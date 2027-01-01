#!/usr/bin/env python3
"""tools/fabric/move_agent.py — move an existing agent to another host with its keyring
carried, not rotated (j189; the owner's "move means move", 2026-10-30, ADR-064 rule 1;
ADR-038 rule 4: "a login moved with its home keeps its key"; plan section 3.5 of
the j422 proposal under docs/proposals/). Run by a fabric-coordinator
holder from its own login, like new_agent.py, whose worker half it reuses.

CONTRACT.
  argv      <login> --to <host> [--dry-run]                    the move
            <login> --to <host> --cut-over [--from <host>] [--dry-run]   the cut-over verb
            each value spaced or with `=`, flags anywhere. -h/--help: HELP on stdout, exit 0.
            An unknown flag, a missing login or --to, --from without --cut-over: exit 2.
  stdin     never read here; the worker phases inherit it.
  env       AGENT_FABRIC_HOSTS_REGISTRY (default runtime/hosts/registry.json), AGENT_FABRIC_HOSTEXEC
            (default runtime/hostexec/hostexec); the rest reaches the host executor as found.
  stdout    HELP; nothing else.
  stderr    `move-agent: …` lines, and what the worker phases print as they come. Never a key, a
            store or a job document: those travel by pipe between two hostexec processes this
            process never reads (provisioning/move_host.py).
  exit      0 done (the move: nothing of the coordinator's left open; the cut-over: the target
            answers ping); 3 waiting on a merge (the move: the roster row's countersignature; the
            cut-over: the placement change) — re-run once it is merged; 1 a refusal or a failed
            step, each named, nothing after it ran; 2 usage.

THE MOVE, in order (the plan's section 3.5; each step is idempotent, so a re-run converges):
  0. refuse unless: the login is an agent placed on a registered source; the target is registered,
     answers as its own id and has its managed settings in force; the source account exists, has
     no active job, every working copy and its store clean with every commit on a remote, and its
     key is the committed one (identities/keys/<id>.asc). All failures are said at once.
  1. the account on the target, by new-agent-worker.sh prepare, with the agent id lineage.json
     already holds. No identity key is minted and no store key enrolled: new_agent.py's step 5 never runs.
  2. the keyring (primary and signing subkey, ADR-038), by pipe from account to account through
     hostexec; then ownertrust, a read-back of every fingerprint against the committed key, and a
     test signature with the signing subkey.
  2b. the shared signing key (ADR-057 §5 rule 11, policies/signing.json `key`), when the account on the target lacks its
     secret: from the coordinator's own keyring, exported here and imported as the account on one pipe (provisioning/signing.py
     import_key, the exporter new-agent step 11 uses), ownertrust 6, then `fabric-sign ready openpgp` as the account there.
     Refused first (step 0): the coordinator's keyring lacks the secret, or there is no terminal and some keygrip of it is
     protected by a passphrase (gpg-agent's keyinfo protection column; its cached column is never read). The refusal
     names the one line the owner runs at a terminal. A failed export, import or ready
     is exit 1, the failing side named.
  3. the store, its key ids unchanged: git pack-objects on the source streamed into index-pack on the target, its remote and
     trust anchors the source's; then fabric-secrets sync there.
  4. new-agent-worker.sh finish --moved: fresh clones of the registry projects the account held,
     bootstrap, the role, the carrier release; the transport key minted fresh and the roster row written
     with `host` (the countersignature is the coordinator's); agentd installed and stopped.
  5. the jobs: fabric-jobs export on the source piped to import on the target, ids kept.
  5b. the working state (j199): `fabric-secrets state apply --rev <the store revision carried> --except state/jobs.json` on the
     target as the account puts the backup committed at that revision back at its home paths (Claude memory and plans, role
     history, outbox, reviews, journal): a file changed after the backup was taken is kept and named, role-history.jsonl is
     merged; then `fabric-secrets state count` on both hosts, and the files per class are printed side by side (a difference is
     said, not refused). A restore or count that answers anything but its lines, or fails, is exit 1 with the jobs already moved;
     a re-run converges. The move takes no backup: the one in the store at the carried revision is what returns.
THE CUT-OVER verb: the source's carrier and user units stopped and read back; waits (exit 3) for
the placement change; then the target's control agent and carrier started and `fabric-ctl <login> ping` asked.

OUT OF SCOPE, the coordinator's: the registry and placement edits, the roster countersignature (and
the old row's removal: ADR-064 rule 3), ADRs. Locking the old account is the owner's.
"""
from __future__ import annotations

import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import pin_entry  # noqa: E402
    pin_entry.ensure(os.path.realpath(__file__), "move-agent")

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import project_clone as pc  # noqa: E402
import roots  # noqa: E402
import workingcopy  # noqa: E402
from provisioning import config as cfg  # noqa: E402
from provisioning.move import Env, Move, Refused  # noqa: E402
from provisioning.move_cutover import CutOver  # noqa: E402
from provisioning.move_host import Hx  # noqa: E402

USAGE = ("usage: python3 tools/fabric/move_agent.py <login> --to <host> [--dry-run]\n"
         "       python3 tools/fabric/move_agent.py <login> --to <host> --cut-over [--from <host>] [--dry-run]\n")
HELP = USAGE + """
Move an existing agent to another registered host, its keyring carried, not rotated (j189).
Run as fabric-coordinator from its own login; --dry-run reads every precondition, says every
refusal, and prints every step; the host phases print what they would do.

  --to <host>     the target, a registry id
  --cut-over      the second verb: stop the source, then (once the placement names the target) start the target and ping
  --from <host>   with --cut-over after the placement change: required after the placement change (the placement no longer names the source)
  --dry-run       change nothing

Exit: 0 done; 3 waiting on a merge (the roster countersignature, the placement change); 1 a refusal or failure; 2 usage.
See runtime/provisioning/README.md "Moving an agent" and this file's docstring.
"""


class UsageError(Exception):
    pass


def parse(argv: list[str]) -> dict:
    o = {"login": "", "to": "", "from": "", "cut": False, "dry": False, "help": False}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("-h", "--help"):
            o["help"] = True
        elif a == "--dry-run":
            o["dry"] = True
        elif a == "--cut-over":
            o["cut"] = True
        elif a in ("--to", "--from") or a.startswith(("--to=", "--from=")):
            name = a.split("=", 1)[0][2:]
            if "=" in a:
                v = a.split("=", 1)[1]
            elif i + 1 < len(argv):
                i += 1
                v = argv[i]
            else:
                raise UsageError(f"--{name} needs a value")
            if not v or v.startswith("-"):
                raise UsageError(f"--{name} needs a host id")
            o[name] = v
        elif a.startswith("-"):
            raise UsageError(f"unknown flag {a}")
        elif o["login"]:
            raise UsageError(f"a second login: {a}")
        else:
            o["login"] = a
        i += 1
    if o["help"]:
        return o
    if not o["login"]:
        raise UsageError("no login")
    if not o["to"]:
        raise UsageError("no --to <host>")
    if o["from"] and not o["cut"]:
        raise UsageError("--from goes with --cut-over")
    return o


def make_env(environ: dict[str, str] | None = None) -> Env:
    env = dict(os.environ if environ is None else environ)
    hx = env.get("AGENT_FABRIC_HOSTEXEC") or cfg.HX

    def remote_of(pid: str) -> str | None:
        try:
            with open(roots.projects_registry(), encoding="utf-8") as fh:
                return pc.registry_remote(fh.read(), pid)
        except (OSError, ValueError):
            return None

    def canonical(pid: str) -> str:
        try:
            return workingcopy.canonical_project(pid, workingcopy.load_registry(roots.projects_registry())) or pid
        except (OSError, ValueError, AttributeError):
            return pid

    return Env(hx=Hx(hx, env), worker=cfg.WORKER, fabric_ctl=os.path.join(cfg.ROOT, "bin", "fabric-ctl"),
               hosts_path=roots.hosts_registry(environ=env), keys_dir=roots.keys_dir(environ=env),
               policy_path=roots.policy("signing.json", environ=env),
               remote_of=remote_of, canonical=canonical)


def main(argv: list[str], environ: dict[str, str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="surrogateescape")
    try:
        o = parse(argv)
    except UsageError as exc:
        print(f"move-agent: {exc}", file=sys.stderr)
        sys.stderr.write(USAGE)
        return 2
    if o["help"]:
        sys.stdout.write(HELP)
        return 0
    env = make_env(environ)
    try:
        if o["cut"]:
            return CutOver(env, o["login"], o["to"], source=o["from"], dry=o["dry"]).run()
        return Move(env, o["login"], o["to"], dry=o["dry"]).run()
    except Refused as exc:
        print(f"move-agent: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
