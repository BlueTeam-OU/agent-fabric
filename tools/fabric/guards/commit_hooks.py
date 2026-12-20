#!/usr/bin/env python3
"""tools/fabric/guards/commit_hooks.py — what git's commit-time hooks decide (ADR-040 Wave 9 batch 4). One module for
policies/githooks/pre-commit, commit-msg, post-commit, guarded-change.sh and locale-carve-out.sh; the first three keep their
paths as forwarders because git runs a hook by path, the two libraries as sourced shims (ADR-040 §5 rule 4) that the oracle
tests still source.

CONTRACT, frozen from the bash (ADR-040 §5 rule 3):
  argv      pre-commit <fabric-root>                  git passes the hook nothing
            commit-msg <fabric-root> <message-file>
            post-commit <fabric-root>
            guarded <fabric-root>                     the library's `guarded_change`: stdout is the label
                                                      (`agent-fabric itself` or `.agent-fabric/`), then one guarded path
                                                      per line; exit 0
            locale-role <path>...                     stdout `<role>|<suffix>` (both empty when not a carve-out); exit 0
                                                      when every path is one locale's translation file, 1 otherwise
            locale-paths                              the staged paths to judge, one per line; exit 0
            <fabric-root> is where the hook file lives (the forwarder works it out from its own real path), which is
            NOT where this module lives: a test, or a checkout the hooks serve, has its own operator clone beside it
            (roots.operator_beside(<fabric-root>)), whose policies/authority.json names the owner role.
  itself    "agent-fabric itself" is ONE predicate, same_repository(<fabric-root>), for every decision that asks it (the
            guard's scope and label, the contributor carve-out, the decision-record check, the hidden-text scope): the
            repository's toplevel is <fabric-root>, or its git common directory is <fabric-root>'s, so a linked worktree of
            the fabric is the fabric. Every other repository is a managed project, whose guarded set is .agent-fabric/.
  hidden    pre-commit also refuses, for EVERY committer (the coordinator, both carve-outs, an unbound session), a staged
            file that tools/fabric/agent_text.py calls text an agent reads (in agent-fabric itself: any *.md, *.md/*.json
            under identities/, operator/identities/ and .agent-fabric/; in a managed project: .agent-fabric/ only) whose STAGED blob holds
            a character tools/fabric/hidden_unicode.py refuses. Exit 1, one `<path>:<line>:<col>: U+XXXX NAME (kind)` per
            character.
  card      pre-commit also refuses, for EVERY committer, a commit that stages .agent-fabric/review-card.md over
            tools/fabric/review_card.py's CARD_CAP bytes. Exit 1, the size and the cap named.
  corpus    pre-commit also refuses, for EVERY committer in every repository, a commit that writes under .agent-fabric/memory/
            where the project's corpus is in the operator (the tree's pointer, or the registry beside the hooks), removes
            that pointer while the registry does not return the project to the default, or, in the operator repository,
            writes projects/<id>/memory/ its staged registry does not declare (guards/corpus_guard.py, ADR-075 §5 rule 5).
            In the operator repository, projects/<id>/memory/ is guarded as .agent-fabric/ is in a managed project.
  secrets   pre-commit refuses, FIRST and for EVERY committer in every repository, a staged blob or path name that holds a
            value of the committing account's own secrets.env, and commit-msg a message that holds one
            (tools/fabric/guards/secret_values.py, ADR-012 §5 rule 9). Exit 1, the variable named, never the value.
  env       AGENT_FABRIC_STATE_DIR etc. are read by runtime/identity.py, which runs for the binding's role;
            AGENT_FABRIC_PYTHON is read by the forwarders only.
            AGENT_FABRIC_OPERATOR is NOT read for the owner role: the operator clone beside the hooks' own checkout is
            (roots.operator_beside). The login is `id -un`, never the password database. With no clone there, a commit
            that stages something guarded is refused, the path named (ADR-045 step D); a clone without the file keeps
            the default owner.
  stdout    only the three library verbs print on stdout; the hooks speak on stderr (and the decision-record check's
            own report, which goes there too).
  stderr    every refusal, in the words the bash used; they are pinned by tests/test_githook_*.py.
  exit      0 admitted; 1 refused or could not judge. A hook that cannot run its decision REFUSES (exit 1 or, from the
            forwarder, 127): the harness reads a hook's silence as no objection. post-commit exits 0 in every path.
  mutations on disk: commit-msg writes the `Kind:` stamp (commit_kind.py) and the `Fabric-Role:` trailer into the message
            file, and only into it; pre-commit makes a scratch tree for the decision-record check and removes it.

Departure from the bash, none observable by the oracles: a path list that `sort -u` ordered by the caller's locale is
ordered by code point (the same in C and UTF-8 locales for the paths git prints); a message file that cannot be read
refuses the commit (the bash read it as empty and let the Kind check fail it).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
# A hook runs in any repository's checkout, whose tools/fabric/guards/ may be tracked or scanned by `git add -A`: no
# __pycache__ is written beside the sibling it imports (the bash ran commit_kind.py as a script, which writes none).
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.dirname(HERE))
import agent_text  # noqa: E402  the one predicate for text an agent reads (lint judges the same files)
import branch_size  # noqa: E402  a branch's count and its Owner-Word rule (ADR-019 §5 rule 4, A 2026-11-24)
import commit_kind  # noqa: E402
import hidden_unicode  # noqa: E402  the one definition of what such text may not hide
import review_card  # noqa: E402  the card's path and cap, as the brief renderer refuses it
import roots  # noqa: E402  the hook's own checkout is the root it is given; roots spells the policy's path (test_roots_seam)
import secret_values  # noqa: E402  the account's own secret values, searched in what a commit records (ADR-012 §5 rule 9)
import state_writes  # noqa: E402  ADR-003 rule 1's predicate, as lint asks it (tools/fabric/state_writes.py)
import context_reads  # noqa: E402  who reads an agent's binding, as lint asks it (tools/fabric/context_reads.py, ADR-067)
import evidence_caps  # noqa: E402  GitHub's list caps have one owner, as lint asks it (tools/fabric/evidence_caps.py, ADR-067)
import process_spawns  # noqa: E402  process lifetime has one owner, as lint asks it (tools/fabric/process_spawns.py, ADR-067)
import work_writes  # noqa: E402  the work lifecycle has one owner, as lint asks it (tools/fabric/work_writes.py, ADR-037 rule 14)
import transport_calls  # noqa: E402  message transport has one owner, as lint asks it (tools/fabric/transport_calls.py, ADR-067)
import importlib.util  # noqa: E402

# tools/fabric/cli/ by path, as lint loads it: it is a package of relative imports, and a name on sys.path would let a
# scratch fabric's own copy answer for the one this hook ships with.
_cli = os.path.join(os.path.dirname(HERE), "cli")
_cli_spec = importlib.util.spec_from_file_location("fabric_cli", os.path.join(_cli, "__init__.py"), submodule_search_locations=[_cli])
sys.modules["fabric_cli"] = importlib.util.module_from_spec(_cli_spec)
_cli_spec.loader.exec_module(sys.modules["fabric_cli"])
from fabric_cli import checks as command_checks, table as command_table  # noqa: E402  a command is recognised through canonical(), as lint asks it (tools/fabric/cli/checks.py, ADR-068)
import roots_bypass  # noqa: E402  the engine finds instance data only through roots, as lint asks it (tools/fabric/roots_bypass.py, ADR-045 §5 rule 1)
import corpus_guard  # noqa: E402  where a project's corpus may be committed, as pre-push asks it (ADR-075 §5 rule 5)

ITSELF = "agent-fabric itself"
AGENT_FABRIC_DIR = ".agent-fabric/"
OPERATOR_FENCE = ".agent-fabric/ and projects/<id>/memory/"
OPERATOR_CORPORA = ":(glob)projects/*/memory/**"
AMEND_PLACEHOLDER = "(amend or empty commit: the whole repository)"
DEFAULT_OWNER = "fabric-coordinator"
# The carve-out's pattern, verbatim what tools/fabric/guards/agent_fabric_dir_authority.py (CI's tripwire) holds too;
# tests/test_agent_fabric_dir_authority.py fails if the two drift.
LOCALE_PATH = re.compile(r"(?:operator/(?=identities/roles/))?identities/(roles/([a-z][a-z0-9-]*)|prompt)/locale/([a-z][a-z0-9-]*)/[^/]+")
# grep's [[:space:]] in a UTF-8 locale takes Unicode spaces too (an em space), so these take any whitespace but the
# line break, as CI's ban_generated_by_attribution.py does: an ASCII-only class admitted " Co-authored-by:" spaced with
# an em space at the keyboard while CI refused it (review of #329, F2).
TRAILER_RE = re.compile(r"^[^\S\n]*(Co-authored-by|Claude-Session):", re.I)
FOOTER_RE = re.compile(r"Generated with\s+\[Claude Code|claude\.ai/code/session_", re.I)
# The stamp's question is the bash's exactly: wider here is not stricter, it skips the stamp on a line git does not read
# as a trailer (an NBSP before it). glibc's [[:space:]] under C.UTF-8, measured with grep on 2026-10-19: it leaves out
# U+001C-001F, U+0085, U+00A0, U+2007 and U+202F (review of #329, round 2).
GREP_SPACE = "\t\v\f\r \u1680\u2000-\u2006\u2008-\u200a\u2028\u2029\u205f\u3000"
FABRIC_ROLE_RE = re.compile(rf"^[{GREP_SPACE}]*Fabric-Role:", re.I | re.ASCII)
HEX_TREE = re.compile(r"[0-9a-f]{40,64}")
ADR_CHECK_TIMEOUT_S = 600
SHORT_TIMEOUT_S = 30


class Refuse(Exception):
    """A refusal with its words; the hook prints them and exits 1."""


def say(text: str = "") -> None:
    print(text, file=sys.stderr)


GIT_TIMEOUT_S = 120


def _git(*args: str) -> subprocess.CompletedProcess:
    # Plain `git <verb>`, not `git -C .` (tools/fabric/git.py): the oracle stands a `git` first on PATH that answers by
    # its first argument, as an older git would, and a verb behind -C is invisible to it. A failure is an exit status
    # the caller reads, never an exception: a hook decides what each failed question means.
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="surrogateescape", timeout=GIT_TIMEOUT_S,
                          stdin=subprocess.DEVNULL)


def lines_of(text: str) -> list[str]:
    """What bash's `mapfile -t` makes of command output: split on newlines only (str.splitlines would split on \\x0b,
    \\x1c, U+2028 too), none for empty output."""
    parts = text.split("\n") if text else []
    if parts and parts[-1] == "":
        parts.pop()
    return parts


def _real(path: str) -> str:
    # readlink -f of nothing is nothing; realpath("") would be the cwd, which would make an absent toplevel equal a root.
    return os.path.realpath(path) if path else ""


def toplevel() -> str:
    r = _git("rev-parse", "--show-toplevel")
    return r.stdout.strip() if r.returncode == 0 else ""


def _common_dir_of(checkout: str) -> str:
    """The git common directory of the checkout at `checkout` as git lays it out on disk, "" when it has none: its own
    .git directory, or, for a linked worktree, what its gitdir's `commondir` names. Read from the files, because a hook
    asks git of its cwd only (`_git`) and the root is not where it runs."""
    dot_git = os.path.join(checkout, ".git")
    if os.path.isdir(dot_git):
        return _real(dot_git)
    try:
        with open(dot_git, encoding="utf-8") as f:
            first = f.readline().strip()
    except (OSError, UnicodeDecodeError):
        return ""
    if not first.startswith("gitdir:"):
        return ""
    gitdir = os.path.join(checkout, first[len("gitdir:"):].strip())
    try:
        with open(os.path.join(gitdir, "commondir"), encoding="utf-8") as f:
            return _real(os.path.join(gitdir, f.read().strip()))
    except (OSError, UnicodeDecodeError):
        return _real(gitdir)


def same_repository(root: str) -> bool:
    """The commit is made in agent-fabric itself: its toplevel is the root, or it shares the root's git common directory
    (a linked worktree of the root's repository, or the root a worktree of the clone being committed in). Most fabric work
    is committed in a worktree, whose toplevel is never the root while it inherits the root's hooks path; asked of the
    toplevel alone, the fence took such a commit for a managed project's and guarded only .agent-fabric/ (j320)."""
    top = toplevel()
    if not top:
        # Not in a work tree: nothing is committed here, and the library answers a project's empty set outside a repository.
        return False
    if _real(top) == _real(root):
        return True
    fabric = _common_dir_of(root)
    if not fabric:
        return False  # the root is no git checkout (an installed copy): nothing can be a worktree of it
    # git's own answer first, since GIT_DIR/GIT_COMMON_DIR outrank the layout. Not --path-format=absolute (git 2.31): an
    # older git echoes an option it does not know and exits 0, and so does a git older than 2.5 for --git-common-dir,
    # which is why an answer that is an option is no answer. Without one the toplevel's own layout is read: it names this
    # commit's repository whichever it is, so neither side of the question is guessed. A fence that fails open when it
    # cannot tell is the defect this predicate exists for, and taking a project for the fabric would lock the fleet out
    # of its projects: when neither source answers, the hook cannot judge and refuses.
    r = _git("rev-parse", "--git-common-dir")
    answer = r.stdout.strip() if r.returncode == 0 else ""
    here = _real(answer) if answer and "\n" not in answer and not answer.startswith("-") else _common_dir_of(top)
    if not here:
        raise Refuse("commit hooks: cannot tell whether this commit is made in agent-fabric (no git common directory for "
                     f"{top}) — not committed")
    return here == fabric


def in_operator_repository(operator: str) -> bool:
    """The commit is made in the operator repository whose clone is `operator`: that clone or a worktree of it, or another
    clone of the same project, such as the checkout a drain commits in (assemble --operator)."""
    if not os.path.isdir(operator):
        return False
    return same_repository(operator) or corpus_guard.is_operator_checkout(toplevel(), operator)


def merge_head() -> str:
    r = _git("rev-parse", "-q", "--verify", "MERGE_HEAD")
    return r.stdout.strip() if r.returncode == 0 else ""


def identity_role(root: str) -> str:
    """The role the live binding holds, "" when none or when it cannot be read."""
    try:
        r = subprocess.run([sys.executable, os.path.join(root, "runtime", "identity.py"), "--role"], capture_output=True,
                           text=True, timeout=SHORT_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.rstrip("\n") if r.returncode == 0 else ""


def owner_role(root: str, hook: str = "pre-commit") -> str:
    # `root`, the fabric checkout the hooks run from, keeps no operator data since ADR-045 step D: the owner is the
    # operator clone's beside it, chosen by where the code is as `<root>/operator` was. Never an exported
    # AGENT_FABRIC_OPERATOR, which would name a foreign tree's owner for this account's hook.
    operator = roots.operator_beside(root)
    # No clone at all refuses: the default owner would stand in for a policy this account cannot read, without a
    # word. Keyed on the tree, not the file: a clone that lacks the file, or holds one of an unusable shape, keeps
    # the bash's default owner below, as it always did. The hooks run at the keyboard only, so the CI marker
    # (roots.ENV_CHECKS_ELSEWHERE) is not asked.
    if not os.path.isdir(operator):
        raise Refuse(f"{hook}: no operator clone at {operator} (ADR-045): the owner role is read from its "
                     "policies/authority.json — not committed.")
    try:
        with open(roots.policy("authority.json", root=operator), encoding="utf-8") as f:
            return str(json.load(f)["role_definitions"]["role"]).rstrip("\n")
    except Exception:  # noqa: BLE001 - any unreadable shape is the default owner, as the bash's `except Exception`
        return DEFAULT_OWNER


def login() -> str:
    """`id -un` through PATH, as the bash asked it (a test stands in for it)."""
    try:
        return subprocess.run(["id", "-un"], capture_output=True, text=True, timeout=SHORT_TIMEOUT_S).stdout.rstrip("\n")
    except (OSError, subprocess.SubprocessError):
        return ""


def _names(*args: str) -> list[str]:
    r = _git(*args)
    return lines_of(r.stdout) if r.returncode == 0 else []


def guarded_change(fabric_root: str) -> tuple[str, list[str]]:
    """(label, guarded paths) of the commit being made: what the staged tree changes of its OWN under the fabric-coordinator
    role's guard. A merge changes only what differs from the clean three-way merge of its parents."""
    itself = same_repository(fabric_root)
    what, prefix = (ITSELF, "") if itself else (AGENT_FABRIC_DIR, AGENT_FABRIC_DIR)
    scope = ["--", prefix] if prefix else []
    operator = roots.operator_beside(fabric_root)
    if not itself and in_operator_repository(operator):
        # The operator repository holds the corpora of the projects that keep theirs there (ADR-075 §6): the same fence
        # as a project's own .agent-fabric/, which is where those slices were.
        what, scope = OPERATOR_FENCE, [*scope, OPERATOR_CORPORA]
    guarded = _names("diff", "--cached", "--no-renames", "--name-only", "--diff-filter=ACDMRT", *scope)
    head_of_merge = merge_head()
    if not head_of_merge:
        # Nothing staged against HEAD: an --amend or an empty commit. In agent-fabric itself every commit is the
        # coordinator's, an amend included, so it must carry the trailer.
        if not guarded and not prefix:
            guarded = [AMEND_PLACEHOLDER]
        return what, guarded
    # A merge in progress is judged even when nothing differs from HEAD: keeping HEAD's guarded tree while the other
    # side moved it drops landed changes.
    wrote = _git("write-tree")
    if wrote.returncode != 0:
        return what, guarded
    staged_tree = wrote.stdout.strip()
    heads_path = _git("rev-parse", "--git-path", "MERGE_HEAD").stdout.strip()
    try:
        with open(heads_path, encoding="utf-8") as f:
            heads_text = f.read()
    except OSError:
        heads_text = ""
    against: list[str] = []
    if sum(1 for line in heads_text.split("\n") if line) == 1:
        clean = _git("merge-tree", "--write-tree", "HEAD", head_of_merge)
        first = clean.stdout.split("\n", 1)[0]
        if clean.returncode in (0, 1) and HEX_TREE.fullmatch(first):
            against = [first]
    if not against:
        # Without a usable clean merge (an octopus, a git older than 2.38) the merge is judged against EVERY parent, so
        # an `-s ours` merge is not waved through.
        for rev in ["HEAD", *heads_text.split()]:
            r = _git("rev-parse", rev)
            if r.returncode == 0:
                against += lines_of(r.stdout)
    changed: set[str] = set()
    for a in against:
        changed.update(_names("diff", "--no-renames", "--name-only", a, staged_tree, *scope))
    return what, sorted(changed)


def locale_paths() -> list[str]:
    """The staged paths the locale carve-out judges: for a merge, what the result adds over the merged-in side."""
    against = [merge_head()] if merge_head() else []
    return _names("diff", "--cached", "--no-renames", "--name-only", "--diff-filter=ACDMRT", *against)


def locale_role(paths: list[str]) -> tuple[str, str] | None:
    """(role, suffix) when every path is a file directly inside ONE locale directory of one role, else None."""
    found: tuple[str, str] | None = None
    for p in paths:
        m = LOCALE_PATH.fullmatch(p)
        if not m:
            return None
        here = (m.group(2) or "language-culture", m.group(3))
        if found is not None and here != found:
            return None
        found = here
    return found


def _holds_locale(login_name: str, suffix: str) -> bool:
    return login_name.endswith("-" + suffix) or login_name == suffix


def _contributor_exit(root: str, role: str, quiet: bool) -> int | None:
    """contributors.py hook's exit status (0 admits, 1 refuses, saying why unless quiet, anything else is not a
    contributor), None when there is no role or the fabric has no such module (a fabric older than it)."""
    module = os.path.join(root, "tools", "fabric", "guards", "contributors.py")
    if not role or not os.path.isfile(module):
        return None
    r = subprocess.run([sys.executable, module, "hook", root, role], timeout=SHORT_TIMEOUT_S * 4, stdin=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL if quiet else None)
    return r.returncode


def adr_pathspecs(base: str, adr: str) -> list[str]:
    """The decision records' pathspecs: the engine's own and the operator's, which since ADR-045 step B holds the
    organisational ones. environ={} because git stores the checkout's own operator/, whatever is exported."""
    return [adr, roots.operator_prefix(base, {}) + adr]


def _check_decision_records(root: str) -> None:
    """In agent-fabric itself, a commit staging anything under docs/adr/ leaves the records consistent in what it
    COMMITS: the staged tree is checked, not the working tree."""
    if not same_repository(root) or _git("diff", "--cached", "--quiet", "--no-renames", "--", *adr_pathspecs(root, "docs/adr/")).returncode == 0:
        return
    try:
        scratch = tempfile.mkdtemp(prefix="pre-commit-adr.")
    except OSError:
        raise Refuse("pre-commit: cannot make a scratch directory to check the decision records") from None
    try:
        # The whole staged tree: a record's Evidence may cite any path in it.
        if _git("checkout-index", "-a", f"--prefix={scratch}/").returncode != 0:
            raise Refuse("pre-commit: cannot materialize the staged tree to check the decision records")
        # Since ADR-045 step B the staged tree holds two halves of one numbering, the engine's docs/adr and
        # the checkout's own operator/docs/adr: each is checked with the other named, as lint checks them
        # (lint_rules/docs.adr_findings). An explicit root alone is only that tree, which left the
        # operator's records unjudged at commit time (#692 F12).
        operator = os.path.join(scratch, roots.operator_prefix(scratch, {}).rstrip("/"))
        if operator != scratch and os.path.isdir(roots.adr_dir(root=operator)):
            pairs = [(operator, scratch), (scratch, operator)]
        elif os.path.isdir(roots.adr_dir(root=roots.operator_beside(root))):
            # Since move-plan step D the staged tree is the engine's half alone: its records are judged with the
            # operator's clone beside this checkout as the other half, for its numbers, live checks and registry,
            # chosen by where the hooks are as the owner role is. That half is not this commit's, so it is not
            # judged itself.
            pairs = [(scratch, roots.operator_beside(root))]
        else:
            pairs = [(scratch, None)]
        failed = []
        for tree, other in pairs:
            argv = [sys.executable, os.path.join(root, "tools", "fabric", "adr.py"), "--root", tree, "check"]
            r = subprocess.run(argv + (["--other", other] if other else []), capture_output=True, text=True,
                               errors="replace", timeout=ADR_CHECK_TIMEOUT_S, stdin=subprocess.DEVNULL)
            if r.returncode != 0:
                failed.append((r.stdout + r.stderr).rstrip("\n"))
        if failed:
            raise Refuse("pre-commit: the decision records in this commit are not consistent — not committed:\n"
                         + "\n".join(failed))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _staged_blobs(paths: list[str], check: str) -> dict[str, bytes]:
    """Each staged path's blob by the object id the index holds for it, never by `:<path>`: that is revision syntax, and a
    file named `0:README.md` read as `:0:README.md` is README.md's stage-0 blob (re-review of #346). A blob git does not
    give refuses: judging nothing would admit."""
    oids: dict[str, str] = {}
    if paths:
        idx = _git("ls-files", "-s", "-z", "--full-name")
        if idx.returncode != 0:
            raise Refuse(f"pre-commit: cannot read the index to judge staged files {check} — not committed")
        for entry in (e for e in idx.stdout.split("\0") if e):
            meta, _, name = entry.partition("\t")
            fields = meta.split()
            if len(fields) == 3 and fields[2] == "0":
                oids[name] = fields[1]
    out: dict[str, bytes] = {}
    for path in paths:
        if path not in oids:
            raise Refuse(f"pre-commit: {path} is staged but has no stage-0 entry in the index — not committed")
        blob = subprocess.run(["git", "cat-file", "blob", oids[path]], capture_output=True, timeout=GIT_TIMEOUT_S,
                              stdin=subprocess.DEVNULL)
        if blob.returncode != 0:
            raise Refuse(f"pre-commit: cannot read the staged {path} to judge it {check} — not committed")
        out[path] = blob.stdout
    return out


def _check_hidden_unicode(root: str) -> None:
    """Before any carve-out is consulted: hidden text is refused whoever commits it, the coordinator included. The staged
    blob is judged, not the work tree. Every staged path that differs from HEAD is judged, a merge included: the authority
    fence may take a merged-in commit as judged when it was made, a content check cannot (a --no-verify commit, a web
    edit, a branch from before this hook). Names are read NUL-separated: git's default output quotes and octal-escapes a non-ASCII
    name, which then no longer ends in .md and was never judged (review of #346, F1). A question git does
    not answer refuses: judging nothing would admit."""
    itself = same_repository(root)
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to check them for hidden Unicode — not committed")
    judged = [p for p in r.stdout.split("\0") if p and agent_text.is_agent_text(p, itself=itself)]
    lines: list[str] = []
    for path, data in _staged_blobs(judged, "for hidden Unicode").items():
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8")
            continue
        lines += [f"{path}:{f.line}:{f.column}: U+{f.codepoint:04X} {f.name} ({f.kind})" for f in hidden_unicode.scan(text)]
    if lines:
        raise Refuse("\n".join(lines) + "\npre-commit: staged text an agent reads holds characters the reader does not see "
                     "— not committed. What is refused, and what is allowed, is defined in tools/fabric/hidden_unicode.py.")


def _staged_deletion(path: str) -> bool:
    """Whether the commit deletes `path`. The judging checks list staged files with --diff-filter=ACMRT, which leaves a
    deletion out: a policy deleted whole removes every entry, and its modules must be judged as for any removed entry
    (#511 F16)."""
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=D", "--", path)
    if r.returncode != 0:
        raise Refuse(f"pre-commit: cannot tell whether this commit deletes {path} — not committed")
    return path in r.stdout.split("\0")


def _check_state_writes(root: str) -> None:
    """In agent-fabric itself, whoever commits: a staged module of the fabric's own Python is judged against ADR-003 rule 1
    (tools/fabric/state_writes.py), with the policy the commit stages; a module whose entry this commit removes is judged
    too, staged or not.
    Lint judges the whole tree in CI; this stops the module that adds a write before it is recorded."""
    if not same_repository(root):
        return
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to judge them for ADR-003 rule 1 — not committed")
    staged = [p for p in r.stdout.split("\0") if p]
    judged = [p for p in staged if state_writes.judged_path(p)]
    deleted = _staged_deletion(state_writes.POLICY)
    if not judged and state_writes.POLICY not in staged and not deleted:
        return
    policy = _git("cat-file", "blob", f":{state_writes.POLICY}")
    try:
        writers = state_writes.parse_writers(policy.stdout) if policy.returncode == 0 else {}
    except ValueError:
        raise Refuse(f"pre-commit: the staged {state_writes.POLICY} is not JSON — not committed") from None
    if state_writes.POLICY in staged or deleted:
        # An entry dropped in this commit, its module unchanged: judge that module too, from the index.
        before = _git("cat-file", "blob", f"HEAD:{state_writes.POLICY}")
        try:
            was = state_writes.parse_writers(before.stdout) if before.returncode == 0 else {}
        except ValueError:
            was = {}   # HEAD's list unreadable admitted nothing then either
        listed = _git("ls-files", "-z")
        if listed.returncode != 0:
            raise Refuse("pre-commit: cannot read the index to judge the modules whose state-writers entries this commit "
                         "removes — not committed")
        tracked = set(listed.stdout.split("\0"))
        judged += [m for m in state_writes.removed_entries(was, writers) if m in tracked and m not in judged
                   and state_writes.judged_path(m)]
    lines: list[str] = []
    for path, data in _staged_blobs(judged, "for ADR-003 rule 1").items():
        try:
            lines += state_writes.scan(path, data.decode("utf-8"), writers)
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8; ADR-003 rule 1 is not judged")
    if lines:
        raise Refuse("\n".join(lines) + f"\npre-commit: a module writes per-agent state outside runtime/identity.py, or "
                     f"opens a lock file off its terms — not committed. Write through identity, or name the module and "
                     f"the record's clause in {state_writes.POLICY} (agent-fabric ADR-003 rule 1).")


def _check_context_reads(root: str) -> None:
    """In agent-fabric itself, whoever commits: a staged module of the fabric's own Python that reads an agent's binding
    outside identity is refused unless the staged tools/fabric/context-reads.json names it (ADR-067 rule 1); a module whose
    entry this commit removes is judged too. Lint judges the whole tree in CI; this stops the reader before it is recorded."""
    if not same_repository(root):
        return
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to judge who reads the binding — not committed")
    staged = [p for p in r.stdout.split("\0") if p]
    judged = [p for p in staged if context_reads.judged_path(p)]
    deleted = _staged_deletion(context_reads.POLICY)
    if not judged and context_reads.POLICY not in staged and not deleted:
        return
    policy = _git("cat-file", "blob", f":{context_reads.POLICY}")
    try:
        readers = context_reads.parse_readers(policy.stdout) if policy.returncode == 0 else {}
    except ValueError:
        raise Refuse(f"pre-commit: the staged {context_reads.POLICY} is not JSON — not committed") from None
    if context_reads.POLICY in staged or deleted:
        before = _git("cat-file", "blob", f"HEAD:{context_reads.POLICY}")
        try:
            was = context_reads.parse_readers(before.stdout) if before.returncode == 0 else {}
        except ValueError:
            was = {}   # HEAD's list unreadable admitted nothing then either
        listed = _git("ls-files", "-z")
        if listed.returncode != 0:
            raise Refuse("pre-commit: cannot read the index to judge the modules whose context-reads entries this commit "
                         "removes — not committed")
        tracked = set(listed.stdout.split("\0"))
        judged += [m for m in sorted(set(was) - set(readers)) if m in tracked and m not in judged
                   and context_reads.judged_path(m)]
    lines: list[str] = []
    for path, data in _staged_blobs(judged, "for who reads the binding").items():
        try:
            lines += context_reads.scan(path, data.decode("utf-8"), readers)
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8; who reads the binding is not judged")
    if lines:
        raise Refuse("\n".join(lines) + "\npre-commit: a module reads an agent's binding outside runtime/identity.py — not "
                     f"committed. Read it through identity.resolve_context().binding, or name the module and why in "
                     f"{context_reads.POLICY} (agent-fabric ADR-067 rule 1).")


def _check_evidence_caps(root: str) -> None:
    """In agent-fabric itself, whoever commits: a staged module under tools/fabric/ that holds a GitHub list cap or reads
    a pull request's files or commits outside github/evidence.py is refused unless the staged policy names it
    (ADR-067 rule 1, tools/fabric/evidence_caps.py); a module whose entry this commit removes, or a deleted policy's, is
    judged too. Lint judges the whole tree in CI; this stops the copy before it is recorded."""
    if not same_repository(root):
        return
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to judge GitHub's list caps — not committed")
    staged = [p for p in r.stdout.split("\0") if p]
    judged = [p for p in staged if evidence_caps.judged_path(p)]
    deleted = _staged_deletion(evidence_caps.POLICY)
    if not judged and evidence_caps.POLICY not in staged and not deleted:
        return
    policy = _git("cat-file", "blob", f":{evidence_caps.POLICY}")
    try:
        admitted = evidence_caps.parse_modules(policy.stdout) if policy.returncode == 0 else {}
    except ValueError:
        raise Refuse(f"pre-commit: the staged {evidence_caps.POLICY} is not JSON — not committed") from None
    if evidence_caps.POLICY in staged or deleted:
        before = _git("cat-file", "blob", f"HEAD:{evidence_caps.POLICY}")
        try:
            was = evidence_caps.parse_modules(before.stdout) if before.returncode == 0 else {}
        except ValueError:
            was = {}   # HEAD's list unreadable admitted nothing then either
        listed = _git("ls-files", "-z")
        if listed.returncode != 0:
            raise Refuse("pre-commit: cannot read the index to judge the modules whose evidence-caps entries this commit "
                         "removes — not committed")
        tracked = set(listed.stdout.split("\0"))
        judged += [m for m in sorted(set(was) - set(admitted)) if m in tracked and m not in judged
                   and evidence_caps.judged_path(m)]
    lines: list[str] = []
    for path, data in _staged_blobs([p for p in judged if p not in admitted], "for GitHub's list caps").items():
        try:
            lines += evidence_caps.scan(path, data.decode("utf-8"))
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8; GitHub's list caps are not judged")
    if lines:
        raise Refuse("\n".join(lines) + "\npre-commit: a module holds a GitHub list cap or reads a pull request's files or "
                     "commits outside tools/fabric/github/evidence.py — not committed. Read through evidence.PrEvidence, "
                     f"or name the module and why in {evidence_caps.POLICY} (agent-fabric ADR-067 rule 1).")


def _check_process_spawns(root: str) -> None:
    """In agent-fabric itself, whoever commits: a staged module that starts or signals a process group outside
    tools/fabric/process.py is refused unless the staged policy names it (ADR-067 rule 1, tools/fabric/process_spawns.py);
    a module whose entry this commit removes, or a deleted policy's, is judged too. Lint judges the whole tree in CI."""
    if not same_repository(root):
        return
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to judge process spawns — not committed")
    staged = [p for p in r.stdout.split("\0") if p]
    judged = [p for p in staged if process_spawns.judged_path(p)]
    deleted = _staged_deletion(process_spawns.POLICY)
    if not judged and process_spawns.POLICY not in staged and not deleted:
        return
    policy = _git("cat-file", "blob", f":{process_spawns.POLICY}")
    try:
        allowed = process_spawns.parse_allowed(policy.stdout) if policy.returncode == 0 else {}
    except ValueError:
        raise Refuse(f"pre-commit: the staged {process_spawns.POLICY} is not JSON — not committed") from None
    if process_spawns.POLICY in staged or deleted:
        before = _git("cat-file", "blob", f"HEAD:{process_spawns.POLICY}")
        try:
            was = process_spawns.parse_allowed(before.stdout) if before.returncode == 0 else {}
        except ValueError:
            was = {}   # HEAD's list unreadable admitted nothing then either
        listed = _git("ls-files", "-z")
        if listed.returncode != 0:
            raise Refuse("pre-commit: cannot read the index to judge the modules whose process-spawns entries this commit "
                         "removes — not committed")
        tracked = set(listed.stdout.split("\0"))
        judged += [m for m in sorted(set(was) - set(allowed)) if m in tracked and m not in judged
                   and process_spawns.judged_path(m)]
    lines: list[str] = []
    for path, data in _staged_blobs(judged, "for process spawns").items():
        try:
            lines += process_spawns.scan(path, data.decode("utf-8"), allowed)
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8; process spawns are not judged")
    if lines:
        raise Refuse("\n".join(lines) + "\npre-commit: a module starts or signals a process group outside "
                     "tools/fabric/process.py — not committed (agent-fabric ADR-067 rule 1).")


def _check_work_writes(root: str) -> None:
    """In agent-fabric itself, whoever commits: a staged module that writes a job's state or a pool claim outside
    tools/fabric/work/ is refused unless the staged policy names it (ADR-037 rule 14, ADR-067 rule 1,
    tools/fabric/work_writes.py); a module whose entry this commit removes, or a deleted policy's, is judged too. Lint judges
    the whole tree in CI."""
    if not same_repository(root):
        return
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to judge work writes — not committed")
    staged = [p for p in r.stdout.split("\0") if p]
    judged = [p for p in staged if work_writes.judged_path(p)]
    deleted = _staged_deletion(work_writes.POLICY)
    if not judged and work_writes.POLICY not in staged and not deleted:
        return
    policy = _git("cat-file", "blob", f":{work_writes.POLICY}")
    try:
        allowed = work_writes.parse_allowed(policy.stdout) if policy.returncode == 0 else {}
    except ValueError:
        raise Refuse(f"pre-commit: the staged {work_writes.POLICY} is not JSON — not committed") from None
    if work_writes.POLICY in staged or deleted:
        before = _git("cat-file", "blob", f"HEAD:{work_writes.POLICY}")
        try:
            was = work_writes.parse_allowed(before.stdout) if before.returncode == 0 else {}
        except ValueError:
            was = {}   # HEAD's list unreadable admitted nothing then either
        listed = _git("ls-files", "-z")
        if listed.returncode != 0:
            raise Refuse("pre-commit: cannot read the index to judge the modules whose work-writes entries this commit "
                         "removes — not committed")
        tracked = set(listed.stdout.split("\0"))
        judged += [m for m in sorted(set(was) - set(allowed)) if m in tracked and m not in judged
                   and work_writes.judged_path(m)]
    lines: list[str] = []
    for path, data in _staged_blobs(judged, "for work writes").items():
        try:
            lines += work_writes.scan(path, data.decode("utf-8"), allowed)
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8; work writes are not judged")
    if lines:
        raise Refuse("\n".join(lines) + "\npre-commit: a module writes a job's state or a pool claim outside "
                     "tools/fabric/work/ — not committed (agent-fabric ADR-037 rule 14, ADR-067 rule 1).")


def _check_transport_calls(root: str) -> None:
    """In agent-fabric itself, whoever commits: a staged module that calls the relay's api() or imports the carrier's
    adapter outside tools/fabric/gzcoord/transport/ is refused unless the staged policy names it (ADR-067 rule 1,
    tools/fabric/transport_calls.py); a module whose entry this commit removes, or a deleted policy's, is judged too. Lint judges
    the whole tree in CI."""
    if not same_repository(root):
        return
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to judge transport calls — not committed")
    staged = [p for p in r.stdout.split("\0") if p]
    judged = [p for p in staged if transport_calls.judged_path(p)]
    deleted = _staged_deletion(transport_calls.POLICY)
    if not judged and transport_calls.POLICY not in staged and not deleted:
        return
    policy = _git("cat-file", "blob", f":{transport_calls.POLICY}")
    try:
        allowed = transport_calls.parse_calls(policy.stdout) if policy.returncode == 0 else {}
    except ValueError:
        raise Refuse(f"pre-commit: the staged {transport_calls.POLICY} is not JSON — not committed") from None
    if transport_calls.POLICY in staged or deleted:
        before = _git("cat-file", "blob", f"HEAD:{transport_calls.POLICY}")
        try:
            was = transport_calls.parse_calls(before.stdout) if before.returncode == 0 else {}
        except ValueError:
            was = {}   # HEAD's list unreadable admitted nothing then either
        listed = _git("ls-files", "-z")
        if listed.returncode != 0:
            raise Refuse("pre-commit: cannot read the index to judge the modules whose transport-calls entries this commit "
                         "removes — not committed")
        tracked = set(listed.stdout.split("\0"))
        judged += [m for m in sorted(set(was) - set(allowed)) if m in tracked and m not in judged
                   and transport_calls.judged_path(m)]
    lines: list[str] = []
    for path, data in _staged_blobs(judged, "for transport calls").items():
        try:
            lines += transport_calls.scan(path, data.decode("utf-8"), allowed)
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8; transport calls are not judged")
    if lines:
        raise Refuse("\n".join(lines) + "\npre-commit: a module calls the relay's api() or imports the carrier's "
                     "adapter outside tools/fabric/gzcoord/transport/ — not committed (agent-fabric ADR-067 rule 1).")


def _check_command_names(root: str) -> None:
    """In agent-fabric itself, whoever commits: a staged hook or guard module that recognises a command by name instead of
    asking tools/fabric/cli canonical() is refused unless the staged policy names it (ADR-068 rule 7, ADR-067 rule 1,
    tools/fabric/cli/checks.py), by the staged commands.json; a module whose entry this commit removes, or a deleted policy's,
    is judged too. Lint judges the whole tree, and the table against `commands`, in CI."""
    if not same_repository(root):
        return
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to judge command names — not committed")
    staged = [p for p in r.stdout.split("\0") if p]
    judged = [p for p in staged if command_checks.judged_path(p)]
    deleted = _staged_deletion(command_checks.POLICY)
    if not judged and command_checks.POLICY not in staged and not deleted:
        return
    policy = _git("cat-file", "blob", f":{command_checks.POLICY}")
    try:
        allowed = command_checks.parse_allowed(policy.stdout) if policy.returncode == 0 else {}
    except ValueError:
        raise Refuse(f"pre-commit: the staged {command_checks.POLICY} is not JSON — not committed") from None
    if command_checks.POLICY in staged or deleted:
        before = _git("cat-file", "blob", f"HEAD:{command_checks.POLICY}")
        try:
            was = command_checks.parse_allowed(before.stdout) if before.returncode == 0 else {}
        except ValueError:
            was = {}   # HEAD's list unreadable admitted nothing then either
        listed = _git("ls-files", "-z")
        if listed.returncode != 0:
            raise Refuse("pre-commit: cannot read the index to judge the modules whose command-names entries this commit "
                         "removes — not committed")
        tracked = set(listed.stdout.split("\0"))
        judged += [m for m in sorted(set(was) - set(allowed)) if m in tracked and m not in judged
                   and command_checks.judged_path(m)]
    # The staged table; a scratch fabric that links runtime/ whole tracks no commands.json, and its work-tree file is the table.
    blob = _git("cat-file", "blob", f":{command_table.COMMANDS_FILE}")
    try:
        if blob.returncode == 0:
            doc = json.loads(blob.stdout)
        else:
            with open(os.path.join(root, command_table.COMMANDS_FILE), encoding="utf-8") as fh:
                doc = json.load(fh)
        names = sorted(command_table.commands_of(doc))
    except (OSError, ValueError, command_table.TableError):
        raise Refuse(f"pre-commit: cannot read {command_table.COMMANDS_FILE} to judge command names — not committed") from None
    lines: list[str] = []
    for path, data in _staged_blobs(judged, "for command names").items():
        try:
            lines += command_checks.literal_findings(path, data.decode("utf-8"), names, allowed)
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8; command names are not judged")
    if lines:
        raise Refuse("\n".join(lines) + "\npre-commit: a module recognises a fabric command by name instead of asking "
                     "tools/fabric/cli canonical() — not committed (agent-fabric ADR-068 rule 7, ADR-067 rule 1).")


def _check_roots_bypass(root: str) -> None:
    """In agent-fabric itself, whoever commits: a staged module that reads AGENT_FABRIC_ROOT, builds the account's clone by hand
    or joins an instance-data path onto a root it found is refused unless the staged policy names it with a reason (ADR-045 §5
    rule 1, tools/fabric/roots_bypass.py); a module whose entry this commit removes, or a deleted policy's, is judged too. Lint
    judges the whole tree in CI."""
    if not same_repository(root):
        return
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT")
    if r.returncode != 0:
        raise Refuse("pre-commit: cannot list the staged files to judge roots bypasses — not committed")
    staged = [p for p in r.stdout.split("\0") if p]
    judged = [p for p in staged if roots_bypass.judged_path(p)]
    deleted = _staged_deletion(roots_bypass.POLICY)
    if not judged and roots_bypass.POLICY not in staged and not deleted:
        return
    policy = _git("cat-file", "blob", f":{roots_bypass.POLICY}")
    try:
        # A reasonless entry admits nothing, so only the first of the pair is read.
        allowed = roots_bypass.parse_modules(policy.stdout)[0] if policy.returncode == 0 else {}
    except ValueError:
        raise Refuse(f"pre-commit: the staged {roots_bypass.POLICY} is not JSON — not committed") from None
    if roots_bypass.POLICY in staged or deleted:
        before = _git("cat-file", "blob", f"HEAD:{roots_bypass.POLICY}")
        try:
            was = roots_bypass.parse_modules(before.stdout)[0] if before.returncode == 0 else {}
        except ValueError:
            was = {}   # HEAD's list unreadable admitted nothing then either
        listed = _git("ls-files", "-z")
        if listed.returncode != 0:
            raise Refuse("pre-commit: cannot read the index to judge the modules whose roots-bypass entries this commit "
                         "removes — not committed")
        tracked = set(listed.stdout.split("\0"))
        judged += [m for m in sorted(set(was) - set(allowed)) if m in tracked and m not in judged
                   and roots_bypass.judged_path(m)]
    lines: list[str] = []
    for path, data in _staged_blobs(judged, "for roots bypasses").items():
        if not roots_bypass.is_python_command(path, data[:200]) or path in allowed:
            continue
        try:
            lines += roots_bypass.scan(path, data.decode("utf-8"))
        except UnicodeDecodeError:
            lines.append(f"{path}: not UTF-8; roots bypasses are not judged")
    if lines:
        raise Refuse("\n".join(lines) + "\npre-commit: a module finds a tree or reads instance data without "
                     "tools/fabric/roots.py — not committed (agent-fabric ADR-045 §5 rule 1).")


def _check_review_card() -> None:
    """A commit that stages the project review card over its cap is refused, whoever commits (j475: a project's card reached 2396
    bytes over two commits, and every review of the project failed at render until it was cut). Only a commit that changes the card
    is judged: an over-cap card already committed does not stop unrelated work, and the commit that shortens it is the
    one that gets judged. The staged blob, by the index's object id, as _check_hidden_unicode reads it."""
    r = _git("diff", "--cached", "-z", "--no-renames", "--name-only", "--diff-filter=ACMRT", "--", review_card.CARD_PATH)
    if r.returncode != 0:
        raise Refuse(f"pre-commit: cannot tell whether {review_card.CARD_PATH} is staged to check its size — not committed")
    if not any(r.stdout.split("\0")):
        return
    idx = _git("ls-files", "-s", "-z", "--full-name", "--", review_card.CARD_PATH)
    fields = idx.stdout.split("\0", 1)[0].partition("\t")[0].split() if idx.returncode == 0 else []
    if len(fields) != 3 or fields[2] != "0":
        raise Refuse(f"pre-commit: {review_card.CARD_PATH} is staged but has no stage-0 entry in the index — not committed")
    size = _git("cat-file", "-s", fields[1])
    if size.returncode != 0 or not size.stdout.strip().isdigit():
        raise Refuse(f"pre-commit: cannot read the staged {review_card.CARD_PATH} to check its size — not committed")
    if review_card.over_cap(int(size.stdout)):
        raise Refuse("pre-commit: " + review_card.refusal(f"staged {review_card.CARD_PATH}", int(size.stdout))
                     + " — not committed. A reviewer gets it whole on every turn (agent-fabric ADR-020).")


def _check_secret_values(what: str, scan) -> None:
    """Before anything else, whoever commits, in every repository: a value of this account's own secrets is never recorded.
    A check that cannot run refuses, like every other here."""
    try:
        found = scan(secret_values.needles(secret_values.load()))
    except secret_values.CannotJudge as e:
        raise Refuse(f"{what}: {e} — not committed") from None
    if found:
        raise Refuse(f"{what}: " + secret_values.refusal("this commit", found) + "\n  Not committed.")


def _check_corpus_location(root: str) -> None:
    """Whoever commits, in every repository: no slice into a tree whose project keeps its corpus in the operator, the pointer
    not removed while the registry keeps it there, and in the operator repository no corpus its staged registry does not
    declare (corpus_guard.refusals, agent-fabric ADR-075 §5 rule 5). The registry is the operator clone's beside the hooks,
    as owner_role reads it; a commit that touches no corpus path is not asked about it."""
    try:
        changes = corpus_guard.name_status("diff", "--cached")
    except corpus_guard.CannotJudge as e:
        raise Refuse(f"pre-commit: cannot tell whether this commit writes a memory corpus ({e}) — not committed") from None
    if not any(p == corpus_guard.POINTER or p.startswith(corpus_guard.CORPUS_PREFIX) or corpus_guard.OPERATOR_CORPUS.match(p)
               for _s, p in changes):
        return
    top = toplevel()
    operator = roots.operator_beside(root)
    form, project = corpus_guard.form_of(roots.projects_registry(root=operator), top) if top else (None, None)
    old = "HEAD"
    if merge_head():
        heads_path = _git("rev-parse", "--git-path", "MERGE_HEAD").stdout.strip()
        staged = _git("write-tree")
        try:
            with open(heads_path, encoding="utf-8") as f:
                heads = f.read().split()
            if staged.returncode != 0:
                raise OSError(staged.stderr.strip())
            changes, old = corpus_guard.own_changes(["HEAD", *heads], staged.stdout.strip())
        except (OSError, corpus_guard.CannotJudge) as e:
            raise Refuse(f"pre-commit: cannot tell what this merge writes of its own in a memory corpus ({e}) — not committed") from None
    before = corpus_guard.has_commit("HEAD") and corpus_guard.is_pointer(f"{old}:{corpus_guard.POINTER}")
    after = corpus_guard.is_pointer(f":{corpus_guard.POINTER}")
    forms = corpus_guard.staged_registry_forms() if in_operator_repository(operator) else None
    lines = corpus_guard.refusals(changes, before, after, form, project, forms)
    if lines:
        raise Refuse("pre-commit: " + "\n  ".join(lines) + "\n  Not committed.")


def pre_commit(root: str) -> int:
    _check_secret_values("pre-commit", secret_values.scan_staged)
    _check_decision_records(root)
    _check_hidden_unicode(root)
    _check_review_card()
    _check_corpus_location(root)
    _check_state_writes(root)
    _check_context_reads(root)
    _check_evidence_caps(root)
    _check_process_spawns(root)
    _check_work_writes(root)
    _check_transport_calls(root)
    _check_command_names(root)
    _check_roots_bypass(root)
    what, staged = guarded_change(root)
    if not staged:
        return 0
    owner = owner_role(root)
    held = identity_role(root)
    if held == owner:
        return 0
    # THE LOCALE CARVE-OUT (policies/AUTHORITY.md): a commit staging nothing but one locale's translations, from the
    # session bound to that role on the login named for that suffix.
    own = locale_role(locale_paths())
    if own:
        loc_role, suffix = own
        if held == loc_role and _holds_locale(login(), suffix):
            return 0
        raise Refuse(f"pre-commit: this commit changes only {loc_role}'s locale/{suffix}/ translations,\n"
                     f"  which the holder of {loc_role} named for {suffix} may commit — this session's\n"
                     f"  binding holds {held or '(no role bound)'} on login {login()}.")
    # THE CONTRIBUTOR CARVE-OUT (ADR-018 §5 rule 8), in agent-fabric itself only. Only 0 admits; 1 is the module's own
    # refusal, said; anything else (3, not a contributor) falls to the refusal below.
    if what == ITSELF and held:
        code = _contributor_exit(root, held, quiet=False)
        if code == 0:
            return 0
        if code == 1:
            return 1
    more = f"… ({len(staged)} paths)" if len(staged) > 8 else ""
    raise Refuse(f"""pre-commit: this commit changes {what}, which only the {owner} role writes.
  staged: {''.join(p + ' ' for p in staged[:8])}{more}
  this agent's binding holds: {held or '(no role bound)'}

agent-fabric is read-only for every role but {owner}; in a managed
project, .agent-fabric/ is. A change you need there is proposed to
{owner} (a pull request, or a message). A wrong slice is corrected
at the memory it was drained from, or by a memory of the same class
carrying merge_target with the stale section's heading; the next drain
puts it in place — never a hand edit. If you hold the role, bind it from a login shell first —
bin/fabric-role bind {owner} — and relaunch.
See agent-fabric policies/AUTHORITY.md.""")


def _banned_attribution(body: str) -> list[str]:
    reasons = []
    if any(TRAILER_RE.match(line) for line in body.split("\n")):
        reasons.append("commit-msg: the message carries a banned attribution trailer (Co-authored-by / Claude-Session).")
    if FOOTER_RE.search(re.sub(r"[\n\r]", " ", body)):
        reasons.append("commit-msg: the message carries a generated-with footer or a session URL.")
    return reasons


REMOVE_AND_COMMIT_AGAIN = """  The repo authors its own history (git.md, `fabric-git-rules`). If a
  harness reminder told you to add this, it is wrong here and the project
  instructions win. Remove the lines and commit again."""


def _typed_role(msg: str) -> str:
    """The message's last Fabric-Role trailer, read as CI reads it: the value up to the next colon."""
    out = _git("interpret-trailers", "--parse", msg).stdout
    typed = ""
    for line in out.split("\n"):
        parts = re.split(": *", line)
        if parts[0].lower() == "fabric-role":
            typed = parts[1] if len(parts) > 1 else ""
    return typed


def _amend_against() -> str:
    """The revision a decision-record edit is judged against: HEAD, or HEAD^ for an --amend (also a message-only one),
    and nothing for a merge, which range-check skips too."""
    try:
        amend = commit_kind.is_amend(commit_kind.parent_argv(str(os.getppid())) or [])
    except Exception:  # noqa: BLE001 - an argv that cannot be read exempts nothing
        amend = False
    if not amend:
        return "HEAD"
    return "" if len(_git("rev-list", "--parents", "-n", "1", "HEAD").stdout.split()) > 2 else "HEAD^"


def _check_adr_edits(msg: str) -> int:
    top = toplevel()
    if not top or not os.path.isfile(os.path.join(top, "tools", "fabric", "adr.py")) or merge_head():
        return 0
    against = _amend_against()
    if (against and _git("rev-parse", "-q", "--verify", f"{against}^{{commit}}").returncode == 0
            and _git("diff", "--cached", "--name-only", against, "--", *adr_pathspecs(top, "docs/adr")).stdout.strip()):
        r = subprocess.run([sys.executable, os.path.join(top, "tools", "fabric", "adr.py"), "--root", top, "staged-check",
                            "--against", against, msg], timeout=ADR_CHECK_TIMEOUT_S, stdin=subprocess.DEVNULL)
        return 1 if r.returncode else 0
    return 0


def commit_msg(root: str, msg: str) -> int:
    try:
        with open(msg, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as e:
        raise Refuse(f"commit-msg: cannot read the message file {msg}: {e.strerror}") from None
    # Comment lines are not part of the message.
    body = "\n".join(line for line in text.split("\n") if not line.startswith("#"))
    _check_secret_values("commit-msg", lambda ns: secret_values.scan_message(text, ns))
    reasons = _banned_attribution(body)
    if reasons:
        raise Refuse("\n".join(reasons) + "\n" + REMOVE_AND_COMMIT_AGAIN)

    # A commit that changes what the role guards is REFUSED unless the live binding holds the owning role (the same fact
    # pre-commit checked); CI reads the Fabric-Role trailer written below, which is the fence/tripwire split.
    what, guarded = guarded_change(root)
    role = ""
    if guarded:
        role = identity_role(root)
        owner = owner_role(root, "commit-msg")
        if role != owner:
            contributor = _contributor_exit(root, role, quiet=True) if what == ITSELF else None
            own = locale_role(locale_paths())
            if contributor != 0 and not (own and role == own[0] and _holds_locale(login(), own[1])):
                raise Refuse(f"commit-msg: a guarded change, but this agent's binding holds '{role or 'no role'}', not {owner}.")
        # A guarded commit declares the binding the fence just checked, never a role typed into the message: CI reads the
        # trailer, so a typed `Fabric-Role: <owner>` would pass there as the owner's (review of #75).
        typed = _typed_role(msg)
        if typed and typed != role:
            raise Refuse(f"commit-msg: the message declares Fabric-Role: {typed}, but this agent's binding holds "
                         f"'{role or 'no role'}' — remove the line; the hook writes the binding.")
    # EVERY commit declares its KIND (ADR-019 §5 rule 3); an amended merge is told by the argv of the git that runs
    # this hook, its parent.
    if commit_kind.main(["commit_kind.py", msg, str(os.getppid())]) != 0:
        return 1
    # A BRANCH past commits.refuse_over takes a commit that adds work only with the owner's word in it (ADR-019 §5 rule 4,
    # A 2026-11-24); at advice_over it is told to land. After the Kind stamp, which says whether this commit is work.
    try:
        amend = commit_kind.is_amend(commit_kind.parent_argv(str(os.getppid())) or [])
    except Exception:  # noqa: BLE001 - an argv that cannot be read is no amend, as _amend_against reads it
        amend = False
    try:
        refused, lines = branch_size.hook(msg, amend, merge_head())
    except RuntimeError as e:
        raise Refuse(f"commit-msg: cannot count this branch's work commits ({e}), so this commit is refused") from None
    for line in lines:
        say(line)
    if refused:
        return 1
    # A decision record's body edit is recorded in the commit that makes it (agent-fabric ADR-001), judged by the
    # repository's OWN tools/fabric/adr.py.
    if _check_adr_edits(msg):
        return 1
    # EVERY commit records the role the account held (every account commits under one git author); a session with no
    # binding records nothing: the trailer states a fact about the account, never a claim it cannot make.
    with open(msg, encoding="utf-8", errors="replace") as f:
        has_role = any(FABRIC_ROLE_RE.match(line) for line in f.read().split("\n"))
    if not has_role:
        role = role or identity_role(root)
        if role:
            _git("interpret-trailers", "--in-place", "--if-exists", "addIfDifferent", "--trailer", f"Fabric-Role: {role}", msg)
    return 0


def post_commit() -> int:
    """File the commit's timestamp proof as its note (ADR-057 §5 rule 4), where git signs through fabric-sign. A post-commit
    hook cannot refuse a commit, and this one never fails: a failure is said, and left to the pre-push hook."""
    try:
        programs = "".join(_git("config", "--get", key).stdout.strip().rsplit("/", 1)[-1] for key in ("gpg.program", "gpg.ssh.program"))
        if "fabric-sign" not in programs:
            return 0
        try:
            ok = subprocess.run(["fabric-sign", "note", "HEAD"], timeout=300, stdin=subprocess.DEVNULL).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if not ok:
            say("post-commit: no proof note yet for HEAD; the pre-push hook attaches it")
    except Exception:  # noqa: BLE001 - nothing here may fail a commit
        pass
    return 0


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(errors="surrogateescape")
    sys.stderr.reconfigure(errors="surrogateescape")
    verb, args = (argv[0], argv[1:]) if argv else ("", [])
    if verb == "post-commit":
        return post_commit()
    try:
        if verb == "pre-commit" and len(args) == 1:
            return pre_commit(args[0])
        if verb == "commit-msg" and len(args) == 2:
            return commit_msg(*args)
        if verb == "guarded" and len(args) == 1:
            what, paths = guarded_change(args[0])
            print("\n".join([what, *paths]))
            return 0
        if verb == "locale-role":
            found = locale_role(args) if args else None
            print("|".join(found or ("", "")))
            return 0 if found else 1
        if verb == "locale-paths" and not args:
            paths = locale_paths()
            if paths:
                print("\n".join(paths))
            return 0
        say("usage: commit_hooks.py pre-commit <root> | commit-msg <root> <file> | post-commit | guarded <root> | locale-role <path>... | locale-paths")
        return 2
    except Refuse as e:
        say(str(e))
        return 1
    except Exception as e:  # noqa: BLE001 - a hook that cannot judge refuses, and says why
        say(f"{verb}: could not judge ({type(e).__name__}: {e}); not committed")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
