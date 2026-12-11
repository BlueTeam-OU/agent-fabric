#!/usr/bin/env python3
"""The order of the steps around the operator checkout in .github/workflows/ci.yml
(docs/split/move-plan.md step D; agent-fabric ADR-045).

Past step D the job `guards-and-suites` checks out the private operator
repository's main into `.operator-main` and one step judges the branch's
authority and signatures against it with MAIN's guards. That is safe only
while the order holds, and nothing else in the tree notices when it stops:

  (a) no step before the judging step runs the branch's own code: a
      contributor's entry admits tools/ and tests/, so a python3 on them, a
      pip install (which puts the checkout first on sys.path) or `sudo
      python_pin.py` before it would run branch code beside the operator's
      checkout. A run: there calls only commands of an allow-list, since the
      ways to reach the branch's code (an interpreter, a build tool, a cd into
      the tree, a test runner) cannot all be listed; and git only as those
      steps call it: `git fetch --no-tags origin` of the timestamp proofs'
      notes ref into itself, and `git cat-file -e origin/main:<path>`, each
      word of the argument list held, so no option, remote, refspec or object
      they do not write passes. What changes what git and bash do is held to
      what those steps set today: a step's `env:` to the probe's
      OPERATOR_DEPLOY_KEY alone, key and value (BASH_ENV, ENV, PATH,
      GIT_SSH_COMMAND, GIT_CONFIG_*, GIT_EXEC_PATH, LD_PRELOAD would choose
      what runs), no step `working-directory:`, and no `env:` or `defaults:`
      on the job or the workflow. A redirect writes only to /dev/null or
      "$GITHUB_OUTPUT", or dups a descriptor (2>&1): any file could be a hook
      or the config under .git, or the tree, and $GITHUB_ENV, which no step
      there writes, sets the environment of every later step, the judge's too.
      A `[` takes plain words, the probe's operators (-e, -L, -z) and quoted
      variables the probe names only: bash evaluates `-v`'s array subscript
      and `$_` is whatever the script last passed, so no other variable may
      stand where an operator could. An action there is one of an allow-list
      by exact name, pinned to the commit ci.yml writes (actions/checkout
      today), so no tag, other commit, other action or `docker://` image; and the job sets no `container:` or `services:`;
  (b) no step at all lies between that checkout and the judging step;
  (c) a step before the checkout refuses a `.operator-main` that already
      exists (file or symlink), before the probe's early `exit 0`, with an
      `exit N` (N in 1..255) that runs whenever the test holds. Held as the
      shape the probe has, fail closed: echo commands only, then
      `if [ -e P ] || [ -L P ]; then`, echo commands only, and that exit,
      each command after a newline or `;`, so no condition is added to the
      test or the `if`, and the exit is not after `&&` or `||`, not a
      pipeline's or subshell's, and not nested. Neither that step nor the
      job sets `continue-on-error:`, under which the exit fails nothing.
      The checkout writes into
      the workspace, and what the branch left there would be read as the
      operator's.

The workflow is parsed by a small block-YAML loader in this file, because the
suites are stdlib-only and hosts are not provisioned with PyYAML; a self-check
holds the loader to PyYAML's reading wherever PyYAML happens to be installed.

The rules are checked as functions of a parsed workflow, so each one is shown
to fail on a workflow that breaks it (a good shape, then one mutation per
rule) before the real file is held to them. Plain script: prints ok/FAIL,
exit 1 on any failure. An optional argv[1] names the workflow to judge.
"""
from __future__ import annotations

import copy
import os
import re
import sys


# --- a block-YAML loader for the subset the workflow files use -----------------
# Mappings, block sequences, plain and quoted scalars, `|`/`>` block scalars,
# and flow collections on one line. Not YAML: no anchors, tags, multi-line
# plain or quoted scalars, or documents. A flow collection it cannot parse
# stays a string, which a rule reading it as a mapping then refuses (env:) or
# fails on loudly; an escape it cannot decode refuses the file, in a flow
# collection too (UnreadableEscape).

_KEY = re.compile(r"""^("[^"]*"|'[^']*'|[^\s:#'"\[{][^:]*?)\s*:(?:\s+(.*))?\Z""")
_BLOCK_HEAD = re.compile(r"^([|>])([+-]?)(\d?)\Z")
_INT = re.compile(r"^[-+]?\d+\Z")
_FLOAT = re.compile(r"^[-+]?(?:\d+\.\d*|\.\d+)(?:[eE][-+]?\d+)?\Z")


def _strip_comment(text: str) -> str:
    """Cut a ` #` comment that is outside quotes. A quote opens only where a scalar
    can start, so the apostrophe of `the operator's main` is not one."""
    quote = ""
    for i, ch in enumerate(text):
        if quote:
            if ch == quote and not (quote == '"' and text[i - 1] == "\\"):
                quote = ""
        elif ch in "'\"" and (i == 0 or text[i - 1] in " :-,[{"):
            quote = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i].rstrip()
    return text.rstrip()


# A double-quoted scalar's escapes this loader decodes. YAML has more (\x60 is a
# backtick, \x7b a brace), and dropping the backslash of one would hand the
# rules other text than the runner runs, so an unknown escape refuses the file.
_ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"'}


_DOUBLE_QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')


class UnreadableEscape(ValueError):
    """Not swallowed by _flow's fallback: a misread escape is never a string."""


def _escape(m: re.Match) -> str:
    if m.group(1) not in _ESCAPES:
        raise UnreadableEscape(f"a double-quoted escape this loader does not decode: \\{m.group(1)}")
    return _ESCAPES[m.group(1)]


def _scalar(text: str):
    if len(text) >= 2 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if len(text) >= 2 and text[0] == text[-1] == '"':
        return re.sub(r"\\(.)", _escape, text[1:-1])
    if text in ("true", "True", "TRUE"):
        return True
    if text in ("false", "False", "FALSE"):
        return False
    if text in ("", "~", "null", "Null", "NULL"):
        return None
    if _INT.match(text):
        return int(text)
    if _FLOAT.match(text):
        return float(text)
    return text


def _flow(text: str):
    """One-line `{a: b, c: d}` / `[a, b]`; text that is not one stays a string."""
    pos = 0

    def skip():
        nonlocal pos
        while pos < len(text) and text[pos] == " ":
            pos += 1

    def token(stops: str) -> str:
        nonlocal pos
        skip()
        start = pos
        if pos < len(text) and text[pos] in "'\"":
            q = text[pos]
            pos += 1
            while pos < len(text) and not (text[pos] == q and text[pos - 1] != "\\"):
                pos += 1
            pos += 1
        else:
            while pos < len(text) and text[pos] not in stops:
                pos += 1
        return text[start:pos].strip()

    def value():
        nonlocal pos
        skip()
        if text[pos] == "{":
            pos += 1
            out = {}
            skip()
            while text[pos] != "}":
                key = _scalar(token(":,}"))
                if text[pos] != ":":
                    raise ValueError("flow mapping key without a colon")
                pos += 1
                out[key] = value()
                skip()
                if text[pos] == ",":
                    pos += 1
                    skip()
            pos += 1
            return out
        if text[pos] == "[":
            pos += 1
            out = []
            skip()
            while text[pos] != "]":
                out.append(value())
                skip()
                if text[pos] == ",":
                    pos += 1
                    skip()
            pos += 1
            return out
        return _scalar(token(",]}"))

    try:
        result = value()
        skip()
        if pos == len(text):
            return result
    except UnreadableEscape:
        raise
    except (IndexError, ValueError):
        pass
    # Given up on: the collection stays a string, but an escape in any of its
    # double-quoted runs still refuses the file, whatever came before it that the
    # tokeniser could not read ('it''s', 'x\').
    for run in _DOUBLE_QUOTED.finditer(text):
        re.sub(r"\\(.)", _escape, run.group(1))
    return text


def _is_item(body: str) -> bool:
    return body == "-" or body.startswith("- ")


def load_yaml(text: str):
    raw = text.split("\n")

    def indent_of(line: str) -> int:
        return len(line) - len(line.lstrip(" "))

    def peek(i: int):
        """The next line with content: (index, indent, comment-free text)."""
        while i < len(raw):
            body = _strip_comment(raw[i]).strip()
            if body and not raw[i].lstrip().startswith("#"):
                return i, indent_of(raw[i]), body
            i += 1
        return len(raw), -1, ""

    def block_scalar(i: int, parent: int, style: str, chomp: str):
        body: list[str] = []
        width = None
        while i < len(raw):
            line = raw[i]
            if line.strip() and indent_of(line) <= parent:
                break
            if width is None and line.strip():
                width = indent_of(line)
            body.append(line[width:] if width is not None and line.strip() else "")
            i += 1
        while body and body[-1] == "":
            body.pop()
        if style == "|":
            joined = "\n".join(body)
        else:
            joined = ""
            for n, line in enumerate(body):
                if n:
                    joined += "\n" if (line == "" or body[n - 1] == "") else " "
                joined += line
        if chomp == "-" or not body:
            return joined, i
        return joined + "\n", i

    def node(i: int, indent: int):
        i, found, body = peek(i)
        if found != indent:
            raise ValueError(f"line {i + 1}: expected indent {indent}, found {found}")
        if _is_item(body):
            return sequence(i, indent)
        if _KEY.match(body):
            return mapping(i, indent)
        return (_flow(body) if body[0] in "{[" else _scalar(body)), i + 1

    def sequence(i: int, indent: int):
        out = []
        while True:
            i, found, body = peek(i)
            if found != indent or not _is_item(body):
                return out, i
            after = raw[i].lstrip(" ")[1:]
            rest = after.lstrip(" ")
            if not _strip_comment(rest).strip():
                j, deeper, _ = peek(i + 1)
                if deeper <= indent:
                    out.append(None)
                    i += 1
                    continue
                item, i = node(j, deeper)
            else:
                # The item's own text is a line at the column after the dash, so an
                # item that starts a mapping continues at that column.
                column = indent + 1 + len(after) - len(rest)
                raw[i] = " " * column + rest
                item, i = node(i, column)
            out.append(item)

    def mapping(i: int, indent: int):
        out = {}
        while True:
            i, found, body = peek(i)
            if found != indent or _is_item(body):
                return out, i
            m = _KEY.match(body)
            if not m:
                raise ValueError(f"line {i + 1}: not a mapping entry: {body!r}")
            key = _scalar(m.group(1))
            rest = (m.group(2) or "").strip()
            head = _BLOCK_HEAD.match(rest)
            if head:
                out[key], i = block_scalar(i + 1, indent, head.group(1), head.group(2))
            elif rest:
                out[key] = _flow(rest) if rest[0] in "{[" else _scalar(rest)
                i += 1
            else:
                j, deeper, nxt = peek(i + 1)
                if deeper > indent or (deeper == indent and _is_item(nxt)):
                    out[key], i = node(j, deeper)
                else:
                    out[key] = None
                    i += 1

    i, indent, _ = peek(0)
    return node(i, indent)[0] if i < len(raw) else None


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CI = os.path.join(ROOT, ".github", "workflows", "ci.yml")
JOB = "guards-and-suites"
AUTHORITY_NAME = "the branch's authority and signatures"
CHECKOUT_PATH = ".operator-main"

# Names of the repository's own top-level directories: a run: that names one
# runs, reads or builds from the branch. Taken from the tree, so a directory
# added later is covered without this file changing.
REPO_DIRS = sorted(d for d in os.listdir(ROOT)
                   if os.path.isdir(os.path.join(ROOT, d)) and d not in (".git", CHECKOUT_PATH))
# `origin/main:tools/x` is a git object of main, not the working tree.
_PATH = re.compile(r"(?<![\w/.:@-])(?:\./)?(?:%s)/" % "|".join(re.escape(d) for d in REPO_DIRS))

# What the steps before the judging step run today (the timestamp proofs' fetch
# and the operator probe), and no more: a command added there is judged by
# widening this list, not by a detector that guesses what runs branch code.
ALLOWED_COMMANDS = frozenset({"git", "echo", "[", "exit"})
# git runs other programs on request: an alias, a hook, core.fsmonitor or
# core.sshCommand set by -c, a helper found by --exec-path, a repository or work
# tree moved by -C or --git-dir; and after the subcommand too: fetch's
# --upload-pack runs its value through the shell for a local-path remote (`.`,
# `tools`, `./tools`). A fetch also writes refs: one into refs/remotes/origin/main
# would make the judging step's `git archive origin/main` read the branch's own
# guards. So git's whole argument list is held to what those steps write, word
# for word (git_refusal), and which git runs by refusing any assignment before
# a command. The scanner keeps quoted text verbatim, quotes included, so a
# quoted word passes only where it equals one listed here as the step writes it.
GIT_REMOTE = "origin"
GIT_FETCH_OPTIONS = frozenset({"--no-tags"})
# The timestamp proofs' notes ref into itself, bare or as ci.yml quotes it. No
# refspec into refs/heads/ or refs/remotes/ is listed: none is fetched today.
GIT_FETCH_REFSPECS = frozenset({"+refs/notes/fabric-ots:refs/notes/fabric-ots",
                                "'+refs/notes/fabric-ots:refs/notes/fabric-ots'"})
# The probe's existence test of a path in main: origin/main and a plain relative
# path, unquoted, no segment starting with a dot.
_GIT_MAIN_OBJECT = re.compile(r"origin/main:[\w-][\w.-]*(?:/[\w-][\w.-]*)*\Z")
SHELL_KEYWORDS = frozenset({"if", "then", "elif", "else", "fi", "!", "{", "}"})
# A command inside a word is a command too, and the scan below reads no quoted text.
_SUBSTITUTION = re.compile(r"\$\(|`|<<|[<>]\(")
_REDIRECT = re.compile(r"\d*(?:>>|>&|<&|>|<)(\S*)\Z")
# The environment the steps before the judging step set today, key and value:
# the probe's deploy key, which it only tests for being empty. A variable there
# changes what every later command does (BASH_ENV and ENV run a file before the
# script, PATH, GIT_SSH_COMMAND, GIT_CONFIG_* and GIT_EXEC_PATH choose what git
# runs, LD_PRELOAD loads a library into each program), and those cannot all be
# listed, so one added there is judged by widening this mapping.
PRE_JUDGE_ENV = {"OPERATOR_DEPLOY_KEY": "${{ secrets.OPERATOR_DEPLOY_KEY }}"}
# Keys of the job and the workflow that reach every step before the judge, none
# of which ci.yml sets on guards-and-suites or at the top today: an env: as
# above, a defaults.run.shell that runs every run: through another program, a
# defaults.run.working-directory that moves it into the tree.
PRE_JUDGE_INHERITED = ("env", "defaults")
# Where a redirect in those steps may write, spelled as the steps spell it:
# away, or the step's outputs file, which only `if:` expressions read. Not
# $GITHUB_ENV: what is written there is the environment of every later step,
# the judging step's included, and no step there writes it. Any other target is
# a file, and REPO_DIRS leaves out .git, where a hook or the config runs code.
REDIRECT_TARGETS = frozenset({"/dev/null", '"$GITHUB_OUTPUT"'})
# A redirect operator inside a word (the scan keeps `x>f` one word); an operator
# ending in & dups a descriptor, and its target must be a descriptor number.
_REDIRECT_OP = re.compile(r">>|>&|<&|<>|>\||>|<")
_FD = re.compile(r"[0-9]+\Z")
# The actions the steps before the judging step use today, by exact name, each
# pinned to the commit ci.yml writes: an action is a program the workflow
# fetches and runs, so a tag (movable), another commit (GitHub resolves a commit
# that exists only in a fork of the action's repository), another action, a path
# inside a listed one (`actions/checkout/sub`) or a `docker://` image is
# refused, and one added there is judged by widening this map. setup-python and
# setup-node come after the judge and are not held here.
PRE_JUDGE_ACTIONS = {"actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1"}
# Job keys that run something beside every step before the judge, none set on
# guards-and-suites today: a `container:` runs each step inside an image the
# branch names, `services:` starts containers alongside the job.
PRE_JUDGE_JOB_KEYS = ("container", "services")
# What a `[` in those steps may test with, as the probe writes it. bash
# evaluates an array subscript in `-v`'s operand (`[ -v "a[$(make test)]" ]`
# runs make), and `-v` can be spelt `'-v'`, `$'\x2dv'` or `${X:--v}`, which this
# check does not expand. So each `[` argument is held instead: a plain word,
# whose leading-dash ones are these operators, or one of the variables the
# probe tests, quoted: any other could hold `-v` (`$_` is the previous
# command's last argument, which the script chooses). `test` is not on
# ALLOWED_COMMANDS; were it added, it is held alike.
TEST_OPERATORS = frozenset({"-e", "-L", "-z"})
TEST_VARIABLES = frozenset({"OPERATOR_DEPLOY_KEY"})
_TEST_WORD = re.compile(r'(?:[\w./:=!\]-]+|"\$(%s)")\Z' % "|".join(sorted(TEST_VARIABLES)))


def _scan(run: str) -> list[tuple[str, list[str]]] | None:
    """Each simple command as (the separator before it, its words): "" for the
    first, else one of && || ; newline | & ( ). One left-to-right pass as the shell
    reads them, so a quote inside a comment or an escaped one cannot pair with a
    later quote and hide the commands between. Quoted text is kept verbatim,
    quotes included, and nothing inside it is read: it never equals an unquoted
    word, so a quoted command, keyword or exit status counts as none, and
    git_refusal passes it only where it equals a quoted word a step writes.
    None for what this pass does not read: an unterminated quote, or a
    backslash outside quotes other than a line continuation."""
    segments: list[tuple[str, list[str]]] = [("", [])]
    word = ""

    def flush() -> None:
        nonlocal word
        if word:
            segments[-1][1].append(word)
        word = ""

    i = 0
    while i < len(run):
        ch = run[i]
        if ch == "\\":
            if run[i + 1:i + 2] != "\n":
                return None
            # bash removes a continuation and joins what is on either side:
            # `a\<NL>#` is the word `a#`, no comment, so the word stays open.
            i += 2
        elif ch == "'":
            end = run.find("'", i + 1)
            if end < 0:
                return None
            word += run[i:end + 1]
            i = end + 1
        elif ch == '"':
            end = i + 1
            while end < len(run) and run[end] != '"':
                end += 2 if run[end] == "\\" else 1
            if end >= len(run):
                return None
            word += run[i:end + 1]
            i = end + 1
        elif ch == "#" and not word:
            end = run.find("\n", i)
            i = len(run) if end < 0 else end
        elif ch in " \t":
            flush()
            i += 1
        elif ch == "&" and word.endswith((">", "<")):
            word += ch
            i += 1
        elif run[i:i + 2] in ("&&", "||"):
            flush()
            segments.append((run[i:i + 2], []))
            i += 2
        elif ch in "\n;|&()":
            flush()
            segments.append((ch, []))
            i += 1
        else:
            word += ch
            i += 1
    flush()
    return segments


def _segments(run: str) -> list[list[str]] | None:
    """The words of each simple command (_scan without the separators)."""
    scanned = _scan(run)
    return None if scanned is None else [words for _, words in scanned]


def _command(words: list[str]) -> list[str]:
    """A simple command's words from its command word on: the redirects and shell
    keywords before it dropped. An assignment before a command is kept as the
    command word: it can change which program the next word runs."""
    words = list(words)
    while words:
        redirect = _REDIRECT.match(words[0])
        if redirect:
            del words[:1 if redirect.group(1) else 2]
        elif words[0] in SHELL_KEYWORDS:
            del words[0]
        else:
            break
    return words


def _unquoted_redirect(word: str) -> int:
    """Where a redirect operator starts in a word as _scan keeps it, outside its
    quotes, or -1. In double quotes a backslash escapes the next character, as
    the scan reads them."""
    quote = ""
    i = 0
    while i < len(word):
        ch = word[i]
        if quote:
            if quote == '"' and ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
        elif ch in "<>":
            return i
        i += 1
    return -1


def redirect_refusal(segments: list[list[str]]) -> str | None:
    """Why a redirect in these commands writes somewhere the steps before the
    judging step do not, or None. Every redirect, wherever it stands in its
    command and however it is joined to its words, fail closed: one with no
    target is refused too."""
    for words in segments:
        n = 0
        while n < len(words):
            at = _unquoted_redirect(words[n])
            if at < 0:
                n += 1
                continue
            op = _REDIRECT_OP.match(words[n], at)
            assert op, words[n]
            target = words[n][op.end():]
            if not target:
                n += 1
                target = words[n] if n < len(words) else ""
            if op.group(0).endswith("&"):
                if not _FD.match(target):
                    return f"a descriptor dup to something other than a descriptor: {op.group(0)}{target!r}"
            elif op.group(0) not in (">", ">>", "<") or target not in REDIRECT_TARGETS:
                return f"a redirect to a target not on the allow-list: {op.group(0)} {target!r}"
            n += 1
    return None


def git_refusal(args: list[str]) -> str | None:
    """Why git with these words after `git` is not a command the steps before the
    judging step run, or None. Redirects are dropped wherever they stand: they
    route git's output and are not its arguments."""
    words: list[str] = []
    i = 0
    while i < len(args):
        redirect = _REDIRECT.match(args[i])
        if redirect:
            i += 1 if redirect.group(1) else 2
        else:
            words.append(args[i])
            i += 1
    sub, rest = (words[0], words[1:]) if words else ("", [])
    if sub == "fetch":
        n = 0
        while n < len(rest) and rest[n] in GIT_FETCH_OPTIONS:
            n += 1
        refspecs = rest[n + 1:]
        if rest[n:n + 1] != [GIT_REMOTE] or not refspecs or any(r not in GIT_FETCH_REFSPECS for r in refspecs):
            return f"a git fetch other than the timestamp proofs' from origin: {' '.join(rest)!r}"
        return None
    if sub == "cat-file":
        if len(rest) != 2 or rest[0] != "-e" or not _GIT_MAIN_OBJECT.match(rest[1]):
            return f"a git cat-file other than -e of a path in origin/main: {' '.join(rest)!r}"
        return None
    return f"a git subcommand or option not on the allow-list: {sub!r}"


def is_checkout(step: dict) -> bool:
    return str(step.get("uses", "")).startswith("actions/checkout@")


def operator_checkout(step: dict) -> bool:
    return is_checkout(step) and (step.get("with") or {}).get("path") == CHECKOUT_PATH


def branch_code(step: dict) -> str | None:
    """Why this step runs the branch's own code, or changes what git and bash
    run, or None."""
    env = step.get("env")
    if env is not None:
        if not isinstance(env, dict):
            return f"a step env: that is not a mapping: {env!r}"
        for key, value in env.items():
            if key not in PRE_JUDGE_ENV or value != PRE_JUDGE_ENV[key]:
                return f"a step env: entry not on the allow-list: {key}={value!r}"
    if "working-directory" in step:
        return f"a step working-directory: {step['working-directory']!r}"
    if "uses" in step:
        uses = str(step["uses"])
        if uses.startswith("./"):
            return f"local action {uses}"
        name, at, ref = uses.partition("@")
        if not at or name not in PRE_JUDGE_ACTIONS:
            return f"an action not on the allow-list ({sorted(PRE_JUDGE_ACTIONS)}) by name and commit: {uses!r}"
        if PRE_JUDGE_ACTIONS[name] != ref:
            return (f"{name} pinned to {ref!r}, not the commit this check holds ({PRE_JUDGE_ACTIONS[name]}): "
                    "a bump moves PRE_JUDGE_ACTIONS with ci.yml")
    run = step.get("run")
    if not isinstance(run, str):
        return None
    if step.get("shell") not in (None, "bash", "sh"):
        return f"a run: in shell {step['shell']!r}, not read as a shell script"
    # The runner substitutes a ${{ }} expression into the script text before bash
    # reads it, so a PR title or branch name it names would become shell code.
    if "${{" in run:
        return "a ${{ }} expression in the script text, substituted before the shell reads it"
    found = _SUBSTITUTION.search(run)
    if found:
        return f"a command substitution or here-document: {found.group(0)!r}"
    segments = _segments(run)
    if segments is None:
        return "a script this check cannot read: an unterminated quote or a backslash escape"
    for cmd in map(_command, segments):
        if not cmd:
            continue
        if cmd[0] not in ALLOWED_COMMANDS:
            return f"a command not on the allow-list: {cmd[0]!r}"
        if cmd[0] == "git":
            why = git_refusal(cmd[1:])
            if why:
                return why
        if cmd[0] in ("[", "test"):
            for word in cmd[1:]:
                if not _TEST_WORD.match(word) or (word.startswith("-") and word not in TEST_OPERATORS):
                    return (f"a test argument other than a plain word, an operator of {sorted(TEST_OPERATORS)} "
                            f"or one of the probe's quoted variables {sorted(TEST_VARIABLES)}: {word!r}")
    why = redirect_refusal(segments)
    if why:
        return why
    found = _PATH.search(run)
    if found:
        return f"a repository path: {found.group(0).strip()!r}"
    return None


_STATUS = re.compile(r"[0-9]+\Z")
# Separators after which a command runs whenever the one before it ran: a
# newline, `;`, or none at the script's start. After `&&` or `||` it is
# conditional; after `|` or `&`, or between `(` and `)`, it is a pipeline's, a
# background job's or a subshell's, whose exit ends no more than that.
_PLAIN_SEPARATORS = frozenset({"", ";", "\n"})
# What the probe runs before its refusal's exit, and no more: any other command
# could change what that exit does (`enable -n exit`, an alias or a function
# named exit, `trap 'exit 0' EXIT`), and those cannot all be listed. A command
# added there is judged by widening this set.
REFUSAL_PREAMBLE = frozenset({"echo"})


def _refusing_exit(cmd: list[str]) -> bool:
    """`exit N` with N in 1..255. A bare exit leaves with the last command's
    status, which may be 0, and bash keeps a status's low eight bits, so
    `exit 256` is 0."""
    return (cmd[:1] == ["exit"] and len(cmd) == 2 and bool(_STATUS.match(cmd[1]))
            and 1 <= int(cmd[1]) <= 255)


def refuses_existing_checkout(step: dict) -> bool:
    """An unconditional run: whose script starts, after echo commands only, with
    `if [ -e P ] || [ -L P ]; then` (P the checkout path, the two tests in
    either order) and whose then-part runs echo commands only up to an
    `exit N`, N in 1..255. Every command up to that exit stands after a newline
    or `;`, and the exit before neither `|` nor `&`. Held as a shape and fail
    closed, so nothing can widen or negate the test, guard the `if`, or make the
    exit conditional (`&&`, `||`), a subshell's or pipeline's, nested, or
    preceded by another exit. Read as commands (_scan), so an exit in a comment
    or in quoted or echoed text is no refusal."""
    run = step.get("run")
    # continue-on-error, an expression included, lets the refusal's exit leave
    # the step failed and the job running: no refusal then. Its presence at all
    # is refused, fail closed, as `if:` is.
    if not isinstance(run, str) or "if" in step or "continue-on-error" in step:
        return False
    scanned = _scan(run)
    if scanned is None:
        return False
    # Each command with every separator since the one before it: the shell reads
    # on past a newline after `&&`, `||` or `|`, so `true &&` then `exit 1` on
    # the next line is still conditional, and the empty command between must not
    # hide that. The last entry, with no words, carries the separators after the
    # last command.
    commands: list[tuple[list[str], list[str]]] = []
    pending: list[str] = []
    for sep, words in scanned:
        pending.append(sep)
        if words:
            commands.append((pending, words))
            pending = []
    commands.append((pending, []))

    k = 0
    while True:
        before, words = commands[k]
        if not words or not set(before) <= _PLAIN_SEPARATORS:
            return False
        if words[0] == "if":
            break
        if words[0] not in REFUSAL_PREAMBLE:
            return False
        k += 1
    if k + 3 > len(commands):
        return False
    test, (join, other), (then_before, then_words) = commands[k][1], commands[k + 1], commands[k + 2]
    if not (len(test) == 5 and test[:2] == ["if", "["] and test[3:] == [CHECKOUT_PATH, "]"]
            and join == ["||"] and len(other) == 4 and other[:1] == ["["] and other[2:] == [CHECKOUT_PATH, "]"]
            and {test[2], other[1]} == {"-e", "-L"}
            and set(then_before) <= _PLAIN_SEPARATORS and then_words[:1] == ["then"]):
        return False
    body = commands[k + 3:]
    if then_words[1:]:
        body.insert(0, (then_before, then_words[1:]))
    # Up to the first exit only, and an exit past the test's own `fi` never: the
    # probe fails later for other reasons (its empty deploy key), and an exit
    # there must not stand in for this refusal's. `fi`, `else` and every other
    # reserved word is no preamble command, so it ends the search.
    for n, (before, words) in enumerate(body):
        if not words or not set(before) <= _PLAIN_SEPARATORS:
            return False
        if words[0] == "exit":
            return _refusing_exit(words) and not {"|", "&", "(", ")"} & set(body[n + 1][0])
        if words[0] not in REFUSAL_PREAMBLE:
            return False
    return False


def violations(doc: dict) -> list[str]:
    steps = (doc.get("jobs", {}).get(JOB) or {}).get("steps")
    if not isinstance(steps, list):
        return [f"job {JOB} has no steps"]
    checkouts = [i for i, s in enumerate(steps) if operator_checkout(s)]
    judges = [i for i, s in enumerate(steps) if str(s.get("name", "")).startswith(AUTHORITY_NAME)]
    if len(checkouts) != 1 or len(judges) != 1:
        return [f"expected one operator checkout and one judging step, found {len(checkouts)} and {len(judges)}"]
    co, judge = checkouts[0], judges[0]
    found = []
    if judge < co:
        found.append("(b) the judging step comes before the operator checkout")
    else:
        for i in range(co + 1, judge):
            found.append(f"(b) step {i} ({steps[i].get('name', steps[i].get('uses', '?'))!r}) lies between the operator checkout and the judging step")
    for i in range(min(judge, len(steps))):
        why = branch_code(steps[i])
        if why:
            found.append(f"(a) step {i} ({steps[i].get('name', steps[i].get('uses', '?'))!r}) before the judging step runs the branch's code: {why}")
    if judge < co:
        found.append("(a) the judging step is not after the checkout, so the order cannot be judged")
    job = doc["jobs"][JOB]
    for where, holder in ((f"job {JOB}", job), ("the workflow", doc)):
        for key in PRE_JUDGE_INHERITED:
            if key in holder:
                found.append(f"(a) {where} sets {key}:, which reaches every step before the judging step: {holder[key]!r}")
    for key in PRE_JUDGE_JOB_KEYS:
        if key in job:
            found.append(f"(a) job {JOB} sets {key}:, which runs beside every step before the judging step: {job[key]!r}")
    if not any(refuses_existing_checkout(s) for s in steps[:co]):
        found.append(f"(c) no unconditional step before the checkout refuses an existing {CHECKOUT_PATH}")
    # A job that continues on error passes whatever the refusal's exit says.
    if "continue-on-error" in job:
        found.append(f"(c) job {JOB} sets continue-on-error:, so the refusal's exit fails nothing: {job['continue-on-error']!r}")
    return found


GOOD_TEXT = r"""
jobs:
  guards-and-suites:
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with: {fetch-depth: 0}
      - name: the timestamp proofs
        run: git fetch --no-tags origin '+refs/notes/fabric-ots:refs/notes/fabric-ots' || echo none
      - name: the operator's main
        id: operator
        env:
          OPERATOR_DEPLOY_KEY: ${{ secrets.OPERATOR_DEPLOY_KEY }}
        run: |
          if [ -e .operator-main ] || [ -L .operator-main ]; then
            echo "::error::stale .operator-main"
            exit 1
          fi
          if git cat-file -e origin/main:operator 2>/dev/null; then
            exit 0
          fi
          if [ -z "$OPERATOR_DEPLOY_KEY" ]; then
            echo "::error::no deploy key"
            exit 1
          fi
          echo needed=true >> "$GITHUB_OUTPUT"
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with: {repository: x/y, path: .operator-main}
      - name: the branch's authority and signatures, judged by main's own guards and data
        run: /usr/bin/python3 -I "$base/tools/fabric/guards/ban_unsigned_commits.py"
      - name: no copy outlives
        if: always()
        run: rm -rf "$RUNNER_TEMP/operator-main"
      - name: pin
        run: sudo /usr/bin/python3 tools/fabric/python_pin.py install
"""
GOOD = load_yaml(GOOD_TEXT)


def mutate(fn):
    doc = copy.deepcopy(GOOD)
    fn(doc["jobs"][JOB]["steps"])
    return doc


def mutate_doc(fn):
    doc = copy.deepcopy(GOOD)
    fn(doc)
    return doc


def judge_below_pin(steps):
    steps.append(steps.pop(4))  # signing step moved below the pin step


def judge_below_pin_swap(steps):
    steps[4], steps[6] = steps[6], steps[4]


def step_between(steps):
    steps.insert(4, {"name": "inserted", "run": "echo hi"})


def no_refusal(steps):
    steps[2]["run"] = steps[2]["run"].replace("[ -e .operator-main ] || [ -L .operator-main ]", "false")


def refusal_without_exit(steps):
    # Only the refusal's own exit: the deploy-key exit 1 later in the probe stays.
    steps[2]["run"] = steps[2]["run"].replace("exit 1", "true", 1)


def pip_before(steps):
    steps.insert(1, {"name": "deps", "run": "python3 -m pip install -r requirements.txt"})


def refusal_after_early_exit(steps):
    run = steps[2]["run"]
    head, tail = run.split("if git cat-file", 1)
    steps[2]["run"] = "if git cat-file" + tail + "\n" + head


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(("ok   " if good else "FAIL ") + label + (f"\n     {detail}" if detail and not good else ""))
        fails += not good

    # Positive control first: the rules accept a workflow of the right shape.
    base = violations(GOOD)
    # GOOD's trailing `pin` step is after the judge and may run branch code.
    check("control: the right shape has no violation", base == [], "; ".join(base))

    def fails_with(label: str, doc: dict, tag: str) -> None:
        got = violations(doc)
        check(label, any(v.startswith(tag) for v in got), "; ".join(got) or "no violation")

    fails_with("mutation: the signing step moved below the python pin step -> (a)",
               mutate(judge_below_pin_swap), "(a)")
    fails_with("mutation: the signing step moved to the end -> (a)/(b)",
               mutate(judge_below_pin), "(")
    fails_with("mutation: a step inserted between checkout and the judging step -> (b)",
               mutate(step_between), "(b)")
    fails_with("mutation: the .operator-main refusal removed -> (c)",
               mutate(no_refusal), "(c)")
    fails_with("mutation: the refusal's own exit 1 removed, a later exit 1 kept -> (c)",
               mutate(refusal_without_exit), "(c)")
    fails_with("mutation: a pip install before the judging step -> (a)", mutate(pip_before), "(a)")
    for label, text in (("commented out", "# exit 1"), ("only echoed", 'echo "would exit 1"'),
                        ("in a warning", 'echo "::warning::.operator-main found; exit 1 skipped"')):
        def disarmed(steps, text=text):
            steps[2]["run"] = steps[2]["run"].replace("exit 1", text, 1)
        fails_with(f"mutation: the refusal's exit 1 {label} -> (c)", mutate(disarmed), "(c)")
    fails_with("mutation: the refusal placed after the probe's early exit 0 -> (c)",
               mutate(refusal_after_early_exit), "(c)")

    def conditional(steps):
        steps[2]["if"] = "github.event_name == 'push'"
    fails_with("mutation: the refusal made conditional -> (c)", mutate(conditional), "(c)")

    # Each guard below is an echo, the one command REFUSAL_PREAMBLE admits, so
    # only the separator checks can refuse these: a `[` or `true` in front would
    # already fail as a command off the preamble list and prove nothing about them.
    for label, text in (("after &&", "echo x && exit 1"), ("after ||", "echo x || exit 1"),
                        ("after && and a newline", "echo x &&\n    exit 1"),
                        ("in a nested if", 'if [ -n "$STRICT" ]; then exit 1; fi'),
                        ("in a subshell", "( exit 1 )"), ("piped", "exit 1 | cat"),
                        ("in the else", "echo x\n  else\n    exit 1"),
                        ("of status 256, which is 0", "exit 256"), ("of status 0", "exit 0"),
                        ("after an exit 0", "exit 0\n    exit 1"),
                        ("after a command off the preamble list", "true\n    exit 1"),
                        ("in a group", "{ exit 1; }"), ("in the background", "exit 1 &")):
        def guarded(steps, text=text):
            steps[2]["run"] = steps[2]["run"].replace("exit 1", text, 1)
        fails_with(f"mutation: the refusal's exit {label} -> (c)", mutate(guarded), "(c)")

    the_test = "if [ -e .operator-main ] || [ -L .operator-main ]"
    for label, old, new in (
            ("widened by && on another test", "[ -L .operator-main ]; then",
             '[ -L .operator-main ] && [ -n "$STRICT" ]; then'),
            ("joined by && instead of ||", "] || [ -L", "] && [ -L"),
            ("negated", "if [ -e", "if ! [ -e"),
            # echo, not a test, so the separator check before the `if` is what refuses it.
            ("guarded by || before its if", the_test, "echo x || " + the_test),
            ("inside an outer if", the_test, 'if [ -n "$STRICT" ]; then\n' + the_test),
            ("after `enable -n exit`", the_test, "enable -n exit\n" + the_test),
            ("after an EXIT trap of status 0", the_test, "trap 'exit 0' EXIT\n" + the_test)):
        def reshaped(steps, old=old, new=new):
            assert old in steps[2]["run"], old
            steps[2]["run"] = steps[2]["run"].replace(old, new, 1)
            if new.startswith("if [ -n"):
                steps[2]["run"] += "fi\n"
        fails_with(f"mutation: the refusal's test {label} -> (c)", mutate(reshaped), "(c)")

    def status_255(steps):
        steps[2]["run"] = steps[2]["run"].replace("exit 1", "exit 255", 1)
    check("control: the refusal's exit 255 is a refusal", violations(mutate(status_255)) == [])

    def job_env(doc):
        doc["jobs"][JOB]["env"] = {"GIT_CONFIG_COUNT": "1"}
    fails_with("mutation: a job-level env GIT_CONFIG_COUNT -> (a)", mutate_doc(job_env), "(a)")

    def workflow_shell(doc):
        doc["defaults"] = {"run": {"shell": "python {0}"}}
    fails_with("mutation: a workflow defaults.run.shell -> (a)", mutate_doc(workflow_shell), "(a)")

    def job_working_directory(doc):
        doc["jobs"][JOB]["defaults"] = {"run": {"working-directory": "tools"}}
    fails_with("mutation: a job defaults.run.working-directory -> (a)", mutate_doc(job_working_directory), "(a)")

    def workflow_env(doc):
        doc["env"] = {"BASH_ENV": "tools/x.sh"}
    fails_with("mutation: a workflow-level env BASH_ENV -> (a)", mutate_doc(workflow_env), "(a)")

    def step_env(steps):
        steps[1]["env"] = {"GIT_SSH_COMMAND": "sh tools/x.sh"}
    fails_with("mutation: a step env GIT_SSH_COMMAND before the judge -> (a)", mutate(step_env), "(a)")

    def only_e(steps):
        steps[2]["run"] = steps[2]["run"].replace(" || [ -L .operator-main ]", "")
    fails_with("mutation: the refusal tests -e alone, not a dangling symlink -> (c)", mutate(only_e), "(c)")

    def step_continue(steps):
        steps[2]["continue-on-error"] = True
    fails_with("mutation: continue-on-error on the refusing step -> (c)", mutate(step_continue), "(c)")

    def job_continue(doc):
        doc["jobs"][JOB]["continue-on-error"] = True
    fails_with("mutation: continue-on-error on the job -> (c)", mutate_doc(job_continue), "(c)")

    def job_container(doc):
        doc["jobs"][JOB]["container"] = "ghcr.io/x/y:latest"
    fails_with("mutation: a job container: -> (a)", mutate_doc(job_container), "(a)")

    def job_services(doc):
        doc["jobs"][JOB]["services"] = {"db": {"image": "x/y"}}
    fails_with("mutation: job services: -> (a)", mutate_doc(job_services), "(a)")

    # The loader against PyYAML, where PyYAML is installed: only the keys the rules
    # read, since PyYAML also reads `on:` as True and the rest is not ours to judge.
    try:
        import yaml
    except ImportError:
        print("skip loader agrees with PyYAML (skipped: PyYAML absent)")
    else:
        def read(doc: dict) -> list:
            job = doc["jobs"][JOB]
            keys = ("name", "uses", "run", "if", "with", "env", "shell", "working-directory", "continue-on-error")
            job_keys = PRE_JUDGE_INHERITED + PRE_JUDGE_JOB_KEYS + ("continue-on-error",)
            inherited = [{k: h[k] for k in job_keys if k in h} for h in (doc, job)]
            return inherited + [{k: s[k] for k in keys if k in s} for s in job["steps"]]
        with open(CI, encoding="utf-8") as f:
            ci_text = f.read()
        for label, text in (("the good document", GOOD_TEXT), ("ci.yml", ci_text)):
            check(f"loader agrees with PyYAML on {label}",
                  read(load_yaml(text)) == read(yaml.safe_load(text)))

    # The detector's own cases: each class of branch code, and what is not.
    for label, step in (
            ("python3 on tools/", {"run": "python3 tools/x.py"}),
            ("python3 on tests/", {"run": "/usr/bin/python3 -I tests/run.py"}),
            ("pip install", {"run": "pip install foo"}),
            ("sudo python_pin.py", {"run": "sudo /usr/bin/python3 tools/fabric/python_pin.py install"}),
            ("a sourced script", {"run": "source ./env.sh"}),
            ("a local action", {"uses": "./.github/actions/x"}),
            ("python3 -m on a package of the tree", {"run": "python3 -m tests.run"}),
            ("a cd into the tree, then a script", {"run": "cd tools && python3 x.py"}),
            ("make", {"run": "make test"}),
            ("npm ci", {"run": "npm ci"}),
            ("pytest", {"run": "pytest"}),
            ("python3 setup.py", {"run": "python3 setup.py"}),
            ("a command after a keyword", {"run": "if [ -e x ]; then ./x; fi"}),
            ("a command after an assignment", {"run": "FOO=1 node -e 1"}),
            ("a command substitution in an echo", {"run": 'echo "$(python3 x.py)"'}),
            ("a variable as the command", {"run": '$tool --version'}),
            ("a python shell", {"run": "print(1)", "shell": "python"}),
            ("a command after a comment's apostrophe", {"run": "# it's fine\nmake test\necho 'done'"}),
            ("a command between escaped quotes", {"run": "echo it\\'s; make test; echo \\'x"}),
            ("a PATH assignment before git", {"run": "PATH=tools:$PATH git fetch"}),
            ("a git alias that runs a program", {"run": "git -c alias.t='!make test' t"}),
            ("git -c core.fsmonitor", {"run": "git -c core.fsmonitor=x status"}),
            ("git -c core.sshCommand", {"run": "git -c core.sshCommand='sh x.sh' fetch origin"}),
            ("git --exec-path", {"run": "git --exec-path=bin frob"}),
            ("git -C into the tree", {"run": "git -C tools log"}),
            ("git config", {"run": "git config core.hooksPath x"}),
            ("a git subcommand not on the list", {"run": "git status"}),
            ("git fetch --upload-pack through the shell", {"run": "git fetch --upload-pack='make test' ."}),
            ("git fetch --upload-pack of a program", {"run": "git fetch --upload-pack=make ."}),
            ("git fetch of a directory as the remote", {"run": "git fetch tools"}),
            ("git fetch of a ./ path as the remote", {"run": "git fetch ./tools"}),
            ("git fetch of the branch into origin/main",
             {"run": "git fetch origin '+refs/pull/860/head:refs/remotes/origin/main'"}),
            ("git fetch into a local branch", {"run": "git fetch origin main:main"}),
            ("git fetch of no refspec", {"run": "git fetch --no-tags origin"}),
            ("git fetch of a second refspec beside the notes",
             {"run": "git fetch origin +refs/notes/fabric-ots:refs/notes/fabric-ots main:main"}),
            ("git fetch of the notes ref quoted otherwise",
             {"run": 'git fetch --no-tags origin "+refs/notes/fabric-ots:refs/notes/fabric-ots"'}),
            ("git fetch with an option after the remote",
             {"run": "git fetch origin --upload-pack=make +refs/notes/fabric-ots:refs/notes/fabric-ots"}),
            ("git cat-file of another revision", {"run": "git cat-file -e HEAD:operator"}),
            ("git cat-file -p", {"run": "git cat-file -p origin/main:operator"}),
            ("git cat-file of a quoted object", {"run": "git cat-file -e 'origin/main:operator'"}),
            ("a step env BASH_ENV", {"run": "echo hi", "env": {"BASH_ENV": "tools/x.sh"}}),
            ("a step env GIT_SSH_COMMAND",
             {"run": "git fetch --no-tags origin +refs/notes/fabric-ots:refs/notes/fabric-ots",
              "env": {"GIT_SSH_COMMAND": "sh tools/x.sh"}}),
            ("a step env of the deploy key's name with another value",
             {"run": "echo hi", "env": {"OPERATOR_DEPLOY_KEY": "x"}}),
            ("a step env that is an expression", {"run": "echo hi", "env": "${{ fromJSON(vars.E) }}"}),
            ("a step env on an action", {"uses": "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", "env": {"LD_PRELOAD": "x.so"}}),
            ("a step working-directory", {"run": "echo hi", "working-directory": "tools"}),
            ("a redirect into .git/config", {"run": "echo x >> .git/config"}),
            ("a redirect into a git hook", {"run": "echo x > .git/hooks/post-checkout"}),
            ("a redirect joined to its word", {"run": "echo x>.git/hooks/post-checkout"}),
            ("a redirect into the tree", {"run": "echo x > tools/x.py"}),
            ("a redirect to a relative file", {"run": "echo x > x.py"}),
            ("a redirect to an absolute file", {"run": "echo x > /tmp/x"}),
            ("a redirect to $GITHUB_ENV", {"run": 'echo X=1 >> "$GITHUB_ENV"'}),
            ("a redirect to $GITHUB_OUTPUT unquoted", {"run": "echo x=1 >> $GITHUB_OUTPUT"}),
            ("an &> redirect", {"run": "echo x &>.git/config"}),
            ("a >| redirect", {"run": "echo x >| .git/config"}),
            ("a descriptor dup to a file", {"run": "echo x >&.git/config"}),
            ("a redirect with no target", {"run": "echo x >"}),
            ("a redirect after /dev/null in one word", {"run": "echo x >/dev/null>.git/config"}),
            ("a redirect before the command", {"run": ">.git/config echo x"}),
            ("a command after a continuation and a #", {"run": "echo a\\\n#; make test"}),
            ("[ -v on an array subscript", {"run": '[ -v "a[$x]" ]'}),
            ("[ -v quoted", {"run": "[ '-v' a ]"}),
            ("[ -v ANSI-C quoted", {"run": "[ $'\\x2dv' a ]"}),
            ("[ with an operator from a default", {"run": "[ ${X:--v} a ]"}),
            # Operands the word check admits, so only the operator check can refuse these (F10).
            ("[ -v on a plain word", {"run": "[ -v x ]"}),
            ("[ -v on the probe's variable", {"run": '[ -v "$OPERATOR_DEPLOY_KEY" ]'}),
            # $_ is the script's own choice and can be -v; the variable list refuses these (F11),
            # the first one the operator check as well.
            ("[ -v reached through $_", {"run": "echo 'a[$'\"(echo RAN >&2)]\"; [ -v \"$_\" ]"}),
            ("[ with $_ standing for an operator", {"run": 'echo x -v; [ "$_" "$V" ]'}),
            ("[ with a variable the probe does not test", {"run": '[ -z "$V" ]'}),
            # Actions, held by name and commit; then a ${{ }} in the script text.
            ("the checkout action at another commit", {"uses": "actions/checkout@" + "0" * 40}),
            ("a ${{ }} expression in the script", {"run": 'echo "${{ github.event.pull_request.title }}"'}),
            ("a ${{ }} expression unquoted", {"run": "echo ${{ github.head_ref }}"}),
            ("a docker:// action", {"uses": "docker://alpine:3"}),
            ("an action not on the list", {"uses": "actions/setup-node@949feb2413d6458794dcd2491c4babbbce0c15c1"}),
            ("the checkout action by tag", {"uses": "actions/checkout@v4"}),
            ("a path inside the checkout action", {"uses": "actions/checkout/x@3d3c42e5aac5ba805825da76410c181273ba90b1"}),
            ("an action with no ref", {"uses": "actions/checkout"})):
        check(f"branch_code sees {label}", branch_code(step) is not None)
    for label, text in (("a backtick as \\x60", 'run: "echo \\x60make test\\x60"\n'),
                        ("a brace as \\x7b", 'run: "echo $\\x7b{ github.head_ref }}"\n'),
                        ("an escape in a flow collection", 'k: {a: "\\x60"}\n'),
                        ("an escape after a scalar the flow reader cannot parse", 'k: {b: \'it\'\'s\', a: "\\x60"}\n'),
                        ("an escape after an escaped backslash", 'k: {a: "x\\\\", b: "\\x60"}\n')):
        try:
            load_yaml(text)
            refused = False
        except UnreadableEscape:
            refused = True
        check(f"the loader refuses {label} rather than misread it", refused)
    # The escapes it does decode, as YAML does: a wrong decoding would hand the rules other text.
    check("the loader decodes \\\\, \\\", \\t and \\n as YAML does",
          load_yaml('k: "a\\\\b\\"c\\td\\ne"\n') == {"k": 'a\\b"c\td\ne'})
    for label, step in (
            ("git fetch", {"run": "git fetch --no-tags origin '+refs/notes/fabric-ots:refs/notes/fabric-ots'"}),
            ("git cat-file on a main object", {"run": "git cat-file -e origin/main:policies/authority.json"}),
            ("git archive of main's tools", {"run": "git cat-file -e origin/main:tools/fabric"}),
            ("the checkout action pinned to a commit", {"uses": "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"}),
            ("a separator inside quoted text", {"run": 'if [ -e x ]; then echo "a; python3 x.py | sh"; exit 1; fi'}),
            ("a redirect to $GITHUB_OUTPUT", {"run": 'echo "needed=true" >> "$GITHUB_OUTPUT"'}),
            ("an || after a git fetch",
             {"run": "git fetch origin +refs/notes/fabric-ots:refs/notes/fabric-ots 2>/dev/null || echo none"}),
            ("an apostrophe in a comment",
             {"run": "# the operator's main\ngit fetch origin +refs/notes/fabric-ots:refs/notes/fabric-ots"}),
            ("git cat-file with its redirect",
             {"run": "git cat-file -e origin/main:policies/authority.json 2>/dev/null"}),
            ("a descriptor dup", {"run": "echo x 2>&1"}),
            ("the deploy key's env", {"run": "echo hi", "env": dict(PRE_JUDGE_ENV)})):
        check(f"branch_code passes {label}", branch_code(step) is None)

    path = sys.argv[1] if len(sys.argv) > 1 else CI
    with open(path, encoding="utf-8") as f:
        real = load_yaml(f.read())
    got = violations(real)
    check(f"{os.path.relpath(path, ROOT) if path.startswith(ROOT) else path}: the operator steps are in order",
          got == [], "\n     ".join(got))

    print("all passed" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
