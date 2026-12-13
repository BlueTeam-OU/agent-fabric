"""tools/fabric/provisioning/carrier_step.py — steps 7c-7e of a new-agent run: a new
login's way onto the channel without the relay (agent-fabric ADR-064; the
relay-free cutover's W14).

  7c  the pinned carrier release installed, as the account (account_carrier.py install)
  7d  the account's roster row (naming its host when that is not the coordinator's): valid already (a re-run after the coordinator
      countersigned it) or written out for the coordinator and the run left open
  7e  the account's control agent and carrier units started (account_carrier.py start); for a moved account (`finish --moved`)
      the opposite: every unit bootstrap started is stopped and disabled until move_agent.py --cut-over

What the relay used to do for a new account — move its inbox cursor to the
channel's newest message (relay_catchup.py) and import its history through
the relay at bootstrap — is nothing here: a carrier delivers what arrives
after it starts, so there is no backlog to skip and nothing to read through
a relay that may be stopped. (Steps 7c-7e and 5 read no relay, and the tests pin that.)

THE ROW is the one step that is not the account's to finish: the account mints
its key and signs its own row (`gzcoord-carrier roster-row`), and the
coordinator picks the port and countersigns it (`roster-admit`, ADR-064 rule 2).
This module never signs for the coordinator. It writes the row where the
operator can read it (on the host the account is placed on, which it names), says the command, and the run ends with
status 3 (open) after everything else ran: the re-run, once the roster on origin/main holds the row, finds it valid
and starts the units. Status 3 is "open" for any of three causes: the row, no user manager yet to start the units in
(`loginctl enable-linger`), or the account's key not yet merged to origin/main; the re-run starts them in all. `roster-row` refuses until the account's key is on
origin/main, which a first run of a new login has not got yet (step 5 only says to commit it): that refusal is open,
with its own words, read from its status; any other refusal of it is a failed step.

Each function returns the lines that leave the run open, [] when done; a step
that fails dies (steps are idempotent, a re-run converges).
"""
from __future__ import annotations

import re

import json
import os
import socket
import subprocess

import roots

OPEN_EXIT = 3        # the worker's and new-agent's status for "every step ran; something is left for another login or a re-run"
UNIT = "agent-fabric-agentd"
DORMANT_UNIT = re.compile(r"agent-fabric-[A-Za-z0-9_.@-]+\.(service|timer)")
NO_KEY_EXIT = 4   # gzcoord/carrier/main.py NO_KEY_EXIT: roster-row's status for "the key is not on origin/main yet"
ROW_DIR_MODE = 0o755
ROW_MODE = 0o644      # the row holds a public PeerId and signatures; the coordinator's login must read it


def moved(w) -> bool:
    """Whether this run is a move's finish (worker_args --moved). Read with a default so the steps' older callers, which build their
    own argument object, keep their tests unchanged as the oracle."""
    return bool(getattr(w.a, "moved", False))


def _tail(text: str | None, n: int = 5) -> list[str]:
    return [ln for ln in (text or "").splitlines() if ln.strip()][-n:]


def uid_of(login: str) -> int:   # -1: unknown
    """Through getent, as the worker finds the home: the account may live in a directory the Python pwd module reads
    differently from the tools the rest of the run asks. A login getent does not know is a refusal at the caller, not a guess."""
    got = subprocess.run(["getent", "passwd", login], capture_output=True, text=True, timeout=30, check=False)
    fields = got.stdout.strip().split(":")
    if got.returncode != 0 or len(fields) < 3 or not fields[2].isdigit():
        return -1
    return int(fields[2])


def manager_env(w) -> list[str]:
    """The account's user manager, which `sudo -u` + `env -i` does not reach: the same variables a login session has."""
    # AGENT_FABRIC_RUN_USER: where the host keeps user runtime directories, a test's own tree instead of /run/user.
    uid = uid_of(w.a.login)
    if uid < 0:
        w.die(f"step failed: the uid of {w.a.login} could not be read (getent passwd); nothing after it ran")
    run = f"{w.env.get('AGENT_FABRIC_RUN_USER') or '/run/user'}/{uid}"
    return [f"XDG_RUNTIME_DIR={run}", f"DBUS_SESSION_BUS_ADDRESS=unix:path={run}/bus"]


def host_name() -> str:
    return socket.gethostname().split(".")[0]


def install(w, env: list[str] | None = None) -> None:
    script = roots.account_clone(w.home, "tools", "fabric", "provisioning", "account_carrier.py")
    if w.a.dry:
        w.say(f"would: as {w.a.login}: account_carrier.py install")
        return
    # The account's user manager is reached, so a release replaced under running units restarts them, as when agentd
    # runs the same install; without it the units are invisible, run on the old programs, and 7e finds them replaced.
    got = w.as_login([w.py, "-I", script, "install"], env=env, login_shell=False)
    if got.returncode != 0:
        for ln in _tail(got.stdout):
            w.say(f"   {ln}")
        w.die(f"step failed: the carrier release for {w.a.login} (account_carrier.py install); nothing after it ran")
    w.say("7c. carrier release " + ("already installed" if '"status": "current"' in (got.stdout or "") else "installed"))


def row_file(w) -> str:
    base = w.env.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "agent-fabric", "new-agent", f"roster-row-{w.a.login}.json")


def placement_host(w) -> str | None:
    """The registry id the row must name as `host`, None for the coordinator's own host (ADR-064 rule 2: one spelling of
    that host, no key; roster.valid_rows refuses the other). The host is this worker's own, the one the account is placed
    on and the run reached as a registry id, never a name the operator typed. A registry that cannot be read, or that does
    not hold this host, is a failed step: a row without its host would be admitted as the coordinator's."""
    # Imported here: new_agent.py imports this module on every run, and only a row that is written needs the roster library.
    from gzcoord.carrier import roster as rosterlib
    from provisioning import host_steps
    here = host_steps.host_check(w.a.login).split("\n", 1)[0]    # `hostname -s`, the id the coordinator reached this host as
    path = roots.hosts_registry(root=roots.checkout_operator(w.root))    # beside the worker's checkout, as worker.py reads it
    try:
        with open(path, encoding="utf-8") as fh:
            hosts = json.load(fh)["hosts"]
        if not isinstance(hosts, dict):
            raise TypeError("hosts is not an object")
        coordinator = rosterlib.coordinator_host(rosterlib.Roster("", "", (0, 0), (), hosts))
    except (OSError, ValueError, KeyError, TypeError, rosterlib.RosterError) as exc:
        w.die(f"step failed: the hosts registry {path} cannot name the coordinator's host for {w.a.login}'s roster row ({type(exc).__name__}: {exc}); nothing after it ran")
    if here == coordinator:
        return None
    if here not in hosts:
        w.die(f"step failed: this host, {here}, is not in the hosts registry {path}, so {w.a.login}'s roster row cannot name it; nothing after it ran")
    return here


def roster_row(w) -> list[str]:
    """7d. The account's row valid in its own clone's roster (render-config refuses otherwise), or the row written out."""
    login = w.a.login
    carrier = roots.account_clone(w.home, "bin", "gzcoord-carrier")
    if w.a.dry:
        w.say(f"would: as {login}: gzcoord-carrier render-config (is its roster row valid?), else roster-row")
        return []
    # A moved account's clone still holds the OLD host's row for its agent id, and that row is valid, so render-config says
    # nothing about the row this host must get: the moved path compares peer and host below, never render-config.
    if not moved(w) and w.as_login([carrier, "render-config"], login_shell=False).returncode == 0:
        w.say("7d. roster row valid")
        return []
    got = w.as_login([carrier, "roster-row"], login_shell=False, stderr=subprocess.PIPE)   # stdout is the JSON
    why = _tail(got.stderr, 1)
    if got.returncode == NO_KEY_EXIT and why:
        # The one refusal that is a hand-over and not a failure: the account's key is not on origin/main yet, and step 5
        # only said to commit it. The run is left open with the order that fixes it, since every step after this one is
        # independent of it. Told by the carrier's exit status 4, never by its words; every
        # other refusal, status 2 (a wrong login in the lineage, no secret subkey, a program that is not the release's, a bad
        # signature), does not converge by merging keys, so it stays a failed step; an unknown refusal fails, never opens.
        return [f"gzcoord-carrier roster-row refused for {login}: {why[0]}; once identities/keys/ is merged to origin/main, "
                "re-run this command, which writes the row for the coordinator; the carrier is not started"]
    try:
        row = json.loads(got.stdout) if got.returncode == 0 else None
    except ValueError:
        row = None
    if not isinstance(row, dict):
        for ln in _tail(got.stderr):
            w.say(f"   {ln}")
        w.die(f"step failed: gzcoord-carrier roster-row as {login} (exit {got.returncode}); nothing after it ran")
    # Not under login_signature, countersigned at admit with the rest (admit.py ROW_IN_KEYS), so adding it here is sound.
    host = placement_host(w)
    if host is not None:
        row["host"] = host
    if moved(w) and _roster_holds(w, row):
        w.say("7d. roster row valid (this host's PeerId and host are in the roster)")
        return []
    path = row_file(w)
    os.makedirs(os.path.dirname(path), mode=ROW_DIR_MODE, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, ROW_MODE)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(row, fh, indent=1, sort_keys=True)
        fh.write("\n")
    os.chmod(path, ROW_MODE)
    w.say(f"7d. roster row of {login} written to {path} on {host_name()}")
    return [f"roster row of {login} needs the coordinator's countersignature: the row is {path} on {host_name()}; as fabric-coordinator, "
            f"gzcoord-carrier roster-admit {path} --port <free port in the roster's range>, merge the roster, "
            "then re-run this command; the carrier is not started"]


def _roster_holds(w, row: dict) -> bool:
    """Whether the account's clone roster already holds the row this host just made: the same agent id, PeerId and host. The
    old host's row (same agent id, another PeerId) is not it: a re-key is the coordinator's removal and admission (ADR-064 rule 3)."""
    from control.carrier_install import ROSTER_REL   # a moved account's step only; the module is large
    path = roots.account_clone(w.home, *ROSTER_REL.split(os.sep))
    got = w.as_login(["cat", path], login_shell=False, stderr=subprocess.PIPE)
    try:
        rows = json.loads(got.stdout)["rows"] if got.returncode == 0 else []
    except (ValueError, KeyError, TypeError):
        rows = []
    return any(isinstance(r, dict) and r.get("agent_id") == row.get("agent_id") and r.get("peer_id") == row.get("peer_id")
               and r.get("host") == row.get("host") for r in rows)


def start(w, env: list[str] | None = None) -> list[str]:
    """7e. The control agent and the carrier's two units, in the account's user manager."""
    login = w.a.login
    if w.a.dry:
        w.say(f"would: as {login}: systemctl --user enable --now {UNIT}; account_carrier.py start")
        return []
    env = env or manager_env(w)
    run_dir = env[0].split("=", 1)[1]
    if not w.sudo_test("-S", f"{run_dir}/bus"):
        return [f"{login} has no user manager at {run_dir}/bus (loginctl enable-linger {login}): the control agent and the "
                "carrier are installed, not started"]
    got = w.as_login(["systemctl", "--user", "enable", "--now", UNIT + ".service"], env=env, login_shell=False)
    if got.returncode != 0:
        for ln in _tail(got.stdout):
            w.say(f"   {ln}")
        w.die(f"step failed: systemctl --user enable --now {UNIT} as {login}; nothing after it ran")
    script = roots.account_clone(w.home, "tools", "fabric", "provisioning", "account_carrier.py")
    got = w.as_login([w.py, "-I", script, "start"], env=env, login_shell=False)
    if got.returncode != 0:
        for ln in _tail(got.stdout):
            w.say(f"   {ln}")
        w.die(f"step failed: the carrier's units for {login} (account_carrier.py start); nothing after it ran")
    w.say(f"7e. {UNIT} and the carrier's units started")
    return []


def leave_dormant(w, env: list[str] | None) -> None:
    """7e for a moved account: everything bootstrap (step 7) enabled and started is off again, the control agent, the harness and
    the timers alike: a timer left running would, from the target, back this agent's state up into the store it shares with the
    source. bootstrap.py is the supply tier's, so the worker undoes the start here; a re-run finds it already off. A host with
    no user manager never started anything."""
    login = w.a.login
    if w.a.dry:
        w.dormant_done = True
        w.say(f"would: as {login}: systemctl --user disable --now {UNIT} and every other enabled agent-fabric-* unit (moved: dormant until move_agent.py --cut-over)")
        return
    run_dir = env[0].split("=", 1)[1]
    if not w.sudo_test("-S", f"{run_dir}/bus"):
        w.say(f"7e. moved: no user manager at {run_dir}/bus, so nothing was started; {UNIT} stays installed and dormant")
        w.dormant_done = True
        return
    listing = w.as_login(["systemctl", "--user", "list-unit-files", "agent-fabric-*", "--state=enabled", "--no-legend", "--plain"],
                         env=env, login_shell=False)
    if listing.returncode not in (0, 1) or (listing.returncode == 1 and listing.stdout.strip()):   # exit 1 and no output: nothing enabled
        for ln in _tail(listing.stdout):
            w.say(f"   {ln}")
        w.die(f"step failed: systemctl --user list-unit-files as {login}; nothing after it ran")
    names = [ln.split()[0] for ln in listing.stdout.splitlines() if ln.split() and DORMANT_UNIT.fullmatch(ln.split()[0])]
    # The control agent too when its file is installed at all (any state); a bootstrap that failed before installing it has
    # nothing to stop, and `disable` of an unknown unit would end the run with a step that is not the cause.
    installed = w.as_login(["systemctl", "--user", "list-unit-files", UNIT + ".service", "--no-legend", "--plain"], env=env, login_shell=False)
    if installed.returncode == 0 and any(ln.split()[:1] == [UNIT + ".service"] for ln in installed.stdout.splitlines()):
        names.append(UNIT + ".service")
    todo = sorted(set(names))
    for unit in todo:
        got = w.as_login(["systemctl", "--user", "disable", "--now", unit], env=env, login_shell=False)
        if got.returncode != 0:
            for ln in _tail(got.stdout):
                w.say(f"   {ln}")
            w.die(f"step failed: systemctl --user disable --now {unit} as {login}; nothing after it ran")
    w.say(f"7e. moved: {len(todo)} unit(s) stopped and disabled ({', '.join(todo) or 'none installed'}), the carrier's units not started "
          "(move_agent.py --cut-over starts them)")
    w.dormant_done = True


def ensure_dormant(w) -> None:
    """For `finish --moved`, whatever the steps after bootstrap did: the units are off. Run after a failed step too, so a refusal
    never leaves the target answering for the agent id; a step that already did it is not repeated."""
    if not moved(w) or getattr(w, "dormant_done", False):
        return
    leave_dormant(w, None if w.a.dry else manager_env(w))


def carrier_steps(w) -> list[str]:
    env = None if w.a.dry else manager_env(w)       # a dry run asks no host
    install(w, env)
    open_ = roster_row(w)
    if moved(w):
        # Dormant until the cut-over verb of move_agent.py: the source's daemon and this one must never both answer for
        # the agent id, and the roster that makes this host's row count is the coordinator's merge.
        leave_dormant(w, env)
        return open_
    return open_ or start(w, env)
