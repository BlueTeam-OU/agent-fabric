#!/usr/bin/env python3
"""tools/fabric/new_agent.py — give a role its own account on a host:
everything the control plane can do without a person at a terminal, in
order, idempotently, then the short list of what only a person can do
(ADR-040 Wave 5; runtime/provisioning/new-agent.sh, a shim for one
release, says so and runs this). Run by a
fabric-coordinator holder from its own login; the account steps go through
the host half, runtime/provisioning/new-agent-worker.sh, and the secrets
step is the coordinator's as the account's parent (ADR-038).

Standard library only, and nothing imported from the fabric:
tests/test_new_agent_cli.py runs this in a fixture fabric that holds fakes of the
tools it calls (ADR-040 rule 5's fixture departure).

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):
  argv      <login> <role> (--claude-account <slug> | --no-claude-account)
            [--host <id>] [--project <id>]...
            [--claude VERSION|stable|latest] [--surname <Surname>]
            [--no-signing-key] [--dry-run],
            or <login> --human [--host <id>] [--dry-run],
            or --signing-key-only <login> (step 11 alone); each value
            spaced or with `=`, flags anywhere. -h/--help: HELP on stdout,
            exit 0 (the bash's header, lines 2-52, cut where it cut).
            An unknown flag, a third positional or a missing login/role:
            exit 2 (USAGE for the last). A flag without its value: exit 1,
            one line (bash: "unbound variable"). --claude must be stable,
            latest or a version with an optional [-.]suffix of [A-Za-z0-9.].
            Exactly one of --claude-account and --no-claude-account
            (2026-10-07, the owner: the starting Claude account is part of
            onboarding, so a re-run names it too): neither or both, exit 2.
            --human (ADR-044): no role, and none of --claude-account,
            --no-claude-account, --claude, --project: exit 2.
  stdin     never read by this process; the worker phases and step 11's
            gpg inherit it (pinentry asks there). Step 11 runs when stdin
            and stdout are both terminals, or with none for a key stored
            without a passphrase (gpg-agent's protection column, ADR-057 §5 rule 11).
  env       AGENT_FABRIC_HOSTS_REGISTRY (default runtime/hosts/registry.json);
            everything else reaches the host executor, the worker and the
            store tools as found.
  stdout    HELP; nothing else of its own.
  stderr    `new-agent: …` lines: the host, each step's result, a refusal;
            what store-enroll, the hand-over and the sync print, each line indented three spaces.
  exit      0 when every step ran (or a dry run planned them); 3 when every
            step ran but the carrier is left unstarted: the account's roster
            row, which only fabric-coordinator countersigns (the run says the
            command); or its key not yet on origin/main (roster-row refuses, status 4:
            commit and merge identities/keys/); or no user manager yet to
            start it in; its re-run, once that is settled, starts it; 1 for a
            refusal or a failed step (`step failed: …`, nothing after it
            ran; step 11, the last, fails alone: 0-10 stay done); 2 for
            usage; hostexec's own refusal of the host is 1.

A HUMAN LOGIN (ADR-044; the coordinator's request of 2026-10-08). A
person's login is an identity of the fleet with a kind, `human`, in
runtime/hosts/registry.json: it has an account, a key its parent
certifies, a store and the relay credential, and nothing of a session —
no claude or ori, no SSH host keys, no bootstrap (agent files, hooks,
agentd), no role, no Claude account, no issued key. It is placed and its
kind recorded BEFORE the run, never by it: the kind decides what
fabric-secrets status requires of the login, and the login's own clone is
what status reads, so a run that came first would end NOT OK. A --human
run on a login the registry does not hold as a human is refused, and so
is an agent run on one it does (ADR-044 rule 5: neither becomes the
other). moveto's sudo grant is the host operator's to give.

THE SIGNING KEY, step 11 (the coordinator's request of 2026-10-08: two
agents in two days started unable to sign). The fleet's commit-signing
key is shared (the owner's choice). On a terminal, an agent's last step
imports it: this login's gpg exports the key its git config signs with
and the account's gpg imports it on a pipe — the passphrase is asked by
gpg's own pinentry, never read, echoed or passed here — its ownertrust is
set, and a test signature and `fabric-sign ready openpgp` as the account
prove it. With no terminal the step runs only for a key stored without a passphrase
(gpg-agent's protection column, never its cache); a protected key stops it,
naming the owner's one terminal line, and the run ends with exit 3 (the account cannot sign yet). With --no-signing-key, the closing
prints the two lines a person runs.
A human never gets it (ADR-044 rule 3).

STEP 12 AND THE OPERATOR'S GH TOKEN (the owner, 2026-10-16). Registering the
subkey needs `admin:ssh_signing_key` on the operator's gh token, and a
`gh auth refresh` alone does not last: fabric-secrets sync rewrites gh's config
from the stored GH_TOKEN. So the token's scopes are read before anything is made
(the dry run too; X-OAuth-Scopes of `gh api -i user`, the token never printed)
and, when the scope is missing or unknowable, one paragraph says so and what
fixes it. It never refuses the run.

THE FABRIC'S ORIGIN (same day). Step 4 clones the fabric over https (no key yet);
step 6 only switched the --project clones to their SSH remote. When agent-fabric
is not a --project, the worker is given its registry remote (--fabric-remote) and
switches that clone too, under step 6's rules: only if it differs, never in a dry run.

THE CLAUDE ACCOUNT (ADR-031; the owner, 2026-10-07). Assigned after new-agent
by fabric-accounts, the token was written but the account's own sync
refused it until identities/keys/ merged; new-agent's first sync (operator seed,
bundle, take-bundle, sync --no-pull) applies what the store holds before that. The
seed is this login's operator origin/main, fetched and carried as a git bundle to
~/projects/blueteam-fabric (operator_checkout.py bundle | seed): take-bundle reads the
store's writers from that clone, which step 6c would make only after this bundle brings
the SSH key. A clone already there is never overwritten; a human is not seeded (ADR-044). So
the slug is checked against this login's templates before any account is
made — unknown, tokenless or unreadable all refuse, never skip — the token
is written by the same writer fabric-accounts uses (fabric-secrets store
assign) before the bundle, and finish compares the applied token's
fingerprint with the template's and fails on any other answer.

Deliberate differences from the bash: a flag without its value is one
line, not "unbound variable"; every step is bounded (STEP_TIMEOUT_S, the
worker's phases WORKER_TIMEOUT_S), and one that runs out is that step's
failure; the store tool runs on this interpreter (the fleet's pin), where
the bash ran PATH's python3.

TWO HALVES (review, 2026-09-16). This is the ORCHESTRATOR: it runs on the
coordinator's host and keeps what only the coordinator holds — the
registry, its own store, the API keys. The HOST half,
runtime/provisioning/new-agent-worker.sh, runs on the host the account is
placed on (runtime/hosts/registry.json; --host names a new placement)
through runtime/hostexec/hostexec — directly on this host, over ssh to any
other — in two phases around the secrets step: `prepare` (0-4) and
`finish` (6-10). The host names itself (`hostname -s`, checked against the
registry id) and the coordinator never stamps a host it is not on.

FAILURE SEMANTICS (review, 2026-09-16 — before this, `run x; say done`
announced success whatever x returned, and a failed useradd, clone,
bootstrap or bind left a half-made account while later steps went on).
Every step names one of three: must (a failure stops the run, naming the
step; nothing after it runs), probe (a question, never an error),
best_effort (a failure is one warning line). A pipeline that ends in a
filter is judged by its FIRST command's status, never by the filter's.
tests/test_new_agent_cli.py runs the real sequence against fakes and injects a
failure at each must.

NEVER: a secret value on the terminal (provision keeps them inside its
process, and the parent cannot read what it put); a copy of the
coordinator's admin or provisioning keys (provision shares an allowlist of
names, and refuses those even when named); a guess at a port offset.
"""
from __future__ import annotations

import os
import sys

# Before any import that needs the pin: the modules are the entry (rule 7).
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import pin_entry  # noqa: E402
    pin_entry.ensure(os.path.realpath(__file__), "new-agent")

import json
import pwd
import signal
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import project_clone as pc  # noqa: E402
import roots  # noqa: E402
import workingcopy  # noqa: E402
from provisioning import config as cfg  # noqa: E402
from provisioning.carrier_step import OPEN_EXIT  # noqa: E402
from provisioning.new_agent_args import HELP, Exit, die, parse, parse_signing_key_only, say  # noqa: E402
from provisioning.github_signing_key import scope_notice  # noqa: E402
from provisioning.verify import SIGNING_KEY_ONLY  # noqa: E402
from provisioning.signing import account_holds, on_tty, protected_why, signing_fpr, signing_key  # noqa: E402
from provisioning.steps import Steps  # noqa: E402
from provisioning import surname as persona_surname  # noqa: E402
from provisioning.store_step import HUMAN_SHARED, claude_template, login_kind, secrets_step  # noqa: E402


def project_remote(pid: str) -> str | None:
    """The registry's SSH remote for a project (its first remote when it
    names none), or None when the registry does not hold it."""
    try:
        with open(roots.projects_registry(), encoding="utf-8") as fh:
            return pc.registry_remote(fh.read(), pid)
    except (OSError, ValueError):
        return None


def current_project_id(pid: str) -> str:
    """`pid`'s current id when the registry lists it as renamed_from, else `pid` as given (project_remote then refuses an unknown one)."""
    try:
        return workingcopy.canonical_project(pid, workingcopy.load_registry(roots.projects_registry())) or pid
    except (OSError, ValueError, AttributeError):
        return pid


def hosts_registry(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError) as exc:
        say(f"{path}: {exc}")
        return {}


def new_agent(argv: list[str]) -> int:
    only = parse_signing_key_only(argv)
    coord = pwd.getpwuid(os.getuid()).pw_name
    if coord == "root":
        die("run this as the fabric-coordinator login, not root: the account's store is filled from yours.")
    if only is not None:
        return signing_key_only(only)
    o = parse(argv)
    login, role, host, dry = o["login"], o["role"], o["host"], o["dry"]

    # ---- what is asked for must exist in the fabric ---------------------
    if not o["human"] and not os.path.isfile(os.path.join(roots.role_dir(role), "charter.md")):
        die(f"no role '{role}' under identities/roles/ (fabric-role list).")
    remote = {}
    # An old id resolves to the current one before it names a clone directory; nothing places a project under an old id.
    o["projects"] = [current_project_id(p) for p in o["projects"]]
    for pid in o["projects"]:
        r = project_remote(pid)
        if r is None:
            die(f"project '{pid}' is not in projects/registry.json — register it first.")
        remote[pid] = r
    # The surname before anything is made, the dry run too (ADR-056 rule 4): a run that would end with a claim
    # it cannot write must not make an account first.
    if o["surname"] is not None:
        try:
            why = persona_surname.check(login, o["surname"])
        except persona_surname.Refused as exc:
            why = f"{exc}; nothing made"
        if why:
            die(why)

    # Before anything is made, the dry run too: step 12 is the last to fail and the first the operator can mend.
    if not o["human"]:
        notice = scope_notice()
        if notice:
            say(notice)

    hosts_path = roots.hosts_registry()
    with tempfile.NamedTemporaryFile(prefix="new-agent-", suffix=".log", delete=False) as fh:
        log = fh.name
    LOGS.append(log)
    try:
        return run_steps(o, login, role, host, dry, remote, hosts_path, Steps(log))
    finally:
        remove_logs()


# The bash's EXIT trap removed its log when a signal ended it too; a
# signal's default action ends this process with no finally run. So each
# of these, unless it was ignored on entry, removes the log first and then
# ends the process by the same signal, as the bash's death reported it.
LOGS: list[str] = []


FATAL_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


def remove_logs() -> None:
    while LOGS:
        try:
            os.remove(LOGS.pop())
        except OSError:
            pass


def die_of(signum: int, _frame) -> None:
    remove_logs()
    signal.signal(signum, signal.SIG_DFL)
    os.kill(os.getpid(), signum)


def run_steps(o: dict, login: str, role: str, host: str, dry: bool, remote: dict, hosts_path: str, s: Steps) -> int:
    human = o["human"]
    slug = o["claude-account"]
    fp = claude_template(s, slug) if slug else ""
    # ---- the host the account lives on ----------------------------------
    # Placement is the registry's: an account already placed is provisioned
    # there and nowhere else; a new account goes to --host, or to this host.
    reg = hosts_registry(hosts_path)
    placed = str((reg.get("placement") or {}).get(login, ""))
    kind = login_kind(reg, login, hosts_path)
    if human and not (placed and kind == "human"):
        die(f"{login} is not placed as a human: add \"{login}\": \"<host>\" to placement and \"{login}\": \"human\" to "
            "kinds in runtime/hosts/registry.json, merged, first — its clone reads its kind there (ADR-044); nothing made")
    if not human and kind == "human":
        die(f"{login} is a human login (runtime/hosts/registry.json kinds): new_agent.py {login} --human; an agent's "
            "pieces are never made for it (ADR-044 rule 5)")
    local_host = next((h for h, e in (reg.get("hosts") or {}).items() if isinstance(e, dict) and e.get("ssh") is None), "")
    if placed and host and placed != host:
        die(f"{login} is placed on {placed} (runtime/hosts/registry.json); --host {host} would make a second account of "
            "that name. Move the placement first, or drop --host.")
    host = host or placed or local_host
    if not host:
        die("no host: name one with --host, or register this host (ssh null) in runtime/hosts/registry.json")
    if s.through([cfg.HX, "--resolve", host], timeout=60, quiet_stdout=True) != 0:
        raise Exit(1, None)
    # The host names itself; a name other than the id it was reached as is refused.
    rc, check = s.capture([cfg.HX, host, "--", cfg.WORKER, "host-check", login], timeout=120)
    if rc != 0:
        s.tail(5)
        die(f"host {host}: unreachable, or its worker did not run")
    reported = check.split("\n", 1)[0]
    if reported != host:
        die(f"host {host} answers as '{reported}'; the registry id is the host's short hostname (fabric-host {host} check)")
    say(f"host {host}{' (this host)' if host == local_host else ' (over ssh)'}; account {login}, "
        + ("a human (ADR-044)" if human else f"role {role}"))
    if human:
        say("a human: steps 0, 1 and 4 on the host, 5, then 10; no claude, ori, SSH host keys, bootstrap, role, "
            "toolchain or signing key (ADR-044)")
    if not placed:
        say(f"placement: add \"{login}\": \"{host}\" to runtime/hosts/registry.json placement (fabric-status on the "
            "account reports drift until it is there)")
    dry_arg = ["--dry-run"] if dry else []
    who = ["--human"] if human else [role]
    # Step 11 needs a person at a terminal (pinentry asks there) or a key stored without a passphrase
    # (ADR-057 §5 rule 11).
    signing_next = not human and not o["no-signing-key"] and (on_terminal() or not protected_why())

    # ---- 0-4 on the host ---------------------------------------------------
    claude = ["--claude", o["claude"]] if o["claude"] else []
    if s.through([cfg.HX, host, "--", cfg.WORKER, "prepare", login, *who, *claude, *dry_arg]) != 0:
        die("the host half stopped (above); nothing after it ran")

    # ---- 5. the account's key, store and secrets (ADR-038) ------------------
    # Its parent is this login: the key is made in the account on its host,
    # certified here, its store mirrored here and filled with put — which this
    # login cannot read back. Every piece is idempotent: store-enroll keeps a
    # key and id already made, and provision leaves a name the store holds
    # alone (a key is minted once; a second run must not mint again).
    if dry and human:
        say(f"would: store_enroll.py {login} --host {host} --born-now; provision identity, and share "
            f"{HUMAN_SHARED} only (a human: no other name, no issued key); its store to {login} as a bundle; "
            f"fabric-secrets sync --no-pull as {login}")
    elif dry:
        say(f"would: store_enroll.py {login} --host {host} --role {role} --born-now; provision identity, share, issue-key openrouter "
            f"and openai (each once); this login's operator origin/main to {login} as a git bundle, seeding "
            f"~/projects/blueteam-fabric unless it is there; its store to {login} as a bundle; fabric-secrets sync --no-pull as {login}")
        say(f"would: fabric-secrets store assign {slug} {login} (token {fp}), before the bundle" if slug else
            "would: assign no Claude account (--no-claude-account: the broker path only)")
    else:
        secrets_step(s, login, host, slug, fp, human=human, role=role)
    claim_surname(login, o["surname"], dry)

    # ---- 6-10 on the host ---------------------------------------------------
    clones = [a for pid in o["projects"] for a in ("--clone", f"{pid}={remote[pid]}")]
    account = [] if human else ["--claude-account", f"{slug}={fp}"] if slug else ["--no-claude-account"]
    nxt = ["--signing-key-next"] if signing_next and not dry else []
    # The closing's hand-import lines run here, on the coordinator's host: an
    # account on another reaches its gpg through fabric-host (#118, Codex).
    via = ["--via-host", host] if host != local_host and not human else []
    # Step 4 cloned the fabric over https, as the account had no key; a project clone of it is switched in step 6,
    # and when it is not a --project the worker switches it from this remote. Not for a human (ADR-044: no key).
    fabric = project_remote("agent-fabric") if not human and "agent-fabric" not in o["projects"] else None
    fabric_arg = ["--fabric-remote", fabric] if fabric else []
    finished = s.through([cfg.HX, host, "--", cfg.WORKER, "finish", login, *who, *clones, *account, *nxt, *via, *fabric_arg, *dry_arg])
    if finished not in (0, OPEN_EXIT):
        die("the host half stopped (above); nothing after it ran")
    # Every step ran but one that is another role's (the roster row's countersignature, its key's merge, a user manager): steps 12 and 11 still run and the
    # status says it is open, never that it is done.
    left_open = finished == OPEN_EXIT

    # ---- 12. its signing subkey on GitHub (ADR-057 rule 6) -------------------
    # Best effort: the push token of this login may lack the admin:ssh_signing_key
    # scope, and an agent whose key is not registered still works; its commits
    # read "Unverified" until someone runs the line this prints.
    if not human:
        register_signing_key(s, login, dry)

    # ---- 11. the signing key, at a terminal or for an unprotected key --------
    if dry and signing_next:
        say(f"would: 11. export this login's signing key and import it as {login} (gpg's pinentry asks its "
            "passphrase at a terminal; with none, the key must be stored without one), set its ownertrust, sign once "
            "as it, and run fabric-sign ready openpgp as it")
    elif signing_next:
        rc = signing_key(login, host, via=host if host != local_host else "")
        return rc or (OPEN_EXIT if left_open else 0)
    elif not human and not dry and not o["no-signing-key"]:
        # No terminal and a protected key (ADR-057 §5 rule 11): the run is not finished silently. An account that
        # already holds the key can sign, so only one that lacks it opens the exit.
        fpr, _ = signing_fpr()
        if not fpr or not account_holds(login, host, fpr):
            say(f"11. the signing key: NOT carried — no terminal, and {protected_why() or 'the key could not be carried'}; "
                f"{login} cannot sign commits until it is")
            say(f"    the owner's one line, at a terminal: {SIGNING_KEY_ONLY.format(login=login)}")
            return OPEN_EXIT
    return OPEN_EXIT if left_open else 0


def claim_surname(login: str, surname: str | None, dry: bool) -> None:
    """5a. The surname claim, once step 5 has given the account its agent id (ADR-056 rule 4): written into this
    checkout, never committed here — fabric-coordinator commits claims.json and surnames.json with identities/keys/. The first name stays
    null until the agent chooses one (rule 5). A must: an agent provisioned without the claim it was promised
    would take the surname's name with no record of it."""
    if surname is None:
        return
    if dry:
        say(f"would: 5a. claim {surname} for {login}'s agent id in identities/personas/claims.json (first_name null: "
            "the agent chooses it) and mark it taken in identities/personas/surnames.json, to commit with identities/keys/")
        return
    try:
        aid = persona_surname.write_claim(login, surname)
    except (persona_surname.Refused, OSError) as exc:
        die(f"step failed: 5a. the surname claim: {exc}")
    say(f"5a. {surname} claimed for {login} ({aid}) in identities/personas/claims.json and marked taken in "
        "identities/personas/surnames.json, first_name null until it chooses one (ADR-056 rule 5); fabric-coordinator "
        "commits both with identities/keys/")


def signing_key_only(login: str) -> int:
    """`--signing-key-only <login>`: step 11 and nothing else, for an account that exists — when new-agent ran
    without a terminal, with --no-signing-key, or its step 11 failed, only printed lines were left (2026-10-15).
    Runs at a terminal, or with none for a key stored without a passphrase (ADR-057 §5 rule 11; a protected key
    makes the step itself fail, naming the owner's line); refused for a human (ADR-044 rule 3).
    The host is the registry's placement, else this host, as for the run that made the account."""
    hosts_path = roots.hosts_registry()
    reg = hosts_registry(hosts_path)
    if login_kind(reg, login, hosts_path) == "human":
        die(f"{login} is a human login (runtime/hosts/registry.json kinds): a human holds no signing key for the "
            "control plane (ADR-044 rule 3); nothing done")
    local_host = next((h for h, e in (reg.get("hosts") or {}).items() if isinstance(e, dict) and e.get("ssh") is None), "")
    host = str((reg.get("placement") or {}).get(login, "")) or local_host
    if not host:
        die(f"no host for {login}: no placement in runtime/hosts/registry.json and no host of this one's; nothing done")
    # The account must exist before the key is exported: the export asks the passphrase, and an import into no
    # account would spend it on a failure.
    with tempfile.NamedTemporaryFile(prefix="new-agent-", suffix=".log", delete=False) as fh:
        LOGS.append(fh.name)
    try:
        s = Steps(LOGS[-1])
        rc, check = s.capture([cfg.HX, host, "--", cfg.WORKER, "host-check", login], timeout=120)
        if rc != 0:
            s.tail(5)
            die(f"host {host}: unreachable, or its worker did not run; nothing done")
        lines = check.split("\n")
        if lines[0] != host:
            die(f"host {host} answers as '{lines[0]}'; the registry id is the host's short hostname; nothing done")
        if "account: present" not in lines:
            die(f"{login} has no account on {host}: --signing-key-only is for an account new-agent made; nothing done")
    finally:
        remove_logs()
    say(f"11 alone: the signing key into {login}'s keyring on {host}")
    return signing_key(login, host, via=host if host != local_host else "")


def register_signing_key(s: Steps, login: str, dry: bool) -> None:
    by_hand = f"python3 {cfg.GITHUB_SIGNING_KEY} add {login}"
    if dry:
        say(f"would: 12. register {login}'s signing subkey, in SSH form, as a GitHub signing key ({by_hand})")
        return
    rc, out = s.capture([sys.executable, cfg.GITHUB_SIGNING_KEY, "add", login])
    if rc == 0:
        say(f"12. {out or 'its signing key is registered on GitHub'}")
        return
    s.tail(1)
    say(f"12. its signing key was NOT registered on GitHub (above): its commits read Unverified there until: {by_hand}")


def on_terminal() -> bool:
    """A person at this terminal: stdin and stdout both one."""
    return on_tty()


def main(argv: list[str]) -> int:
    for sig in FATAL_SIGNALS:
        if signal.getsignal(sig) != signal.SIG_IGN:
            signal.signal(sig, die_of)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="surrogateescape")
    try:
        return new_agent(argv)
    except Exit as exc:
        if exc.code == 0 and exc.msg is None:
            sys.stdout.write(HELP)
        elif exc.msg:
            print(exc.msg, file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
