"""tools/fabric/provisioning/move.py — move an existing agent to another host with its
keyring carried (j189; the owner's "move means move", ADR-064 rule 1, ADR-038 rule 4;
plan section 3.5 of the j422 proposal under docs/proposals/). The entry
is tools/fabric/move_agent.py; its contract and exit codes are in its docstring.

WHAT IS THE AGENT'S IDENTITY HERE. The agent id lineage.json holds (ADR-039), the GPG
key committed at identities/keys/<id>.asc, and the store named by that id keep every
one of their values. What is NEW on the target is only what ADR-064 rule 3 makes host
bound: the transport key and, when the agent first runs there, the fabric-control key.
No identity key is minted and no store key enrolled: new_agent.py's step 5 is never
called, and `store init`, which would commit a second root into the store, never runs.

THE SECRET BOUNDARY. The key is exported on the source and imported on the target by
move_host.Hx.pipe, two hostexec processes joined by one file descriptor this process
never reads. The store travels the same way, as a pack streamed into `git index-pack --stdin`
on the target: no file holds it, only the scratch repository the pack is indexed into (ciphertext and signed
history; removed on exit and on HUP, INT and TERM). The shared signing key (step 2b, ADR-057 §5 rule 11) travels from the
coordinator's own keyring by signing.import_key, the one exporter step 11 of new-agent uses, on the
same kind of pipe; no call here carries a key, and none has one in its arguments.

REFUSE FIRST. Everything that could make the move wrong is read before any account is
made, each failure named, all of them said at once; a read that gets no answer is a
refusal, never "fine" (unknown stays unknown).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from typing import Callable

from provisioning import config as cfg, move_keys as mk, signing
from provisioning.launch_record import PROVIDERS as LAUNCH_PROVIDERS
from provisioning.move_host import Hx

OPEN_EXIT = 3
# Where an account's store lives, relative to its home: secretstore.core.store_dir(); tests/test_move_agent.py pins the equality.
STORE_REL = ".local/share/agent-fabric/secrets"
# The two git config keys a store's trust hangs on (secretstore.trust.TRUST_KEY, mirrors.FIRST_CONTACT_KEY; the test pins them).
TRUST_KEY = "agent-fabric.trustedbase"
FIRST_CONTACT_KEY = "agent-fabric.firstcontact"
AGENT_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
FINGERPRINT = re.compile(r"[0-9A-F]{40,64}")
SIGN_LINE = b"move-agent: a test signature\n"
ACCOUNT_JOBS = "projects/agent-fabric/bin/fabric-jobs"
ACCOUNT_SECRETS = "projects/agent-fabric/bin/fabric-secrets"
# `fabric-sign ready` at the person's terminal: hostexec's `env -i` leaves the account's gpg no GPG_TTY, so the shell names the pty
# it was given before gpg's pinentry runs (step 11's test signature does the same). The key is "$1", never spliced.
READY_TTY = 't="$(tty)" || t=""; GPG_TTY="$t" exec ' + cfg.ACCOUNT_SIGN + ' ready openpgp "$1"'
ACCOUNT_ROLE = "projects/agent-fabric/bin/fabric-role"
# The working-state classes, in the order `fabric-secrets state count|apply` print them (secretstore/statecopy.CLASSES; the test pins
# the equality). The jobs are the one member the restore leaves to its own step: that file on the target is the source's current
# list, the backup's is as old as the backup.
STATE_CLASSES = ("memory", "plans", "state")
JOBS_MEMBER = "state/jobs.json"

# Run as the account on the source, one sh, one answer: a line `move-probe<TAB>kind<TAB>...` each. The profile of a login shell
# may print anything, so only these lines count, and the last must be `done`. A branch counts as unpushed when any of its commits
# is on no remote-tracking ref (a branch pushed under another name is pushed; a branch with no remote at all is not), and HEAD
# is read too, so work on a detached checkout is not lost between the branches. Untracked files are dirt: the move leaves them behind.
PROBE = r'''
t() { printf 'move-probe\t%s' "$1"; shift; for a in "$@"; do printf '\t%s' "$a"; done; printf '\n'; }
store="$HOME/''' + STORE_REL + r'''"
for d in "$HOME"/projects/*; do
  [ -e "$d/.git" ] || continue
  n=${d##*/}
  if ! st=$(git -C "$d" status --porcelain 2>/dev/null); then t unreadable "$n"; continue; fi
  [ -z "$st" ] || t dirty "$n"
  if ! refs=$(git -C "$d" for-each-ref --format='%(refname)' refs/heads 2>/dev/null); then t unreadable "$n"; continue; fi
  set -f
  for r in HEAD $refs; do
    if git -C "$d" rev-parse -q --verify "$r" >/dev/null 2>&1; then
      if ! x=$(git -C "$d" rev-list -1 "$r" --not --remotes 2>/dev/null); then t unreadable "$n"; break; fi
      [ -z "$x" ] || t unpushed "$n" "${r#refs/heads/}"
    fi
  done
  set +f
  [ -d "$d/.git" ] && t repo "$n" "$(git -C "$d" remote get-url origin 2>/dev/null)"
done
if [ -d "$store/.git" ]; then
  t store present
  if s=$(git -C "$store" status --porcelain --untracked-files=no 2>/dev/null) && [ -z "$s" ]; then :; else t store-dirty; fi
  if h=$(git -C "$store" rev-parse HEAD 2>/dev/null); then t store-head "$h"; else t store-unreadable; fi
  if a=$(git -C "$store" rev-list -1 HEAD --not refs/remotes/origin/main 2>/dev/null); then [ -z "$a" ] || t store-unpushed; else t store-unreadable; fi
  t store-url "$(git -C "$store" config --get remote.origin.url 2>/dev/null)"
  t store-trust "$(git -C "$store" config --get ''' + TRUST_KEY + r''' 2>/dev/null)"
  t store-first "$(git -C "$store" config --get ''' + FIRST_CONTACT_KEY + r''' 2>/dev/null)"
  t store-gpgid "$(cat "$store/.gpg-id" 2>/dev/null)"
else
  t store missing
fi
t done
'''

# Run as the account on the target, a pack on stdin (STORE_PACK): the store built from it in a scratch directory of the account's
# own home and moved into place only once complete, so a failure leaves no half store. Nothing but the scratch directory is ever
# written: the pack goes into the object database as it arrives, so no bundle file holds the ciphertext. What `git clone` of a
# bundle set up is set up here by hand, because the probe and STORE_FF read it: refs/remotes/origin/main at the same commit as
# main (so a source commit not yet pushed is "pushed" on the target, as before), branch.main's upstream, the remote's url, and the
# trust anchors. $4 is the commit the source packed; update-ref fails if the stream did not carry it, and rev-list --objects walks
# the whole history so a pack with a missing object is refused here, not on the first read of the store. The scratch directory is
# removed on exit and on a hangup or a kill that can be caught (whether a trap on EXIT alone runs for a signal depends on the sh,
# so the signals are named); only SIGKILL leaves it, in the account's home with mode 0700.
CLONE = r'''
set -eu
store="$HOME/''' + STORE_REL + r'''"
[ ! -e "$store" ] || { echo "move-agent: $store already exists on this host" >&2; exit 3; }
umask 077
d=
trap 'rm -rf "$d"' EXIT
# The EXIT trap is first and "$d" empty until mktemp answers (rm -rf "" removes nothing). The three signals are ignored around
# mktemp so that a hangup to the whole session cannot kill it between its mkdir and its write of the name, which would leave the
# directory with d empty; an ignored disposition survives the exec. A hangup lost here still ends the run: the connection is gone,
# index-pack fails on stdin, set -e runs the EXIT trap.
trap '' HUP INT TERM
d=$(mktemp -d "$HOME/.move-store.XXXXXX")
trap 'exit 1' HUP INT TERM
git init -q -b main "$d/store"
git -C "$d/store" index-pack --stdin >/dev/null
git -C "$d/store" update-ref refs/heads/main "$4"
git -C "$d/store" rev-list --objects --quiet "$4"
git -C "$d/store" update-ref refs/remotes/origin/main "$4"
git -C "$d/store" remote add origin "$1"
git -C "$d/store" config branch.main.remote origin
git -C "$d/store" config branch.main.merge refs/heads/main
git -C "$d/store" checkout -q -f main
git -C "$d/store" config ''' + TRUST_KEY + r''' "$2"
if [ -n "$3" ]; then git -C "$d/store" config ''' + FIRST_CONTACT_KEY + r''' "$3"; fi
mkdir -p "$(dirname "$store")"
mv "$d/store" "$store"
'''
# The provider the account last launched on, which the agent files installed on the target must follow (a worker `finish` with no
# record would choose from the flags it is given: --no-claude-account alone means openrouter). The state directory is the one
# AGENTS.md names; the writer on the target keeps an existing record, so the carried one is what `finish` finds.
READ_LAUNCH = 'cat "${XDG_STATE_HOME:-$HOME/.local/state}/agent-fabric/agents/$(id -un)/launch-provider.json"'
WRITE_LAUNCH = 'exec python3 -I "$HOME/projects/agent-fabric/tools/fabric/provisioning/launch_record.py" "$1"'
JOBS_FILE = "${XDG_STATE_HOME:-~/.local/state}/agent-fabric/agents/<login>/jobs.json"
STORE_FF = f'git -C "$HOME/{STORE_REL}" fetch -q origin main && git -C "$HOME/{STORE_REL}" merge -q --ff-only FETCH_HEAD'
STORE_HEAD = f'git -C "$HOME/{STORE_REL}" rev-parse HEAD 2>/dev/null || echo none'
# $1 is the commit to carry, the head the probe read: the pack holds exactly its history, never the other branches of the store.
STORE_PACK = f'printf "%s\\n" "$1" | git -C "$HOME/{STORE_REL}" pack-objects -q --revs --stdout'


class Refused(Exception):
    """One line to say, exit 1."""


def pipe_failure(what: str, source: str, target: str, exp, imp) -> str | None:
    """The refusal for a finished pipe, or None. An importer that stops early makes the exporter die of a broken pipe, so a
    failure on both sides says both: the exporter's line alone would name the symptom."""
    parts = [f"{what} on {side} failed: {r.why()}" for side, r in ((source, exp), (target, imp)) if r.rc != 0]
    if len(parts) == 2:
        return f"{parts[1]} (the export on {source} said: {exp.why()})"
    return parts[0] if parts else None


@dataclass
class Env:
    """What the move reads and runs, so a test hands it fixtures: the host executor, the registries, the fabric's keys."""
    hx: Hx
    worker: str
    fabric_ctl: str
    hosts_path: str
    keys_dir: str
    remote_of: Callable[[str], str | None]
    canonical: Callable[[str], str]
    gpg: str = "gpg"
    say: Callable[[str], None] = lambda m: print(f"move-agent: {m}", file=sys.stderr, flush=True)
    sleep: Callable[[float], None] = time.sleep
    # policies/signing.json; "" carries no shared key (a test that is not about it). The real entry always passes it.
    policy_path: str = ""
    agent: str = "gpg-connect-agent"
    terminal: Callable[[], bool] = signing.on_tty


@dataclass
class Probe:
    dirty: list[str] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)
    unpushed: list[tuple[str, str]] = field(default_factory=list)
    repos: dict[str, str] = field(default_factory=dict)
    store: dict[str, str] = field(default_factory=dict)
    flags: set[str] = field(default_factory=set)
    done: bool = False


def parse_probe(text: str) -> Probe:
    p = Probe()
    for line in text.splitlines():
        f = line.split("\t")
        if f[0] != "move-probe" or len(f) < 2:
            continue
        kind, rest = f[1], f[2:]
        if kind == "done":
            p.done = True
        elif kind == "dirty" and rest:
            p.dirty.append(rest[0])
        elif kind == "unreadable" and rest:
            p.unreadable.append(rest[0])
        elif kind == "unpushed" and len(rest) >= 2:
            p.unpushed.append((rest[0], rest[1]))
        elif kind == "repo" and rest:
            p.repos[rest[0]] = rest[1] if len(rest) > 1 else ""
        elif kind == "store" and rest:
            p.store["presence"] = rest[0]
        elif kind.startswith("store-"):
            if rest:
                p.store[kind[6:]] = rest[0]
            else:
                p.flags.add(kind)
    return p


def read_json(path: str) -> object:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        raise Refused(f"{path}: {exc}") from None


class Move:
    def __init__(self, env: Env, login: str, target: str, *, dry: bool):
        self.e, self.login, self.target, self.dry = env, login, target, dry
        self.hx = env.hx
        self.source = ""
        self.agent_id = ""
        self.role = ""
        self.provider = ""
        self.job_table: list[tuple[str, str]] = []
        self.committed: list[mk.Key] = []
        self.probe = Probe()
        self.job_ids: list[str] = []
        self.clones: dict[str, str] = {}
        self.local_host = ""
        self.hosts: dict = {}
        self.shared = ""
        self.target_account = False

    say = property(lambda self: self.e.say)

    # ---- reading the registry --------------------------------------------------------------------------------------------
    def registry(self) -> dict:
        reg = read_json(self.e.hosts_path)
        if not isinstance(reg, dict):
            raise Refused(f"{self.e.hosts_path} is not a registry")
        self.hosts = reg.get("hosts") if isinstance(reg.get("hosts"), dict) else {}
        self.local_host = next((h for h, v in self.hosts.items() if isinstance(v, dict) and v.get("ssh") is None), "")
        return reg

    def placement(self, reg: dict) -> str:
        pl = reg.get("placement")
        return str(pl.get(self.login, "")) if isinstance(pl, dict) else ""

    # ---- 1. refuse unless ------------------------------------------------------------------------------------------------
    def preflight(self) -> list[str]:
        """Every refusal, named, in one pass; [] when the move may start. Nothing here changes a host."""
        out: list[str] = []
        try:
            reg = self.registry()
        except Refused as exc:
            return [str(exc)]
        kinds = reg.get("kinds")
        if isinstance(kinds, dict) and kinds.get(self.login) == "human":
            out.append(f"{self.login} is a human login (runtime/hosts/registry.json kinds): only an agent is moved (ADR-044)")
        self.source = self.placement(reg)
        if not self.source:
            out.append(f"{self.login} is not placed on any host (runtime/hosts/registry.json placement): there is nothing to move it from")
        elif self.source not in self.hosts:
            out.append(f"{self.login} is placed on {self.source}, which the registry does not hold as a host")
        elif self.source == self.target:
            out.append(f"{self.login} is already placed on {self.target}: nothing to move (--cut-over is the next verb)")
        if self.target not in self.hosts:
            out.append(f"the target {self.target} is not registered in runtime/hosts/registry.json")
        out += self.identity()
        if self.target in self.hosts and self.source != self.target:
            out += self.target_ready()
            out += self.shared_ready()
        if self.source in self.hosts and self.source != self.target:
            out += self.source_ready()
        return out

    def identity(self) -> list[str]:
        try:
            lineage = read_json(os.path.join(self.e.keys_dir, "lineage.json"))
        except Refused as exc:
            return [str(exc)]
        hits = [a for a, r in lineage.items() if isinstance(r, dict) and r.get("login") == self.login] if isinstance(lineage, dict) else []
        if len(hits) != 1 or not AGENT_ID.fullmatch(hits[0]):
            return [f"identities/keys/lineage.json records {len(hits)} agent(s) for {self.login}; the move needs exactly one id"]
        self.agent_id = hits[0]
        asc = os.path.join(self.e.keys_dir, f"{self.agent_id}.asc")
        try:
            r = subprocess.run([self.e.gpg, "--batch", "--show-keys", "--with-colons", asc], capture_output=True, timeout=60,
                               stdin=subprocess.DEVNULL, text=True, errors="replace")
        except (OSError, subprocess.TimeoutExpired) as exc:
            return [f"the committed key {asc} could not be read: {exc}"]
        self.committed = mk.parse_keys(r.stdout) if r.returncode == 0 else []
        if mk.primary(self.committed) is None or mk.signing_subkey(self.committed) is None:
            return [f"the committed key {asc} lists no primary key with a live signing subkey"]
        if not all(FINGERPRINT.fullmatch(k.fpr) for k in self.committed):
            return [f"the committed key {asc} lists a fingerprint that is not hexadecimal; it is never put on a command line"]
        return []

    def target_ready(self) -> list[str]:
        out: list[str] = []
        t = self.target
        if self.hx.resolve(t).rc != 0:
            return [f"the target {t} has no route from here (hostexec --resolve {t})"]
        r = self.hx.run(t, [self.e.worker, "host-check", self.login], timeout=120)
        lines = r.out.split("\n")
        if not r.ok:
            return [f"the target {t} is unreachable, or its worker did not run: {r.why()}"]
        self.target_account = "account: present" in lines
        if lines[0] != t:
            out.append(f"the target {t} answers as '{lines[0]}'; the registry id is the host's short hostname")
        m = self.hx.run(t, ["@fabric/bin/fabric-managed", "check"], timeout=120)
        if not (m.ok and "in force" in m.out.split("\n", 1)[0]):
            out.append(f"managed settings are not in force on {t} ({m.why()}): runtime/hosts/README.md step 10")
        return out

    def shared_on_target(self) -> bool:
        """Whether the account's keyring on the target holds the shared key's signing secret; a listing that did not answer is a
        refusal, and only gpg's "No secret key" at status 2 is absence."""
        r = self.hx.run(self.target, ["gpg", "--batch", "--list-secret-keys", "--with-colons", "--", self.shared], login=self.login, timeout=120)
        # gpg and hostexec both exit 2 for many errors; only gpg's own words are "this keyring holds no such key".
        if r.rc == 2 and "No secret key" in r.err:
            return False
        if not r.ok:
            raise Refused(f"{self.login}'s keyring on {self.target} could not be read for the shared signing key: {r.why()}")
        return signing.signs_with_secret(r.out)

    def shared_ready(self) -> list[str]:
        """ADR-057 §5 rule 11, refused first: the coordinator's keyring must hold the shared key's secret, and the carry must be
        able to run without a person (every keygrip stored without a passphrase: gpg-agent's protection column) or with one (a terminal for pinentry). Nothing is asked of
        either when the account on the target already holds the key: no export will happen."""
        if not self.e.policy_path:
            return []
        key, why = signing.policy_key(self.e.policy_path)
        if why:
            return [f"the shared signing key could not be read from the policy: {why}"]
        self.shared = key
        if not key:
            return []
        if self.target_account:
            try:
                if self.shared_on_target():
                    return []
            except Refused as exc:
                return [str(exc)]
        grips, why = signing.keygrips(key, self.e.gpg)
        if not grips:
            return [f"the shared signing key {key[-16:]} cannot be carried to {self.target}: {why}"]
        if self.e.terminal():
            return []
        held = signing.protection_problem(key, gpg=self.e.gpg, agent=self.e.agent)
        if held:
            return [f"the shared signing key {key[-16:]} must be carried to {self.login} on {self.target}, and there is no terminal for "
                    f"pinentry and {held}; the owner's one line, at a terminal: python3 tools/fabric/move_agent.py {self.login} --to {self.target}"]
        return []

    def source_ready(self) -> list[str]:
        out: list[str] = []
        s, login = self.source, self.login
        r = self.hx.run(s, [self.e.worker, "host-check", login], timeout=120)
        lines = r.out.split("\n")
        if not r.ok:
            return [f"the source {s} is unreachable, or its worker did not run: {r.why()}"]
        if lines[0] != s:
            return [f"the source {s} answers as '{lines[0]}'; the registry id is the host's short hostname"]
        if "account: present" not in lines:
            return [f"{login} has no account on {s}"]
        jobs = self.hx.run(s, [ACCOUNT_JOBS, "list", "--json", "--all"], login=login, timeout=120)
        try:
            rows = json.loads(jobs.out) if jobs.ok else None
        except ValueError:
            rows = None
        if not isinstance(rows, list) or not all(isinstance(j, dict) and isinstance(j.get("id"), str) for j in rows):
            out.append(f"{login}'s job list could not be read (fabric-jobs list --json --all: {jobs.why(False)})")
        else:
            self.job_ids = sorted(j["id"] for j in rows)
            self.job_table = sorted((j["id"], str(j.get("state", ""))) for j in rows)
            for j in rows:
                if j.get("state") == "active":
                    out.append(f"{login} has an active job: {j['id']}; finish, pause or deliver it first")
        role = self.hx.run(s, [ACCOUNT_ROLE, "status"], login=login, timeout=120)
        bound = [ln.split()[1] for ln in role.out.splitlines() if ln.startswith("role") and len(ln.split()) > 1] if role.ok else []
        if len(bound) != 1:
            out.append(f"{login}'s role could not be read on {s} (fabric-role status: {role.why()})")
        else:
            self.role = bound[0]
        rec = self.hx.run(s, ["sh", "-c", READ_LAUNCH], login=login, timeout=120)
        try:
            prov = json.loads(rec.out).get("provider") if rec.ok else None
        except (ValueError, AttributeError):
            prov = None
        if prov not in LAUNCH_PROVIDERS:
            out.append(f"{login}'s launch provider could not be read on {s} (launch-provider.json: {rec.why()}); a move does not guess what it ran on")
        else:
            self.provider = prov
        pr = self.hx.run(s, ["sh", "-c", PROBE, "_"], login=login, timeout=300)
        self.probe = parse_probe(pr.out)
        if not pr.ok or not self.probe.done:
            out.append(f"{login}'s working copies and store could not be read on {s} ({pr.why()})")
            return out
        p = self.probe
        out += [f"working copy ~/projects/{n} on {s} is not clean (uncommitted or untracked files)" for n in p.dirty]
        out += [f"working copy ~/projects/{n} on {s} could not be read" for n in p.unreadable]
        out += [f"branch {b} of ~/projects/{n} on {s} has commits on no remote (unpushed)" for n, b in p.unpushed]
        out += self.store_ready()
        out += self.source_key_ready()
        return out

    def store_ready(self) -> list[str]:
        p, s = self.probe, self.source
        if p.store.get("presence") != "present":
            return [f"{self.login} has no store on {s} (~/{STORE_REL}): there is nothing to carry"]
        out = []
        if "store-dirty" in p.flags:
            out.append(f"the store of {self.login} on {s} has uncommitted changes")
        if "store-unpushed" in p.flags:
            out.append(f"the store of {self.login} on {s} has commits not on its remote (a push first)")
        if "store-unreadable" in p.flags:
            out.append(f"the store of {self.login} on {s} could not be read (no origin/main, or git failed)")
        for key in ("head", "url", "trust", "gpgid"):
            if not p.store.get(key):
                out.append(f"the store of {self.login} on {s} has no {key} to carry")
        prim = mk.primary(self.committed)
        if prim is not None and p.store.get("gpgid") and p.store["gpgid"] != prim.fpr:
            out.append(f"the store of {self.login} is encrypted to {p.store['gpgid']}, not to the committed key {prim.fpr}")
        return out

    def source_key_ready(self) -> list[str]:
        prim = mk.primary(self.committed)
        if prim is None:
            return []
        listing = self.hx.run(self.source, ["gpg", "--batch", "--list-secret-keys", "--with-colons", "--", prim.fpr], login=self.login, timeout=120)
        if not listing.ok:
            return [f"{self.login}'s keyring on {self.source} holds no secret key {prim.fpr[-16:]}: {listing.why()}"]
        bad = mk.mismatches(self.committed, mk.parse_keys(listing.out))
        return [f"the key on {self.source} is not the committed one: {b}" for b in bad]

    # ---- the plan, and the run --------------------------------------------------------------------------------------------
    def plan(self) -> list[str]:
        prim = mk.primary(self.committed)
        fpr = prim.fpr[-16:] if prim else "?"
        pids = ", ".join(sorted(self.clone_map())) or "none"
        return [
            f"1. {self.target}: new-agent-worker prepare {self.login} {self.role or '<role>'} (the account, its home, the tools, a fresh clone of the fabric)",
            f"1b. the launch provider {self.provider or '<its own>'} read on {self.source} and recorded on {self.target} before finish",
            f"2. the keyring: {self.source} gpg --export-secret-keys {fpr} | {self.target} gpg --import, as {self.login}, by pipe only; then ownertrust, "
            f"a read-back of every fingerprint against identities/keys/{self.agent_id or '<id>'}.asc, and a test signature",
            f"2b. the shared signing key {self.shared[-16:] or '<policy key>'}, when {self.login}'s keyring on {self.target} lacks it: this host's (the "
            f"coordinator's) gpg --export-secret-keys | {self.target} gpg --import, as {self.login}, by pipe only (ADR-057 rule 11); then "
            "ownertrust 6 and `fabric-sign ready openpgp` as it there",
            f"3. the store ({self.agent_id or '<id>'}, key ids unchanged): git pack-objects on {self.source} | index-pack on {self.target}, its remote and trust anchors "
            "as the source's; fabric-secrets sync --no-pull there",
            f"4. {self.target}: new-agent-worker finish {self.login} --moved (fresh clones of: {pids}; bootstrap; the role bound; the carrier "
            "release installed; a NEW transport key and the roster row written, with host; agentd installed and stopped)",
            f"5. jobs: fabric-jobs export on {self.source} | import on {self.target} ({len(self.job_ids)} job(s))",
            f"5b. working state: on {self.target} as {self.login}, the state backup committed at the store revision carried "
            f"({(self.probe.store.get('head') or '<head>')[:12]}, not the latest) put back at its home paths, a file changed after the backup "
            f"was taken kept; then the file counts per class, {self.source} against {self.target}",
            f"6. left to the coordinator: countersign the row (remove the old row first: ADR-064 rule 3), `move_agent.py {self.login} --to {self.target} "
            f"--cut-over` (stops the source, exits 3), the placement change, then the same with `--from {self.source}`",
        ]

    def clone_map(self) -> dict[str, str]:
        """project id -> registry SSH remote, for each main clone the account holds that the registry knows; the others are said."""
        out: dict[str, str] = {}
        for name in sorted(self.probe.repos):
            pid = self.e.canonical(name)
            remote = self.e.remote_of(pid)
            if remote is None:
                continue
            out[pid] = remote
        return out

    def run(self) -> int:
        refusals = self.preflight()
        for line in refusals:
            self.say(f"refused: {line}")
        if refusals:
            if self.dry:
                for line in self.plan():
                    self.say(f"would: {line}")
            return 1
        self.clones = self.clone_map()
        for name in sorted(self.probe.repos):
            if self.e.remote_of(self.e.canonical(name)) is None:
                self.say(f"not carried: ~/projects/{name} is not a registry project (it is clean and pushed; clone it by hand if it is needed)")
        self.say(f"{self.login} ({self.agent_id}), role {self.role}: {self.source} -> {self.target}"
                 + (" (dry run: the host phases only say what they would do)" if self.dry else ""))
        if self.dry:
            for line in self.plan():
                self.say(f"would: {line}")
        self.worker_phase("prepare")
        if self.dry:
            self.worker_phase("finish")
            return 0
        self.carry_launch()
        self.carry_key()
        self.carry_shared_key()
        self.carry_store()
        rc = self.worker_phase("finish")
        if rc not in (0, OPEN_EXIT):
            raise Refused("the host half stopped (above); nothing after it ran")
        self.carry_jobs()
        self.restore_state()
        if rc == OPEN_EXIT:
            self.say("done, with the coordinator's part open (above): countersign the row, --cut-over (stops the source), change the placement, --cut-over --from <source>")
        else:
            self.say(f"done: {self.login} is on {self.target}, dormant; --cut-over (stops the source), the placement change, --cut-over --from <source>")
        return rc

    def worker_phase(self, phase: str) -> int:
        dry = ["--dry-run"] if self.dry else []
        if phase == "prepare":
            args = [phase, self.login, self.role, *dry]
        else:
            clones = [a for pid, r in sorted(self.clones.items()) for a in ("--clone", f"{pid}={r}")]
            fabric = self.e.remote_of("agent-fabric") if "agent-fabric" not in self.clones else None
            via = ["--via-host", self.target] if self.target != self.local_host else []
            args = [phase, self.login, self.role, *clones, "--no-claude-account", "--moved", *via,
                    *(["--fabric-remote", fabric] if fabric else []), *dry]
        rc = self.hx.through(self.target, [self.e.worker, *args])
        if rc not in (0, OPEN_EXIT if phase == "finish" else 0):
            raise Refused(f"the host half ({phase}) stopped on {self.target} (above); nothing after it ran")
        return rc

    def carry_launch(self) -> None:
        got = self.hx.run(self.target, ["sh", "-c", WRITE_LAUNCH, "_", self.provider], login=self.login, timeout=120)
        if not got.ok:
            raise Refused(f"the launch provider ({self.provider}) could not be recorded for {self.login} on {self.target}: {got.why()}")
        self.say(f"1b. the launch provider: {self.provider}, as on {self.source}")

    # ---- 2. the keyring ---------------------------------------------------------------------------------------------------
    def carried(self) -> list[mk.Key]:
        prim = mk.primary(self.committed)
        r = self.hx.run(self.target, ["gpg", "--batch", "--list-secret-keys", "--with-colons", "--", prim.fpr], login=self.login, timeout=120)
        if r.rc == 2:      # gpg: no such key
            return []
        if not r.ok:
            raise Refused(f"{self.login}'s keyring on {self.target} could not be read: {r.why()}")
        return mk.parse_keys(r.out)

    def carry_key(self) -> None:
        prim = mk.primary(self.committed)
        sub = mk.signing_subkey(self.committed)
        if not mk.mismatches(self.committed, self.carried()):
            self.say(f"2. the keyring: {prim.fpr[-16:]} is already on {self.target}")
        else:
            self.say(f"2. the keyring: {prim.fpr[-16:]}, {self.source} -> {self.target}, by pipe; no file, no log, no argument holds it")
            exp, imp = self.hx.pipe((self.source, ["gpg", "--batch", "--export-secret-keys", prim.fpr], self.login),
                                    (self.target, ["gpg", "--batch", "--import"], self.login))
            bad = pipe_failure("the key carry", self.source, self.target, exp, imp)
            if bad:
                raise Refused(bad)
        trust = self.hx.run(self.target, ["gpg", "--batch", "--import-ownertrust"], login=self.login, stdin=f"{prim.fpr}:6:\n".encode())
        if not trust.ok:
            raise Refused(f"its ownertrust on {self.target}: {trust.why()}")
        bad = mk.mismatches(self.committed, self.carried())
        if bad:
            raise Refused("the key on the target is not the committed one: " + "; ".join(bad))
        signed = self.hx.run(self.target, ["gpg", "--batch", "--local-user", f"{sub.fpr}!", "--detach-sign"], login=self.login,
                             stdin=SIGN_LINE, timeout=120)
        if not signed.ok:
            raise Refused(f"a test signature with the signing subkey {sub.fpr[-16:]} as {self.login} on {self.target}: {signed.why()}")
        self.say(f"2. the keyring on {self.target}: {len(self.committed)} fingerprint(s) equal the committed key, and the signing subkey signs")

    # ---- 2b. the shared signing key ---------------------------------------------------------------------------------------
    def carry_shared_key(self) -> None:
        """While ADR-057 rule 1 is deferred every account signs with the shared key (policies/signing.json `key`), and the account's own
        key (step 2) is not it. It comes only from the coordinator's keyring, through the one exporter new-agent step 11 uses; a key the
        account already holds is not exported again, and either way the account is proved by `fabric-sign ready`, so a move whose
        account cannot sign is refused here and never finishes silently."""
        key = self.shared
        if not key:
            self.say("2b. the shared signing key: the policy names none; nothing to carry")
            return
        if self.shared_on_target():
            self.say(f"2b. the shared signing key {key[-16:]}: already in {self.login}'s keyring on {self.target}; its ownertrust and ready follow")
        else:
            why = signing.import_key(self.login, key, self.hx.argv(self.target, [], self.login), terminal=self.e.terminal(), gpg=self.e.gpg,
                                     say=self.say, step="2b.")
            if why:
                raise Refused(f"the shared signing key {key[-16:]} was not carried to {self.login} on {self.target}: {why}")
        trust = self.hx.run(self.target, ["gpg", "--batch", "--import-ownertrust"], login=self.login, stdin=f"{key}:6:\n".encode())
        if not trust.ok:
            raise Refused(f"the shared signing key's ownertrust as {self.login} on {self.target}: {trust.why()}")
        # The key keeps its passphrase in the account, so proving it may need pinentry: with a person at this terminal the proof runs
        # on the terminal (as step 11's test signature does); with none it is captured, and a passphrase it cannot ask is the refusal.
        ready_cmd = [cfg.ACCOUNT_SIGN, "ready", "openpgp", key]
        if self.e.terminal():
            # hostexec's `env -i` also drops TERM, which a curses pinentry needs to draw on the pty: step 11 puts it back the same way.
            term = os.environ.get("TERM", "")
            term_env = ["env", f"TERM={term}"] if signing.TERM_VALUE.fullmatch(term) else []
            rc = self.hx.through(self.target, [*term_env, "sh", "-c", READY_TTY, "_", key], login=self.login, timeout=300, tty=True)
            if rc != 0:
                raise Refused(f"{self.login} cannot sign on {self.target} after the shared signing key was carried (fabric-sign ready openpgp exit {rc}, above)")
        else:
            ready = self.hx.run(self.target, ready_cmd, login=self.login, timeout=300)
            if not ready.ok:
                raise Refused(f"{self.login} cannot sign on {self.target} after the shared signing key was carried (fabric-sign ready openpgp): {ready.why()}")
        self.say(f"2b. the shared signing key {key[-16:]} is in {self.login}'s keyring on {self.target}, trusted, and fabric-sign ready passes there")

    # ---- 3. the store -----------------------------------------------------------------------------------------------------
    def carry_store(self) -> None:
        p = self.probe.store
        have = self.hx.run(self.target, ["sh", "-c", STORE_HEAD], login=self.login, timeout=120)
        head = have.out.strip()
        if not have.ok:
            raise Refused(f"the store on {self.target} could not be read: {have.why()}")
        if head == p["head"]:
            self.say(f"3. the store: already on {self.target} at {head[:12]}")
        elif head != "none":
            # The source's store moves on while the move waits for the roster merge (its own state backup commits and pushes): a
            # target that is only behind is fast-forwarded from the same remote; one that diverged is never replaced.
            ff = self.hx.run(self.target, ["sh", "-c", STORE_FF], login=self.login, timeout=300)
            now = self.hx.run(self.target, ["sh", "-c", STORE_HEAD], login=self.login, timeout=120).out.strip()
            if now != p["head"]:
                raise Refused(f"the store on {self.target} is at {head[:12]} and could not be brought to the source's {p['head'][:12]} "
                              f"by a fast-forward from its remote ({ff.why()}); it is not replaced")
            self.say(f"3. the store: {self.target} fast-forwarded {head[:12]} -> {now[:12]}")
        else:
            self.say(f"3. the store: {self.source} -> {self.target} as a pack, remote and trust anchors set")
            exp, imp = self.hx.pipe((self.source, ["sh", "-c", STORE_PACK, "_", p["head"]], self.login),
                                    (self.target, ["sh", "-c", CLONE, "_", p["url"], p["trust"], p.get("first", ""), p["head"]], self.login))
            bad = pipe_failure("the store carry", self.source, self.target, exp, imp)
            if bad:
                raise Refused(bad)
        sid = self.hx.run(self.target, [ACCOUNT_SECRETS, "store", "id"], login=self.login, timeout=120)
        if sid.out.strip() != self.agent_id:
            raise Refused(f"the store on {self.target} answers agent id '{sid.out.strip()}' (exit {sid.rc}), not {self.agent_id}")
        sync = self.hx.run(self.target, [ACCOUNT_SECRETS, "sync", "--quiet", "--no-pull"], login=self.login)
        if sync.rc not in (0, 2):
            raise Refused(f"fabric-secrets sync as {self.login} on {self.target} (exit {sync.rc}): {sync.why()}")
        self.say(f"3. fabric-secrets sync ran on {self.target}" + (" (some names are missing: exit 2, as at a first sync)" if sync.rc == 2 else ""))

    # ---- 5. the jobs ------------------------------------------------------------------------------------------------------
    def target_job_table(self) -> list[tuple[str, str]]:
        r = self.hx.run(self.target, [ACCOUNT_JOBS, "list", "--json", "--all"], login=self.login, timeout=120)
        try:
            rows = json.loads(r.out) if r.ok else None
        except ValueError:
            rows = None
        if not isinstance(rows, list) or not all(isinstance(j, dict) and isinstance(j.get("id"), str) for j in rows):
            raise Refused(f"{self.login}'s job list on {self.target} could not be read: {r.why(False)}")
        return sorted((j["id"], str(j.get("state", ""))) for j in rows)

    def carry_jobs(self) -> None:
        there = self.target_job_table()
        if there and there == self.job_table:
            self.say(f"5. jobs: the {len(there)} job(s) are already on {self.target}")
            return
        if there:
            raise Refused(f"{self.login}'s job list on {self.target} holds {len(there)} job(s) that are not the source's {len(self.job_ids)} "
                          f"(ids or states differ: the source's list changed since it was carried). `import` fills an empty list only; "
                          f"the target has not run, so remove {JOBS_FILE} on {self.target} as {self.login} and run the move again")
        if not self.job_ids:
            self.say("5. jobs: the source has none")
            return
        exp, imp = self.hx.pipe((self.source, [ACCOUNT_JOBS, "export"], self.login), (self.target, [ACCOUNT_JOBS, "import"], self.login))
        bad = pipe_failure("the jobs carry", self.source, self.target, exp, imp)
        if bad:
            raise Refused(bad)
        if self.target_job_table() != self.job_table:
            raise Refused(f"after the import the job ids on {self.target} are not the source's")
        self.say(f"5. jobs: {len(self.job_ids)} job(s) moved, ids kept")

    # ---- 5b. the working state --------------------------------------------------------------------------------------------
    def restore_state(self) -> None:
        """The backup the store revision carried holds the memory, the role history, the outbox, the reviews and the journal (the
        keyring, the store and the jobs travel in their own steps); put it back, then read both sides' counts. The revision is the
        one the store was carried at, never whatever the target's store holds later: a newer backup would be state the source
        never had when it was frozen."""
        head = self.probe.store["head"]
        got = self.hx.run(self.target, [ACCOUNT_SECRETS, "state", "apply", "--rev", head, "--except", JOBS_MEMBER], login=self.login)
        if not got.ok:
            raise Refused(f"the working state of {self.login} could not be restored on {self.target} from the store revision {head[:12]}: {got.why()}")
        applied = parse_counts(got.out, "state-apply", lambda ks: ks == ("restored", "present", "kept"), per_class=True)
        taken = None
        for ln in got.out.splitlines():
            f = ln.split()
            if f[:2] == ["state-apply", "taken"] and len(f) == 3 and f[2].isdigit():
                taken = f[2]
        if applied is None or taken is None:
            raise Refused(f"the restore on {self.target} answered something else than its counts: {got.why()}")
        when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(taken)))
        self.say(f"5b. working state: the backup of {when} (store revision {head[:12]}) restored on {self.target}")
        for c in STATE_CLASSES:
            a = applied[c]
            self.say(f"5b.   {c}: {a['restored']} restored, {a['present']} already there, {a['kept']} kept (changed after the backup)")
        for line in got.err.splitlines():
            if line.strip():
                self.say(f"5b.   {line.strip()[:300]}")
        counts = {}
        for side in (self.source, self.target):
            r = self.hx.run(side, [ACCOUNT_SECRETS, "state", "count"], login=self.login)
            parsed = parse_counts(r.out, "state-count", None) if r.ok else None
            if parsed is None or tuple(parsed) != STATE_CLASSES:
                raise Refused(f"the working-state files of {self.login} could not be counted on {side}: {r.why()}")
            counts[side] = parsed
        kept = sum(applied[c]["kept"] for c in STATE_CLASSES)
        differs = [c for c in STATE_CLASSES if counts[self.source][c] != counts[self.target][c]]
        self.say(f"5b. read-back, files per class ({self.source} -> {self.target}): "
                 + ", ".join(f"{c} {counts[self.source][c]} -> {counts[self.target][c]}" for c in STATE_CLASSES)
                 + (f"; {', '.join(differs)} differ: the source has changed since the backup, or the target kept a newer file (above)"
                    if differs else "; equal")
                 + (f"; {kept} file(s) kept as newer on {self.target}: equal counts do not say equal content" if kept else ""))


def parse_counts(text: str, tag: str, keys, per_class: bool = False) -> dict | None:
    """`tag key=N …` (state-count) or `tag CLASS key=N …` per class (state-apply) as {class: n} or {class: {key: n}}; None when
    a line is not that shape or a class is missing or repeated, so a tool that said something else is never read as zero."""
    out: dict = {}
    for ln in text.splitlines():
        f = ln.split()
        if not f or f[0] != tag:
            continue
        if per_class:
            if len(f) < 3 or f[1] not in STATE_CLASSES or f[1] in out:
                if len(f) >= 2 and f[1] == "taken":
                    continue
                return None
            pairs = [kv.partition("=") for kv in f[2:]]
            if not all(v.isdigit() for _, _, v in pairs) or not keys(tuple(k for k, _, _ in pairs)):
                return None
            out[f[1]] = {k: int(v) for k, _, v in pairs}
        else:
            pairs = [kv.partition("=") for kv in f[1:]]
            if out or not pairs or not all(v.isdigit() and k in STATE_CLASSES for k, _, v in pairs):
                return None
            out = {k: int(v) for k, _, v in pairs}
    return out if out and (not per_class or set(out) == set(STATE_CLASSES)) else None
