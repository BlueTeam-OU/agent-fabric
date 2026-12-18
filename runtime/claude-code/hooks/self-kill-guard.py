#!/usr/bin/env python3
"""runtime/claude-code/hooks/self-kill-guard.py: a PreToolUse hook on Bash.

Refuses a command that kills processes chosen by a pattern
(`pkill -f PAT`, `pgrep -f PAT | xargs kill`, `kill $(pgrep -f PAT)`,
`killall -r PAT`) when PAT selects any process of the session's own tree:
its session process (session_proc's nearest session above this hook),
the bash the harness will run this very command in, and every process it has
started — the harness's background tasks, its inbox watch, its servers —
and the harness processes above it (2.1.322's bg-pty-host and daemon,
harness_ancestors). And it refuses any kill whose target is a gzcoord-inbox process, by
pattern or by pid.

WHY. A session's claude process carries its opening prompt in argv, and the
prompt named the inbox watch's command. So `pgrep -f 'gzcoord-inbox
--follow' | xargs kill`, meant to clear a stale watcher, killed the session
that ran it: architect-cto-01, twice, on 2026-09-29; fabric-coordinator
earlier with a `pkill -f` pattern. Advice did not stop it; this does. The
launcher's prompt no longer names the command — and the kill still froze
sessions (python-dev-03 and the owner, 2026-10-13): every Bash call runs as
`bash -c '… eval '<the whole command>' …'`, so a pattern the command
spells matches the shell running it (pkill spares only itself), the call
never returns, and the session hangs; or it matches the harness's tracked
inbox watch. Neither is the claude process, so a guard of claude alone let
it through. An inbox watch never needs killing: it ends by itself at its
next delivery or its deadline, and gzcoord-inbox itself refuses a second one.

THE SHELL. At PreToolUse the shell that will run the command does not exist
yet, so it is modelled: its command line as Claude Code writes it (seen
2026-10-13), the session's SessionStart env files inside it (the fabric's
export and sealing unset), the raw command beside it, generous on purpose;
its name bash.

TWO LAYERS. First a reading of the command: every argument of a pgrep or
pkill with -f, and killall -r's regexes, is matched against each process
of the tree's command line (or name, without -f), the modelled shell's,
and a model of an inbox watch's — generous on purpose, since a false deny
costs a rephrase. Then the ground truth: the same question put to pgrep
itself, list-only (pkill without its signals, killall as pgrep -x), against
the real processes and a stand-in carrying the modelled shell's command
line, and a deny when it names one of the tree, the stand-in or an inbox
watch. By pid it over-reports instead of reading bash's argument order:
in a command holding the word kill anywhere, every integer-looking token
is a candidate, refused when it is claude, of the tree, or an inbox watch
by its /proc command line — outside a quoted here-document's body in an
input of data readers alone (drop_data_heredoc_bodies, _drop_bodies); a negative `kill` operand
(-1, a group) is refused outright; an operand held in a variable or a substitution is refused too.

A command word whose expansions hide its name (`k"$p"i"$q"ll`) is kill when its letters spell it in order and bash,
its expansions empty or split, can reach kill, pkill or killall from it (command_names, _reaches_kill_tool): the
spelling alone took a kept here-document's prose for kill and held a session five hours (j1103).
A body a command stores in a file (a redirection, tee, or a here-document opened by anything but a data reader) is
kept judged when anywhere in the rest of that command there is a runner word (a shell, an interpreter, `source`,
`eval`; an argument counts: `grep bash notes.txt`), or a `/` word in a segment that is neither a data reader's nor one
that receives a here-document's body (`./k.sh`, `flock /tmp/l ./k.sh`, on a later line or after `&&` on the opening
line); or, as the command word or any word behind a known prefix (PREFIXES) or a wrapper that runs its argument
(RUN_WRAPPERS: `ionice -c3 "$f"`, `chrt -f 1 k`), `.` (`exec` as the command word only), a word it cannot read, or a
mention of the written file's name (`k` run from PATH). The decision is the command's whole, never one segment's
(_runs_what_it_writes). The cost, accepted: a command that writes a file from a here-document and also holds one of
these (`python3 t.py`, `grep bash notes.txt`, `echo hi | python3`, `ls /tmp`, `mkdir -p /tmp/x`, `cd /repo && git
commit -F - <<'EOF'`, `cat > cat`) is denied though it never runs the file, a rephrase. A write beside commands that
are none of these (`chmod +x k.sh && cat k.sh`, `find . -name k.sh | grep k`, `ionice -c3 cargo build`) stays allowed
with its body dropped. The file under another name is followed only when the opening line gives it and the command word
or a prefix runs it (`cat > k.sh <<'X' && cp k.sh k && nohup k`); given on a later line, or run behind a run-wrapper
(`ionice -c3 k`), it is not. Nor are a program that runs a file and is no runner (`awk -f`), and an unreadable word or
the bare written name behind a wrapper not in RUN_WRAPPERS (`mywrap k`).

WHAT IT CANNOT READ IS REFUSED, NEVER ASKED (the owner's decision, 2026-12-18, j1547): a pattern or pid held in a
variable or a substitution, killall -g, an expansion the hook does not evaluate. Since round 4 of #242 these were
"neither a pass nor a deny" and asked; but sessions run unattended, an ask waits for a human who is not there
(rust-ui-dev-01 sat 34 h), and a deny costs the agent one rephrase, which each reason spells out (the pid echoed
first, then killed by its literal number). The argument the layers above make for a false deny holds for these too.
Those refusals judge only what bash would run as a kill: kill, pkill or killall as a command word of shell text, or
in a string a shell runs (trap's action, `su -c`, `sg`, a `bash -c` payload), or behind a program that runs its
operands after bash expands them (`find -exec`, `busybox`, any program that is no data reader:
_kills_as_command), its unevaluated expansion in that command's own words; an interpreter's here-document program (`python3 - <<'X'`, also
behind a prefix the guard reads surely: `timeout 60 python3 - <<'X'`) is its language, not bash's, to them
(drop_interpreter_bodies), while the denies above still read it. Prose that said kill beside a brace or a `$` stopped
sessions on the old ask (j1547 for 34 h; j1198, j1253, j1538, j1552); as a deny it would refuse a command that kills
nothing, with no kill to rephrase.

SCOPE. This guard stops a session killing its own tree by accident or by a straightforward command. A session that
deliberately hides the kill (text read from elsewhere at run time, built from pieces, a renamed copy) is not stopped by
any static reading of bash, and is out of scope. A pattern handed to pgrep, pkill or killall by xargs is neither: it is
often literal in the command (`echo -f claude-fable | xargs pkill`, a here-document or here-string into `xargs pkill
-f`), and modelling what xargs reads (its splitting, -I, -d, -0, -a, -E) is the exact reading this guard gave up for
pgrep's own options. Such a tool is denied by its shape, whatever feeds it (XARGS_MARK; j1055); `| xargs kill`, which
takes pids, is judged by pid as before. What is not static is the second layer's pgrep ground truth against
the live tree, where it applies.

Seven review rounds on #69 and #70 each found a spelling a
re-implementation of procps's rules misread; procps does not misread
itself. The second layer only adds denials.

Output: a decision on stdout — deny when either layer says the tree or a
watch is selected, and when what a kill would select cannot be read (a
pattern or pid in a variable or a command substitution, killall -g, an
unevaluated expansion) — or nothing; never an ask. Exit 0 always: input it
cannot read is passed, never blocked.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shlex
import signal
import subprocess
import time
import warnings
import sys

PREFIXES = {"timeout", "sudo", "env", "nohup", "nice", "xargs", "exec", "command", "builtin", "setsid", "stdbuf"}
KILL_TOOLS = {"pgrep", "pkill", "killall", "kill"}
# Words that open or continue a compound command before the command itself.
COMPOUND = {"{", "}", "!", "if", "then", "elif", "else", "while", "until", "do", "time", "coproc"}
# What a lifted $( … ), ` … ` or <( … ) leaves in its place: no real pattern
# contains it, so a pattern that does was built from a substitution.
SUBST = "__SELF_KILL_GUARD_SUBST__"
# A candidate judged against the process NAME rather than the command line.
NAME_PREFIX = "__NAME__:"
# killall -g: it kills the whole process group of what it names, which no
# pattern reading can see.
GROUP_MARK = "__GROUP__"
# A pgrep, pkill or killall behind xargs: xargs adds the arguments it reads from its input, so the pattern (and an -f)
# may be words no reading of this command's text places on the tool's line (j1055).
XARGS_MARK = "__XARGS__"
# A name a pattern without -f is judged against, beside the session process's own comm (main reads it): under
# 2.1.322's bg-pty-host layout that comm is the version, while `claude` still names the harness processes above the
# session, so `pkill claude` stays refused.
SESSION_NAME = "claude"
# The ground truth's whole budget: under the hook's 5 s timeout, so the
# refusals of what it cannot read, after it, are still reached (ninth round).
GROUND_TRUTH_BUDGET_S = 3.0
# Each prefix's own options that take a separate value. Per prefix, never
# merged: a flag that takes a value in one program is boolean in another
# (xargs -r, env -i, sudo -E), and a merged set read the kill after such a
# flag as its value and passed it (re-review of #69, N1).
VALUE_OPTIONS = {
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "sudo": {"-u", "--user", "-g", "--group", "-h", "--host", "-p", "--prompt", "-C", "--close-from",
             "-D", "--chdir", "-U", "--other-user", "-r", "--role", "-t", "--type", "-T", "--command-timeout",
             "-R", "--chroot"},
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string", "-a", "--argv0"},
    "exec": {"-a"},
    "xargs": {"-I", "-L", "-n", "--max-args", "-P", "--max-procs", "-s", "--max-chars", "-d", "--delimiter",
              "-E", "-a", "--arg-file"},
    "nice": {"-n", "--adjustment"},
    "stdbuf": {"-i", "-o", "-e"},
    # A RUN_WRAPPERS member, not a prefix: read here only by _past_prefixes, which walks a run-wrapper only when its
    # options are listed (its first operand is then always the program).
    "ionice": {"-c", "--class", "-n", "--classdata"},
}
# A whole word, as KILL_WORD reads it: `\b` took the kill in `self-kill-guard.py` or `kill.log`, which bash never
# runs as kill, and every listing pgrep beside such a name was then judged as a kill (j1058). A `-` or `.` glued to the
# word is literal; a kill cut out of such a name by an expansion (`a=${b-kill}; $a`) is a name built from pieces, out
# of scope, and was never judged further (no kill command word follows it for the pid and pattern readers).
# A `.` before the word still counts, unlike KILL_WORD's: an interpreter's `os.kill`, `process.kill` or
# `Process.kill` fed by a pgrep kills what it lists, and the base's `\b` judged it (review of #902, F1). A `.` after it
# does not: `./kill.sh` behind xargs is a script the guard cannot read, judged as `./stop.sh` would be, by nothing.
KILLS = re.compile(r"(?<![\w-])(?:kill|pkill|killall)(?![\w.-])")


def unquoted(command: str) -> str:
    """The command with every quote and backslash dropped: bash joins
    `k''ill`, `k"ill"`, `\\kill` into kill and `12''34`, `"12"34`, `12\\34`
    into 1234, which the raw text hides from a regex (round 3 of #242).
    A backslash-newline goes first, as bash drops it (`ki\\<NL>ll`); then
    the `$` of `$'…'` and `$"…"` and every brace, so `ki$'l'l` and
    `kill 4321{7,}` still show the word kill (round 4). Over-joins where
    bash would not; a false deny is a rephrase."""
    return re.sub(r"\$(?=['\"])|['\"\\{}]", "", command.replace("\\\n", ""))


def unevaluated(command: str) -> str | None:
    """The expansion a command that kills uses and this hook does not
    evaluate — ANSI-C or locale quoting, a backslash-newline, a brace
    expansion — or None. Chasing each spelling took four review rounds on
    #242; what is left was asked instead of passed (round 4), and is refused since the owner's decision of
    2026-12-18 (j1547; decision()).

    Judged on the text a shell runs (shell_view) and there only in the simple commands that may run a kill
    (_kill_texts, _kills_as_command: a command word tool_commands resolves to kill, pkill or killall, so `ki$'l'l`,
    `k"$p"ill` and `\\kill` count, or a kill a wrapper, a string runner or another program runs after bash expands
    its words): a regex for the word over the whole text took prose for a kill and a `$'` or a brace anywhere for its
    operand, so a python here-document saying "kill the mutant" beside a dict, or a quoted job title naming kill and
    `$'`, asked, and an unattended session stopped on the ask (j1547 for 34 h; j1198, j1253, j1538, j1552). A kill
    behind xargs reads its operands from elsewhere in the command (xargs, parallel), so there the whole text is
    searched. The count of numbers is asked of the whole input, interpreters' bodies included, wherever the word kill
    survives drop_heredoc_bodies, as before #906: it backs the deny's [:MAX_PIDS] reach (kill_operands), which reads
    an interpreter's `subprocess.run(["kill", …])` too; a data file written from a here-document is dropped first, so
    its numbers are not counted (review of #906, F4). The cost: a python program, or a kept body, holding the word
    kill and more than MAX_PIDS numbers is refused (a rephrase: fewer numbers per command)."""
    kept = drop_heredoc_bodies(command)
    named = (KILLS.search(kept) or KILLS.search(unquoted(kept))
             or any(os.path.basename(w[0]) in {"kill", "pkill", "killall"} for w in tool_commands(command)))
    too_many = f"more than {MAX_PIDS} numbers" if named and len(pid_candidates(command)) > MAX_PIDS else None
    shell = shell_view(command)
    texts = _kill_texts(shell)
    if not texts:
        return too_many
    if any(FED_WORD.search(t) for t in texts):
        texts = [shell]
    for mark, what in (("$'", "ANSI-C quoting $'…'"), ('$"', 'locale quoting $"…"'),
                       ("\\\n", "a backslash-newline")):
        if any(mark in t for t in texts):
            return what
    if any(re.search(r"\{[^{}]*(,|\.\.)[^{}]*\}", t) for t in texts):
        return "a brace expansion {…}"
    return too_many


def _kill_texts(shell: str) -> list[str]:
    """The simple commands of shell text that may run a kill (_kills_as_command), each searched with what its
    substitutions hold (`kill $(echo 1{2,3})` runs the brace for the kill); the whole text when only it does. Asked
    per simple command first: a word reader over the whole text pairs a quote across a kept here-document body
    (_heredoc_chunks), and read `kill` after `python3 k.py <<'X'` NL `it's` as a quoted word."""
    return [t for t in simple_command_texts(shell) if _kills_as_command(t)] or (
        [shell] if _kills_as_command(shell) else [])


# A program that adds the words it reads from its input to the command it runs.
FED_WORD = re.compile(r"(?<![\w.-])(?:xargs|parallel)(?![\w.-])")


KILL_NAMES = {"kill", "pkill", "killall"}


def _bare_words(words: list[str]) -> list[str]:
    """The words from the command word on: a compound keyword or a leading assignment is not the command."""
    while words and (words[0] in COMPOUND or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0])):
        words = words[1:]
    return words


def _kills_as_command(text: str) -> bool:
    """Whether bash, or a program bash starts, may run a kill tool from the text, so that its unevaluated expansions
    are bash's to expand first: a command word tool_commands resolves to one; a word behind a RUN_WRAPPERS program
    (`ionice -c3 kill`, `doas kill`, `parallel kill`), which tool_commands does not walk; a whole-word kill in any
    word of a simple command that holds a STRING_RUNNERS program, or a shell in argument position (`su -c 'kill …'`,
    `sudo su -c …`, `find -exec sh -c '…'`); and kill, pkill or killall as an unquoted argument of any program that
    is no data reader (`find -exec kill`, `busybox kill`, `unbuffer kill`, `ssh-agent kill`: each runs its operands
    after bash has expanded them, review of #906, F3).

    The unquoted test is on _blank_quoted's words and by the whole name: a quoted argument of a program that runs no
    string is no kill (j1552's `fabric-jobs add "kill guard … $'…'"` title), and neither is a name holding kill
    (`test_self_kill_guard.py`). A data reader's words are its data (`grep kill f{1,2}.log`). Past these, a
    program not known to run its operands is judged as if it did, a rephrase when it does not (`echo kill {a,b}`).

    A NESTED payload or trap's action is shell text of its own, judged by all of the above up to NESTED_DEPTH, as
    _tool_commands reads it: the last loop blanks it as quoted, and the string runners' test reads only the outer
    words, so `bash -c 'busybox kill 4321{7,8}'` and `bash -c "su -c 'kill …' me"` passed (review of #906 round 2,
    F2 and F3)."""
    return _kills_as_command_at(text, 0)


def _kills_as_command_at(text: str, depth: int) -> bool:
    if any(os.path.basename(w[0]) in KILL_NAMES for w in tool_commands(text)):
        return True
    text = drop_heredoc_bodies(text)
    for words in segments(text):
        words = _bare_words(words)
        bases = [os.path.basename(w) for w in words]
        if not words or bases[0] in DATA_READERS:
            continue
        if bases[0] in RUN_WRAPPERS and any(os.path.basename(n) in KILL_NAMES for w in words[1:]
                                            for n in command_names(w)):
            return True
        # A shell as the command word, or behind a prefix, is tool_commands' to read: its payload's prose is no kill.
        runs_string = any(b in STRING_RUNNERS for b in bases) or (
            bases[0] not in PREFIXES | NESTED and any(b in NESTED for b in bases[1:]))
        if runs_string and any(KILLS.search(w) for w in words[1:]):
            return True
    for words in segments(_blank_quoted(text)):
        words = _bare_words(words)
        if words and os.path.basename(words[0]) not in DATA_READERS \
                and any(os.path.basename(w) in KILL_NAMES for w in words[1:]):
            return True
    if depth >= NESTED_DEPTH:
        return False
    for words in segments(text):
        words = _bare_words(words)
        if words and {os.path.basename(n) for n in command_names(words[0])} & PREFIXES:
            words, _ = kill_after_prefixes(words)
        names = {os.path.basename(n) for n in command_names(words[0])} if len(words) > 1 else set()
        if names & (NESTED | {TRAP}):
            # eval's words are joined, as bash joins them. A shell's words after its payload are its positional
            # parameters, which the payload may join and run (`eval "$@"`, `bash -c "$*"`, `eval "find . -name $0"`;
            # review of #906 round 4, F13; round 7, F20). No option is parsed: three rounds of walking bash's options
            # to find the payload each misread a spelling (rounds 5-7, F16, F18, F20). Which words may reach the
            # parameters fails toward the join: any word holding an expansion or a backtick, or a parameter loop or
            # reader (`for a do`, `select`, `getopts`, `.`, `source`), since bash reaches them without a literal $@
            # (`${!i}`, `BASH_ARGV`, round 8, F21); and with no -c the shell runs a script whose text this hook cannot
            # read, so its first word that is no option is joined with what follows. A word joined this way only adds
            # denials: each of words[1:] is still judged alone. trap's words are never joined: its signal names would
            # read as the action's words.
            if names <= {TRAP}:
                joined = []
            elif "eval" in names:
                joined = [" ".join(words[1:])]
            else:
                rest = words[1:]
                starts = {i for i, w in enumerate(rest[:-1]) if REACHES_PARAMETERS.search(w)}
                if not any(w[:1] == "-" and "c" in w[1:] and w[:2] != "--" for w in rest):
                    starts |= {next((i for i, w in enumerate(rest) if w[:1] not in ("-", "+")), len(rest))}
                joined = [" ".join(rest[i:]) for i in sorted(starts) if i < len(rest) - 1]
            if any(_kills_as_command_at(t, depth + 1) for t in dict.fromkeys([*joined, *words[1:]])):
                return True
    return False


def simple_command_texts(text: str) -> list[str]:
    """The raw text of each simple command, comments out (strip_non_arguments), split at the separators segments()
    splits at (BOUNDARIES, read with OPERATOR so a redirection's & or | stays in its command) outside quotes, a
    substitution kept whole inside the command that holds it. The words
    tool_commands gives have their quotes removed, and with them the `$'` and `$"` unevaluated looks for. Fails closed:
    a quote or substitution the scan leaves open gives the whole text as one command.

    Each here-document body is scanned apart from the shell text around it (_heredoc_chunks): bash reads no quote in
    a body as syntax of the command outside it, and an apostrophe in a body a non-shell reads kept (`python3 k.py
    <<'X'` NL `it's`) paired with a quote of a later line, so a kill's brace stood in another text and passed."""
    return [t for chunk in _heredoc_chunks(text) for t in _simple_command_texts(chunk)]


def _heredoc_chunks(text: str) -> list[str]:
    """The text cut at each here-document body: the shell lines and each body, in order, the delimiter lines out. A
    cut is made only after an opening line heredoc_operators reads surely, whose quotes all close on it; from the first
    line it cannot read, or a missing delimiter, the rest is one chunk, as the scan read it before.

    A body is cut again, up to NESTED_DEPTH: a shell may read it (`bash <<'Z'`), and a here-document inside it is
    then a body of its own, whose apostrophe paired with a quote of the kill line after it (review of #906 round 2,
    §2). Cutting a body no shell reads only splits text the scan judges either way."""
    return _heredoc_chunks_at(text, 0)


def _heredoc_chunks_at(text: str, depth: int) -> list[str]:
    lines, chunks, cur, i = text.split("\n"), [], [], 0
    while i < len(lines):
        end = _logical_end(lines, i)
        physical = lines[i:end]
        cur += physical
        i = end
        delims = heredoc_operators("".join(p[:-1] for p in physical[:-1]) + physical[-1])
        if delims is None:
            cur += lines[i:]
            break
        for strip_tabs, delim, _ in delims:
            stop = next((j for j in range(i, len(lines))
                         if (lines[j].lstrip("\t") if strip_tabs else lines[j]) == delim), None)
            if stop is None:
                cur += lines[i:]
                i = len(lines)
                break
            body = "\n".join(lines[i:stop])
            chunks += ["\n".join(cur), *(_heredoc_chunks_at(body, depth + 1) if depth < NESTED_DEPTH else [body])]
            cur, i = [], stop + 1
    return chunks + ["\n".join(cur)]


def _simple_command_texts(text: str) -> list[str]:
    s = strip_non_arguments(text)
    out, start, i, n, quote, depth = [], 0, 0, len(s), None, 0
    while i < n:
        c = s[i]
        if quote:
            if c == "\\" and quote != "'":
                i += 1
            elif c == quote[-1]:
                quote = None
        elif c == "\\":
            i += 1
        elif c == "$" and s.startswith("'", i + 1):
            quote, i = "$'", i + 1
        elif c in "'\"`":
            quote = c
        elif c == "(" and (depth or (i and s[i - 1] in "$<>")):
            depth += 1
        elif c == ")" and depth:
            depth -= 1
        elif not depth and c in "|;&\n()<>":
            # Read as segments() reads OPERATOR: the & or | of a redirection (`>&1`, `&>`, `<&-`, `>|`) is no
            # separator, and splitting there cut `kill 2>&1 4321{7,8}` before its brace (review of #906, F1).
            op = OPERATOR.match(s, i).group()
            if op in BOUNDARIES:
                out.append(s[start:i])
                start = i + len(op)
            i += len(op)
            continue
        i += 1
    if quote or depth:
        return [s]
    out.append(s[start:])
    return [t for t in out if t.strip()]


def kills(command: str) -> bool:
    """Whether the command kills at all, read in the raw text and with its
    quotes dropped (a data reader's here-document body aside), or a command
    word that is a killing tool once its glued expansions are empty
    (`k"$x"ill`, which neither text spells), or that still spells kill when
    no cut resolves it and bash can reach a kill tool's name from it
    (command_names, _reaches_kill_tool)."""
    text = drop_data_heredoc_bodies(command)
    return bool(KILLS.search(text) or KILLS.search(unquoted(text))
                or any(os.path.basename(w[0]) in {"kill", "pkill", "killall"} for w in tool_commands(command)))


def _spells(name: str, word: str) -> bool:
    """Whether `name`'s letters stand in `word` in order, whatever is between them."""
    rest = iter(word)
    return all(c in rest for c in name)


# The names a word _spells reads as kill may run as: a field split or a path can leave pkill or killall in front
# (`pkill$x/ll -1` runs pkill with x=" "), and the guard's reading then judges that word's operands as kill's.
_SPELLED_TOOLS = ("kill", "pkill", "killall")
# _reaches_kill_tool's states, one bit per (name, letters of it read): set when that many letters of the name can
# stand, as bash builds the word, at the end of the text read so far in the current path component.
_TOOL_SPAN = [(sum(len(t) + 1 for t in _SPELLED_TOOLS[:k]), t) for k, t in enumerate(_SPELLED_TOOLS)]
_TOOL_START = sum(1 << off for off, _ in _TOOL_SPAN)
_TOOL_WHOLE = sum(1 << (off + len(t)) for off, t in _TOOL_SPAN)
_TOOL_ALL = sum(((1 << (len(t) + 1)) - 1) << off for off, t in _TOOL_SPAN)
_TOOL_SEGMENTS = [((1 << (len(t) + 1)) - 1) << off for off, t in _TOOL_SPAN]
_TOOL_STEP = {c: sum(1 << (off + p) for off, t in _TOOL_SPAN for p, ch in enumerate(t) if ch == c)
              for c in set("".join(_SPELLED_TOOLS))}
_NAME_HEAD = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
_NAME_TAIL = _NAME_HEAD | frozenset("0123456789")
_SPECIAL_PARAM = frozenset("0123456789#?!$*@-")
# What a ${…} holds when it is a bare parameter: empty, as every expansion here. Anything more is an operator whose
# word may be any text (`${x:-kill}`, `${x:-/bin/kill}`).
_BARE_PARAM = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+|[#?!$*@-]")
_PLACEHOLDER_AT = re.compile(re.escape(SUBST) + r"\d+_")


def _tool_step(states: int, c: str) -> int:
    """The states after one literal character that cannot vanish."""
    return (states & _TOOL_STEP.get(c, 0)) << 1


def _tool_any(states: int) -> int:
    """The states after a glob's text, which may stand for any letters of a name and no `/`."""
    out = 0
    for seg in _TOOL_SEGMENTS:
        if part := states & seg:
            out |= seg & ~((part & -part) - 1)
    return out


def _reaches_kill_tool(word: str) -> bool:
    """Whether bash can run kill, pkill or killall from this quote-stripped command word, under the guard's model:
    every expansion empty, and every unquoted one (the quotes are lost, so any) free to split the word into fields.

    Why it exists (j1103): a quoted here-document body kept for judging is read by shlex into words of prose whose
    apostrophes pair across lines, hundreds of characters long, holding a lifted `$(…)`. _spells found k…i…l…l in
    one, command_names read it as kill, the next word with an expansion as a held pid, and the ask held a session at
    a prompt for five hours. A rule of its own ("a quoted blank names no tool") took three review rounds on #735,
    each a word bash really runs as kill that the rule passed; so this is a model of bash's word, and command_names
    only narrows _spells with it, never widens.

    The name bash runs is the basename, so a literal `/` starts it again; a field split ends the first field at any
    expansion, so the name may be the text before one, whatever follows (`kill$IFS/x -1`), and a later field may be
    the tool behind a prefix (`env$IFS"k"$y"ill" -1`), so a name may also start at one. A `$NAME` run may be the
    variable for any prefix of its letters, the rest glued text after a lost quote (`"$x"kill`), or none of them when
    the `$` was ANSI-C or locale quoting (`ki$'l'l`); it ends at a lifted substitution's placeholder, which was never
    part of it (`k$"i"$(true)ll`). Globs, brace lists, an operator ${…} and a newline (a backslash-newline bash drops)
    may stand for or drop text. What it cannot follow it answers True: a backslash (`$'\\x6b'`, `$'l\\0x'`), an
    unlifted `$(`, `$[` or backtick, an unclosed `${`. One pass, no length cap: a kept body yields words of tens of kB
    on every Bash call. Prose fails it on what never vanishes: letters, blanks and punctuation between or after the
    letters of the name in its last path component."""
    if "\\" in word:
        return True
    states = _TOOL_ALL if word.startswith("~") else _TOOL_START
    whole = False
    # Where a bracket, a brace list or an operator ${…} may still run to: the word's last `]` or `}`. Not the first
    # closer: shlex dropped the quotes, so a `]` or `}` that reads as the end may have been quoted text inside it
    # (`/bin/["]"k]ill`, `k{i,"}"x}ll`, `${x:-"}"/bin/kill}` each run kill).
    optional_to, last_brace, last_bracket = -1, word.rfind("}"), word.rfind("]")
    # Whether the whole word may expand to nothing: bash then drops it, and the next word is the command
    # (`$xp_l$IFSkillalll command kill -1` runs kill). The spelling read this word as kill and judged the words after
    # it as kill's operands; a word that may vanish keeps that reading (the differential's finding).
    vanishes = True
    i, n = 0, len(word)
    while i < n:
        before, c, inside = states, word[i], i <= optional_to
        m = _PLACEHOLDER_AT.match(word, i) if c == "_" else None
        if not (inside or m or c in "$`\n}" or (c == "{" and i < last_brace)):
            vanishes = False
        if m or c in "$`":
            whole |= bool(states & _TOOL_WHOLE)
            states |= _TOOL_START
            # bash drops a backslash-newline before it reads the word, so `$\<NL>x` is $x and `$x\<NL>k` is $xk
            # (#755 F6: `$xk\<NL>illx k"$x"ill -1` is one empty variable, and kill runs).
            k = i + 1
            while k < n and word[k] == "\n":
                k += 1
            nxt = word[k:k + 1]
            if m:
                i = m.end()
            elif c == "`" or nxt in ("(", "["):
                return True
            elif nxt == "{":
                depth, j = 0, k
                while j < n:
                    depth += {"{": 1, "}": -1}.get(word[j], 0)
                    if depth == 0:
                        break
                    j += 1
                if j >= n:
                    return True
                if not _BARE_PARAM.fullmatch(word[k + 1:j]):
                    states, optional_to = _TOOL_ALL, max(optional_to, last_brace)
                i = j + 1
            elif nxt and nxt in _NAME_HEAD:
                # A newline inside the run is read as dropped. Where it was a quoted one instead, bash's name ended
                # there and what follows is a literal holding a newline, never a tool: joining can only say True more.
                j, run, start = k, 0, states
                while j < n and (word[j] in _NAME_TAIL or word[j] == "\n") and not word.startswith(SUBST, j):
                    if word[j] != "\n":
                        run = _tool_step(run | start, word[j])
                    j += 1
                if word.startswith("{", j) and j < last_brace:
                    # Brace expansion comes first, so the list's text and what follows it join the variable's name
                    # (`$xkienv{i,}l$xpl` is two words, $xkienvil and $xkienvl, both empty): no reading of it here.
                    return True
                states = run | start
                i = j
            else:
                # A `$` after this one starts its own expansion, never `$$`: shlex leaves `$""` and `$''` as a bare
                # `$`, so `k$""$1ill` is k, an empty string, $1 and ill, which bash runs as kill (#755 F10).
                i = k if nxt == "$" else k + 1 if nxt and nxt in _SPECIAL_PARAM else i + 1
        elif c == "/":
            states, i = _TOOL_START, i + 1
        elif c == "\n":
            i += 1
        elif c == "*":
            states, i = _tool_any(states), i + 1
        elif c == "?":
            states, i = _tool_step(states, "k") | _tool_step(states, "i") | _tool_step(states, "l") \
                | _tool_step(states, "p") | _tool_step(states, "a"), i + 1
        elif c == "[":
            states, i = _tool_any(states), i + 1
            if i <= last_bracket:
                optional_to = max(optional_to, last_bracket)
        elif c == "{" and i < last_brace:
            optional_to, i = max(optional_to, last_brace), i + 1
        elif c == "}" and not inside:
            # A `}` with no opener before it may close a ${…} shlex split off at a blank bash keeps inside it
            # (`${x:-"}"env }killall$IFS` runs killall): what came before was its value, any text.
            whole |= bool(states & _TOOL_WHOLE)
            states, i = _TOOL_ALL, i + 1
        elif c in "]},":
            states = states if inside else _tool_step(states, c)
            i += 1
        else:
            states, i = _tool_step(states, c), i + 1
        if inside:
            # In a bracket or a brace list every step may be skipped: the alternative it belongs to may not be the one
            # taken, and a bracket's text is one character, or, past a closer that was quoted, more of its pattern.
            states |= before
    return whole or vanishes or bool(states & _TOOL_WHOLE)


def own_claude_cmdline(proc: str = "/proc", pid: int | None = None) -> str | None:
    """The command line of this hook's session process (own_claude)."""
    return own_claude(proc, pid)[1]


def session_proc():
    """tools/fabric/session_proc.py of the tree this hook sits in, loaded by path: the one rule for which process is
    a session (j836). Under 2.1.322's bg-pty-host layout the session's comm is its version and the nearest comm
    `claude` above it is another harness process (bg-pty-host or the daemon), so a walk of its own would guard that
    process's command line and miss the session's."""
    root = os.path.dirname(os.path.dirname(os.path.dirname(HOOKS_DIR)))
    spec = importlib.util.spec_from_file_location("fabric_session_proc", os.path.join(root, "tools", "fabric", "session_proc.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def own_claude(proc: str = "/proc", pid: int | None = None) -> tuple[int | None, str | None]:
    """(pid, command line) of this hook's session process, session_proc's nearest session."""
    p = session_proc().nearest_session(pid or os.getpid(), proc)
    if p is None:
        return None, None
    try:
        with open(f"{proc}/{p}/cmdline", "rb") as fh:
            return p, fh.read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
    except OSError:
        return p, None


def kill_after_prefixes(words: list[str], reach: bool = True) -> tuple[list[str], bool]:
    """The words from the first killing tool behind a chain of prefixes,
    or [] when there is none: a value of the current prefix's option is
    skipped, a prefix switches the option set, anything else is passed.
    And the `reach` its first word is to be read with (command_names)."""
    takes: set[str] = set()
    skip = False
    for i, w in enumerate(words):
        here = reach
        names = {os.path.basename(n) for n in command_names(w, here)}
        # A word walked past as a prefix may itself be the kill bash runs (`"$x"pkill$xcommand pk$xkiall -1` runs
        # pkill; its cuts name command). The spelling read a later word as kill and judged the operands, by accident
        # but rightly; past such a word every later one keeps that reading, so the narrowing removes no kill the
        # spelling found (j1103, the differential's finding). Any word the model says may reach a kill tool, not only
        # one that spells kill with an expansion: a glob (`/usr/bin/k?ll`) or an ANSI-C escape (`$'\x6b'ill`) is one
        # bash runs as kill too (#755 F7). Keeping the base reading only refuses more.
        if reach and _reaches_kill_tool(w):
            reach = False
        if skip:
            skip = False
        elif names & PREFIXES:
            takes = set().union(*(VALUE_OPTIONS.get(n, set()) for n in names & PREFIXES))
        elif w in takes:
            skip = True
        elif names & (KILL_TOOLS | NESTED | {TRAP}):
            return words[i:], here
    return [], True


# A command whose argument is itself a command line: `bash -c '…'`,
# `sudo sh -c "…"`, `eval '…'`. Every word it is given, and all of them
# joined, is judged as a command (reviews of #242: C3, then K2). Locating
# the -c operand modelled bash's option order and missed `bash -o pipefail
# -c …` and `bash -c -- …`; a word that is no command yields nothing, and
# a false deny costs a rephrase. A payload in a variable is not readable.
NESTED = {"bash", "sh", "zsh", "dash", "ksh", "eval"}
NESTED_DEPTH = 4
# trap's action is a string the shell runs at the signal, a payload as NESTED's are (review of #906, F2). Kept out
# of NESTED and TOOL_NAMES, which also make a runner of it beside a written file and let a glued word ending in trap
# lose the kill its spelling reads.
TRAP = "trap"
# A word that may reach a shell's positional parameters, and so join the words after it (_kills_as_command_at): any
# expansion or backtick (a literal $@ is one way among ${!i}, BASH_ARGV and the rest), or a loop or reader over them
# that names none (`for a do`, `for a;`, select, getopts, `.`, source). Broad on purpose: it only adds denials.
REACHES_PARAMETERS = re.compile(r"[$`]|\bfor\s+\w+\s*(?:;|\bdo\b|$)|\b(?:select|getopts|source)\b|(?:^|[;&|\s])\.\s")
TOOL_NAMES = KILL_TOOLS | PREFIXES | NESTED
# An expansion whose end is unambiguous: ${…}, a lifted substitution, a special parameter.
EXPANSION = re.compile(r"\$\{[^}]*\}|" + re.escape(SUBST) + r"\d+_|\$[0-9#?!$*@-]")
NAME_AFTER_DOLLAR = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")


def command_names(word: str, reach: bool = True) -> list[str]:
    """The tool a command word runs when its expansions are empty: bash runs `"$x"kill`, `${x}kill` and `k"$x"ill` as
    kill when x is empty, and they passed the zero and negative denials (review of #268, pre-existing 1-2). The words
    come quote-stripped, so `"$x"kill` reads `$xkill`, where the variable's name ended at the lost quote: every end is
    tried, and every tool a cut names is judged (`$xpkill` is pkill or kill, as the quote stood). Over-reports (a
    variable named skill reads as kill), and a false deny costs a rephrase. A word no cut resolves is read as kill when
    its letters spell it in order AND bash can reach kill, pkill or killall from it (_reaches_kill_tool): the spelling
    alone read a here-document's prose as kill and held a session five hours (j1103). That second test only takes
    kill away from what the spelling gave, never adds it; `reach=False` skips it, the spelling alone, as before
    (kill_after_prefixes, past a word that may itself be the kill). A word that names no tool any way it is cut is the
    one name, as it was."""
    def spelled() -> list[str]:
        return ["kill"] if _spells("kill", word) and (not reach or _reaches_kill_tool(word)) else [word]

    if os.path.basename(word) in TOOL_NAMES or ("$" not in word and SUBST not in word):
        return [word]
    # A tool name that ENDS the word with any expansion before it, whatever their number or length (review of #297,
    # P-1: four glued variables, or a 64-character word, were taken as written): "$p""$q""$r""$s"kill is kill.
    ending = {name for name in TOOL_NAMES
              if word.endswith(name) and ("$" in word[:-len(name)] or SUBST in word[:-len(name)])}
    if len(word) > 64:
        return sorted(ending) or spelled()
    variants = {EXPANSION.sub("", word)}
    for _ in range(3):   # three glued variables; each cut is at most the name's length, so this stays small
        cut = {v[:m.start()] + v[m.start() + 1 + k:] for v in variants if (m := NAME_AFTER_DOLLAR.search(v))
               for k in range(1, len(m.group(1)) + 1)}
        if not cut:
            break
        variants |= cut
    named = {os.path.basename(v) for v in variants if "$" not in v and os.path.basename(v) in TOOL_NAMES}
    if named or ending:
        return sorted(named | ending)
    # A word with an expansion that no cut resolves, whose letters still spell kill in order ("$p""$q"k"$r""$s"ill,
    # past the bounded reduction or the length cap), is read as kill (review of #297, P-1, rounds 2 and 3), unless
    # nothing bash makes of it is a kill tool's name (j1103: prose a quoted body kept judged spells k…i…l…l). Here, not
    # in a separate scan, because every path resolves its command word through this function: the bare word, the word
    # after a prefix's options, a nested shell's payload. Its operands then meet the zero, negative and pid checks.
    return spelled()


SHELLS = re.compile(r"(?:^|[\s|;&(/])(?:bash|sh|zsh|dash|ksh|eval|source|\.)(?=$|[\s;&|)])")
# What ends a here-document's delimiter word outside quotes: a blank or a metacharacter.
WORD_END = " \t;&|()<>"
# What makes a command line's quoting or its `<<` unreadable to heredoc_operators: ANSI-C quoting, where `\'` is a
# literal quote (`cat $'a\' <<true'` is one word to bash, an operator to a plain quote scan; review of #612, round 2
# F4), arithmetic, where `<<` is a shift (`echo $((1<<n))`, `(( x<<2 ))`, the old `$[1<<n]`), and a parameter
# expansion, where it is pattern text (`${x/<<'t'/y}`; review of #612, round 3 F11).
UNREADABLE_LINE = re.compile(r"\$'|\(\(|\$\[|\$\{")
# What a line that opens a here-document may not hold outside plain quotes for its body to be dropped: a
# substitution, a subscript, a subshell or a group can each make a `<<` something bash does not read as an operator.
# Not `$`: a bare `$name` changes nothing about where a `<<` is (`gzcoord-send --to $P - <<'X'` is a data reader's
# body; review of #612, round 4 F15). Who reads the body is another question, and drop_heredoc_bodies asks it
# (_expands_outside_reader: `ionice -c3 $SHELL <<'X'` runs it; review of #694, round 1 F1). What a `$` opens is caught
# where the scan sees it: `$'`, `$((`, `$[` and `${` by UNREADABLE_LINE on the raw line (raw, because the quotes nested
# in `"${x/"<<'t'"/y}"` hide it from a quote scan), and an unquoted `$(` by its `(` here. Not covered: a `$(` inside
# double quotes whose own nested quotes the scan reads as closing them (`echo "$(cat "<<'X'")"` NL the kill NL `X)`
# reads as an operator with the delimiter `X)`; bash reads no operator and runs the kill; review of #694, round 1 F5).
OPENS_SYNTAX = frozenset("`[({")
CLOSES = {"]": "[", ")": "(", "}": "{"}


def heredoc_operators(line: str) -> list[tuple[bool, str, bool]] | None:
    """(strips tabs, delimiter, quoted) of each `<<` operator in a command line, read OUTSIDE quotes and comments: a
    regex on the raw line took `cat '<<true'` for an operator, dropped the lines up to a line `true`, and the kill
    between them, which bash runs, passed (review of #612, P2). The delimiter is its word with the quotes removed;
    any quote or backslash in the word quotes it, and then bash expands nothing in the body. <<< is a here-string.
    None when the line cannot be read surely: UNREADABLE_LINE, a quote, bracket or backtick the scan leaves open at its
    end (bash carries each onto the next line, which this scan does not follow: `a[1` NL `<<"n"]=5` is one subscript,
    and a `{` or `(` alone opens a block a later `} | sh` runs; review of #612, round 4 F13 and its pre-existing
    group), or a line with an operator that holds, outside plain quotes, any of OPENS_SYNTAX. That last test is an
    allowlist, not a list of spellings: `$((1<<n))`, `$[1<<n]`, `${x/<<'t'/y}` and `a[1<<"n"]=5` each hold a `<<`
    bash reads as no operator, and the next spelling of the same kind on the operator's line is caught without being
    named (review of #612, rounds 2 and 3)."""
    if UNREADABLE_LINE.search(line):
        return None
    s, out, i, quote, outside, still_open = strip_non_arguments(line), [], 0, None, [], []
    n = len(s)
    while i < n:
        c = s[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 1
            elif c == quote:
                quote = None
        elif c == "\\":
            i += 1
        elif c in "'\"":
            quote = c
        elif c in OPENS_SYNTAX:
            outside.append(c)
            if c == "`" and still_open and still_open[-1] == "`":
                still_open.pop()
            else:
                still_open.append(c)
        elif c in CLOSES:
            # A closer with nothing to close (a `case` pattern's `a)`) opens nothing either.
            if still_open and still_open[-1] == CLOSES[c]:
                still_open.pop()
        elif s.startswith("<<<", i):
            i += 3
            continue
        elif s.startswith("<<", i):
            j = i + 2
            strip = s.startswith("-", j)
            j += strip
            while j < n and s[j] in " \t":
                j += 1
            k, q = j, None
            while k < n and (q or s[k] not in WORD_END):
                if q:
                    q = None if s[k] == q else q
                elif s[k] in "'\"":
                    q = s[k]
                elif s[k] == "\\":
                    k += 1
                k += 1
            if q:
                return None
            word = s[j:k]
            delim = re.sub(r"['\"\\]", "", word)
            if delim:
                out.append((strip, delim, any(ch in word for ch in "'\"\\")))
            i = k
            continue
        i += 1
    if quote or still_open or (out and outside):
        return None
    return out


def _logical_end(lines: list[str], i: int) -> int:
    """The index after the last physical line of the command line starting at lines[i]: a line ending in an odd run
    of backslashes continues on the next. Bash joins them before it reads the operators, so `cat <<'EOF' \\` NL
    `| sh` pipes the body into sh, which a judgment of the first line alone took for data (review of #612, P1)."""
    j = i
    while j + 1 < len(lines) and (len(lines[j]) - len(lines[j].rstrip("\\"))) % 2:
        j += 1
    return j + 1


def _drop_bodies(text: str, takes) -> str:
    """_strip_bodies, except that nothing is dropped when the same command runs what it writes (_runs_what_it_writes):
    a body stored in a file and run in the same command is code, whatever reads it first. `cat > k.sh <<'X'` NL
    `pkill -f claude-fable` NL `X` NL `bash k.sh` passed with the body dropped (review of #612, fix round 1d6d87fa)."""
    openers: list[str] = []
    rest = _strip_bodies(text, takes, openers)
    return text if rest != text and _runs_what_it_writes(rest, openers) else rest


def _strip_bodies(text: str, takes, opened: list[str] | None = None) -> str:
    """The text with the here-document bodies dropped that are surely data, each up to its delimiter line. The one
    rule for both drops (drop_heredoc_bodies, drop_data_heredoc_bodies), and it fails closed: a body is dropped only
    when the guard is sure bash will not run it, and any doubt keeps it, and everything after it, judged. A false deny
    is a rephrase; a dropped kill runs. Two review rounds on #612 each found a spelling where bash ran a body that a
    narrower reading dropped, so the rule is no longer patched spelling by spelling.

    1. Only a QUOTED delimiter ('X', "X", \\X) drops a body. Bash expands an unquoted body (`$(kill N)`, `${…}`,
       backticks) and joins its backslash-newlines before it compares a line with the delimiter, so where such a body
       ends is bash's to say: `cat <<A` / `x\\` / `A` / `cat <<Y` / `A` / `kill N` / `Y` runs the kill. An unquoted
       operator keeps its body and every line after it.
    2. The data-reader drop (drop_data_heredoc_bodies) drops anything only when the whole input outside the bodies
       is data readers (_data_only); the broad drop (drop_heredoc_bodies) only when no shell may read the body,
       a `$` word outside a data reader counted as one (_expands_outside_reader), and no shell runs a block. An
       opening line `takes(line)` refuses keeps its body and every line after it: the body is code, and its lines are
       not read again for here-documents of their own.
    3. A command line heredoc_operators cannot read surely (None: `$'…'`, `((`, `$[`, `${`, a quote, bracket or
       backtick it leaves open, an operator beside a substitution, subscript or group) opens no droppable
       here-document, and everything from it on is judged.
    4. An operator whose delimiter line is not there drops nothing (review of #70, eighth round).
    The opening line and every line after a body stay: a kill there still runs. `opened`, when given, collects the
    opening line of each here-document whose body is dropped (_written_names reads what that line may write)."""
    lines, out, i = text.split("\n"), [], 0
    while i < len(lines):
        end_of_line = _logical_end(lines, i)
        physical = lines[i:end_of_line]
        joined = "".join(p[:-1] for p in physical[:-1]) + physical[-1]
        out += physical
        i = end_of_line
        delims = heredoc_operators(joined)
        if delims is None or (delims and (not takes(joined) or not all(quoted for _, _, quoted in delims))):
            return "\n".join(out + lines[i:])
        for strip_tabs, delim, _ in delims:
            end = next((j for j in range(i, len(lines))
                        if (lines[j].lstrip("\t") if strip_tabs else lines[j]) == delim), None)
            if end is None:
                return "\n".join(out + lines[i:])
            i = end + 1
            if opened is not None:
                opened.append(joined)
    return "\n".join(out)


def drop_heredoc_bodies(text: str) -> str:
    """A here-document's body is data for the command that reads it — a commit message quoting a kill is not a
    kill — so it is dropped when _drop_bodies is sure of it. Unless a shell may read it (`bash <<'EOF'`, `cat <<'EOF' |
    sh`, eval, or a word the guard cannot read behind a program it does not know: _expands_outside_reader): then the
    body is code, and it and what follows are kept to be judged. A shell run as a command anywhere else in the command
    keeps every body too: a compound command's closing line pipes its whole block, here-documents included, into the
    shell (`if true; then` NL `cat <<'n'` NL `kill N` NL `n` NL `fi | sh` runs the kill; review of #612, round 4,
    pre-existing), and which closer ends which block is bash's to say (_runs_a_shell). A commit message quoting a
    kill beside a later `bash x.sh` is then a rephrase."""
    rest = _drop_bodies(text, lambda line: not SHELLS.search(line) and not _expands_outside_reader(line))
    return text if rest != text and (_runs_a_shell(rest) or _may_alias(rest)) else rest


def _blank_quoted(text: str) -> str:
    """The text with what bash does not split or expand blanked to `_`: comments gone (strip_non_arguments), and each
    quoted span and backslash-escaped character replaced, read the way heredoc_operators reads quotes, so a `$` or a
    word this leaves is one the shell sees unquoted."""
    s, out, i, quote = strip_non_arguments(text), [], 0, None
    while i < len(s):
        c = s[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 1
            elif c == quote:
                quote = None
            out.append("_")
        elif c == "\\":
            i += 1
            out.append("_")
        elif c in "'\"":
            quote = c
            out.append("_")
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _expands_outside_reader(line: str) -> bool:
    """Whether an opening line holds an unquoted `$` (or backtick) in a simple command that is no data reader by its
    exact name, or in a file a data reader writes. Such a word may be the shell that reads the body behind a wrapper the
    guard knows nothing of (`ionice -c3 $SHELL <<'X'`, `cat <<'X' | flock /tmp/l $SHELL`), which the `$` in
    OPENS_SYNTAX refused until a data reader's `--to $P` had to pass (review of #694, round 1 F1). The exact name, not
    the basename: `./cat` is any program. A reader's redirection target or tee operand counts as well: the file it
    names is one _runs_what_it_writes cannot match by name, and a later `$f` behind a wrapper it does not know runs it
    (review of #694, round 2 F1). Quoted, the `$` is hidden from this scan (`cat > "$f"`, `mywrap "$SHELL"`, not
    covered); behind a prefix or RUN_WRAPPERS (`ionice -c3 "$SHELL"`) _runs_what_it_writes still reads it."""
    blank = _blank_quoted(line)
    # The whole line, before the split on | and &, which would take `>|` and `&>` apart.
    if any(re.search(r"[$`]", m.group(1)) for m in WRITE_REDIRECT.finditer(blank)):
        return True
    for piece in re.split(r"[|;&\n]", blank):
        words = piece.split()
        if not words:
            continue
        if words[0] == "tee":
            # A word's head before its first < or >: bash ends `$f` at the operator glued to it (`tee $f<<'X'`,
            # `tee $f>/dev/null`; review of #694, round 3 F1), and a redirect's own target is WRITE_REDIRECT's.
            words = _tee_files([h for h in (re.split(r"[<>]", w)[0] for w in words[1:]) if h])
        elif words[0] in DATA_READERS:
            continue
        if any(re.search(r"[$`]", w) for w in words):
            return True
    return False


# What runs a block it is piped or handed as a command: the shells of SHELLS, `.` as a command word only (`find .` is a
# directory).
BLOCK_SHELLS = NESTED | {"source", "."}
# A wrapper's operand that is no command: a duration (`timeout 5`) or an assignment (`env A=1`).
WRAPPER_OPERAND = re.compile(r"\d[\d.]*[smhd]?|[A-Za-z_][A-Za-z0-9_]*=.*")


SYSTEM_BIN = ("/bin/", "/usr/bin/", "/usr/local/bin/")


def _system_reader(word: str) -> bool:
    """A data reader, echo or printf by its bare name or at a system bin path. Not the bare basename: a reader's name
    at any other path (`./grep`, `/tmp/x/cat`) is any program, as _expands_outside_reader reads `./cat`. Narrower
    than _data_only, which reads every command word by its basename: a reader in a directory not listed here
    (`/usr/sbin/grep`, `/snap/bin/grep`) beside a dropped body is judged though _data_only calls it data. The safe
    side on purpose, pinned in the tests: a false deny is a rephrase, a dropped kill runs (review of #694, round 5
    F9)."""
    readers = DATA_READERS | {"echo", "printf"}
    # The directory compared whole, not as a prefix: `/usr/bin/../../tmp/x/grep` and `/usr/bin/sub/grep` are elsewhere
    # (review of #694, round 5 F8).
    return word in readers or (os.path.dirname(word) + "/" in SYSTEM_BIN and os.path.basename(word) in readers)


def _command_word(words: list[str]) -> int:
    """The index of a simple command's command word: past compound keywords (and `time -p`), assignments and the
    prefixes the guard knows with their options."""
    i = 0
    while i < len(words) and (words[i] in COMPOUND or WRAPPER_OPERAND.fullmatch(words[i])):
        # time's one option, so `time -p grep sh notes` has grep as its command word.
        i += 2 if words[i] == "time" and words[i + 1:i + 2] == ["-p"] else 1
    while i < len(words) and os.path.basename(words[i]) in PREFIXES:
        takes = VALUE_OPTIONS.get(os.path.basename(words[i]), set())
        i += 1
        while i < len(words) and (words[i].startswith("-") or WRAPPER_OPERAND.fullmatch(words[i])):
            i += 2 if words[i] in takes else 1
    return i


# The builtins that assign a variable they are given by name: with an expansion among their words, the name may be
# BASH_ALIASES, spelled so no word holds it (`y=ALIASES; declare -n r=BASH_$y; r[x]=sh`).
NAMING_BUILTINS = {"declare", "typeset", "local", "export", "readonly", "read", "mapfile", "readarray"}
# Those whose words are `name=value`: only the name may be BASH_ALIASES, so a `$` in a value (`export
# PATH="$HOME/bin:$PATH"`) names nothing (review of #902, round 1 F2), unless the command declares a nameref
# anywhere. Assigning to a nameref that has no target yet sets its target, so after `declare -n s` the value of a
# later `s=BASH_$y`, `export s=BASH_$y` or `declare s=BASH_$y` names the variable s stands for, and a
# following `s=sh` defines an alias (review of #902, round 2 F7, each read back in bash 5.3). Which later word
# assigns to the nameref is not worth reading out, so any -n among these builtins' words keeps every body judged;
# read's and mapfile's -n is a count and makes no nameref. Brace expansion and a glob build a word no word holds
# (`-{n,g}`, `?n` beside a file named -n, `BASH_{ALIASE,}S[q]`); a list of such spellings lost to a new one in
# each of three review rounds (#902, F7), so the rule is a shape: every word these builtins are given is a plain
# option, or before any `=` (or `+=`) a bare identifier; any other word may be -n or BASH_ALIASES. A subscript is
# not plain: a quote in the name or the `=` stops bash reading the word as an assignment, so `BASH_ALIASE[S]'='sh`
# is a glob, matching a file named `BASH_ALIASES=sh`, and quote removal leaves no trace of it (#902 round 5).
ASSIGNING_BUILTINS = {"declare", "typeset", "local", "export", "readonly"}
NAMEREF_OPTION = re.compile(r"-[A-Za-z]*n[A-Za-z]*")
# `-` alone is `local -` (save the shell's options), `--` the end of options; neither can become -n.
PLAIN_OPTION = re.compile(r"[-+][A-Za-z]*|--")
ASSIGNED_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?")
# mapfile's -C names a command it runs for each line read, `builtin alias` as well as any other (#902 round 5).
MAPFILE_CALLBACK = re.compile(r"-[A-Za-z]*C.*")
# read's and mapfile's words are option values too (`read -n 1`, `read -d ''`), so no shape holds for them: an
# expansion, a brace or a glob character in any of them is what may make a name (`read BASH_{ALIASE,}S <<< sh`).
READ_EXPANSION = re.compile(r"[$`{*?\[]")
# A command word bash may make into another by expansion, brace expansion or a glob (`$a`, `{al,}ias`, `al?as`);
# `[` and `[[` are tests (a group's `{` and `}` are COMPOUND, never a command word).
EXPANDING_WORD = re.compile(r"[$`{}\[\]*?]")


def _may_alias(rest: str) -> bool:
    """Whether `rest` (the command with its dropped bodies left out) may define an alias. The Bash tool's shell
    expands aliases (its snapshot sets expand_aliases, read back 2026-12-16), and bash expands one on every line read
    after its definition, inside the harness's eval as well: `alias x='{'` NL `x` NL `cat <<'n'` NL … NL `n` NL
    `} | sh` ran the body, and `alias x=sh` NL `cat <<'n' | x` hands it to a shell no reading of the opening line
    can see (j1057; #689 round 4, pre-existing). Which name an alias makes is the shell's to say, so any definition
    keeps every body judged: `alias` or BASH_ALIASES as any word, quotes and backslashes removed (`'al'ias`,
    `\\alias`, `builtin alias`, `printf -v 'BASH_ALIASES[x]' sh`); a command word bash may expand into another
    (`$a x=sh`, `{al,}ias x=sh`; which also catches `} | "$SHELL"`, a shell _runs_a_shell cannot read); an assigning
    builtin given -n in any segment, since a nameref turns any later assignment to it, plain or builtin, into one
    whose value names a variable, or given a word that is neither a plain option nor a plain name (ASSIGNING_BUILTINS
    says how); read or mapfile given an expansion, brace or glob character; printf -v; or mapfile -C. The cost,
    accepted: such a word beside a data reader's quoted kill (`echo alias`, `$PY x.py`, `read -r "$v"`, `read -p
    'go? '`, `export -n v`, `declare a[0]=1`) keeps the kill judged, which is a rephrase. An alias already in the
    snapshot (grep, which, egrep …) names no shell."""
    for words in segments(rest):
        plain = [re.sub(r"[\\'\"]", "", w) for w in words]
        if any(w == "alias" or "BASH_ALIASES" in w for w in plain):
            return True
        i = _command_word(plain)
        if i >= len(plain):
            continue
        word, args = plain[i], plain[i + 1:]
        if word not in {"[", "[["} and EXPANDING_WORD.search(word):
            return True
        if word in ASSIGNING_BUILTINS:
            if any(NAMEREF_OPTION.fullmatch(a) if PLAIN_OPTION.fullmatch(a)
                   else not ASSIGNED_NAME.fullmatch(a.split("=", 1)[0]) for a in args):
                return True
        elif word in NAMING_BUILTINS and any(READ_EXPANSION.search(a) for a in args):
            return True
        if word == "printf" and any(a.startswith("-v") for a in args):
            return True
        if word in {"mapfile", "readarray"} and any(MAPFILE_CALLBACK.fullmatch(a) for a in args):
            return True
    return False


def _runs_a_shell(rest: str) -> bool:
    """Whether `rest` (the command with its dropped bodies left out) may hand a block to a shell: a shell as the
    command word of any simple command, behind compound keywords (and `time -p`), assignments and the prefixes the
    guard knows with their options; or a shell's name as any word of a simple command that is no data reader, echo or
    printf by its bare name or in a system bin directory (_system_reader: `/usr/bin/grep sh notes` is data, review of
    #694 round 3 F7; `./grep` is any program, round 4 F8), which a wrapper the guard does not know may run (`fi | ionice -c3 sh`, `fi | flock /tmp/l sh`; review of
    #694, round 2 F6). Read on the quote-blanked, comment-free text: `grep sh notes`, `# then sh` and a quoted "bash"
    in an argument run nothing, and searching the raw text for the names denied data-only commands main passes
    (review of #694, round 1 F2). The cost, accepted: a shell's name as another program's argument (`ls ~/sh`, pinned
    in the tests, or `which bash`) beside a dropped body keeps it judged, since that program may be the wrapper. `.` and `source` only as the command word: no wrapper execs a builtin, and `git
    add .` is common. A quoted shell (`fi | "bash"`) is not seen here, and a variable one (`fi | $SHELL`) is
    _may_alias's; a `{` or `(` left open on its line is caught by heredoc_operators instead. Linear in the text: a
    regex here once crossed every blank line from every line start (review of #694, round 1 F3)."""
    for words in segments(_blank_quoted(rest)):
        i = _command_word(words)
        if i < len(words) and os.path.basename(words[i]) in BLOCK_SHELLS:
            return True
        if i < len(words) and not _system_reader(words[i]) \
                and any(os.path.basename(w) in NESTED for w in words[i + 1:]):
            return True
    return False


# Who may take a here-document whose body is then no command for the raw-text searches (kills, pid_candidates,
# kill_operands): programs that print, store or send the text and never run any of it. An allowlist because it is the
# safe side: a reader not on it — an interpreter (`python3 - <<X` running subprocess.run(["kill", …])), a pipe into
# one, an unknown tool, a prefix such as `env cat` — keeps its body judged as text, and a false deny there is a
# rephrase. Observed: an agent composing a gzcoord-send body that reported a watch's pid was denied as killing it
# (j866 / OBSERVATION 01a1d8ab). Not git or gh: an alias runs a shell on the stdin (`git -c alias.x='!sh' x`, `gh
# alias set --shell`), which neither SHELLS nor tool_commands sees; a commit message naming a watch's pid is a
# rephrase. Not sort: `sort --compress-program=sh` runs what it sorts (review of #612, round 2 F9). grep, wc, head and
# tail print what they read (review of #612: `grep -c x <<'X'` was denied); tee writes only where _writes_file allows.
DATA_READERS = {"cat", "tee", "grep", "wc", "head", "tail", "gzcoord-send", "gzcoord-compose", "gzmsg"}
# What joins the simple commands of a data-only input: a newline, ;, &&, ||, | and |&. A lone & is not among them.
DATA_JOINS = re.compile(r"\n|&&|\|\||\|&?|;")
# What a data-only input may not hold outside quotes: a group or subshell that can redirect a whole block (`{` NL
# `cat <<'X'` … `X` NL `} > k.sh` NL `bash k.sh`, review of #612, round 2 F5), a substitution (`$(`, `<(`,
# backticks), a lone & (a background job), and a quote left over once the balanced ones are blanked.
DATA_FORBIDDEN = re.compile(r"[(){}`'\"]|(?<![&>|<])&(?![&>])")
QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")
# A redirection that opens a file for writing, and its target: `>`, `>>`, `>|`, `&>`, `&>>`, and `>&` before a word
# that is no fd. `>&2` and `2>&1` duplicate an fd and write no file.
WRITE_REDIRECT = re.compile(r"(?:&>>?|>>?\|?(?!&)|>&(?![\d-]))\s*([^\s;&|()<>]*)")
# Where a write keeps nothing a later command could run.
NO_FILE = {"/dev/null", "/dev/stdout", "/dev/stderr"}
# A backslash-newline bash joins: one after an even run of backslashes is a literal backslash and a newline.
CONTINUATION = re.compile(r"(?<!\\)((?:\\\\)*)\\\n")


def _writes_file(text: str, pieces: list[list[str]]) -> bool:
    """Whether a data-only input stores anything where a later command can run it: a redirection to a file, or a
    file operand of tee. `cat > k.sh <<'X'` NL `kill N` NL `X` NL `bash k.sh` passed with the body dropped (review of
    #612, P3), and so did `exec > k.sh` on a line of its own (round 2 F5). `text` has its quotes blanked, so a quoted
    target counts as a file."""
    if any(m.group(1) not in NO_FILE for m in WRITE_REDIRECT.finditer(text)):
        return True
    for words in pieces:
        if words and os.path.basename(words[0]) == "tee":
            skip, options = False, True
            for w in words[1:]:
                if skip:
                    skip = False
                elif "<" in w or ">" in w:
                    # An operator standing alone (`<< X`, `> f`) takes the next word as its own.
                    skip = w.rstrip("-") and set(w.rstrip("-")) <= set("<>&|")
                elif options and w == "--":
                    options = False
                elif not (options and w.startswith("-")) and w not in NO_FILE:
                    return True
    return False


# What runs a file or a text it is given: the shells of NESTED, the interpreters, `source` and `.`.
RUNNERS = NESTED | {"perl", "ruby", "node", "source", "."}
# Programs that run a command they are given, beside PREFIXES, for _runs_what_it_writes alone: every word behind one is
# a candidate for the command it runs, as behind a prefix, so `ionice -c3 "$f"` and `chrt -f 1 k` reach the written
# file (j920). Named rather than inferred: `ionice -c3 k` and `chmod 755 k` have one shape, and reading every unknown
# program's operands as a command would deny `gh pr comment --body-file notes.md` after a notes file was written. Kept out
# of PREFIXES, which also steers the kill reading (kill_after_prefixes, TOOL_NAMES) and _runs_a_shell.
RUN_WRAPPERS = {"flock", "ionice", "chrt", "taskset", "numactl", "strace", "ltrace", "valgrind", "watch", "su",
                "runuser", "doas", "setpriv", "unshare", "nsenter", "chroot", "firejail", "systemd-run", "xvfb-run",
                "script", "entr", "parallel"}
# Programs that run a string as shell text (su -c, runuser -c, sg's command, trap's action) or run the words after
# them, for _kills_as_command: their quoted word holds the kill bash later runs, which no word reader here splits
# (review of #906, F2). sg is not in RUN_WRAPPERS, whose members also decide what reaches a written file.
STRING_RUNNERS = RUN_WRAPPERS | {"sg", TRAP}
# Written names outside [\w.-] (`k@x`, `a b`) are searched as one alternation; a real command writes a handful, so past
# this many _mentions fails closed rather than spend the hook's budget (codex round 5 of #637, F1).
ODD_NAMES_CAP = 32
INTERPRETER = re.compile(r"python[\d.]*")


def _tee_files(operands: list[str]) -> list[str]:
    """tee's file operands: a word starting with `-` is an option until a `--`, and every word after it is a file
    (`tee -- -k.sh` writes `-k.sh`)."""
    files, options = [], True
    for w in operands:
        if options and w == "--":
            options = False
        elif not (options and w.startswith("-")):
            files.append(w)
    return files


# Words that open or close a keyword compound. A redirection on its closer (`fi <<'X'`, `done <<'X'`, `esac <<'X'`)
# feeds every command inside the block, which segments() splits into commands of their own.
KEYWORD_BLOCK = COMPOUND | {"fi", "done", "esac", "case", "for", "select", "function"}


def _receivers(line: str) -> list[list[str]]:
    """The simple commands of an opening line that receive its here-document's body for certain: the one holding the
    `<<`, and each one piped after it (`cat <<'X' | dd of=k`), which may store the body under an operand's name. Only
    these are spared the `/` check on their operands in _runs_what_it_writes (`cp /dev/stdin k.sh` names the store).
    The rest of the line (`&& chmod +x k.sh && flock /tmp/l ./k.sh`) is an ordinary command: judging the whole line
    as the store let a path-run behind a wrapper there pass (j920)."""
    marks: list[tuple[str, bool]] = []
    out, piped = [], False
    for words, (before, heredoc) in zip(segments(line, marks), marks):
        # No parenthesis or brace group: heredoc_operators reads no line with one beside a `<<`, so such a line never
        # opens a body. A keyword compound it does read is widened in _store_segments, never here.
        piped = heredoc or (piped and before in ("|", "|&"))
        if piped:
            out.append(words)
    return out


def _store_segments(line: str) -> list[list[str]]:
    """The simple commands of an opening line that may store its here-document's body: its _receivers, or, failing
    closed, every command of a line that holds a keyword compound. A `<<` on the closer of a block written on that one
    line (`if true; then dd of=k; fi <<'X'`) reaches every command in it, and telling which commands the block holds
    would take a parser of bash's grammar (review of #820, F1). A block opened on an earlier line is not seen: only
    the line holding the `<<` is an opener (_drop_bodies). This set only adds denials (whether a body is stored, the
    narrow written names): it never spares a command a check, since a keyword anywhere on the line (`time -p true`)
    would spare `mywrap ./k.sh` beside it (review of #820, F6)."""
    parsed = segments(line)
    if any(words and words[0] in KEYWORD_BLOCK for words in parsed):
        return parsed
    return _receivers(line)


def _written_names(rest: str, rest_segments: list[list[str]], openers: list[str]) -> tuple[set[str], set[str]]:
    """The base names of the files a command may write, as two sets (wide, narrow). Both hold each redirection's
    target (a `cat <<'X' > k.sh` as well as `cat > k.sh <<'X'`) and each file operand of tee (`tee k.sh <<'X'`), read
    from the text with its bodies dropped, as _writes_file reads them; and, failing closed, every operand of a command
    that receives a dropped body (_store_segments of each line in `openers`) and is no pure data reader: `cp /dev/stdin
    k.sh <<'X'` and `dd of=k.sh <<'X'` store the body as well, and the guard knows no program's way of naming its
    output, so each operand (and the value of a `key=value` one) counts. The wide set adds the operands of every other
    non-reader on an opening line, since one of them may copy the file to a new name (`cat > k.sh <<'X' && cp k.sh k &&
    nohup k`, review of #820, F2); _runs_what_it_writes looks for it in command position and behind a prefix, as before
    j920. The narrow set is the only one looked for behind RUN_WRAPPERS, where every word is a candidate: with the wide
    set, `cat > notes <<'X' && ionice -c3 cargo build` would make `cargo` a written name and its run a run of the file.
    One pass per line: a command of thousands of words stays linear."""
    names = [m.group(1) for m in WRITE_REDIRECT.finditer(rest)]
    for words in rest_segments:
        tee = next((i for i, name in enumerate(words) if os.path.basename(name) == "tee"), None)
        if tee is not None:
            names += _tee_files(words[tee + 1:])
    wide, narrow = list(names), names
    for line in openers:
        store = {tuple(words) for words in _store_segments(line)}
        for words in segments(line):
            if words and os.path.basename(words[0]) not in DATA_READERS:
                operands = [n for w in words[1:] if not w.startswith("-") for n in (w, w.partition("=")[2])]
                wide += operands
                if tuple(words) in store:
                    narrow += operands
    nowhere = {os.path.basename(f) for f in NO_FILE}

    def bases(found: list[str]) -> set[str]:
        return {n for n in (os.path.basename(re.sub(r"['\"\\]", "", n)) for n in found) if n and n not in nowhere}
    return bases(wide), bases(narrow)


def _is_runner(w: str) -> bool:
    base = os.path.basename(w)
    return base in RUNNERS or bool(INTERPRETER.fullmatch(base))


def _mentions(names: set[str]):
    """A test for whether a word mentions one of `names` as a whole word (not inside a longer name: the characters
    `[\\w.-]` on either side join it to one). A name made of those characters only is found among the word's maximal
    runs of them, a set lookup, so thousands of names cost the words and not their product; any other name is searched
    as a pattern. Past ODD_NAMES_CAP such names every word counts as a mention, failing closed: an alternation of
    thousands, tried at each character of each word, took a crafted command past the hook's 5 s budget, where no
    decision is a pass (codex round 5 of #637, F1)."""
    plain = {n for n in names if re.fullmatch(r"[\w.-]+", n)}
    odd = sorted(names - plain, key=len, reverse=True)
    if len(odd) > ODD_NAMES_CAP:
        return lambda w: True
    pattern = re.compile(r"(?<![\w.-])(?:" + "|".join(map(re.escape, odd)) + r")(?![\w.-])") if odd else None
    return lambda w: any(t in plain for t in re.findall(r"[\w.-]+", w)) or bool(pattern and pattern.search(w))


def _runs_what_it_writes(rest: str, openers: list[str]) -> bool:
    """Whether the command, its here-document bodies dropped, may run a file it wrote. Judged on the whole command,
    never segment by segment, and it fails closed, because three review rounds each found a spelling past a rule that
    tried to say which word names the file or which segment runs it. The command stores a body when a redirection or
    a tee operand names a file (_written_names), or when a command that receives a dropped body (_store_segments) is no
    pure data reader (not DATA_READERS: `sort -ok.sh`, `cp /dev/stdin k.sh`, `dd of=k.sh`, `git commit -F-`), which may
    store it under a name the guard cannot read. Then the body stays judged when ANYWHERE in the rest of the command
    there is
    - a runner word: a shell, an interpreter, `source`, `eval`, in any position and any segment and in any
      whitespace-separated part of a word (`env -S 'bash k.sh'`), so a stdin inherited from a group, a subshell, a loop
      or `exec <` (`( bash -s x ) < k.sh`) is no way out; or `.`, or `exec`, as a command word, or `.` behind a prefix
      (`command . k.sh`);
    - a word with a `/` in a segment whose first word is no pure data reader: `./k.sh`, `"$PWD/k.sh"`, `timeout 5
      ./k.sh`, and `flock /tmp/l ./k.sh` or `mywrap ./k.sh`, whatever the wrapper. A command that receives the body
      (_receivers) is judged by its command position alone, since its operands (`cp /dev/stdin k.sh`) name the
      store; the rest of its opening line is judged as any other line (`cat > k.sh <<'X' && flock /tmp/l ./k.sh`, j920),
      a keyword compound's commands on it included (`cat > k.sh <<'X'; case x in x) mywrap ./k.sh;; esac`);
    - a word the guard cannot read ($f, a substitution) in command position, by the same reckoning (behind a prefix
      such as `timeout 5` or `sudo`, or a wrapper in RUN_WRAPPERS such as `ionice -c3`, any of its words);
    - a mention of a written file's name, whole-word, in command position or anywhere behind a prefix (the wide set of
      _written_names, which holds an opening line's other operands: `cat > k.sh <<'X' && cp k.sh k && nohup k`) or a
      RUN_WRAPPERS wrapper (the narrow set): the file run by its bare name from a PATH directory (`chmod +x
      ~/.local/bin/k && nohup k`, `env PATH=. k.sh`, `chrt -f 1 k`).
    The cost, accepted: a command that writes a file from a here-document and also holds any runner word, an argument
    included (`python3 t.py`, `grep bash notes.txt`, `echo hi | python3`), or any `/` word outside a data reader or a
    command that receives the body (`./other.sh`, `ls /tmp`, `cd /repo && ls`, `cd /repo && git commit -F - <<'EOF'`,
    `cd /repo && gh pr create --body-file - <<'EOF'`, `mkdir -p /tmp/x`, `chmod +x ./k.sh`, and a store inside a
    keyword compound whose closer carries the `<<`, `case x in x) cp /dev/stdin k;; esac <<'X'`: only the closer is
    a receiver, so the `cp` is judged whole although bash feeds it the body), or a file named like a
    command it holds (`cat > cat`), or behind a
    run-wrapper a `$` word or a written name that is not the file run (`flock "$LOCK" make`, `ionice -c3 git commit -F -
    <<'EOF'`, whose `commit` the store's operands made a written name), or a prefix- or keyword-led command on the
    opening line (`cat > notes.txt <<'X' && timeout 60 cargo build`, `&& sudo make install`, `&& time make`, `&& if
    true; then make; fi`, `git commit -F - <<'EOF' && nohup make`, whose own operands the wide set made written names
    and which then mention themselves; the wide set is kept, since narrowing it releases the renames of review of #820,
    F2), keeps the body judged, a false deny and a rephrase. A write beside commands that are none of these (`chmod +x k.sh && cat k.sh`, `find .
    -name k.sh | grep k`, `ionice -c3 cargo build`, `gh pr comment 5 --body-file notes.md`) stays allowed.

    Not covered: the file under another name given on a later line (`cp k.sh j` there, then `nohup j`), or given on
    the opening line and run by that name behind a run-wrapper (`cat > k.sh <<'X' && cp k.sh k && ionice -c3 k`: the
    wide set there would deny `ionice -c3 cargo build`); an unreadable word or the bare written name behind a wrapper
    not in RUN_WRAPPERS (`mywrap "$f"`, `mywrap k`: reading every unknown program's operands as a command would deny
    `gh pr comment --body-file notes.md`); a program that runs a file and is no runner (`awk -f k.awk`); and a
    here-document on a keyword compound's closer whose block opens on an earlier line (`if true; then` NL `dd of=k`
    NL `fi <<'X'` … `nohup k`): only the line holding the `<<` is an opener, so the block's commands are no store."""
    parsed = segments(rest)
    wide, narrow = _written_names(rest, parsed, openers)
    # Whether a body is stored at all is the narrow set's: `cat <<'X' && cp a k` hands the body to cat alone. Only the
    # _receivers are spared the `/` check on their operands; the keyword-widened _store_segments add denials alone.
    stores = bool(narrow) or any(words and os.path.basename(words[0]) not in DATA_READERS
                                 for line in openers for words in _store_segments(line))
    opening = {tuple(words) for line in openers for words in _receivers(line)}
    if not stores:
        return False
    mention_wide, mention_narrow = _mentions(wide), _mentions(narrow)
    for raw in parsed:
        words = raw
        while words and (words[0] in COMPOUND or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0])):
            words = words[1:]
        if not words:
            continue
        prefixed = os.path.basename(words[0]) in PREFIXES
        # `.` and `exec` are runners as the command word only (`find .` is no run), or behind a prefix (`command .`).
        # Not behind RUN_WRAPPERS: a program execs no builtin, and `ionice -c3 find .` is common.
        if any(w2 != "." and _is_runner(w2) for w in words for w2 in w.split()) or words[0] in (".", "exec") \
                or (prefixed and "." in words[1:]):
            return True
        # Behind a prefix or a run-wrapper every word is a candidate for the command it wraps (`timeout 5 ./k.sh`,
        # `env -i $f`, `ionice -c3 "$f"`). A written name is looked for in the wide set in command position and behind a
        # prefix, in the narrow one behind a run-wrapper (_written_names).
        wrapped = os.path.basename(words[0]) in RUN_WRAPPERS
        position = words if prefixed or wrapped else words[:1]
        if any("$" in w or "`" in w for w in position) or any(mention_wide(w) for w in (words if prefixed else words[:1])) \
                or (wrapped and any(mention_narrow(w) for w in words)):
            return True
        if any("/" in w for w in (position if tuple(raw) in opening or words[0] in DATA_READERS else words)):
            return True
    return False


def _data_only(rest: str) -> bool:
    """Whether the whole input, its bodies dropped, is data readers and nothing else: every simple command's first
    word a DATA_READERS program by its basename, joined only by DATA_JOINS, nothing DATA_FORBIDDEN or UNREADABLE_LINE
    outside quotes, and no file written (_writes_file). A command that is no reader — exec, eval, source, `.`, a
    shell, an assignment, a redirection before the command word — fails on its first word. Read on the whole input,
    not the opening line: a block's redirection or an exec on another line stores the body as well."""
    if UNREADABLE_LINE.search(rest):
        return False
    blank = QUOTED.sub("_", strip_non_arguments(CONTINUATION.sub(r"\1", rest)))
    if DATA_FORBIDDEN.search(blank):
        return False
    pieces = [p.split() for p in DATA_JOINS.split(blank)]
    return all(os.path.basename(p[0]) in DATA_READERS for p in pieces if p) and not _writes_file(blank, pieces)


def drop_data_heredoc_bodies(text: str) -> str:
    """drop_heredoc_bodies, narrowed for the searches that read the raw text: the bodies _drop_bodies is sure of are
    dropped only when what is left of the whole input is data readers alone (_data_only); otherwise nothing is.
    drop_heredoc_bodies's own callers (tool_commands, lift, unevaluated) keep the broader drop, and the refusals of
    what the guard cannot read drop an interpreter's program on top of it (shell_view)."""
    rest = _drop_bodies(text, lambda line: True)
    return rest if rest != text and _data_only(rest) else text


# Interpreters whose here-document, on their stdin as the program, is their own language and never bash's.
STDIN_INTERPRETERS = {"perl", "ruby", "node"}
# An option that makes something other than stdin the program (python -c/-m, perl and ruby -e/-E/-n/-p, node -e/-p),
# after which the body is data to a program the guard does not read, which may hand it to a shell.
PROGRAM_OPTION_LETTERS = set("cemnpE")
# The prefixes _past_prefixes walks to an interpreter: PREFIXES, and of RUN_WRAPPERS those whose options VALUE_OPTIONS
# reads (ionice).
WALKED_PREFIXES = PREFIXES | (RUN_WRAPPERS & VALUE_OPTIONS.keys())
# A function of an interpreter's name, or of a prefix walked to one, defined in the command, runs whatever its body
# says (`python3(){ sh; }`, `timeout(){ sh; }`): a function comes before a builtin and a program alike.
_DEFINABLE = r"(?:python[\d.]*|perl|ruby|node|" + "|".join(map(re.escape, sorted(WALKED_PREFIXES))) + ")"
DEFINES_INTERPRETER = re.compile(rf"(?:\bfunction\s+|(?<![\w.-])){_DEFINABLE}\s*\(\s*\)|"
                                 rf"\bfunction\s+{_DEFINABLE}(?![\w.-])")


# A prefix behind which a here-document never reaches the program as its stdin program: xargs reads the body itself
# and builds command lines of it; builtin runs no interpreter.
NOT_STDIN_PREFIXES = {"xargs", "builtin"}
# A prefix's options that make it run a shell, or something other than the word after them: sudo -s/-i (a shell),
# -e (sudoedit), -l (a listing); env -S (a split string, `env -S'sh -s'`). Read per prefix: `timeout -s` is a signal.
SHELL_OPTIONS = {"sudo": (set("siel"), {"--shell", "--login", "--edit", "--list"}),
                 "env": (set("S"), {"--split-string"})}
DURATION = re.compile(r"\d[\d.]*[smhd]?")
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*")


def _bare_or_system(word: str) -> bool:
    """A program by its bare name or at a system bin path (_system_reader's rule: `./python3` is any program)."""
    return word == os.path.basename(word) or os.path.dirname(word) + "/" in SYSTEM_BIN


def _past_prefixes(words: list[str]) -> list[str] | None:
    """The words from the program a chain of known prefixes runs (`timeout 60 python3 -` gives `python3 -`), or None
    when the chain cannot be read surely. Stricter than _command_word and kill_after_prefixes, which skip generously
    to find a kill or a shell: here a word skipped wrongly takes a shell's body for an interpreter's program and drops
    it. So it fails closed on: a walked word holding an expansion (EXPANDING_WORD), a prefix not by its bare name or
    at a system bin path, a prefix that never hands the body on (NOT_STDIN_PREFIXES), an option that runs a shell
    (SHELL_OPTIONS), a duration anywhere but after timeout or an assignment anywhere but after env. A function named
    like one of them is drop_interpreter_bodies's to catch (DEFINES_INTERPRETER). The prefixes are WALKED_PREFIXES:
    PREFIXES, and of RUN_WRAPPERS those whose options VALUE_OPTIONS reads (ionice): su, runuser, script and chroot take
    a first operand that is no program and run a shell on stdin (`su python3 - <<'X'` is user python3's shell reading
    the body), flock, chrt and taskset a lock file, a priority or a mask, and parallel, like xargs, reads its stdin."""
    while words:
        word, name = words[0], os.path.basename(words[0])
        if name not in WALKED_PREFIXES:
            return words
        if EXPANDING_WORD.search(word) or not _bare_or_system(word) or name in NOT_STDIN_PREFIXES:
            return None
        takes = VALUE_OPTIONS.get(name, set())
        letters, longs = SHELL_OPTIONS.get(name, (set(), set()))
        i = 1
        while i < len(words) and words[i].startswith("-") and words[i] != "-":
            w = words[i]
            i += 1
            if EXPANDING_WORD.search(w):
                return None
            if w == "--":
                break
            if w.startswith("--"):
                if w.split("=", 1)[0] in longs:
                    return None
                if w in takes:
                    if i >= len(words) or EXPANDING_WORD.search(words[i]):
                        return None
                    i += 1
                continue
            for k, c in enumerate(w[1:], 1):
                if c in letters:
                    return None
                if "-" + c in takes:
                    # The rest of the cluster is the value (`-c3`, `-uroot`); none left, the next word is.
                    if not w[k + 1:]:
                        if i >= len(words) or EXPANDING_WORD.search(words[i]):
                            return None
                        i += 1
                    break
        if name == "timeout":
            if i >= len(words) or not DURATION.fullmatch(words[i]):
                return None
            i += 1
        while name == "env" and i < len(words) and ASSIGNMENT.fullmatch(words[i]):
            if EXPANDING_WORD.search(words[i]):
                return None
            i += 1
        words = words[i:]
    return words


def _feeds_interpreter(line: str) -> bool:
    """Whether every simple command of an opening line that holds a `<<` is an interpreter by its bare name or at a
    system bin path (_system_reader's rule: `./python3` is any program), directly or behind prefixes the guard reads
    surely (_past_prefixes: `timeout 60`, `nice -n 5`, `env X=1`, `command`, `ionice -c3`), reading its program from
    stdin: options free of PROGRAM_OPTION_LETTERS, then no operand or `-` (the words after `-` are the program's own
    arguments). Not `python3 k.py <<'X'`, whose body is k.py's data, which k.py may run."""
    marks: list[tuple[str, bool]] = []
    receivers = [words for words, (_, heredoc) in zip(segments(line, marks), marks) if heredoc]
    if not receivers:
        return False
    for words in receivers:
        while words and (words[0] in COMPOUND or ASSIGNMENT.fullmatch(words[0])):
            words = words[1:]
        words = _past_prefixes(words)
        if not words:
            return False
        word, base = words[0], os.path.basename(words[0])
        if not (word == base or os.path.dirname(word) + "/" in SYSTEM_BIN) \
                or not (base in STDIN_INTERPRETERS or INTERPRETER.fullmatch(base)):
            return False
        for a in words[1:]:
            if a == "-":
                break
            if not re.fullmatch(r"-[A-Za-z]+", a) or set(a[1:]) & PROGRAM_OPTION_LETTERS:
                return False
    return True


def drop_interpreter_bodies(text: str) -> str:
    """The text with the body of each quoted here-document an interpreter reads as its program emptied
    (_feeds_interpreter), its opening and delimiter lines kept: python, perl, ruby or node source is not bash, and
    bash's syntax read into it (a dict's braces, prose saying "kill the mutant", a markdown cell `| kill | $(…) |`) made
    the then-asks stop sessions (j1547, j1198, j1253, j1538, j1552). For the refusals of what the guard cannot read
    alone (shell_view, decision's held pattern, held pid and unevaluated expansion):
    the deny side's pid candidates and pgrep ground truth still read such a body, since python can
    `subprocess.run(["kill", …])`, and a false deny is a rephrase. A here-document of any other reader is kept whole
    and the scan goes on past its delimiter line. Fails closed as _strip_bodies does: an unquoted delimiter (bash
    expands `$(…)` and backticks in that body and joins its backslash-newlines), a line heredoc_operators cannot read,
    or a missing delimiter line keeps everything from there on; and nothing is emptied when what is left may define
    an alias (_may_alias) or a function named like an interpreter, either of which may make `python3` a shell.

    An accepted cost, left as it is (review of #906, §3): a program that shells out (`os.system('kill 4321{7,8}')`,
    whose /bin/sh is bash on Fedora and Qubes) gets its brace or `$'` expanded by that shell, which the unevaluated
    refusal no longer sees. Its literal pids are still denied by the pid path, which reads this body."""
    lines, out, i = text.split("\n"), [], 0
    while i < len(lines):
        end_of_line = _logical_end(lines, i)
        physical = lines[i:end_of_line]
        joined = "".join(p[:-1] for p in physical[:-1]) + physical[-1]
        out += physical
        i = end_of_line
        delims = heredoc_operators(joined)
        if delims is None or not all(quoted for _, _, quoted in delims):
            out += lines[i:]
            break
        interpreter = bool(delims) and _feeds_interpreter(joined)
        for strip_tabs, delim, _ in delims:
            end = next((j for j in range(i, len(lines))
                        if (lines[j].lstrip("\t") if strip_tabs else lines[j]) == delim), None)
            if end is None:
                out += lines[i:]
                i = len(lines)
                break
            out += lines[end:end + 1] if interpreter else lines[i:end + 1]
            i = end + 1
    view = "\n".join(out)
    if view == text or _may_alias(view) or DEFINES_INTERPRETER.search(view):
        return text
    return view


def shell_view(text: str) -> str:
    """What bash reads as shell, for the refusals of what the guard cannot read: interpreters' programs emptied (drop_interpreter_bodies), then the
    bodies drop_heredoc_bodies is sure are data dropped. A body a shell may read is kept as before."""
    return drop_heredoc_bodies(drop_interpreter_bodies(text))


def strip_non_arguments(text: str) -> str:
    """What bash does not pass to a command, removed outside quotes before
    the words are split: a comment (an unquoted '#' that starts a word, to
    the end of the line; a '#' inside a word is literal), and the fd number
    written against a redirection (`2>`, `1>&`). Quotes are tracked the way
    the shell does: nothing is special inside '…', and only a backslash is
    inside "…"."""
    out, i, n, quote = [], 0, len(text), None
    # A ')' that closes a $( … ) or $(( … )) ends a word, and a '#' after it
    # is literal (`$((1+1))#`); a ')' that closes a subshell is an operator,
    # and a '#' after it starts a comment (review of #70, the seventh
    # round). The depth of open substitutions tells the two apart.
    subst_depth, closed_subst = 0, False
    while i < n:
        c = text[i]
        if quote == "'":
            quote = None if c == "'" else quote
        elif quote == '"':
            if c == "\\" and i + 1 < n:
                out.append(c)
                i += 1
                c = text[i]
            elif c == '"':
                quote = None
        elif c == "\\" and i + 1 < n:
            out.append(c)
            i += 1
            c = text[i]
        elif c in "'\"":
            quote = c
        elif c == "$" and i + 1 < n and text[i + 1] == "(":
            subst_depth += 1
            out.append("$(")
            i += 2
            continue
        elif c == "(" and subst_depth:
            subst_depth += 1
        elif c == ")":
            closed_subst = subst_depth > 0
            subst_depth = max(0, subst_depth - 1)
        elif c == "#" and (i == 0 or text[i - 1] in " \t\n;&|(" or (text[i - 1] == ")" and not closed_subst)):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif c.isdigit() and (i == 0 or text[i - 1] in " \t\n;&|()"):
            j = i
            while j < n and text[j].isdigit():
                j += 1
            if j < n and text[j] in "<>":
                i = j          # the fd: the redirection follows, and goes below
                continue
        out.append(c)
        i += 1
    return "".join(out)


# The operators the lexer may glue into one punctuation token (`|<`, `|&`, `<(`, `>(`, `|(`), longest first, so that
# no word, and no boundary, hides inside one of them.
OPERATOR = re.compile(r"&>>|<<<|<<-?|>>|\|&|&&|\|\||;;|&>|>&|<&|<>|>\||[|;&\n()<>]")
BOUNDARIES = {"|", "||", "|&", ";", ";;", "&", "&&", "\n", "(", ")"}


def segments(piece: str, marks: list[tuple[str, bool]] | None = None) -> list[list[str]]:
    """The simple commands of a command line, each as its words, split on
    |, ;, &, newlines and a subshell's parentheses OUTSIDE quotes (splitting
    the raw text first made a quoted argument that mentions a kill a
    command of its own). A redirection — any operator holding < or >, `>|`
    and `)>` included — and the word after it are not arguments. A glued
    operator token (`|<`, `|&`, `<(`) is taken apart first, so a word after it
    still starts a segment of its own. A line the lexer cannot read (an
    unbalanced quote) is split on its plain separators. `marks`, when given, gets
    one (boundary before it, holds a `<<`) per segment, for _receivers; a line
    the lexer cannot read marks every segment as holding one."""
    lex = shlex.shlex(strip_non_arguments(piece), posix=True, punctuation_chars="();<>|&\n")
    lex.commenters = ""
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    out, cur = [], []
    try:
        toks = list(lex)
    except ValueError:
        out = [seg.split() for seg in re.split(r"[|;&\n]+", piece)]
        if marks is not None:
            marks += [("", True)] * len(out)
        return out
    skip, before, heredoc = False, "", False
    for tok in toks:
        if tok and set(tok) <= set("|;&\n()<>"):
            for op in OPERATOR.findall(tok):
                if op in BOUNDARIES:
                    out.append(cur)
                    if marks is not None:
                        marks.append((before, heredoc))
                    cur, before, heredoc = [], op, False
                    # A boundary ends a redirection that had no target; `<(` and `>(` open a command of their own.
                    skip = False
                elif "<" in op or ">" in op:
                    skip = True    # the redirection's target: a file, or the fd of >&1
                    heredoc |= op in ("<<", "<<-")
            continue
        if skip:
            skip = False
            continue
        cur.append(tok)
    out.append(cur)
    if marks is not None:
        marks.append((before, heredoc))
    return out


def kill_commands(command: str) -> list[list[str]]:
    """Each pgrep, pkill or killall in a command that kills at all, as its
    words from the tool on."""
    if not kills(command):
        return []
    return [w for w in tool_commands(command) if os.path.basename(w[0]) in ("pgrep", "pkill", "killall")]


PLACEHOLDER = re.compile(re.escape(SUBST) + r"(\d+)_")
# What a pid operand may be without being read: the pid of the job this
# very command last started, a process the command itself owns.
OWN_JOB = {"$!", "${!}"}
# A liveness probe sends no signal and is passed (the owner, 2026-10-17: a reviewer's `kill -0 $s` and the phone
# remit's own `s=$!; kill -0 $s` reached the owner as a question). Read from the sources of both kills a command can
# run — bash 5.3's builtin (builtins/kill.def) and util-linux 2.41's kill (misc-utils/kill.c): after the first signal
# a later -N is a process group, not a signal, but -s SIG, -sSIG, -n NUM, -nNUM (bash) and -s, --signal, --timeout N
# SIG (util-linux) set a signal wherever they stand, and `--` ends the options in both. So `kill -0 -- <anything>` is
# the probe: every later word is a pid or job given signal 0, whatever a variable holds, xargs or not. Nothing else
# is: an unquoted variable splits (x='-s KILL -1' makes kill -0 $x a kill -sKILL -1), and the words this guard reads
# have lost their quotes, so a "$x" cannot be told from a $x here. Judging that from the command's text was tried
# twice and passed a SIGKILL to -1 both times (review of #297, F1 in rounds 1 and 2): write the probe with --.


def _zero_probe(words: list[str]) -> bool:
    """`kill -0 -- <operands>`: signal 0, which signals nothing."""
    return words[1:3] == ["-0", "--"] and len(words) > 3


# The word kill as a command anywhere in the text (`/bin/kill`, `command
# kill`, inside any quoting or nested shell), not pkill, killall or a
# hyphenated name; and an integer-looking token, its sign dropped.
KILL_WORD = re.compile(r"(?<![\w.-])kill(?![\w.-])")
INTEGER = re.compile(r"(?<![\w.])[+-]?(\d{1,10})(?![\w.])")
MAX_PIDS = 512


def pid_candidates(command: str) -> list[int]:
    """Every integer-looking token, uncapped, in a command holding the word
    kill as bash reads it — in the raw text, with the quotes dropped, or
    as a command's unquoted word (`k''ill`, `\\kill`). Candidates come from
    every form: the raw text, the text with quotes dropped, and each
    unquoted word of every command read, nested ones included — `12''34`
    is 1234 to bash and 12, 34 to the raw text. Both texts leave out a
    data reader's here-document body (drop_data_heredoc_bodies): a message
    that reports a pid names no target."""
    text, commands = drop_data_heredoc_bodies(command), tool_commands(command)
    flat = unquoted(text)
    if not (KILL_WORD.search(text) or KILL_WORD.search(flat)
            or any(os.path.basename(w[0]) == "kill" for w in commands)):
        return []
    texts = [text, flat, *(word for words in commands for word in words)]
    return list(dict.fromkeys(int(m.group(1)) for t in texts for m in INTEGER.finditer(t)))


def kill_operands(command: str) -> tuple[list[int], list[str]]:
    """What the command may kill by pid: (every integer-looking token in a
    command that holds the word kill anywhere; the `kill` operands it
    cannot read). Reading bash's argument order let spellings through
    twice — a sticky `-0` before `-s TERM`, a payload after `bash -o
    pipefail` (round 2 of #242) — so every number counts, signals and
    values included: a number that is a protected pid by chance is a false
    deny, a rephrase. Unreadable is a variable (`$pid`, `$PPID`, `$$`) or a
    substitution other than one plain pgrep, whose answer the ground truth
    asks list-only; `$!` is the command's own job."""
    pids = pid_candidates(command)[:MAX_PIDS]
    # The resolved words too, as pid_candidates reads them: a split kill holding `$$` names no integer (review of
    # #300, F1).
    if not pids and not KILL_WORD.search(unquoted(drop_data_heredoc_bodies(command))) \
            and not any(os.path.basename(w[0]) == "kill" for w in tool_commands(command)):
        return [], []
    pieces, held = lift(command), []
    for words in tool_commands(command):
        if os.path.basename(words[0]) != "kill" or _zero_probe(words):
            continue
        for w in words[1:]:
            m = PLACEHOLDER.fullmatch(w)
            if w in OWN_JOB or (m and _plain_pgrep(pieces[int(m.group(1))])):
                continue
            if "$" in w or "`" in w or SUBST in w:
                held.append(PLACEHOLDER.sub("$(…)", w))
    return pids, held


def kill_groups(command: str) -> list[str]:
    """The negative operands of each `kill`: `-1` is every process the
    user may signal, `-N` a whole process group — either can hold the
    session. A negative number is read as a signal only as the first
    argument, and `-1` never (round 2 of #242). A 0 operand is the
    caller's own process group, which holds the shell running this very
    command (round 3). Every 0 is refused, also one that may be a
    signal value (`kill -s 0 <pid>`): bash also reads `kill <pid> -s 0`
    as group 0, and telling the two apart is the parsing this guard
    gave up (round 5); a false deny costs a rephrase (`kill -0 <pid>`).
    A liveness probe (_zero_probe) signals nothing, so its operands are none."""
    out = []
    for words in tool_commands(command):
        if os.path.basename(words[0]) != "kill" or _zero_probe(words):
            continue
        for i, w in enumerate(words[1:]):
            if (re.fullmatch(r"-\d+", w) and (w == "-1" or i > 0)) or re.fullmatch(r"\+?0+", w):
                out.append(w)
    return out


def kill_pids(command: str) -> list[int]:
    """The literal pids a `kill` in the command names (kill_operands)."""
    return kill_operands(command)[0]


def _plain_pgrep(piece: str) -> bool:
    """A substitution that is one pgrep with literal arguments: what it
    prints is what the ground truth asks, list-only."""
    cmds = [s for s in segments(piece) if s]
    return (len(cmds) == 1 and os.path.basename(cmds[0][0]) == "pgrep"
            and pgrep_argvs(cmds[0]) is not None)


def lift(command: str) -> list[str]:
    """The command's substitutions, then what is left of it: each $( … )
    (and `…`) is a command of its own, lifted out innermost first, and a
    numbered placeholder word left behind, so `pgrep -u "$(id -un)" -f P`
    keeps its pattern, `kill $(pgrep -f P)` yields the pgrep, and a kill's
    operand can say which substitution it reads. Here-document bodies
    first: a substitution inside one is data too."""
    pieces, rest = [], drop_heredoc_bodies(command)
    while True:
        m = re.search(r"[$<>]\(([^()]*)\)|`([^`]*)`", rest)
        if not m:
            break
        rest = rest[:m.start()] + f"{SUBST}{len(pieces)}_" + rest[m.end():]
        pieces.append(m.group(1) if m.group(1) is not None else m.group(2))
    return pieces + [rest]


def tool_commands(command: str) -> list[list[str]]:
    """Each killing tool (pgrep, pkill, killall, kill) in a command, as its
    words from the tool on: substitutions lifted, here-document bodies
    dropped, segments split, compound keywords, assignments and prefixes
    walked past; a nested shell's literal payload judged as a command of
    its own. The payload is not lifted again: lift() ignores quotes, so its
    substitutions were lifted with the outer command's, and their numbers
    stay the outer ones that kill_operands() reads."""
    return _tool_commands(lift(command), 0)


def _tool_commands(pieces: list[str], depth: int) -> list[list[str]]:
    out = []
    # A substitution lift() could not take out (`$(echo p; (true))`) leaves its text to segments(), which splits it
    # into words no command bash runs has; a spelled kill among them was read rightly only by accident, so every word
    # keeps the spelling alone (command_names `reach`; j1103, the differential's finding).
    parsed = not any(re.search(r"[$<>]\(|`", p) for p in pieces)
    for words in (seg for piece in pieces for seg in segments(piece)):
        if not words:
            continue
        # A kill behind a prefix is still the kill (review of #68):
        # `timeout 5 pkill -f P`, sudo, env, nohup, nice, xargs, exec, and
        # prefixes nested in each other. Walked a word at a time: each
        # prefix met makes ITS options the ones whose next word is a value,
        # so `sudo timeout -s kill 5 pkill -f P` skips timeout's signal and
        # finds pkill. Choosing the option set once, from the outer prefix
        # or merged across all, let a kill through three times (reviews
        # of #69: F3, N1, M1).
        # A compound command's keywords and a leading assignment are not the
        # command: `{ pkill …; }`, `then pkill …`, `x=1 pkill …` (re-review
        # of #70, pre-existing).
        while words and (words[0] in COMPOUND or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0])):
            words = words[1:]
        if not words:
            continue
        reach = parsed
        fed = False
        if {os.path.basename(n) for n in command_names(words[0])} & PREFIXES:
            head = words
            words, reach = kill_after_prefixes(words, reach)
            if not words:
                continue
            # An option value spelt xargs (`sudo -u xargs pkill …`) counts too: a false deny, a rephrase.
            fed = any("xargs" in {os.path.basename(n) for n in command_names(w)}
                      for w in head[:len(head) - len(words)])
        # Each tool the command word may run is judged (command_names).
        for name in command_names(words[0], reach):
            if os.path.basename(name) in NESTED | {TRAP}:
                if depth < NESTED_DEPTH and len(words) > 1:
                    # trap's words are never joined: its signal names after the action would read as kill's operands
                    # (`trap 'kill' 0` is no kill of group 0); which word is the action is its options' to say, so
                    # each is judged.
                    joined = [] if os.path.basename(name) == TRAP else [" ".join(words[1:])]
                    texts = list(dict.fromkeys([*joined, *words[1:]]))
                    out += _tool_commands([drop_heredoc_bodies(t) for t in texts], depth + 1)
            elif os.path.basename(name) in KILL_TOOLS:
                out.append([name, *words[1:], *([XARGS_MARK] if fed and os.path.basename(name) != "kill" else [])])
    return out


_VALUE_SHORT = set("dgGOPstuUFrq")
_VALUE_LONG = ("--delimiter", "--pgroup", "--group", "--older", "--parent", "--session", "--signal", "--terminal",
               "--euid", "--uid", "--pidfile", "--runstates", "--cgroup", "--ns", "--nslist", "--queue")


def _cluster(w: str) -> tuple[str, str | None, bool]:
    """A short-option cluster read as getopt reads it: (the letters that
    take no value, the value-taking letter or None, whether its value is
    the NEXT word). The first value-taking letter ends the cluster; what
    follows it in the word is its glued value (`-uuser`: u, value "user").
    Judging a cluster by its last letter swallowed the pattern after
    `-uuser` (tenth round)."""
    letters = w[1:]
    for k, ch in enumerate(letters):
        if ch in _VALUE_SHORT:
            return letters[:k], ch, k == len(letters) - 1
    return letters, None, False


def _name_candidates(args: list[str]) -> list[str]:
    out, it = [], iter(args)
    for w in it:
        if w == "--":
            out += list(it)
        elif w.startswith("--") and len(w) > 2:
            if "=" not in w and _long(w, *_VALUE_LONG):
                next(it, None)
        elif w.startswith("-") and w != "-":
            if not _is_signal_option(w) and _cluster(w)[2]:
                next(it, None)
        else:
            out.append(w)
    return out


def kill_patterns(command: str) -> list[str]:
    """Every candidate pattern the command selects processes by for a kill:
    each argument of -f/--full's pgrep or pkill, and killall -r's regexes,
    in a command that kills at all."""
    out = []
    for words in kill_commands(command):
        if XARGS_MARK in words:
            out.append(XARGS_MARK)
            words = [w for w in words if w != XARGS_MARK]
        tool = os.path.basename(words[0])
        if tool in ("pgrep", "pkill"):
            # EVERY word that is not an option is a candidate, wherever it
            # stands — an option's value included. procps's getopt takes
            # options after the pattern (`pkill claude-fable -f`), and
            # every exact reading of options tried — the pattern's place,
            # then which options take a value — let a spelling through
            # (`-TSTP -f`: a signal whose last letter looked like a value
            # option swallowed the -f). Six review rounds on #69 and #70.
            # A value that matches the session is a false deny, the safe
            # side. -f counts wherever it stands, alone or in a cluster.
            full, cands, rest_args = False, [], False
            for w in words[1:]:
                # -f counts even after a `--`: getopt may have taken that
                # `--` as an option's value (`pgrep -d -- -f P`), and a
                # candidate too many is the safe side (seventh round).
                # getopt_long takes a unique prefix: --fu, --ful are --full.
                if w.startswith("-") and w not in ("-", "--"):
                    name = w.split("=", 1)[0]
                    if name.startswith("--"):
                        full = full or (len(name) > 2 and "--full".startswith(name))
                    else:
                        full = full or "f" in w[1:]
                if rest_args or not w.startswith("-") or w == "-":
                    cands.append(w)
                elif w == "--":
                    rest_args = True
            if full:
                out += cands
            else:
                # A value of a known value-taking option is no name pattern:
                # against the short name "claude", `-u a` matched (ninth
                # round). The command-line reading above keeps every word.
                cands = _name_candidates(words[1:])
                # Without -f the pattern is matched against the process
                # NAME — the session's is `claude` — so `pkill -c claude`
                # kills it (eighth round). Marked so verdict() judges it
                # against the name, not the command line.
                out += [NAME_PREFIX + c for c in cands]
        elif tool == "killall":
            opts = [w for w in words[1:] if w.startswith("-") and w != "-"]
            regex = any(w == "--regexp" or _long(w, "--regexp") or (not w.startswith("--") and "r" in w[1:])
                        for w in opts if not _is_signal_option(w))
            names = [w for w in words[1:] if not w.startswith("-")]
            # killall matches the process name: exactly, or as a regex with
            # -r (in any cluster, or a prefix of --regexp); a path is its
            # file's basename, near enough to judge.
            out += [NAME_PREFIX + (n if regex else "^" + re.escape(os.path.basename(n)) + "$") for n in names]
            if any(w == "--process-group" or _long(w, "--process-group") or (not w.startswith("--") and "g" in w[1:])
                   for w in opts if not _is_signal_option(w)):
                out.append(GROUP_MARK)
    return out


CLAUDE_LABEL = "this session's own claude process (its command line carries the opening prompt)"
SHELL_LABEL = ("this session's own shell (the bash this very command runs in: the call would never return "
               "and the session would freeze)")
WATCH_LABEL = "the harness's inbox watch (gzcoord-inbox)"
# The command a watch runs, compared with what canonical() reads (agent-fabric ADR-068 rule 7), and the way the
# dispatcher spells it, which the models below carry for a pattern's sake.
INBOX = "gzcoord-inbox"
INBOX_SPOKEN = "fabric gzcoord inbox"
# canonical() needs at most `fabric <noun> <verb>` to name a command. A
# command is asked from every word it holds, so the window loses nothing;
# the whole tail instead made each ask O(n) and the scan O(n^2): 20,000
# words took 5 s, the hook's whole timeout (round 1 of #747, F1).
NAMING_WORDS = 3
# The shell the harness runs a Bash call in, as Claude Code wrote it on
# 2026-10-13: the snapshot, then the session's env files (shell_prefix),
# then the harness's own guards, then the command — its single quotes
# escaped the way the harness escapes them — then the cwd capture.
SHELL_SOURCE = "/bin/bash -c source /home/login/.claude/shell-snapshots/snapshot-bash.sh 2>/dev/null || true && "
SHELL_GUARDS = (": && shopt -u extglob 2>/dev/null || true && { \\builtin unalias -- 'unsetenv'; "
                "\\builtin unset -f -- 'unsetenv'; } >/dev/null 2>&1 || true && eval '")
SHELL_HEAD = SHELL_SOURCE + SHELL_GUARDS
SHELL_TAIL = "' < /dev/null && pwd -P >| /tmp/claude-cwd"
HOOKS_DIR = os.path.dirname(os.path.abspath(__file__))


def shell_prefix(session_id: str | None) -> str:
    """What the harness puts between the snapshot and its guards: the
    session's SessionStart env files, in order (the fabric's own:
    `export AGENT_FABRIC_ROOT=…` and session-seal.py's sealing unset).
    Without them, the fabric's lines rebuilt from session-seal.py; with
    neither, nothing. A pattern matching only these words still kills the
    shell (review of #242)."""
    if session_id and re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*", session_id):
        root = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
        d = os.path.join(root, "session-env", session_id)
        try:
            names = [n for n in os.listdir(d) if re.fullmatch(r"sessionstart-hook-\d+\.sh", n)]
            parts = []
            for n in sorted(names, key=lambda n: int(re.sub(r"\D", "", n))):
                with open(os.path.join(d, n), encoding="utf-8", errors="replace") as fh:
                    parts.append(fh.read(65536))
            if parts:
                return "".join(parts)
        except OSError:
            pass
    try:
        spec = importlib.util.spec_from_file_location("fabric_session_seal", os.path.join(HOOKS_DIR, "session-seal.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        root = os.environ.get("AGENT_FABRIC_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(HOOKS_DIR)))
        return f"export AGENT_FABRIC_ROOT={root}\nunset {' '.join(mod.HARNESS_CREDENTIALS)}  {mod.SHELL_SEAL}\n"
    except Exception:  # noqa: BLE001 - a model that cannot be built is a shorter model, never a failure
        return ""
# An inbox watch as the fleet runs it — the pinned interpreter, the link in
# ~/.local/bin, each mode — and by the script's own name and its shell. A
# real watch these miss is still asked of pgrep by the ground truth.
INBOX_MODELS = tuple(
    [("fabric-python", f"/usr/local/bin/fabric-python -I /home/login/.local/bin/{INBOX} {mode}")
     for mode in ("--until-delivery", "--follow", "--wait")]
    + [(INBOX, f"{INBOX} --until-delivery"), ("bash", f"{SHELL_HEAD}{INBOX} --until-delivery{SHELL_TAIL}")]
    # The dispatcher's spelling of the same watch (agent-fabric ADR-068): the shell keeps what was typed, and the
    # dispatcher execs the checkout's script by path, which re-execs under the pin, so the watch itself is the
    # checkout's gzcoord-inbox (round 2 of #546, F2: a line naming the spoken words never exists).
    + [("fabric-python", f"/usr/local/bin/fabric-python -I /home/login/projects/agent-fabric/bin/{INBOX} --until-delivery"),
       ("bash", f"{SHELL_HEAD}{INBOX_SPOKEN} --until-delivery{SHELL_TAIL}")])

# (what a deny message calls it, process name, command line, is an inbox watch)
Target = tuple[str, str, str, bool]
# pid -> (name, argv): the session's descendants and the harness above it (guarded_tree).
Tree = dict[int, tuple[str, list[str]]]


def shell_texts(command: str, prefix: str = "") -> list[str]:
    """The modelled command line of the shell that will run `command`, and
    the bare command beside it in case the harness's quoting changes."""
    return [SHELL_SOURCE + prefix + SHELL_GUARDS + command.replace("'", "'\"'\"'") + SHELL_TAIL, command]


def is_inbox(argv: list[str]) -> bool:
    """An inbox watch: any word of its argv is gzcoord-inbox, wherever it
    stands; or it is the harness's shell whose command the watch is.

    Any word, because each narrower reading missed a spelling: the first
    four words missed `python3 -I -u -B -X utf8 <path>` (C4), and a walk of
    the interpreter's options missed `timeout 600 <path>`, nohup, setsid,
    `sh <path>` and `--check-hash-based-pycs default` (round 2 of #242,
    N1). The walk could only ever answer yes where this does, so it is
    gone. An editor open on the script is a false deny, a rephrase.

    Which words are gzcoord-inbox is canonical()'s to say, so `fabric
    gzcoord inbox` is one too (round 1 of #546, F2); a word is asked by its
    file name, as inbox-watch.py asks, since canonical() reads a path only
    in a `bin` directory. The harness's shell is asked about the command its
    eval runs, from each of its words as for argv: from its first only, it
    missed `X=1 env command fabric gzcoord inbox` (round 1 of #546, F4) and
    `timeout 600 gzcoord-inbox` (round 1 of #747)."""
    if any(_names_inbox(argv, k) for k in range(len(argv))):
        return True
    return any(_names_inbox(words, k)
               # The eval's closing quote sticks to its last word: `inbox'` is no name.
               for words in ([w.rstrip("'") for w in after.split()] for after in " ".join(argv).split("eval '")[1:])
               for k in range(len(words)))


def _names_inbox(words: list[str], k: int) -> bool:
    """Whether the command starting at words[k] is gzcoord-inbox. A command
    table canonical() cannot read leaves the name as spelled: an unreadable
    table is not "no inbox watch". Only NAMING_WORDS words go to
    canonical(): the callers ask from every k, so a wrapper before the name
    is passed by a later k, not read through here."""
    if k >= len(words):
        return False
    named = [os.path.basename(words[k]), *words[k + 1:k + NAMING_WORDS]]
    try:
        read = _canonical().canonical(named)
    except Exception:  # noqa: BLE001 - TableError or a module that cannot load: the spelled name, as before
        return _spelled(named) == INBOX
    return read is not None and read[0] == INBOX


def _spelled(named: list[str]) -> str:
    """The command as typed, with no table to read it by: the watch's two spellings, the script and the
    dispatcher's `fabric gzcoord inbox`, so the unreadable-table fallback names the watch in either, not one.
    Compared as INBOX_SPOKEN's words, never as a bare `fabric` (ADR-068 rule 7: no command name is guessed)."""
    return INBOX if named[:3] == INBOX_SPOKEN.split() else named[0]


_CANONICAL = []


def _canonical():
    """tools/fabric/cli canonical.py, through inbox-watch.py beside this hook, which loads it by path."""
    if not _CANONICAL:
        spec = importlib.util.spec_from_file_location("fabric_inbox_watch", os.path.join(HOOKS_DIR, "inbox-watch.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _CANONICAL.append(mod.canonical_module())
    return _CANONICAL[0]


def label_of(pid: int, comm: str, argv: list[str], in_tree: bool = True) -> tuple[str, bool]:
    """What a deny message calls a process, and whether it is an inbox
    watch: by pid and process name only. Its argv never reaches the
    message, which the session's transcript keeps: a command line can
    carry a token (review of #242, C6)."""
    if is_inbox(argv):
        return (f"the harness's inbox watch (pid {pid}, {comm})" if in_tree
                else f"an inbox watch (pid {pid}, {comm})"), True
    return f"a process of this session's tree (pid {pid}, {comm})", False


def read_comm(pid: int, proc: str = "/proc") -> str:
    try:
        with open(f"{proc}/{pid}/comm", encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except OSError:
        return "?"


def targets(command: str, cmdline: str | None, tree: Tree | None, shell: bool, prefix: str = "") -> list[Target]:
    """What the first layer judges a pattern against beyond the claude
    process: the modelled shell, each process of the tree, and the inbox
    watch's models — those whatever the session, since a watch never
    needs a kill."""
    out: list[Target] = []
    if shell:
        out += [(SHELL_LABEL, "bash", t, False) for t in shell_texts(command, prefix)]
    for p, (comm, argv) in (tree or {}).items():
        label, inbox = label_of(p, comm, argv)
        out.append((label, comm, " ".join(argv), inbox))
    out += [(WATCH_LABEL if cmdline else f"an inbox watch ({INBOX})", name, text, True)
            for name, text in INBOX_MODELS]
    return out


def _matches(pat: str, target: str) -> bool:
    try:
        with warnings.catch_warnings():
            # procps's ERE ([[:digit:]]) makes Python warn of a nested
            # set; a hook's stderr reaches every session.
            warnings.simplefilter("ignore")
            return re.search(pat, target) is not None
    # A repeat count past sre's limit (`a{99999999999}`) overflows, a deep
    # nesting recurses: neither is a reason to exit non-zero.
    except (re.error, OverflowError, RecursionError):
        return pat in target


def unresolved(pat: str) -> bool:
    """A pattern holding a variable or a command substitution: its text is
    not what pgrep will be given, so it is never matched as written."""
    return bool(UNEXPANDED.search(pat)) or SUBST in pat


def hits(command: str, tgts: list[Target]) -> list[tuple[str, str, bool]]:
    """(pattern, label, is an inbox watch) for each target a kill pattern
    of the command selects: a -f pattern judged against the command line,
    any other against the process name. An unresolved pattern takes no
    part: `"$PAT["` is an invalid regex whose substring fallback denied
    before the held-pattern refusal could say why (review of #242, C5); decision() refuses it with that reason."""
    out = []
    for pat in kill_patterns(command):
        if pat in (GROUP_MARK, XARGS_MARK) or unresolved(pat):
            continue
        by_name = pat.startswith(NAME_PREFIX)
        pat = pat[len(NAME_PREFIX):] if by_name else pat
        out += [(pat, label, inbox) for label, name, text, inbox in tgts if _matches(pat, name if by_name else text)]
    return out


def message(found: list[tuple[str, bool]], pats: list[str] | None = None) -> str:
    """One line: what the command would kill, and what to do instead."""
    what = " and ".join(dict.fromkeys(label for label, _ in found))
    by = f" (pattern {', '.join(repr(p) for p in dict.fromkeys(pats))})" if pats else ""
    if any(inbox for _, inbox in found):
        return (f"This command would kill {what}{by}. Never kill an inbox watch: it ends by itself at its next "
                "delivery or at its deadline, and gzcoord-inbox itself refuses a second watch, so there is nothing to kill. "
                "A stray this session started by hand outside the harness is replaced with "
                "`gzcoord-inbox --until-delivery --replace`, never killed. A message body that names a pid goes to "
                "gzcoord-send from a file or a here-document.")
    if all(label == SHELL_LABEL for label, _ in found):
        return (f"This command would kill {what}{by}. Select by the exact pid of a process you started "
                "(kill <pid>), never by a -f pattern or a name.")
    return (f"This command would kill {what}{by}. A background task of this session stops with TaskStop or "
            "ends by itself; kill by exact pid only a process outside this session's tree, never by a pattern.")


def verdict(command: str, cmdline: str | None, comm: str | None = None) -> str | None:
    """The deny message when a kill pattern matches the session's own
    process: its command line, or without -f its name — `claude`, and its
    own comm when that differs (2.1.322's version comm)."""
    if not cmdline:
        return None
    tgts = [(CLAUDE_LABEL, SESSION_NAME, cmdline, False)]
    if comm and comm not in (SESSION_NAME, "?"):
        tgts.append((CLAUDE_LABEL, comm, cmdline, False))
    found = hits(command, tgts)
    return message([(label, inbox) for _, label, inbox in found], [p for p, _, _ in found]) if found else None


SIGNAL_NAMES = {sig.name[3:] for sig in signal.Signals} | {"IOT", "CLD", "POLL"}


def _is_signal_option(w: str) -> bool:
    """pkill's `-<sig>`: a number or a signal name, any case, SIG optional
    (procps's signal_option). pgrep has no such option."""
    m = re.fullmatch(r"-(\d+|(?:SIG)?([A-Za-z]+[0-9+-]*))", w, re.I)
    if not m:
        return False
    name = (m.group(2) or "").upper()
    return m.group(1).isdigit() or name in SIGNAL_NAMES or name.startswith("RTMIN") or name.startswith("RTMAX")


def _long(w: str, *names: str) -> bool:
    """`w` is one of these long options, or a unique prefix getopt takes."""
    name = w.split("=", 1)[0]
    return len(name) > 2 and any(n.startswith(name) for n in names)


# killall's options the translation understands; any other — a cluster, a
# process group (-g), a user or an age — and it steps aside.
_KILLALL_KNOWN = {"-r", "--regexp", "-I", "--ignore-case", "-q", "--quiet", "-v", "--verbose", "-e", "--exact",
                  "-w", "--wait"}


def _without_output_options(args: list[str]) -> list[str]:
    """The arguments without -c/--count and -d/--delimiter (and -d's value,
    apart or glued): they change what pgrep PRINTS, never what it selects,
    so the list-only question drops them and reads plain pids (ninth
    round: stepping aside on them lost a denial)."""
    out, it = [], iter(args)
    for w in it:
        if w == "--":
            out += [w, *it]      # after it, every word is a pattern, untouched
        elif w.startswith("--") and len(w) > 2:
            if _long(w, "--count"):
                continue
            if _long(w, "--delimiter"):
                if "=" not in w:
                    next(it, None)
                continue
            out.append(w)
        elif w.startswith("-") and w != "-" and not _is_signal_option(w):
            plain, opt, next_is_value = _cluster(w)
            kept = plain.replace("c", "")
            if opt == "d":
                if next_is_value:
                    next(it, None)   # -d's value is the next word, dropped with it
            elif opt:
                kept += w[1 + len(plain):]   # the value option and its glued value, intact
            if kept:
                out.append("-" + kept)
            if opt and opt != "d" and next_is_value:
                out.append(next(it, ""))     # its value, intact
        else:
            out.append(w)
    return out


def pgrep_argvs(words: list[str]) -> list[list[str]] | None:
    """The list-only pgrep calls that select what this kill command would:
    pgrep as it is; pkill without its signal options; `killall NAME` as
    `pgrep -x NAME` per name, `killall -r RE` as `pgrep RE`; -c and -d,
    which change only what pgrep prints, are removed. None — the first
    layer stands — when a word is not literal, or when killall's spelling
    is not one the translation is sure of (a cluster, -g, a path as a
    name): an answer that does not mean "these pids" must not read as "not
    selected" (review of #70, eighth and ninth rounds)."""
    tool, args = os.path.basename(words[0]), words[1:]
    if any("$" in w or "`" in w or SUBST in w or w == XARGS_MARK for w in args):
        return None
    if tool in ("pgrep", "pkill"):
        return [["pgrep", *_without_output_options([w for w in args if tool == "pgrep" or not _is_signal_option(w)])]]
    names, it = [], iter(args)
    regex = icase = False
    for w in it:
        if w in ("-s", "--signal"):
            next(it, None)
        elif w.startswith("--signal=") or _is_signal_option(w):
            continue
        elif w.startswith("-") and w != "-":
            if w not in _KILLALL_KNOWN:
                return None
            regex = regex or w in ("-r", "--regexp")
            icase = icase or w in ("-I", "--ignore-case")
        elif "/" in w:
            return None
        else:
            names.append(w)
    return [["pgrep", *(["-i"] if icase else []), *([] if regex else ["-x"]), n] for n in names] or None


def listed(argv: list[str], timeout: float = 2.0) -> set[int] | None:
    """The pids procps itself names, asked this list-only question; an
    empty set when it names none. None when it could not answer (an option
    pgrep refuses, no pgrep, a timeout): then the checks above are what
    stands."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode == 1:
        return set()
    if r.returncode != 0:
        return None
    # -l and -a print the name or command line after the pid: the first
    # word of each line is the pid.
    return {int(line.split()[0]) for line in r.stdout.splitlines() if line.split() and line.split()[0].isdigit()}


def selects(argv: list[str], pid: int, timeout: float = 2.0) -> bool | None:
    """Whether procps, asked this list-only question, names `pid`."""
    got = listed(argv, timeout)
    return None if got is None else pid in got


def read_argv(pid: int, proc: str = "/proc") -> list[str]:
    try:
        with open(f"{proc}/{pid}/cmdline", "rb") as fh:
            return [a.decode("utf-8", "replace") for a in fh.read().split(b"\0") if a]
    except OSError:
        return []


def session_tree(root: int, proc: str = "/proc", me: int | None = None) -> Tree:
    """Every descendant of the session's claude process, as (name, argv),
    except this hook, what it started and the shells between it and
    claude: those are gone when the command runs. Read only when the
    command kills at all."""
    me = me or os.getpid()
    ppid_of: dict[int, int] = {}
    comm_of: dict[int, str] = {}
    try:
        entries = os.listdir(proc)
    except OSError:
        return {}
    for d in entries:
        if not d.isdigit():
            continue
        try:
            with open(f"{proc}/{d}/stat", encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
            comm_of[int(d)] = raw[raw.index("(") + 1:raw.rindex(")")]
            ppid_of[int(d)] = int(raw[raw.rindex(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            continue
    children: dict[int, list[int]] = {}
    for p, pp in ppid_of.items():
        children.setdefault(pp, []).append(p)

    def below(p: int) -> set[int]:
        seen, todo = set(), list(children.get(p, []))
        while todo:
            c = todo.pop()
            if c not in seen:
                seen.add(c)
                todo += children.get(c, [])
        return seen

    drop, p = {me} | below(me), ppid_of.get(me)
    while p and p != root and p not in drop:
        drop.add(p)
        p = ppid_of.get(p)
    return {p: (comm_of[p], read_argv(p, proc)) for p in below(root) - drop}


def harness_ancestors(session: int, proc: str = "/proc") -> Tree:
    """The harness processes above the session, as (name, argv): under 2.1.322's bg-pty-host layout every process
    from the session's parent up to and including the nearest daemon (session_proc's rule: argv[1] `daemon`, under a
    comm `claude` or a version comm). The daemon's comm follows how it was exec'd: `claude` under the launched
    harness (j800), `2.1.322` when `claude --bg` started it (docs/live-checks/2026-12-06-bg-pty-host-process-tree.md);
    a stop on comm `claude` alone walked past the latter and guarded nothing (j888). A SIGTERM to bg-pty-host ends
    the session (the daemon resumes it 10 s later under new pids); one to the daemon orphans the session from its
    supervisor, and `claude daemon stop` ends every worker: both stay guarded, since a guard of the session and its
    descendants alone passed `kill <its ppid>` and `pkill -f '[c]laude daemon'` (review of #612, P1). No daemon
    above it (the older layout, where the session is comm `claude` under a terminal's shell): nothing, since what is
    above is no harness process."""
    sp, out, p = session_proc(), {}, session
    for _ in range(sp.MAX_HOPS):
        stat = sp.read_stat(p, proc)
        if stat is None or stat[1] <= 1:
            return {}
        p = stat[1]
        parent = sp.read_stat(p, proc)
        if parent is None:
            return {}
        argv = sp.read_argv(p, proc) or []
        out[p] = (parent[0], argv)
        if (parent[0] == sp.SESSION_COMM or sp.VERSION_COMM.match(parent[0])) and argv[1:2] == ["daemon"]:
            return out
    return {}


def guarded_tree(session: int, proc: str = "/proc", me: int | None = None) -> Tree:
    """Every process whose kill ends the session, beside the session itself: its descendants (session_tree) and the
    harness above it (harness_ancestors)."""
    return {**session_tree(session, proc, me), **harness_ancestors(session, proc)}


def _stand_in(command: str, prefix: str = "") -> subprocess.Popen | None:
    """A process carrying the modelled shell's command line, for pgrep to
    be asked about: the real shell does not exist yet. Its program is
    sleep, so nothing of the command ever runs."""
    try:
        return subprocess.Popen([shell_texts(command, prefix)[0].replace("\0", " "), "30"], executable="/bin/sleep",
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, ValueError):
        return None


def ground_truth(command: str, pid: int | None, tree: Tree | None = None,
                 shell: bool = False, prefix: str = "") -> list[tuple[str, bool]] | bool | None:
    """What a kill in the command would select of the session — its
    claude process, its tree, its shell's stand-in — or of any inbox watch,
    as procps answers it: a list of (label, is an inbox watch); False when
    every kill was asked and none would; None when one could not be asked.
    Seven review rounds on #69 and #70 each found a spelling that a
    re-implementation of procps's option and pattern rules misread (the
    owner chose this, 2026-09-30): the tool that will do the matching is
    asked instead. Only pgrep ever runs here, never the kill."""
    known: dict[int, tuple[str, bool]] = {p: label_of(p, comm, argv) for p, (comm, argv) in (tree or {}).items()}
    if pid:
        known[pid] = (CLAUDE_LABEL, False)
    # Every pgrep in a command that kills at all: recognising which pgrep's
    # output a kill reads (`| xargs kill`, `kill $(…)`) missed a loop and a
    # variable (ninth round); a listing pgrep beside a kill word is a false
    # deny, the safe side.
    deadline = time.monotonic() + GROUND_TRUTH_BUDGET_S
    answer: bool | None = False
    stand_in = None
    try:
        for words in kill_commands(command):
            argvs = pgrep_argvs(words)
            if argvs is None:
                answer = None
                continue
            if shell and stand_in is None:
                stand_in = _stand_in(command, prefix)
                if stand_in:
                    known[stand_in.pid] = (SHELL_LABEL, False)
            for argv in argvs:
                left = deadline - time.monotonic()
                if left <= 0:
                    return None
                got = listed(argv, min(2.0, left))
                if got is None:
                    answer = None
                    continue
                # The stand-in's name is sleep, not the shell's bash: it
                # answers only a question asked of command lines (-f).
                full = any(_long(w, "--full") if w.startswith("--") else w.startswith("-") and "f" in w[1:]
                           for w in argv[1:])
                found = [known[p] for p in sorted(got)
                         if p in known and (full or not stand_in or p != stand_in.pid)]
                found += [label_of(p, read_comm(p), argv_p, in_tree=False) for p in sorted(got)
                          if p not in known and is_inbox(argv_p := read_argv(p))]
                if found:
                    return found
    finally:
        if stand_in:
            stand_in.kill()
            stand_in.wait()
    return answer


def protected_pids(command: str, pid: int | None = None, tree: Tree | None = None) -> list[tuple[str, bool]]:
    """What a `kill` names by a literal pid that the session must keep: its
    claude process, any process of its tree (review of #242, C1), or an
    inbox watch anywhere, read from /proc."""
    tree, out = tree or {}, []
    for p in kill_pids(command):
        if pid and p == pid:
            out.append((CLAUDE_LABEL, False))
        elif p in tree:
            out.append(label_of(p, *tree[p]))
        elif is_inbox(argv := read_argv(p)):
            out.append(label_of(p, read_comm(p), argv, in_tree=False))
    return out


UNEXPANDED = re.compile(r"\$(\{|[A-Za-z_])")


def decision(command: str, cmdline: str | None, pid: int | None = None, tree: Tree | None = None,
             shell: bool | None = None, session_id: str | None = None,
             comm: str | None = None) -> tuple[str, str] | None:
    """deny when a kill would select the session's claude process, its
    shell, a process of its tree or an inbox watch; deny too when what it
    would select cannot be evaluated — a pattern or pid held in a variable
    or a command substitution (`pkill -f "$P"`, `kill $PPID`), killall -g,
    an expansion the hook does not evaluate — since its value decides;
    otherwise nothing. Never ask: sessions are unattended, an ask waits for
    a human who is not there, and a deny costs one rephrase (the owner's
    decision, 2026-12-18, j1547). `shell` models the shell the command will
    run in: by default, inside a session (a session process found).
    `comm` is that process's own name (verdict)."""
    why = verdict(command, cmdline, comm)
    if why:
        return "deny", why
    if not kills(command):
        return None
    shell = bool(cmdline) if shell is None else shell
    prefix = shell_prefix(session_id) if shell else ""
    found = hits(command, targets(command, cmdline, tree, shell, prefix))
    if found:
        return "deny", message([(label, inbox) for _, label, inbox in found], [p for p, _, _ in found])
    by_pid = protected_pids(command, pid, tree)
    if by_pid:
        return "deny", message(by_pid)
    groups = kill_groups(command)
    if groups:
        return "deny", (f"This command kills by a negative or zero operand ({groups[0]}): -1 is every process "
                        "you may signal, 0 the command's own process group (a signal 0 is spelt -0) and -N a whole process group, any "
                        "of which can hold this session's claude process, its shell and its tasks. Kill by the "
                        "exact pid of a process outside this session's tree.")
    # Denied, as every kill the guard cannot read is: the rephrase is always at hand (the pattern on the tool's own
    # line, or the pid), and an ask in an unattended session waits for no one (j1055).
    if cmdline and XARGS_MARK in kill_patterns(command):
        return "deny", ("This command runs pgrep, pkill or killall behind xargs, which adds the arguments it reads "
                        "from its input: the pattern it kills by, and whether it is matched against command lines "
                        "(-f), are not on that tool's line, so they cannot be checked against this session's claude "
                        "process, its shell, its tasks or an inbox watch. Write the pattern on the tool's own line "
                        "(pkill -f PATTERN), or kill by the exact pid of a process you started.")
    # procps's own answer, when it can be asked: it adds denials, never
    # removes one — the reading above stays as the floor.
    truth = ground_truth(command, pid, tree, shell, prefix)
    if truth:
        return "deny", message(truth) + " (pgrep, asked the same question, says so.)"
    # What the hook cannot evaluate is refused, never asked (the owner's decision, 2026-12-18, j1547): sessions run
    # unattended, an ask waits for a human who is not there (rust-ui-dev-01 sat 34 h), and a deny costs the agent one
    # rephrase. It was "neither a pass nor a deny" since round 4 of #242; each reason below says how to rephrase so
    # the guard can read the kill. First among these: the word reader takes `$"1234"` for a variable, which it is not.
    expansion = unevaluated(command)
    count = bool(expansion) and expansion.startswith("more than")
    if count and not _kill_texts(shell_view(command)):
        # The count needs only the word kill (an interpreter's program may hold the kill), so with no kill command in
        # the shell text the reason claims none (review of #906, F4).
        return "deny", (f"This command names kill beside {expansion}, which the guard does not evaluate as pids "
                        "past its reach, so what it may kill cannot be checked against this session's claude "
                        "process, its shell, its tasks or an inbox watch. Split it so no part names kill beside "
                        f"more than {MAX_PIDS} numbers, and kill each pid by its literal number.")
    if expansion:
        how = ("Kill fewer pids per command, each by its literal number." if count
               else "Say the pid plainly, without $'…', $\"…\", braces or a backslash-newline.")
        return "deny", (f"This kill uses an expansion the guard does not evaluate ({expansion}), so what it "
                        "would kill cannot be checked against this session's claude process, its shell, its "
                        f"tasks or an inbox watch. {how}")
    # The refusals below read only what bash reads as shell: an interpreter's program is no kill command, and its
    # `$`, backticks or a line starting "kill" are no held pattern or pid (drop_interpreter_bodies). The denies above
    # read the whole command.
    shell_text = drop_interpreter_bodies(command)
    if cmdline:
        pats = kill_patterns(shell_text)
        if GROUP_MARK in pats:
            return "deny", ("killall -g kills the whole process group of what it names, and which group this "
                            "session is in cannot be read from the command. Kill by pid instead: list the "
                            "processes first (pgrep -a NAME), then kill each by its literal number.")
        held = [p for p in pats if unresolved(p)]
        if held:
            return "deny", (f"This command kills by a pattern held in a variable or a command substitution "
                            f"({PLACEHOLDER.sub('$(…)', held[0])}), whose value cannot be checked against this "
                            "session's claude process, its shell or a process it started. Write the pattern "
                            "literally on the tool's own line (pkill -f PATTERN), or read the pids first (pgrep "
                            "-a PATTERN) and kill each by its literal number.")
        # A pid held the same way ($PPID, $$, $(head lock)) can be the
        # session's own (review of #242, pre-existing B).
        held = kill_operands(shell_text)[1]
        if held:
            return "deny", (f"This command kills a pid held in a variable or a command substitution ({held[0]}), "
                            "whose value cannot be checked against this session's tree. Read the pid first (echo "
                            "it), then kill it by the literal number; `kill $!` of a job this command started is "
                            "read as it is.")
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        command = (payload.get("tool_input") or {}).get("command") or ""
    except (ValueError, AttributeError):
        return 0
    pid, cmdline = own_claude()
    # The tree is read only for a command that kills: the hook runs on
    # every Bash call.
    tree = guarded_tree(pid) if pid and kills(command) else {}
    d = decision(command, cmdline, pid, tree, session_id=payload.get("session_id"),
                 comm=read_comm(pid) if pid else None)
    if d:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": d[0],
                                                 "permissionDecisionReason": d[1]}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
