"""tools/fabric/provisioning/new_agent_args.py — new-agent's command line: its
usage, its help, the shapes it checks a flag's value against, and the parse
(ADR-040 Wave 5; carried from tools/fabric/new_agent.py). A refusal is an Exit
with the status and the line the orchestrator prints; nothing here touches the host."""
from __future__ import annotations

import re
import sys


# The value reaches the worker's as_login eval inside single quotes, so a
# suffix may carry no quote, semicolon or other shell character — only
# what a real pre-release or build tag holds (review of #34).
CLAUDE_TARGET = re.compile(r"stable|latest|[0-9]+\.[0-9]+\.[0-9]+([-.][A-Za-z0-9.]+)?")


# A template's slug as fabric-secrets store templates names it (its SLUG_RE);
# the fingerprint, sha256[:12] of the token, as it answers it.
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")


FINGERPRINT = re.compile(r"[0-9a-f]{12}")


USAGE = ("usage: python3 tools/fabric/new_agent.py <login> <role> (--claude-account <slug> | --no-claude-account) [--host <id>] "
         "[--project <id>]... [--claude VERSION|stable|latest] [--surname <Surname>] [--no-signing-key] [--dry-run]\n"
         "       python3 tools/fabric/new_agent.py <login> --human [--host <id>] [--dry-run]\n"
         "       python3 tools/fabric/new_agent.py --signing-key-only <login>\n")


# A surname as identities/personas/surnames.json spells one: letters, with a space, hyphen or apostrophe inside
# ("Ibn al-Haytham"). The list itself is the check (provisioning/surname.py); this keeps a flag out of the value.
SURNAME = re.compile(r"[A-Z][A-Za-z' -]{0,62}[A-Za-z]")


NO_ACCOUNT_CHOICE = ("new-agent: name the Claude account it starts on: --claude-account <slug> (fabric-accounts "
                     "templates), or --no-claude-account for the broker path only")


HELP = """\
tools/fabric/new_agent.py — give a role its own account on a
registered host (the one --host names, else the one the registry places it on, else this one): everything the control plane can do without a person at a
terminal, in order, idempotently, then the short list of what only a
person can do. Run by a fabric-coordinator holder from its own login
(the account steps go through sudo; the secrets step is the
coordinator's as the account's parent, ADR-038).

  python3 tools/fabric/new_agent.py <login> <role> (--claude-account <slug> | --no-claude-account) [--host <id>] [--project <id>]... [--claude VERSION|stable|latest] [--surname <Surname>] [--no-signing-key] [--dry-run]
  python3 tools/fabric/new_agent.py <login> --human [--host <id>] [--dry-run]
  python3 tools/fabric/new_agent.py --signing-key-only <login>

  python3 tools/fabric/new_agent.py <login> <role> --claude-account <slug> --project <id> --project <id>
  python3 tools/fabric/new_agent.py <login> <role> --claude-account <slug> --host <host-id> --project <id>      # on another host
  python3 tools/fabric/new_agent.py <login> <role> --no-claude-account --project <id>   # the broker path only
  python3 tools/fabric/new_agent.py <login> <role> --claude-account <slug> --surname Huber   # its surname claimed now
  python3 tools/fabric/new_agent.py <login> --human     # a person's login (ADR-044): placed with kinds "human" first

--surname claims the agent's surname (ADR-056 rule 4): on
identities/personas/surnames.json and unclaimed, checked before anything
is made, the dry run too; once the account has its agent id, the claim
{surname, first_name: null} is written into this checkout's
identities/personas/claims.json and the surname marked taken in
identities/personas/surnames.json, for fabric-coordinator to commit with
identities/keys/. The agent chooses its first name itself (rule 5).

On a terminal, an agent's last step imports the fleet's signing key
(gpg's pinentry asks its passphrase); with none it runs only for a key
stored without a passphrase, and a protected key stops it, naming the
owner's one terminal line, and the run exits 3. With --no-signing-key the
closing names the command that runs that step alone, later:

  python3 tools/fabric/new_agent.py --signing-key-only <login>

step 11 and nothing else, for an account that exists, on the host the
registry places it; refused for a human, and with no terminal for a protected key. The
two gpg lines a person runs by hand follow it as the fallback.

The Claude account it starts on is a template in this login's store
(fabric-accounts templates): checked before any account is made,
its token written into the new store before the first sync, and its
fingerprint compared in finish (ADR-031).

TWO HALVES (review, 2026-09-16). This script is the ORCHESTRATOR: it
runs on the coordinator's host and keeps what only the coordinator
holds — the registry, its own store, the API keys. The
HOST half, runtime/provisioning/new-agent-worker.sh, runs on the host
the account is placed on (runtime/hosts/registry.json; --host names a
new placement) through runtime/hostexec/hostexec — directly on this
host, over ssh to any other — in two phases around the secrets step:
`prepare` (0-4) and `finish` (6-10). The host names itself (`hostname
-s`, checked against the registry id) and the coordinator never stamps
a host it is not on.

WHY THIS EXISTS. The host runbook (the managed project's docs/host/
PROVISIONING.md) is twelve sections a person walks by hand, and twice
on 2026-09-15 an account was walked through it in a session and came
out short: a claude binary never installed, a root-owned ~/.local/bin,
the GitHub host key never trusted so every SSH step failed as a
password prompt, pnpm and node_modules absent, and — the one that
mattered — a fill-from that copied the coordinator's admin keys into
the new account's config. Each of those is one line here, checked
before it is done, so the second account costs what the first did.

WHAT IT DOES, in order (each step is skipped when already true):
  0. the host: what it must already have and what it can hold. The
     tools the fabric and the projects use (git, gh, node, npm,
     python3, jq, gpg) are audited and a missing one is named with its
     package. A Qubes AppVM keeps only /home and /usr/local across a
     reboot, so there the package is the TemplateVM's (dnf there, not
     here); off Qubes it is the host's own, and a tool with no package
     on the platform is named with its build command, or "install by hand" (paperkey on
     AlmaLinux). The account's own tools go under its ~/.local. What
     a PROJECT needs of the host beyond that is the project's own
     integration/provisioning/host-check.sh, run in finish. [worker: prepare]
  1. the Linux account (useradd), home 700, the shared-cache group, and the
     account persisted across the host's reboot (linger; on Qubes the record
     snapshot under /rw — persist_accounts.py)
  2. ~/.ssh ~/.claude ~/.config/gh ~/.local/{bin,share}, owned by the
     account; claude and ori installed AS THE ACCOUNT the way their
     vendors say — `curl -fsSL https://claude.ai/install.sh | bash -s --
     <version>` — at the version the fleet pins in
     runtime/claude-code/harness.json (what `fabric-ctl … upgrade
"""


class Exit(Exception):
    def __init__(self, code: int, msg: str | None = None):
        super().__init__(msg)
        self.code, self.msg = code, msg


def say(msg: str) -> None:
    print(f"new-agent: {msg}", file=sys.stderr, flush=True)


def die(msg: str) -> "NoReturn":  # noqa: F821
    raise Exit(1, f"new-agent: {msg}")


def parse_signing_key_only(argv: list[str]) -> str | None:
    """`--signing-key-only <login>` (or `=<login>`) and nothing else: the login, or None when the flag is absent.
    Step 11 alone takes no role, host, account or dry run: the account exists, and the registry says where."""
    at = [i for i, a in enumerate(argv) if a == "--signing-key-only" or a.startswith("--signing-key-only=")]
    if not at:
        return None
    i = at[0]
    if argv[i] == "--signing-key-only":
        if i + 1 >= len(argv):
            raise Exit(1, "new-agent: --signing-key-only needs a value")
        login, used = argv[i + 1], {i, i + 1}
    else:
        login, used = argv[i].split("=", 1)[1], {i}
    rest = [a for j, a in enumerate(argv) if j not in used]
    if any(a in ("-h", "--help") for a in rest):
        raise Exit(0, None)
    if rest or len(at) > 1:
        raise Exit(2, "new-agent: --signing-key-only <login> takes nothing else: it runs step 11 alone, for an account "
                      "that exists")
    if not login or login.startswith("-"):
        raise Exit(2, USAGE.rstrip("\n"))
    return login


def parse(argv: list[str]) -> dict:
    o = {"dry": False, "login": "", "role": "", "projects": [], "claude": "", "host": "", "claude-account": None,
         "no-claude-account": False, "human": False, "no-signing-key": False, "surname": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--host", "--claude", "--project", "--claude-account", "--surname"):
            if i + 1 >= len(argv):
                raise Exit(1, f"new-agent: {a} needs a value")
            v = argv[i + 1]
            i += 1
            if a == "--project":
                o["projects"].append(v)
            else:
                o[a[2:]] = v
        elif a.startswith(("--host=", "--claude=", "--project=", "--claude-account=", "--surname=")):
            name, v = a[2:].split("=", 1)
            if name == "project":
                o["projects"].append(v)
            else:
                o[name] = v
        elif a == "--dry-run":
            o["dry"] = True
        elif a in ("--no-claude-account", "--human", "--no-signing-key"):
            o[a[2:]] = True
        elif a in ("-h", "--help"):
            raise Exit(0, None)
        elif a.startswith("-"):
            raise Exit(2, f"new-agent: unknown flag {a}")
        elif not o["login"]:
            o["login"] = a
        elif not o["role"]:
            o["role"] = a
        else:
            raise Exit(2, f"new-agent: unexpected argument {a}")
        i += 1
    if o["human"]:
        if o["role"]:
            raise Exit(2, f"new-agent: a human login has no role (ADR-044): python3 tools/fabric/new_agent.py {o['login']} --human")
        if o["claude-account"] is not None or o["no-claude-account"] or o["claude"] or o["projects"] or o["surname"] is not None:
            raise Exit(2, "new-agent: --human takes --host and --dry-run only: a human has no Claude account, no claude "
                          "no project clones and no persona surname (ADR-044, ADR-056)")
        if not o["login"]:
            raise Exit(2, USAGE.rstrip("\n"))
        return o
    if not (o["login"] and o["role"]):
        raise Exit(2, USAGE.rstrip("\n"))
    if o["claude"] and not CLAUDE_TARGET.fullmatch(o["claude"]):
        raise Exit(2, "new-agent: --claude takes stable, latest or a version")
    if o["surname"] is not None and not SURNAME.fullmatch(o["surname"]):
        raise Exit(2, f"new-agent: --surname {o['surname']!r} is not a surname (identities/personas/surnames.json)")
    given = o["claude-account"] is not None
    if given == o["no-claude-account"]:
        raise Exit(2, NO_ACCOUNT_CHOICE)
    if given and not SLUG.fullmatch(o["claude-account"]):
        raise Exit(2, f"new-agent: --claude-account {o['claude-account']!r} is not an account slug (lowercase, digits, "
                      "dashes; fabric-accounts templates)")
    return o
