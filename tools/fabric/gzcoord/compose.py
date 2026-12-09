"""tools/fabric/gzcoord/compose.py — write a ready-to-edit GZCoord message,
so no session hand-types a header. The command is bin/gzcoord-compose.

CONTRACT:
  argv      <TYPE> (--to <host/login> | --to-role <slug> | --broadcast)
            --subject <line> [--in-reply-to <id>] [--reply-expected yes|no]
            [--repository <org/repo> [--project <id>]] [--authorizes <owner>/<repo>#<n>@<sha>]
            [-o FILE] | -h | --help
  env       what gzcoord-send reads to say who this session is
            (AGENT_FABRIC_ROOT, AGENT_FABRIC_STATE_DIR, XDG_STATE_HOME);
            nothing else
  stdout    the message, or nothing with -o; --help's text
  stderr    a warning the validator raised, REPOSITORY left out and why,
            the PROJECT fallback (a --repository the registry does not
            know), the file written, a refusal
  exit      0 composed; 1 usage (an option given twice included), a
            value with a line break, bytes that are not UTF-8 or nothing
            but blanks, an --authorizes that fabric-pr arm would not read
            (see below), --project without --repository or one the
            registry contradicts or cannot check, a --repository that
            several registered projects own with no --project naming one,
            or -o FILE that exists or cannot be written; 2 the
            message would be invalid (an unknown or retired type, an
            assignment toward a role, an address of the wrong shape, ROLE
            or PROJECT unknown), a --to naming a role slug that no host
            places as a login, or refused by send (an IN-REPLY-TO that is
            not an id): the validator's own reason, in the reader's
            language

It never sends. --to is checked as send checks a TO (placement.py): a role
slug no host places is refused, since send would refuse it whatever flag
it is given; any other address no host places is a warning, and composed.
FROM, ROLE and PROJECT are what gzcoord-send resolves for
this login (gzmsg.whoami, inbox.identity), so a composed message passes
send's FROM check. MESSAGE-ID is minted here (gzmsg.mint_id, as `gzmsg
new-id`): every composed file is a new message with its own id, which is
why -o refuses a file that exists (send keeps an id in its file, and an id
reused for other text is refused there). REPOSITORY is the working copy's
origin as <org>/<repo> unless given; when it cannot be read it is left out
(it is optional, SPEC §7.3) and stderr says why — never guessed.

PROJECT is this login's, except for a --repository given: then it is the
project projects/registry.json maps that repository to (the reader a
REQUEST's job intake uses). --project names it where a repository belongs to
more than one (refused, exit 1, when none is named), and is refused (exit 1) when the registry says otherwise or
cannot say; --project alone is a usage error. A repository the registry does
not know, or a registry that cannot be read, leaves the login's own PROJECT,
and stderr says so in one line. A REPOSITORY taken from origin is never
mapped: it is the working copy's, which the login's project already names.

--authorizes writes the AUTHORIZES: header line `fabric-pr arm
--authorization` reads; it reads it nowhere else, so the same line in a
section grants nothing (REQUEST 01a1c1c2, 2026-11-09). The value is
checked with arm's own pattern (github.arm.WAIVES), and the message must be
a DECISION or a REPLY with a --to login, the only shape arm accepts.
Given once: a header key has one value (a repeated key is a duplicate the
validator refuses, and arm reads one), so a grant for a second pull request
is a second message.

The body is the type's sections as empty headings, then REFERENCES:. The
table is this tool's skeleton convention (fabric-coordinator, 2026-10-07),
not a protocol rule: SPEC §11 lets a message use any section. Toward a
role, REQUEST: is left out, since SPEC §13 makes a role-addressed message
carrying it an assignment the validator refuses; a REQUEST itself toward a
role is still refused. The whole skeleton is validated as send validates
(gzmsg.validate, width off) before anything is written.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import git  # noqa: E402
from gzcoord import gzmsg, i18n, inbox, placement  # noqa: E402

SECTIONS: dict[str, tuple[str, ...]] = {
    "INFO": ("CONTEXT", "NOTES"),
    "OBSERVATION": ("OBSERVATION", "VERIFIED", "NOT-VERIFIED", "IMPACT", "REQUEST"),
    "QUESTION": ("CONTEXT", "QUESTION"),
    "REQUEST": ("REQUEST", "ACCEPTANCE", "DELIVER-TO"),
    "REVIEW": ("CONTEXT", "REQUEST", "IMPACT"),
    "DECISION": ("DECISION", "RATIONALE"),
    "HANDOFF": ("CONTEXT", "REQUEST"),
    "REPLY": ("REPLY",),
}

HELP = """\
usage: gzcoord-compose <TYPE> (--to <host/login> | --to-role <slug> | --broadcast)
                       --subject <line> [--in-reply-to <id>] [--reply-expected yes|no]
                       [--repository <org/repo> [--project <id>]] [--authorizes <owner>/<repo>#<n>@<sha>]
                       [-o FILE]

Write a GZCoord message with its header filled and its sections empty, to
edit and then send with gzcoord-send. It never sends.

FROM, ROLE and PROJECT are this login's, as gzcoord-send resolves them;
MESSAGE-ID is minted; REPOSITORY is origin's <org>/<repo> unless given,
and left out (said on stderr) when it cannot be read. A --repository also
sets PROJECT to the registry's project for it (--project picks one where
several own it, and must agree); an unregistered one keeps this login's. The message is
validated before it is written.

The sections, then REFERENCES: — a convention of this tool, not a
protocol rule (any section is allowed):
  INFO         CONTEXT: NOTES:
  OBSERVATION  OBSERVATION: VERIFIED: NOT-VERIFIED: IMPACT: REQUEST:
  QUESTION     CONTEXT: QUESTION:
  REQUEST      REQUEST: ACCEPTANCE: DELIVER-TO:
  REVIEW       CONTEXT: REQUEST: IMPACT:
  DECISION     DECISION: RATIONALE:
  HANDOFF      CONTEXT: REQUEST:
  REPLY        REPLY:
  X-<name>     (REFERENCES: only)
Toward a role (--to-role) REQUEST: is left out: it would make the message
an assignment, which goes to one login. A REQUEST toward a role is refused.

  --authorizes <owner>/<repo>#<n>@<sha>
            the AUTHORIZES: header line that `fabric-pr arm --authorization`
            reads (a DECISION or REPLY, --to a login; sha 8 to 40 hex
            digits); in a section it grants nothing. Once.
  -o FILE   write to FILE, created mode 0600; refused if FILE exists (a
            new message is a new file: send keeps the id in it)

exit: 0 composed; 1 usage (a value with a line break, bytes that are not
UTF-8, an option given twice, an --authorizes arm would not read, a
--project without --repository or contradicted or unverifiable by the registry,
a --repository several projects own with no --project), -o FILE exists or cannot be written; 2 the
message would be invalid, or refused by gzcoord-send (the reason)
"""

# Any line break the parser or a terminal would honour: a value carrying
# one would write a line of its own into the header (a forged key).
_BREAK = re.compile("[\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029]")
# origin's URL: scp-like (git@host:org/repo), or a URL with a scheme
# (https://, ssh://, git://, file:// is not a forge and is not matched).
_REMOTE = (re.compile(r"^[^/@:\s]+@[^/:\s]+:(?P<path>[^\s]+)$", re.ASCII),
           re.compile(r"^(?:https?|ssh|git)://[^/\s]+/(?P<path>[^\s]+)$", re.ASCII))
_ORG_REPO = re.compile(r"^(?P<org>[A-Za-z0-9._-]+)/(?P<repo>[A-Za-z0-9._-]+?)(?:\.git)?/?$")


class Usage(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise Usage(message)


class _Once(argparse.Action):
    """argparse keeps the last of a repeated option: `--to a/b --to c/d`
    would address c/d and drop a/b without a word."""

    def __call__(self, parser, namespace, values, option_string=None):  # type: ignore[override]
        if getattr(namespace, self.dest, None) is not None:
            raise Usage(f"{option_string} given twice")
        setattr(namespace, self.dest, values)


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = _Parser(prog="gzcoord-compose", add_help=False, allow_abbrev=False)
    p.add_argument("type")
    where = p.add_mutually_exclusive_group(required=True)
    where.add_argument("--to", action=_Once)
    where.add_argument("--to-role", action=_Once)
    where.add_argument("--broadcast", action="store_true")
    p.add_argument("--subject", required=True, action=_Once)
    p.add_argument("--in-reply-to", action=_Once)
    p.add_argument("--reply-expected", action=_Once)
    p.add_argument("--repository", action=_Once)
    p.add_argument("--project", action=_Once)
    p.add_argument("--authorizes", action=_Once)
    p.add_argument("-o", dest="output", action=_Once)
    a = p.parse_args(argv)
    # A value is carried exactly or refused: never a forged line, a byte
    # turned into "?" on the way out, or a header the parser reads as empty.
    for flag in ("type", "to", "to_role", "subject", "in_reply_to", "reply_expected", "repository", "project", "authorizes"):
        value = getattr(a, flag)
        if value is None:
            continue
        name = "TYPE" if flag == "type" else "--" + flag.replace("_", "-")
        if any("\udc80" <= c <= "\udcff" for c in value):
            raise Usage(f"{name} holds bytes that are not UTF-8")
        if _BREAK.search(value):
            raise Usage(f"{name} holds a line break; a header value is one line")
        if not gzmsg.js_trim(value):
            raise Usage(f"{name} is empty")
    if a.project is not None and a.repository is None:
        # Without a repository there is nothing to check it against, and a bare override would stamp a project on the
        # sender's word alone.
        raise Usage("--project is checked against --repository, and none was given")
    if a.authorizes is not None:
        check_authorizes(a)
    return a


def registry_projects(repository: str) -> list[str] | str:
    """The registered projects whose remote is `repository`, or why the registry cannot say (a string)."""
    tools = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if tools not in sys.path:
        sys.path.insert(0, tools)
    # The one reader of the registry that maps a REPOSITORY header to a project, the intake's own, so a message's
    # PROJECT and the job its REQUEST becomes name the same project. Loaded here, after the arguments passed: it
    # pulls in the whole job tool.
    import jobs  # noqa: E402,F401 — registers fabric_jobs
    from fabric_jobs.records import registered_projects_of
    try:
        return registered_projects_of(repository)
    except (OSError, ValueError, AttributeError) as e:
        return f"the registry cannot be read ({type(e).__name__}: {e})"


def project_for(repository: str, given: str | None, session: str | None) -> tuple[str | None, str | None]:
    """(the PROJECT header, a warning or None) for a REPOSITORY given on the command line; raises Usage for a refusal.
    The registry decides: PROJECT names the project the repository belongs to, not the project of the session that
    sent the message (observation 01a21e25: a REQUEST about another project's repository carried the sender's). A
    repository the registry does not know, or a registry that cannot be read, leaves the session's project, said."""
    found = registry_projects(repository)
    if isinstance(found, str) or not found:
        why = found if isinstance(found, str) else f"{repository} is not in projects/registry.json"
        if given is not None:
            raise Usage(f"--project {given} cannot be checked: {why}")
        return session, f"PROJECT is this session's: {why}"
    if given is not None:
        if given not in found:
            raise Usage(f"--project {given} contradicts the registry: {repository} belongs to {', '.join(found)}")
        return given, None
    if len(found) > 1:
        raise Usage(f"{repository} belongs to more than one registered project ({', '.join(found)}): name one with --project")
    return found[0], None


def check_authorizes(a: argparse.Namespace) -> None:
    """Refuse what `fabric-pr arm --authorization` would refuse of the line, so a typo fails here and not at
    the arming. Only the shape: whose word it is, and for which head, is arm's to judge."""
    # arm's pattern, not a copy: a copy would drift and accept what arm refuses. Imported here because it
    # pulls in the whole arming tool, which no other compose needs.
    from github import arm
    if not arm.WAIVES.fullmatch(a.authorizes):
        raise Usage("--authorizes is not <owner>/<repo>#<number>@<head sha of 8 to 40 hex digits>")
    if a.type not in ("DECISION", "REPLY"):
        raise Usage(f"--authorizes: arm reads it on a DECISION or a REPLY, not a {a.type}")
    if a.to is None:
        raise Usage("--authorizes: arm reads it on a message sent --to the login that arms, not a role or a broadcast")


def origin_repository(cwd: str) -> tuple[str | None, str | None]:
    """(<org>/<repo>, None) or (None, why it was left out)."""
    # The working copy at cwd, not one a session's GIT_DIR or GIT_CONFIG_*
    # points at.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        r = git.run(cwd, "remote", "get-url", "origin", check=False, timeout=30, env=env,
                    what="git remote get-url origin")
    except git.GitError as e:
        return None, str(e)
    if r.returncode != 0:
        lines = [l for l in r.stderr.strip().splitlines() if l.strip()]
        return None, (lines[-1] if lines else f"git remote get-url origin: exit {r.returncode}")
    url = r.stdout.strip()
    for shape in _REMOTE:
        m = shape.fullmatch(url)
        if m:
            path = _ORG_REPO.fullmatch(m.group("path"))
            if path:
                return f"{path.group('org')}/{path.group('repo')}", None
    # The URL is never echoed: a remote can carry a credential in more
    # places than a pattern can name (a scheme's user part, an scp-style
    # "token@host:", a query string), and stderr reaches a transcript.
    # `git remote get-url origin` shows it to a person who wants it
    # (review of #107).
    return None, "origin's URL is not <host>/<org>/<repo> (see `git remote get-url origin`)"


def skeleton(mtype: str, header: list[tuple[str, str]], to_role: bool) -> str:
    names = SECTIONS.get(mtype, ())
    if to_role:
        names = tuple(n for n in names if n != "REQUEST")
    lines = [f"[GZCOORD/1] {mtype}", *(f"{k}: {v}" for k, v in header), ""]
    for name in (*names, "REFERENCES"):
        lines += [f"{name}:", ""]
    return "\n".join(lines)


def write_new(path: str, text: str) -> None:
    """Created, never followed or replaced: O_EXCL refuses a file or a link
    already there. A failed write leaves no partial file behind."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    except BaseException:
        os.unlink(path)
        raise


def main(argv: list[str]) -> int:
    if any(a in ("-h", "--help") for a in argv):
        sys.stdout.write(HELP)
        return 0
    try:
        a = parse_args(argv)
    except Usage as e:
        print(f"gzcoord-compose: {e}\n{HELP.split(chr(10) + chr(10))[0]}", file=sys.stderr)
        return 1

    who = gzmsg.whoami()
    t = i18n.t_for(who)
    tax_path = gzmsg.find_taxonomy()
    taxonomy = gzmsg.load_taxonomy(tax_path) if tax_path else None
    me = inbox.identity(who, taxonomy)
    if me.get("roleError"):
        print(f"gzcoord-compose: warning: {me['roleError']}", file=sys.stderr)

    # The same test as send's, before anything is minted or written: a
    # skeleton TO a role is never left on disk for send to refuse later.
    if a.to is not None:
        try:
            unplaced = placement.addressee_problem({"TO": a.to}, taxonomy.roles if taxonomy else ())
        except placement.Unreadable as e:
            print(f"gzcoord-compose: warning: {t('address.placement-unknown', {'address': a.to, 'detail': str(e)})}", file=sys.stderr)
            unplaced = None
        if unplaced and unplaced["kind"] == "role":
            print(f"gzcoord-compose: {t('address.is-a-role', unplaced)}", file=sys.stderr)
            return 2
        if unplaced:
            # Composed all the same: it never sends, and an account being
            # placed right now is the case send's --force is for.
            print(f"gzcoord-compose: warning: {t('address.not-an-account', unplaced)}", file=sys.stderr)

    repository = a.repository
    if repository is None:
        repository, why = origin_repository(os.getcwd())
        if repository is None:
            print(f"gzcoord-compose: REPOSITORY left out: {why}", file=sys.stderr)

    project = me.get("project")
    if a.repository is not None:
        # Only a repository given: origin's is the working copy's, which the session's own project already names.
        try:
            project, note = project_for(a.repository, a.project, project)
        except Usage as e:
            print(f"gzcoord-compose: {e}", file=sys.stderr)
            return 1
        if note:
            print(f"gzcoord-compose: warning: {note}", file=sys.stderr)

    header: list[tuple[str, str]] = [("FROM", me["address"])]
    # Unknown stays unknown: a missing ROLE or PROJECT is left out, and the
    # validator below refuses the message for it.
    if me.get("slug"):
        header.append(("ROLE", me["slug"]))
    if project:
        header.append(("PROJECT", project))
    if repository is not None:
        header.append(("REPOSITORY", repository))
    if a.to is not None:
        header.append(("TO", a.to))
    elif a.to_role is not None:
        header.append(("TO-ROLE", a.to_role))
    else:
        header.append(("BROADCAST", "true"))
    if a.in_reply_to is not None:
        header.append(("IN-REPLY-TO", a.in_reply_to))
    if a.reply_expected is not None:
        header.append(("REPLY-EXPECTED", a.reply_expected))
    if a.authorizes is not None:
        header.append(("AUTHORIZES", a.authorizes))
    header += [("MESSAGE-ID", gzmsg.mint_id()), ("SUBJECT", a.subject)]

    text = skeleton(a.type, header, a.to_role is not None)
    result = gzmsg.validate(text, taxonomy=taxonomy, max_columns=0, t=t)
    # send refuses an id that is not id-shaped where the validator only
    # warns; a composed message is one send will take.
    refused = [c for c in (gzmsg.id_complaint(k, v, t) for k, v in header if k in ("MESSAGE-ID", "IN-REPLY-TO")) if c]
    for w in result["warnings"]:
        if w not in refused:
            print(f"gzcoord-compose: warning: {w}", file=sys.stderr)
    if not result["ok"] or refused:
        for e in (*result["errors"], *refused):
            print(f"gzcoord-compose: {e}", file=sys.stderr)
        return 2

    if a.output is None:
        sys.stdout.write(text)
        return 0
    try:
        write_new(a.output, text)
    except OSError as e:
        print(f"gzcoord-compose: cannot write {a.output}: {e.strerror or e}", file=sys.stderr)
        return 1
    print(f"gzcoord-compose: written to {a.output}", file=sys.stderr)
    return 0


def run(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        return main(argv)
    except KeyboardInterrupt:
        return 130
    except Exception as e:  # noqa: BLE001 — send's last resort: one line, exit 1, never a traceback
        print(f"gzcoord-compose: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
