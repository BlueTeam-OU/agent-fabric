#!/usr/bin/env python3
"""runtime/claude-code/hooks/post-review-shape-guard.py: a PreToolUse hook on Bash.

Refuses a command that names `fabric-pr` and `post-review` and is not the
bare command `fabric-pr post-review [options] <n> [< <report>]` (or its
dispatcher spelling `fabric pr post-review …`), unless every mention of the
two words is in text the shell never runs; and names the bare form.

WHICH WORDS ARE `fabric-pr`. tools/fabric/cli canonical() says, never a
pattern here (agent-fabric ADR-068 §5 rule 7): it reads `fabric-pr`, `fabric
pr`, `bin/fabric-pr` and the `env`/`command` prefixes to the one command, so
a spelling the dispatcher adds is guarded the day it is added. The command
table it reads (runtime/claude-code/commands.json) is from this hook's own
checkout; one that cannot be read refuses, as any other failure to decide.

WHY. Posting the review class's report on one's own pull request is the
author's job (ADR-020), and every account allows it: user-settings.py
writes `Bash(fabric-pr *)` into its permissions. That rule is a prefix
match. A call wrapped in anything else (`cd <worktree> && …`, `… 2>&1 |
tail -8`, an env assignment, a path to the script) does not match it and
goes to the auto-mode classifier, which reads a review posted on the
poster's own pull request as [Self-Approval] and refuses — for the rest of
the session, so the owner had to post by hand: fabric-coordinator on
gateway #75 (2026-10-20) and twice on 2026-10-27, python-dev-03 on #400,
python-dev-01 twice on #449 (2026-11-01, REPLY 01a196fa). A prose allow
entry in policies/auto-mode.json (#396) did not stop it, and a memory did
not reach the other accounts. A deny here costs a rephrase and keeps the
classifier from ever being asked; the classifier's refusal costs the owner.

WHAT COUNTS AS BARE. The whole command, stripped, is `fabric-pr` (or
`fabric pr`) as its first word, then `post-review`, then words with no shell
operator in them — no `;`, `&`,
`|`, `$`, a backtick, a parenthesis, `>` or a newline — and at most one
`<` redirection from a file. Quotes are allowed around a word, not around
the command: `"fabric-pr"` and `\\fabric-pr` are not the prefix the rule
matches, and neither is a path, an assignment or `env` before it.

WHY INERT TEXT, NOT A PARSE OF WHAT RUNS. Two rounds of review on #451
found that deciding which words run misses both ways: a text regex let
`time …`, `{ …; }` and `bash -c "…"` through and denied quoted mentions;
a shlex walk of command positions let `"$(…)"`, `time -p`, `sudo -E bash
-c` and `bash <<EOF` through, and went quadratic and recursive. A guard
for a habit must not need a shell parser to be right (pipe-status-guard
learned the same). So the question is turned round: the two words are
looked for in everything except text the shell provably never runs (a
live word canonical() reads as `fabric-pr`, with `post-review` anywhere
after it) —
  - a comment (`#` beginning a word, to the end of the line);
  - a single-quoted string, or an ANSI-C `$'…'` one (a `\\'` in it does not
    close it); a quote left open is live, so a misread cannot hide what
    follows (review of #451, F10);
  - the body of a heredoc whose delimiter is quoted in any part (`<<'EOF'`,
    `<<"EOF"`, `<<\\EOF`, `<<"E"OF`, whose delimiter is EOF), wherever it stands, inside a `"$(…)"` included, ended as
    bash ends it: the delimiter alone on its line, leading tabs only after
    `<<-`;
and those two last are live after all when the command names a word that
runs its arguments (RUNNERS: a shell, `eval`, `source`, `su`, `ssh`,
`watch`, `flock`; by bare name, its quotes off, anywhere, and by a path unless
the command only reads files, since `grep … runtime/ssh` reads one) or `.` as a command
word (after `{`, `elif` or a case arm's `)` too) or before `/dev/stdin`,
since a `-c` string, a piped script or a heredoc fed to a shell runs;
`.` as an argument is a path (`grep -rn '…' .`, F9). Everything
else is live: unquoted words,
double-quoted strings (a `$(…)` in one runs), an unquoted heredoc's body.
Over-reported, on purpose, and named in the deny so the session knows the
way through: an unquoted or double-quoted mention (`echo fabric-pr
post-review`, `git commit -m "… fabric-pr post-review …"`) — put the words
in single quotes, a quoted heredoc or a file. Not seen: a script file that
runs a post-review (`bash post.sh`), and a program that runs text it was
given in a way no word here names (`python -c`, `sed …/e`) — a fence against
the habit of wrapping, not a sandbox.

COMMAND WORDS THE WALK CANNOT NAME. Inert text is only safe while nothing
can run it, and a word whose letters the shell picks can be anything,
`bash` or `fabric-pr` included: `read -r c <<< 'fabric-pr post-review 1';
$c`, `"${c}" post-review 1`, `e$c`, `/bin/${c} -c '…'`. The invariant: when
the walk meets a command word it cannot name statically, the command is
refused if it also holds text that could be post-review's input or its
words — `post-review`, or `fabric-pr` as COMMAND_WORD reads it (not the
start of a longer name), anywhere (quoted, a heredoc, a comment too), or a `<` (a redirection, a here-string, a heredoc). Without that text
the unnameable word is passed (`"$PY" -m pytest`, `$EDITOR notes.md`), so
the refusal stays rare; with it, there is a post-review the walk cannot
rule out, and a refusal costs a rephrase. A command word the walk cannot
name is
  - one with a mark anywhere outside single quotes: an unquoted or
    double-quoted expansion (`$c`, `${c}`, `e$c`, `/bin/${c}`), a `$(…)` or
    backtick, `$'…'` (its escapes spell the name), a glob (`*`, `?`, `[`) or a
    brace list (`{a,b}`) or an extglob (`@(`, `+(`, `!(`, `?(`, `*(` glued to
    the word). Failing closed: no part of such a word is trusted to
    name the command, not even the text after its last `/` (three rounds of
    review on #637 each found a spelling past a rule that said where the last
    part begins: `${c/z/z}`, `$c/`, `{fabric-pr,x,o/n}`, `$'/x/\x66…'`). The
    cost: `"$R"/bin/fabric-pr` and `$ROOT/bin/fabric-pr` are unnamed too, and
    are refused whenever the line holds `fabric-pr` as COMMAND_WORD reads it (post-review text or a `<`
    is not needed); `cd "$R" && bin/fabric-pr` or the bare name is the way
    through. `[` and `[[` alone are the test builtin, not a glob;
  - the command word position itself is not trusted to the walk's reading of
    wrappers (`timeout 5s`, `sudo -u X`, `setsid`, a leading `2>/dev/null`
    all misread it): after a wrapper, or a program this file does not list
    as one that never runs its arguments (PLAIN), every later word that is
    not nameable counts, until a PLAIN command shows up (`sudo grep -n x
    "$f"` is a grep). Which words are option values the walk does not know
    (`env -vu echo $c`, `strace -o echo $c`, `env --uns echo $c`), so it fails
    closed: a word right after an option word (one starting with `-`) is never
    taken for the PLAIN command, and an unnameable word counts whether or not
    it might be an option value (`env -u $c` word-splits into value and
    command). A word starting with `-` (a glued `--chdir=/tmp/echo` too) and an
    assignment (`TAG=/tmp/echo`) are never a command's name, whatever their
    last part says. A wrapper with a positional operand before its command
    (`sg GROUP`, `chroot DIR`, `ip netns exec NAME`, `runuser`, `su`) takes the
    first word that is no option as that operand, so the next PLAIN name does
    not end the open phase either (a non-PLAIN one is still read as a command
    too, so `runuser -u me env -S '…'` sets env's flag). The cost: `xargs`,
    `parallel`, `find -exec` and `env -S`, whose command line never names a
    PLAIN command, are refused beside a `<`, `fabric-pr` or post-review text,
    expansion or not (`xargs -r rm -f < list.txt`, `git ls-files -z | xargs -0
    grep -l 'post-review'`); `xargs -n 1 grep …` is not. An expansion after
    any wrapper option (`sudo -n grep -n x "$f"`) is refused with cause
    `word`; `sudo -n grep -n x f < in` passes. A `find` the walk may read as
    a wrapper's option value or as its operand (`sudo -n find`, `env -i find`,
    `runuser -u me find`, `chroot /srv/ip find`) is not followed, so its -exec
    words count wherever the open phase stands: `sudo -n find . -exec grep -l
    'post-review' {} +` is refused `wrapper`, while `sudo find …`, `timeout 60
    find …`, `chroot /srv/x find …` and `sg grp find …` pass. The deny's reason
    names which of
    the five causes it fell to (the heredoc, the word, the wrapper, the bare-form rule, the
    guard being unable to decide). The causes are decided in this order:
    `undecided` (main(), when the command table cannot be read, before any
    other), then heredoc, over word, wrapper and bare; then word or wrapper,
    the first one found; then bare. A
    redirection's fd and target are no word at all, except a stdin (fd 0)
    target the walk cannot name given to a SCRIPT_READER named in the
    command, outside a PLAIN one, with neither `-c` nor a script operand
    (by bash's option grammar, read back on bash 5.2: an option's value,
    every `o`/`O` of a cluster taking one, an operand after `-s` and a
    stdin path are none), which is its script (`bash < <(curl …)`, `bash
    -oe pipefail <<< "$c"`, `. /dev/stdin <<< "$c"`, `< <(…) sudo bash`).
    The costs: `bash < "$f"` beside a `<` is refused; so is any su with
    such a stdin, `-c` or not (`su -c '…' me < "$f"`: su's grammar could
    not be read back here, so it is given none); so is a shell's name as
    an unlisted program's option value (`shellcheck -s bash < "$f"`), and
    a zsh operand after a `-O`, which zsh takes as no value (`zsh -Oe x.sh
    < "$f"`); while `bash x.sh < "$f"`, `bash -c '…' < "$f"` and `grep
    bash < "$f"` pass. A `< <(…)` target is the redirection's whole
    target, so an unnamed word after it is judged (`./tool < <(gen) "$arg"`
    is refused) (j42, #789). Not covered: a script fed by a heredoc or a
    pipe (`echo … | bash`: SCOPE), a script on another fd, a dup of stdin
    included (`bash /dev/fd/3 < <(…) 3<&0`; read back on bash 5.2, the
    other order, `3<&0 < <(…)`, dups the original stdin, so bash runs
    that and not the `<(…)`'s output), and a compound command's
    stdin (`{ bash; } < <(…)`), where judging it would refuse every `while
    read …; done < <(…)`.
    A `do` straight after a PLAIN `for` or `select` head (`for ((…)) do`,
    `for x do`) opens a body whose words are commands, as a `{` does. Nor
    is a word of
    `$(( … ))` arithmetic closed by `))` (`$(( ($(date +%s)-s)/1000 ))` read as a
    subshell named `$(date …)-s` refused j22's probe; j36): bash runs no text of it
    but its own `$( … )`, which the walk reads as ever. Closed by a lone `)`, bash
    reads `$( (…) …)` instead, and the walk names none of it. The same holds
    for a `(( … ))` command where a word begins (`((echo a) )` is `( (echo a)
    )`), for `$[ … ]`, and for `${ … }`, where a `<<` is a pattern and a `#` no
    comment but a `<( … )` runs (j39); within `"…"`, through any of these, no
    `<( … )` runs and the walk opens no frame for one (bash still pairs its
    parentheses directly in a `"${ }"`, which the walk over-reports), and a
    `'` is still a quote. `${ `
    and `${|` are a matched pair to bash 5.2 (a bad substitution, then the
    next line runs) and a command substitution to bash 5.3: the walk follows
    neither, so such a word is one it cannot name (#786). A `<( … )` is
    a /dev/fd path that names nothing as a whole argument (`comm -12
    <(sort a) <(sort b)`), but the script of a runner anywhere in the
    command (`bash <(…)`, `setsid bash <(…)`, `source <(…)`, `. <(…)`)
    or glued into a word it cannot be named; the cost: `source <(kubectl
    completion bash)` and `bash <(curl …)` are refused, the `<(` being
    the `<`, and so is a shell's name (SCRIPT_READERS) given to a program
    this file does not list before a `<(` (`shellcheck -s bash <(…)`),
    since which words are option values the walk does not know; another
    runner's name is not one (`rsync -e ssh --files-from <(…)` passes,
    as does `rsync -a -e ssh . host:/dst --files-from <(…)`: a `.` counts
    only after eval or watch) (#786 F9, F11, F12, F15);
  - what `xargs` and `find -exec` run, unless a PLAIN command is named
    there: `xargs grep -n foo` is a grep, `xargs env` and `xargs -I X env
    -S X` run what stdin says; `env -S` runs its text.
SCOPE. This guard stops the accidental non-bare shapes a session writes. A
session that deliberately hides a command (reading it from a file, building it
at run time, `eval` of text assembled from pieces the walk cannot see) is not
stopped by any static reading of bash, and is out of this guard's scope: the
fence for that is the harness permission (only the bare `fabric-pr` form is
allowed without the classifier) and the review's identity on GitHub.

Not covered: an argument assembled from pieces (`fabric-pr ${a}${b}`), a
program not in PLAIN or RUNNERS that runs text itself. The dispatcher `fabric`
is not in PLAIN, since its noun is a command (`fabric $c` with c='pr
post-review 1'): an expansion after it counts, at the cost of a refusal of
`fabric status "$x"` beside text that names post-review. The list PLAIN,
with every command the fabric's table allows by name (fabric_plain(): the
table keeps each one that runs another in `not_allowed`), is what keeps
everyday commands (`git`, `gh`, `grep`, `sed`, `fabric-python`,
`gzcoord-send`, `fabric-pr gate`) passing; a name missing from both costs one
false refusal when the line also holds an expansion argument beside a `<` or
the words: `gzcoord-send $S/msg.txt` after a heredoc was the common one (j36).

COST. One pass over the text, no recursion and no backtracking: each
character is looked at a bounded number of times, so the 5 s the settings
give the hook covers any command a session sends (review of #451, F3, F6,
F7). Nothing is scanned unless `post-review`, `fabric-pr` (COMMAND_WORD) or a `<`
occurs in the text. canonical()'s table is read only when `post-review` does,
the command's name not looked for before canonical() is asked; the walk reads
the same file once, as it starts.

Output: one deny decision on stdout, or nothing. Exit 0 always: a payload it
cannot read is passed, never blocked (a command table it cannot read is not
a payload: that refuses).
"""
from __future__ import annotations

import importlib
import importlib.util
import json
from collections import deque
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))
# The command and verb this guard is about, compared with what canonical() reads, never with the words as spelled.
COMMAND, VERB = "fabric-pr", "post-review"
# The command's name as the trigger reads it: `fabric-pr` not followed by a word character or `-`, so a longer name
# that begins with it (the login `fabric-probe`, j880) is not the command. A substring check refused every call that
# held that login beside an expansion, `$S/msg.txt` or a `$(…)`. Only the end is a word edge: the text before the name
# is the shell's to cut (`$'\tfabric-pr'` word-splits to the name itself; review 1 of #733, F5), so anything may stand
# there. Spelling `fabric-pr` out of a longer word (`${c%obe}`) is the deliberate hiding SCOPE leaves out.
COMMAND_WORD = re.compile(r"fabric-pr(?![\w-])")
# Greedy over classes that exclude `<`, so a match never backtracks: linear on any input (the lazy form was not).
# The command's words come before the `<`; whether they are `fabric-pr post-review` is canonical()'s to say.
BARE = re.compile(r"([^;&|$`()<>\n]*)(?:<[^;&|$`()<>\n]*)?")
# What ends a word of live text for canonical(): the shell's operators and quotes (a double-quoted `"fabric-pr"`
# still runs it) and the backslash (`\fabric-pr` does too).
LIVE_WORD = re.compile(r"[^\s;&|()<>`\"$\\]+")
# canonical() needs at most `fabric <noun> <verb>` to name a command; the arguments are not its question here.
NAMING_WORDS = 3
# A word that runs its arguments as commands, wherever it stands: over-reported in argument position, which costs a
# rephrase. `.` is `source` only as a command word: as an argument it is a path (`grep -rn '…' .`; review of #451, F9).
RUNNERS = {"bash", "sh", "dash", "zsh", "ksh", "eval", "source", "su", "ssh", "watch", "flock"}
# The RUNNERS that read a path they are given as a script, so a `<( … )` beside them is what they run (#786 F9, F12).
# Not eval, watch or flock (read back in bash 5.2: none of them runs a `<( … )` given as their own argument), nor ssh,
# whose far side cannot read the local fd: `rsync -e ssh --files-from <(git ls-files)` names nothing. A `.` after a
# runner that takes a command line reads it all the same: `eval . <(…)`, `watch . <(…)` run it; after ssh or flock it
# does not (`flock l . <(…)` execs no `.`). Read back in bash 5.2; review of #786, F14, F15.
SCRIPT_READERS = {"bash", "sh", "dash", "zsh", "ksh", "source", "su"}
CMDLINE_RUNNERS = {"eval", "watch"}
# Wrappers that take positional words before the command, and how many non-option words each skips (`sg GROUP cmd`,
# `chroot DIR cmd`, `ip netns exec NAME cmd`, `runuser USER cmd`, `su USER`). The walk cannot tell the operand from the
# command, so the first non-option words are the operand and a PLAIN name among them does not end the open phase.
OPERANDS = {"sg": 1, "chroot": 1, "runuser": 1, "su": 1, "ip": 3}
WRAPPERS = {"sudo", "env", "exec", "command", "builtin", "nohup", "nice", "time", "timeout", "xargs", "then", "do",
            "else", "elif", "if", "while", "until", "!", "{", "coproc"} | set(OPERANDS)
# The stdin (fd 0) paths. What `.` reads a script from when it is fed a heredoc or a pipe is these and any /dev/fd/N
# (`3<<'EOF'`): live_text's `stdin` adds the latter for `.`, and script_given() takes only these. `.` followed by one runs that input,
# wherever the reading of command words placed it: a leading redirection (`2>/dev/null . /dev/stdin`) is a word
# the walk cannot tell from a command (j543, #451 round 4 F11). Over-reported as an argument, which costs a rephrase.
STDIN_PATHS = {"/dev/stdin", "/dev/fd/0", "/proc/self/fd/0"}
# Commands that only read the files they are given: under one of these, a path whose last part names a runner
# (`grep … runtime/ssh`) is a file, not a shell (j543, F12). Anything else keeps a runner by path live, so a command
# word the walk misreads (`2` of `2>/dev/null`, `root` of `sudo -u root`) over-reports instead of letting
# `/bin/bash -c '…'` through (review of #501 round 4, F6). find, sed and awk are not readers: each can run a command.
READERS = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "git", "ls", "cat", "head", "tail", "wc", "diff", "stat",
           "file", "less", "more"}
WORD_END = set(" \t\n;&|()<>")
# Words after which the next word is a command word again, not an argument.
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "!", "{"}
ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
# After `$`, what starts an expansion (a name or digit is tested apart): `${`, `$@`, `$?`, `$$`, `$!`, `$-`, `$#`, `$*`.
EXPANSION_CHARS = set("_{@*#?$!-")
# The walk's stack kinds that are bash's matched pairs, not command text: $(( )) and (( )), $[ ], ${ } (live_text).
OPAQUE = "ARP"
# After `${`, what makes it bash 5.3's command substitution (`${ cmd; }`, `${| cmd; }`), which runs its commands and
# heredocs; bash 5.2 reads the same text as a matched pair, says "bad substitution" and runs the next line. The walk
# opens no group for it and names nothing (live_text; review of #786).
FUNSUB_NEXT = ("", " ", "\t", "\n", "|")
# Programs that feed their command line from elsewhere: what follows is the command, or the stdin is its arguments.
FEEDERS = {"xargs", "parallel"}
EXEC_FLAGS = {"-exec", "-execdir", "-ok", "-okdir"}
# Programs known not to run their arguments as a command (as far as this fence goes: `sed`'s `e` and `python -c` run
# text too, and are no more seen than before). Under one of these an expansion is an argument; under anything else (a
# wrapper, a program the list does not know) a later word may be the command, so an expansion there is not nameable.
# Keep it to what agents run every day beside text that mentions post-review: each name is a false refusal avoided.
PLAIN = READERS | {"echo", "printf", "cd", "pwd", "gh", "sed", "awk", "jq", "python", "python3", "fabric-python", "tee",
                   "sort", "uniq", "tr", "cut", "cp", "mv", "rm", "mkdir", "rmdir", "touch", "ln", "chmod", "du", "kill", "test",
                   "[", "[[", "true", "false", ":", "export", "local", "declare", "readonly", "unset", "read", "set",
                   "shift", "exit", "return", "for", "case", "select", "find", "date", "sleep", "basename", "dirname",
                   "realpath", "mktemp", "tar", "curl", "make", "cargo", "npm", "pytest", COMMAND, "fabric-adr",
                   "fabric-jobs", "fabric-status", "fabric-whoami"}
# The fabric's own commands, by its command table rather than a list here (fabric_plain()): every one the table allows
# by name, since the table keeps each command that runs another (`fabric`, fabric-lease, fabric-secret-run, fabric-host,
# fabric-sign) in `not_allowed`, with that reason beside it. A hand list (fabric-adr, fabric-jobs, …) missed
# gzcoord-send, gzcoord-compose, fabric-review, fabric-ctl and gzcoord-inbox, and fabric-python, du and kill were
# missing above: of the 26 refusals one account's transcripts held (j36, 2026-12-04), 21 were `gzcoord-send $S/msg.txt`
# or its like beside a heredoc or a `<`, an argument taken for a command word (one more was `$(( … ))`).
_fabric_plain: frozenset[str] | None = None
REASON = ("Post the review as the bare command `fabric-pr post-review [--repo <owner/name>] [--model <m>] <n> < <report>`, "
          "and nothing else in the call: no `cd … &&` (use --repo for another repository), no `2>&1`, no pipe, no `;`, "
          "no wrapper (time, env, bash -c), no path to the script, no variable, "
          "no command word from an expansion, substitution or glob. The bare form is what the "
          "`Bash(fabric-pr *)` permission every account has matches; a wrapped one goes to the auto-mode classifier, "
          "which refuses a review on your own pull request as [Self-Approval] for the rest of the session. "
          "Read its output in the next call. If this command only mentions the two words (a grep, a commit message, "
          "a doc), put them in single quotes, a quoted heredoc (<<'EOF') or a file.")
# The lead for a call that names neither word, refused only for what its unnamed command word could run on a `<`: led by
# REASON it told a session with a scratch path in a variable or a for-loop over hosts to post a review, naming a command
# the call does not contain (j1214, seen in j1153). So it says what was seen and the ways through instead.
# The heredoc cause blames neither the command word nor the post's form: the guard cannot tell where a body ends
# (#915 round 9, F22).
HEREDOC = ("This call holds a heredoc whose end this guard cannot find as bash finds it, so it cannot tell which "
           "lines after it run, and refuses the call whatever they are.")
UNNAMED = ("This call names neither fabric-pr nor post-review, but one of its command words is one this guard cannot "
           "name (from a variable, a loop variable, a substitution or a glob, or run by a wrapper such as xargs) and "
           "it holds a `<`, a here-string or a heredoc, so it could run `fabric-pr post-review` on that input. "
           "Write the command word out (the path itself, or `cd \"$S\" && ./run.sh`), make one call per loop value, "
           "or give the input as a file argument instead of on stdin.")
# One short clause per cause class, appended to the lead, so a refusal says which rule it fell to.
CAUSES = {
    "word": " Refused for: a command word the walk cannot name (an expansion, substitution, glob, brace list or extglob; "
            "`\"$R\"/bin/fabric-pr` is one).",
    "wrapper": " Refused for: a command line that names no plain command (`xargs`, `parallel`, `find -exec`, `env -S`) "
               "beside a `<` or the words.",
    "bare": " Refused for: the bare-form rule, the call names fabric-pr with post-review and is not the bare command.",
    "undecided": " Refused for: the guard could not decide (its command table is unreadable).",
    "heredoc": " Refused for: a heredoc delimiter the walk cannot read as bash does (an expansion, a backtick or an "
               "escape in the word, or a `(`, `<(` or `>(` glued to it); spell the delimiter as plain letters, e.g. "
               "<<'EOF', with a space before any `(`, `<(` or `>(` that follows it.",
}


class Simple:
    """The walk's state for one simple command and the word being read in it. A `$( … )` or backtick gets a fresh one
    and the outer one is kept, so the word that holds the substitution is still seen whole when it closes."""
    __slots__ = ("first", "after_wrapper", "prev", "command", "phase", "plain_name", "fed", "env", "exec", "redir",
                 "word", "uq", "wilds", "after_option", "operands", "runs", "after_runner", "unnamed_stdin", "reader",
                 "cmdline", "option_value", "stdin_flag", "loop_words")

    def __init__(self) -> None:
        self.word: list[str] = []     # the current word, its quotes off
        self.uq: list[str] = []       # one char per char of `word`: itself if unquoted, "Q" if quoted or escaped
        self.wilds: list[int] = []    # offsets in the word where the shell, not the text, decides what it says
        self.reset()

    def clear_word(self) -> None:
        self.word.clear()
        self.uq.clear()
        self.wilds = []

    def reset(self) -> None:
        self.first, self.after_wrapper, self.prev, self.command = True, False, "", ""
        # The nameability walk, apart from the above: "cmd" (the command word is still to come), "open" (a wrapper or
        # an unknown program stands in front, so a later word may be the command), "plain" (the command is known
        # not to run its arguments).
        self.phase, self.plain_name = "cmd", ""
        self.after_option = False   # the last word was an option of a wrapper: the next may be its value
        self.operands = 0           # positional words the wrapper in front still takes before its command
        self.fed = self.env = self.exec = False
        self.redir = ""             # a redirection's target comes next: "<" the command's stdin, ">" any other
        # A stdin target the walk cannot name (`< <(curl …)`, `<<< "$c"`, `< $f`), on either side of the command word:
        # the script of a SCRIPT_READER named in the command, given no `-c` and no script operand (`bash < <(…)`,
        # `< <(…) sudo bash`; j42). Judged once the command ends, when all its words are in (#789 F3).
        self.unnamed_stdin = False
        # The SCRIPT_READER was given its script another way, so its stdin is data: `-c` (`bash -c '…' < f`) or a
        # script operand (`bash x.sh < f`). Not an option's value (`-euo pipefail`, `--rcfile f`), an operand after
        # `-s` (positional parameters) or a stdin path (`bash /dev/stdin`): bash runs stdin in each (read back on bash
        # 5.2; #789 rounds 1-3). Never set for su (script_given()).
        self.cmdline = False
        self.reader = ""            # the SCRIPT_READER (or `.`) that set `runs`: su's stdin is always its script
        self.option_value = 0       # how many words to come are the values of options already read (`-oO a b`)
        self.stdin_flag = False     # `-s` stood in a cluster: the operands are positional parameters, stdin the script
        self.loop_words = 0         # words after a PLAIN `for` or `select`: a `do` is its keyword only as the 1st or 2nd
        # A word of this command reads a path as a script (SCRIPT_READERS, or `.`), wherever the walk put the command
        # word: after a wrapper's operand or an unlisted wrapper (`setsid bash`, `env -u HOME bash`) it is not `command`
        # (#786 F9).
        self.runs = False
        self.after_runner = False   # eval or watch stood earlier in this command: a `.` after it reads a script (F14)


# bash's long options that take the next word as their value (bash(1) INVOCATION). In a cluster bash takes a value
# for each `o`/`O` anywhere in it (`-abouo emacs ignoreeof`, shell.c parse_shell_options; read back: `bash -oe
# pipefail` and `bash -oO pipefail extglob` run stdin). The same letters are applied to every SCRIPT_READER: zsh's `-O`
# takes none, so a zsh operand after one is over-reported (header).
SHELL_VALUE_LONG = {"--rcfile", "--init-file"}


def script_given(s: Simple, full: str, stdin: bool) -> None:
    """A word after the SCRIPT_READER: does it give the reader its script, so that stdin is data (`s.cmdline`)? By
    bash's option grammar, not by position (#789 rounds 2-4). su is given none: its stdin is always judged as its
    script (`su -c '…' me < "$f"` over-reported, header), since its option grammar could not be read back here and
    each rule written for it opened a hole the next review found (#789 round 3, F9-F10)."""
    if s.reader == "su":
        return
    if full[:2] == "--":
        option = full.split("=", 1)[0]
        s.option_value = int("=" not in full and option in SHELL_VALUE_LONG)
    elif full[:1] in "-+" and len(full) > 1:        # a cluster: `-euo`, `-oe`, `-lc`, `+O`
        flags = full[1:]
        s.cmdline = full[0] == "-" and "c" in flags
        s.stdin_flag = s.stdin_flag or (full[0] == "-" and "s" in flags)
        s.option_value = sum(f in "oO" for f in flags)
    elif stdin or s.stdin_flag or full == "-":      # `bash /dev/stdin`, `bash -s x`, `bash -`: stdin is the script
        pass
    else:
        s.cmdline = True                            # a script operand: `bash x.sh`, `. x.sh`


def fabric_plain() -> frozenset[str]:
    """PLAIN with the table's commands less its `not_allowed`, read once. A table that cannot be read adds none: the
    guard then judges as it did before it read the table for this, failing closed, never refusing more."""
    global _fabric_plain
    if _fabric_plain is None:
        try:
            canonical_module()
            table = importlib.import_module("fabric_cli.table")
            doc = table.load(ROOT)
            blocked = doc.get("not_allowed")
            # Without the list of what runs another command, no command is known not to.
            _fabric_plain = frozenset(PLAIN | (set(table.commands_of(doc)) - set(blocked))) if isinstance(blocked, dict) else frozenset(PLAIN)
        except Exception:
            _fabric_plain = frozenset(PLAIN)
    return _fabric_plain


def unnameable(uq: str) -> list[int]:
    """Offsets in an unquoted-text mask where a glob or a brace expansion makes the shell pick the word's letters.
    One pass: no regex, so no input backtracks."""
    found: list[int] = []
    brace, seen = -1, False
    for k, ch in enumerate(uq):
        if ch in "*?[":
            found.append(k)
        elif ch == "{":
            brace, seen = k, False
        elif ch == "," and brace != -1:
            seen = True
        elif ch == "." and brace != -1 and uq[k - 1:k] == ".":
            seen = True
        elif ch == "}" and brace != -1:
            if seen:
                found.append(brace)
            brace = -1
    return found


def live_text(cmd: str) -> tuple[str, str]:
    """(the text the shell may run, why a command word is one the walk cannot name: "" no, "word", "wrapper" or
    "heredoc"). The text is the command less comments, single-quoted strings and quoted-delimiter heredoc bodies, those
    two given back when the command names a shell, eval or source; the cause is the invariant of the header's COMMAND
    WORDS THE WALK CANNOT NAME. "heredoc" is set when a delimiter the walk cannot predict is queued and overrides a
    "word" or "wrapper" set before it, so refusal() returns it ahead of word, wrapper and bare (main()'s `undecided` precedes it)."""
    live: list[str] = []
    inert: list[str] = []
    runner = False
    dynamic = ""
    plain = fabric_plain()      # once per walk, a set lookup per word: the suite's 100 000 `eval`s are timed
    states = [Simple()]
    # N: unquoted (top level, $( … ) or ` … `); D: inside "…"; A: inside $(( … )) or a (( … )) command; R: inside
    # $[ … ]; P: inside ${ … }. A, R and P are bash's matched pairs (parse_matched_pair, parse_arith_cmd): no `<` or `>`
    # in them is a redirection or a heredoc, no `#` a comment, and no word a command (OPAQUE).
    stack = ["N"]
    # Beside each frame of `stack`: an A, R or P opened inside "…", directly or through others, where bash runs no
    # `<( … )` (under a `$[` or `$((` it does not even pair its parentheses, so a `}` in it closes the `${`); a $( … )
    # or backtick quotes afresh. A `'` is a quote there all the same: bash 5.2 reads `"${x:-'}"`
    # as an open quote (review of #786, F6).
    dq = [False]
    depth = [0]                 # open parentheses inside each $( … ) and $(( … )), brackets inside each $[ … ]
    # Heredocs queued and not yet read, by the stack depth they were queued at: (delimiter, quoted, <<-). bash reads
    # their bodies at the next newline of the same frame: a newline inside a group or a quote is a character of it,
    # one inside a $( … ) or backtick is that frame's own (parse_comsub saves the outer heredocs), and what a frame
    # leaves unread goes to `soon` when it closes (review of #786, F1, F3 and F4).
    pending: dict[int, deque[tuple[str, bool, bool]]] = {}
    # A $( … )'s heredocs it closed without reading: bash warns ("unterminated here-document") and gathers them at the
    # very next newline, in whatever frame, a `${ }`, a `"…"` or a `$(( ))` too, ahead of that frame's own (bash 5.2
    # on fabric-h2, review of #786 F4). A backtick's text is reparsed when it runs, where they meet its end: dropped.
    soon: deque[tuple[str, bool, bool]] = deque()
    # Depths of process substitutions opened as a whole argument word, unmarked: if text is glued after the `)`, the
    # word is one the walk cannot name after all (`ec<(:)ho` is `ec/dev/fd/63ho`), marked when it closes.
    quiet: set[int] = set()
    n, i = len(cmd), 0

    def group(at: int) -> str:
        """The matched pair `$[` (R) or `${` (P) opening at `at`, or "". Not `${ ` or `${|`: bash 5.3 runs those."""
        if cmd.startswith("$[", at):
            return "R"
        if cmd.startswith("${", at) and cmd[at + 2:at + 3] not in FUNSUB_NEXT:
            return "P"
        return ""

    def add(text: str, plain: bool = False) -> None:
        s = states[-1]
        s.word.append(text)
        s.uq.extend(text if plain else "Q" * len(text))

    def mark() -> None:
        """An offset where the shell, not the text, picks the word's letters: any such mark makes the word unnamed."""
        s = states[-1]
        s.wilds.append(len(s.uq))

    def literal(s: Simple, name: str, full: str) -> None:
        """A word that names itself where a command (or what a wrapper runs) may be."""
        nonlocal dynamic
        if name in plain:
            s.phase, s.plain_name, s.loop_words = "plain", name, 0     # a nested `for` counts its own head (#789 F1)
            return
        s.phase = "open"
        if name == "env":
            s.env = True
        elif name in FEEDERS:
            s.fed = True
        elif name in OPERANDS:
            s.operands = OPERANDS[name]

    def end_word() -> None:
        """Close the word: its quotes are already off (`"bash" -c` names bash), so it is a runner by its name."""
        nonlocal runner, dynamic
        s = states[-1]
        if not s.word:
            return
        if stack[-1] in OPAQUE:         # `$(( ($(date +%s)-s)/1000 ))`: arithmetic holds operands, never a command
            s.clear_word()
            return
        full = "".join(s.word)
        wilds = s.wilds + unnameable("".join(s.uq))
        brace = full == "{" and s.uq == ["{"]
        loop_do = full == "do" and s.uq == ["d", "o"]
        redir = s.redir
        s.clear_word()
        if redir:                   # the target of a redirection: neither a command word nor a wrapper's argument
            s.redir = ""
            s.unnamed_stdin = s.unnamed_stdin or (redir == "<" and bool(wilds))
            return
        if brace and not s.first:
            # A lone unquoted `{` after words (`function f {`, `coproc N {`) opens a group whose next word is a command
            # word: bash runs `. <(…)` there (read back; review of #786). The next word is read as a command word again,
            # and nothing the walk learned of the command is dropped: as an option value or argument (`env -u { -S …`,
            # `bash -c '…' { x <(…)`) the `{` is a plain word and the command around it still runs (#786 F16). As an
            # argument this over-reports (`echo { $x` beside a `<`). A PLAIN command before it (`for ((…)) {`; `select x
            # in 1; {` is not one: its `;` already ended the command, and bash 5.2 refuses `select x {`, `for x {` and
            # `select x in 1 {`, read back for j42) is no longer the one running: the phase goes back to reading a command,
            # or its body's words would never be judged (#786 F18).
            s.first = True
            if s.phase == "plain":
                s.phase = "cmd"
            return
        name = full.rsplit("/", 1)[-1]
        # A runner by bare name counts anywhere (`find -exec bash -c '…'` runs it); by path, unless the command
        # only reads files (READERS says why).
        named = name in RUNNERS and ("/" not in full or s.command not in READERS)
        stdin = full in STDIN_PATHS or (full.startswith("/dev/fd/") and full[8:].isdigit())
        reads = (named and name in SCRIPT_READERS) or (name == "." and (s.first or s.after_runner))
        s.runs = s.runs or reads
        s.after_runner = s.after_runner or (named and name in CMDLINE_RUNNERS)
        if s.runs and s.option_value:
            # An option's value, whatever it names: `bash --rcfile ./bash -s x` reads stdin (read back), the `./bash` no
            # reader of its own (#789 round 3, F9).
            s.option_value -= 1
        elif reads:
            s.reader = s.reader or name
        elif s.runs and not s.cmdline:
            script_given(s, full, full in STDIN_PATHS)     # fd 0 only: `bash /dev/fd/3` reads no stdin (#789 F7)
        runner = runner or named or (s.first and name == ".") or (s.prev == "." and stdin)
        if not (s.prev == "." and full == "--"):            # `. -- /dev/stdin` reads the path after the --
            s.prev = full
        if s.first:
            option = s.after_wrapper and (name.startswith("-") or "=" in name or name.isdigit())
            s.after_wrapper = name in WRAPPERS or option
            s.first = s.after_wrapper or "=" in name         # an assignment leaves the command word still to come
            if not s.first:
                s.command = name
        # Can the walk name this word? Not with a mark anywhere in it, a part before the last `/` included: where the
        # last part begins is itself what an expansion, a brace list or `$'…'` can move (header, #637 F1).
        unnamed = bool(wilds) and not (full in ("[", "[[") and wilds == list(range(len(full))))
        if s.phase == "plain":
            if s.plain_name in ("for", "select"):
                # `for ((…)) do $c; done`, `for x do $c; done`: the `do` with no `;` before it ends the loop's head as
                # `{` does (F18). After `in` it is a list word (`for x in a do; do`), and bash refuses it elsewhere.
                s.loop_words += 1
                if loop_do and s.loop_words <= 2:
                    s.first, s.phase = True, "cmd"
                    return
            if s.plain_name == "find" and full in EXEC_FLAGS:       # what `-exec` runs is a command line of its own
                s.phase, s.fed, s.exec = "open", True, True
            elif s.exec and full in (";", "+"):
                # Back to find: the exec'd command's name (`true`) must not stand for the next `-exec`.
                s.phase, s.plain_name, s.fed, s.exec = "plain", "find", False, False
            return
        if s.phase == "cmd" and ASSIGN.match(full):
            return
        # Which words are option values, and which options take one, is unknown for any wrapper (`env -vu`, `--uns`,
        # `strace -o`), so unnamed is judged first and a word straight after an option is never the PLAIN command
        # that ends the open phase: it may be the option's value (#637 F2, F10).
        after_option, s.after_option = s.after_option, False
        if unnamed:
            dynamic = dynamic or "word"
            s.phase = "open"
        elif s.phase == "cmd" and name in KEYWORDS:
            return
        elif full[:1] == "-" or ASSIGN.match(full):
            # Never a command's name, whatever the part after a `/` says (`env TAG=/tmp/echo $c`, `--chdir=/tmp/echo`): the
            # phase is open, as a wrapper's option leaves it (codex round 3 of #637, F1).
            if full in EXEC_FLAGS and s.phase == "open":
                s.fed = s.exec = True           # a find swallowed as an operand (`chroot /srv/ip find`) still runs its -exec
            s.phase = "open"
            if s.env and (full == "--split-string" or full.startswith("--split-string=")
                          or (full[:1] == "-" and full[1:2] != "-" and "S" in full)):
                dynamic = dynamic or "wrapper"      # `env -S 'text'` runs the text as a command line
        elif s.phase == "open" and s.operands and not after_option:
            s.operands -= 1                         # `sg test $c`: `test` is the group, not the command
            if name not in plain:                  # but `runuser -u me env -S …` may be the command: it sets its flags
                literal(s, name, full)
        elif not (after_option and name in plain):
            literal(s, name, full)
        if s.phase == "open":
            s.after_option = full[:1] == "-"

    def stdin_script() -> None:
        """A runner reading its script from a stdin the walk cannot name (`bash < <(curl …)`) runs text it cannot see.
        Not under a PLAIN command (`grep -c bash < "$f"`), nor a shell given `-c` (`bash -c '…' < "$f"`)."""
        nonlocal dynamic
        s = states[-1]
        if s.unnamed_stdin and s.runs and not s.cmdline and s.phase != "plain":
            dynamic = dynamic or "word"

    def separator() -> None:
        nonlocal dynamic
        end_word()
        stdin_script()
        s = states[-1]
        if s.phase == "open" and s.fed:     # xargs, or find -exec, whose command line never named a plain command
            dynamic = dynamic or "wrapper"
        s.reset()

    def open_sub(kind: str, in_word: bool = True) -> None:
        dq.append(kind in OPAQUE and (stack[-1] == "D" or (stack[-1] in OPAQUE and dq[-1])))
        if in_word:                         # not for a `(( … ))` command, which is no part of a word
            mark()                          # the word holding the substitution is not text the walk can read
            states[-1].word.append("")
        states.append(Simple())
        stack.append(kind)
        if kind != "B":
            depth.append(0)

    def read_bodies(due: list[tuple[str, bool, bool]]) -> None:
        """Read each heredoc's body from `i`, the start of the line after a newline, in order."""
        nonlocal i
        for delim, quoted, dash in due:
            body_start = i
            while i < n:
                nl = cmd.find("\n", i)
                line_end = n if nl == -1 else nl
                line = cmd[i:line_end]
                # An unquoted body is read as bash reads it: a backslash-newline joins the next line on before the
                # comparison, so the lines `EO\` and `F` end a `<<EOF` body (#915 round 9, section 2).
                # Linear: what a join keeps of a line ends in an even run, so the joined line's trailing run has the
                # parity of the last line alone, and the pieces are joined once (#915 round 10, F23).
                pieces = []
                while not quoted and nl != -1 and (len(line) - len(line.rstrip("\\"))) % 2 == 1:
                    pieces.append(line[:-1])
                    nl = cmd.find("\n", line_end + 1)
                    nxt_end = n if nl == -1 else nl
                    line, line_end = cmd[line_end + 1:nxt_end], nxt_end
                if pieces:
                    line = "".join(pieces) + line
                # bash's own rule: the delimiter alone on its line, leading tabs only after <<- (review of #451, F10).
                if (line.lstrip("\t") if dash else line) == delim:
                    (inert if quoted else live).append(" " + cmd[body_start:i] + " ")
                    i = line_end
                    break
                i = line_end + 1
            else:
                # No line ended it: the scan and bash disagree about the delimiter, so what follows is read as live,
                # never inert. A guard that cannot tell where a body ends fails closed (#915 round 3, section 2).
                live.append(" " + cmd[body_start:n] + " ")

    def close_sub(kind: str) -> None:
        unread = pending.pop(len(stack), None)
        if unread and kind != "B":
            soon.extend(unread)
        separator()
        states.pop()
        stack.pop()
        dq.pop()
        if kind != "B":
            depth.pop()

    while i < n:
        c = cmd[i]
        top = stack[-1]
        s = states[-1]
        if top == "D":
            if c == "\n" and soon:
                live.append(c)
                i += 1
                due = list(soon)
                soon.clear()
                read_bodies(due)
                continue
            if c == "\\" and i + 1 < n:
                live.append(cmd[i:i + 2])
                i += 2
                continue
            if c == '"':
                stack.pop()
                dq.pop()
            elif c == "$" and cmd.startswith("$$", i):
                mark()                              # bash pairs `$$` first: `"$${"` opens no group (review of #786, F2)
                add("$$")
                live.append("$$")
                i += 2
                continue
            elif c == "$" and group(i):
                # `"${x:-"<<3"}"`: the inner quotes are the group's, not the end of the string (review of #786).
                open_sub(group(i))
                live.append(cmd[i:i + 2])
                i += 2
                continue
            elif cmd.startswith("$((", i):
                open_sub("A")
                live.append("$((")
                i += 3
                continue
            elif cmd.startswith("$(", i):
                open_sub("S")
                live.append("$(")
                i += 2
                continue
            elif c == "`":
                open_sub("B")
            else:
                if c == "$" and i + 1 < n and (cmd[i + 1].isalnum() or cmd[i + 1] in EXPANSION_CHARS):
                    mark()
                if c == "$" and cmd.startswith("${", i) and i + 2 < n and not group(i):
                    dynamic = dynamic or "word"     # `"${ cmd; }"`: as unquoted below (review of #786, F5)
                add(c)
            live.append(c)
            i += 1
            continue
        # Unquoted: the top level, a $( … ) or a ` … `.
        if c == "\\" and i + 1 < n:
            live.append(cmd[i:i + 2])
            add(cmd[i + 1])
            i += 2
            continue
        if cmd.startswith("$'", i):
            j = i + 2                                    # ANSI-C quoting: \' does not close it (review of #451, F10)
            while j < n and cmd[j] != "'":
                j += 2 if cmd[j] == "\\" else 1
            (inert if j < n else live).append(" " + cmd[i + 2:j] + " ")
            live.append(" ")
            mark()                                       # `$'\x62ash'`: the escapes spell what the walk reads raw
            add(cmd[i + 2:j])
            i = j + 1
            continue
        if c == "$" and cmd.startswith("$$", i):
            # bash pairs `$$` before anything: `$${a; …` opens no group, and `;` still ends the command (review of
            # #786, F2).
            mark()
            add("$$", True)
            live.append("$$")
            i += 2
            continue
        if c == "$" and cmd.startswith("${", i) and not group(i) and i + 2 < n:
            # `${ ` or `${|`: bash 5.2 reads a matched pair (no heredoc, and it runs the next line after its bad
            # substitution), bash 5.3 a command substitution (heredocs, commands). The walk follows neither, so it names
            # nothing (review of #786).
            dynamic = dynamic or "word"
        if c == "$" and group(i):
            # Matched pairs where bash reads `<<` as a shift or a pattern, never a heredoc whose delimiter swallowed
            # the next line unwalked (PR 778 round-2 review §2, j39). The word holding them is unnamed, as for `$c`.
            open_sub(group(i))
            live.append(cmd[i:i + 2])
            i += 2
            continue
        if c == "$" and i + 1 < n and (cmd[i + 1].isalnum() or cmd[i + 1] in EXPANSION_CHARS):
            mark()
            add(c, True)
            live.append(c)
            i += 1
            continue
        if c == "'":
            close = cmd.find("'", i + 1)
            # A quote left open is live: bash refuses the command anyway, and an open quote must not hide what follows.
            (inert if close != -1 else live).append(" " + cmd[i + 1:(n if close == -1 else close)] + " ")
            close = n if close == -1 else close
            live.append(" ")
            add(cmd[i + 1:close])
            i = close + 1
            continue
        # Never in arithmetic: bash refuses `$((x #))` and runs the next line, where a comment would hold A open and
        # clear every later command word (review of #778, F1). Nor in `${#x}` or `${x:-# y}`, which bash expands.
        if c == "#" and not s.word and top not in OPAQUE:
            nl = cmd.find("\n", i)
            i = n if nl == -1 else nl
            continue
        if c == '"':
            stack.append("D")
            dq.append(False)
            live.append(c)
            s.word.append("")                            # a word has begun: a `#` after it is no comment
            i += 1
            continue
        if c in "<>" and cmd[i + 1:i + 2] == "(" and (top in "NSB" or (top == "P" and not dq[-1])):
            # A process substitution, `${x:-<(cmd)}` included, is a frame of its own: an outer heredoc's body comes
            # after its `)` (review of #786). Not in "…", where bash runs none. A whole argument word is a /dev/fd path
            # that names nothing (`comm -12 <(sort a) <(sort b)`, F8), unless a runner reads it as its script
            # (`bash <(…)`, `source`, `.`: F9) or it is the command word or glued to one; then it marks its word as any
            # substitution does. In a ${ } the P has marked it already.
            whole = top in "NSB" and not s.word and not s.first and not s.runs and not s.redir
            open_sub("S", in_word=not whole)
            if whole:
                quiet.add(len(stack))
            live.append(cmd[i:i + 2])
            i += 2
            continue
        if top in OPAQUE and c in "<>":
            # A shift or a comparison (`<<`, `<=`, `>>`, `>=`), whole: no heredoc, no redirection; in `${ }` a pattern
            # or a word. Ahead of their branches, which took `1 << 3` for a heredoc whose delimiter `3` swallowed the
            # next line (review of #778, F2; j39).
            end_word()
            j = i
            while j < n and cmd[j] in "<>":
                j += 1
            live.append(cmd[i:j])
            i = j
            continue
        if cmd.startswith("<<<", i):
            # A here-string is one operator: stepping one character would leave `<< x` at i+1, read as a heredoc whose
            # body (the next lines, a live post-review among them) went inert (j830 mutation S10).
            fd = ""
            if s.word and "".join(s.uq).isdigit():
                fd = "".join(s.word)
                s.clear_word()
            else:
                end_word()
            s.redir = "<" if fd in ("", "0") else ">"     # `bash 3<<< "$v"` reads no script from it (#789 F4)
            live.append("<<<")
            i += 3
            continue
        if cmd.startswith("<<", i):
            end_word()
            dash = cmd.startswith("<<-", i)
            j = i + 2 + dash
            while j < n and cmd[j] in " \t":
                j += 1
            # The delimiter is one word with its quotes removed, and quoted if any part of it is: `<<"E"OF` is EOF,
            # quoted, and `<<'a b'` holds a space. Cutting the word at the first closing quote read `<<"E"OF` as `E`,
            # took the body for live text up to the end, and let a later piped drain through (#721 round 3, j1131).
            # A backslash-newline is a line continuation bash removes before it reads the word, outside quotes and
            # inside double quotes alike: `<<\<newline>EOF` and `<<E\<newline>OF` are EOF, unquoted. Kept, the newline
            # made a delimiter no line equals and the rest of the command inert (#915 round 6, F12). `$'…'` and `$"…"`
            # are quoting with the `$` dropped: `<<$'EOF'` ends at EOF, not at a line `$EOF` (round 3, section 2).
            # A delimiter whose end the scan cannot predict is `unsure`: an expansion (`$`, a backtick, in or out of
            # double quotes) whose word bash may read past WORD_END (`'E'${x y}`, `"$(echo ")")"`), or a `$'…'` holding
            # an escape bash decodes (`$'E\x4fF'` is EOF). Its body is still queued, as live text, and both guards refuse
            # the call on the `heredoc` cause, since neither can tell where bash ends the body (#915 rounds 7-11).
            k, parts, quoted, unsure = j, [], False, False
            while k < n and cmd[k] not in WORD_END:
                c = cmd[k]
                if c == "\\" and cmd[k + 1:k + 2] == "\n":
                    k += 2
                elif c == "\\":
                    quoted = True
                    parts.append(cmd[k + 1:k + 2])
                    k += 2
                elif c == "$" and cmd[k + 1:k + 2] in ("'", '"'):
                    if cmd[k + 1] == "'":
                        close = cmd.find("'", k + 2)
                        unsure = unsure or "\\" in cmd[k + 2:n if close == -1 else close]
                    k += 1
                elif c == "'":
                    quoted = True
                    close = cmd.find("'", k + 1)
                    close = n if close == -1 else close
                    parts.append(cmd[k + 1:close])
                    k = close + 1
                elif c == '"':
                    quoted = True
                    m = k + 1
                    while m < n and cmd[m] != '"':
                        if cmd[m] == "\\" and cmd[m + 1:m + 2] == "\n":
                            m += 2
                            continue
                        if cmd[m] == "\\" and m + 1 < n and cmd[m + 1] in '$`"\\':
                            parts.append(cmd[m + 1])
                            m += 2
                            continue
                        # `"$(echo ")")"`: an inner quote belongs to the substitution in bash, not to this one, so a `$` or
                        # backtick here makes the word as unreadable as outside quotes (#915 round 8, F19).
                        unsure = unsure or cmd[m] in "$`"
                        parts.append(cmd[m])
                        m += 1
                    k = m + 1
                else:
                    unsure = unsure or c in "$`"
                    parts.append(c)
                    k += 1
            k = min(k, n)
            # A `(` glued to the word (`'E'<(x)`, `E>(x)`, extglob's `E@(a b)`) is still part of it in bash: the word
            # runs on past WORD_END, so the scan's `E` is a guess bash does not share (#915 round 9, F21).
            unsure = unsure or cmd[k:k + 1] == "(" or (cmd[k:k + 1] in ("<", ">") and cmd[k + 1:k + 2] == "(")
            delim = "".join(parts)
            if delim:
                pending.setdefault(len(stack), deque()).append((delim, quoted and not unsure, dash))
            if unsure:
                # Live text is not enough: the lines up to the scan's guess are taken as one block and never walked, so a
                # runner (`bash -c '…'`) or an expanded command word after bash's real end would pass. The delimiter is
                # undecidable, and the call is refused for it (#915 round 8, F20).
                # It overrides an earlier cause: the inbox guard refuses on this cause alone, and a first-wins `word`
                # from a line before would hide it there (#915 round 11, F21). Here any cause refuses.
                dynamic = "heredoc"
            live.append(cmd[i:k])
            i = k
            continue
        # No group is ever at a depth with pending heredocs: they are queued only in N, S or B, and a frame's go when
        # it closes. So a newline in a group reads only `soon`.
        if c == "\n" and (soon or len(stack) in pending):
            separator()
            live.append(c)
            i += 1
            due = list(soon) + list(pending.pop(len(stack), ()))
            soon.clear()
            read_bodies(due)
            continue
        if c in "<>" and cmd[i + 1:i + 2] != "(":
            # A redirection: its fd number (`2` of `2>/dev/null`) and its target are not command words. Dropped here,
            # not read as a command: the walk took `2` for the command and the real one for an argument (#631 F2).
            fd = ""
            if s.word and "".join(s.uq).isdigit():
                fd = "".join(s.word)
                s.clear_word()
            else:
                end_word()
            s.redir = "<" if c == "<" and fd in ("", "0") else ">"     # `bash 3< <(…)` reads no script from it
            live.append(c)
            i += 1
            continue
        if c == "&" and (cmd[i - 1:i] in ("<", ">") or cmd[i + 1:i + 2] == ">") and cmd[i + 1:i + 2] != "&":
            end_word()                                  # `>&2`, `&>file`: part of a redirection, not a separator
            s.redir = ">"
            live.append(c)
            i += 1
            continue
        if c == "|" and cmd[i - 1:i] == ">":
            live.append(c)                              # `>|file`
            i += 1
            continue
        if c == "(" and s.uq and s.uq[-1] in "@+!?*":
            mark()                                      # `fabric-p@(r)`: an extglob, the shell picks the letters
        if c == "(" and cmd.startswith("((", i) and top in "NSB" and not s.word and cmd[i - 1:i] not in ("<", ">"):
            # `(( … ))` where a word begins is bash's arithmetic command (anywhere else bash refuses the line), read as
            # `$(( … ))` is, lone-`)` reparse included: `((echo a) )` is `( (echo a) )` (j39).
            open_sub("A", in_word=False)
            live.append("((")
            i += 2
            continue
        if top == "A" and c == ")" and depth[-1] == 0:
            if cmd[i + 1:i + 2] == ")":                 # bash: `))` closes arithmetic, and never runs its text
                close_sub("A")
                live.append("))")
                i += 2
                continue
            # Closed by a lone `)`, bash rereads the whole as `$( (…) …)`, a command substitution: the words the walk
            # set aside as arithmetic may have been commands, so it cannot name them (`$(($c) < r)`).
            # The second `(` of `$((` was a subshell's, and this `)` closes it.
            dynamic = dynamic or "word"
            stack[-1] = top = "S"
            dq[-1] = False
            depth[-1] = 1
        if top in "SA" and c == "(":
            depth[-1] += 1
        elif top == "A" and c == ")":
            depth[-1] -= 1
        elif top == "S" and c == ")":
            if depth[-1] == 0:
                glued = len(stack) in quiet and i + 1 < n and cmd[i + 1] not in WORD_END
                quiet.discard(len(stack))
                close_sub("S")
                if glued:
                    mark()                              # `ec<(:)ho`: text after the `)` makes it no /dev/fd path alone
                    states[-1].word.append("")
                live.append(c)
                i += 1
                continue
            depth[-1] -= 1
        elif top == "R" and c == "[":
            depth[-1] += 1                              # `$[ a[1] << 1 ]`: bash counts the brackets
        elif top == "R" and c == "]":
            if depth[-1] == 0:
                close_sub("R")
                live.append(c)
                i += 1
                continue
            depth[-1] -= 1
        elif top == "P" and c == "}":
            close_sub("P")                              # the first `}`: `${x:-{a}b}` is `{a` then `b}`
            live.append(c)
            i += 1
            continue
        elif top == "B" and c == "`":
            close_sub("B")
            live.append(c)
            i += 1
            continue
        elif c == "`":
            open_sub("B")
            live.append(c)
            i += 1
            continue
        elif cmd.startswith("$((", i):
            open_sub("A")
            live.append("$((")
            i += 3
            continue
        elif cmd.startswith("$(", i):
            open_sub("S")
            live.append("$(")
            i += 2
            continue
        if c in ";&|(\n" or (c == ")" and top == "N"):        # `x) cmd`: a case arm's command word follows
            separator()
        elif c in WORD_END:
            end_word()
        else:
            add(c, True)
        live.append(c)
        i += 1
    # A substitution still open at the end: where bash would close it is not in the text, so whether what follows was
    # arithmetic or a command the walk cannot say. Its words are judged all the same, each with its own kind on top of
    # `stack` (an A left there clears the outer words too), but the walk names nothing (review of #778, F1).
    while len(states) > 1:
        dynamic = dynamic or "word"
        separator()
        states.pop()
        while stack.pop() == "D":           # a `"` left open inside it goes with it
            dq.pop()
        dq.pop()
    separator()
    return "".join(live) + ("".join(inert) if runner else ""), dynamic


def canonical_module():
    """tools/fabric/cli/canonical.py, its package loaded BY PATH as fabric_cli (as tools/fabric/cli/fabric.py loads
    it), so nothing on sys.path answers for the import."""
    if "fabric_cli" not in sys.modules:
        here = os.path.join(ROOT, "tools", "fabric", "cli")
        spec = importlib.util.spec_from_file_location("fabric_cli", os.path.join(here, "__init__.py"),
                                                      submodule_search_locations=[here])
        if spec is None or spec.loader is None:
            raise ImportError(f"no package at {here}")
        package = importlib.util.module_from_spec(spec)
        sys.modules["fabric_cli"] = package
        spec.loader.exec_module(package)
    return importlib.import_module("fabric_cli.canonical")


def bare(cmd: str, canonical) -> bool:
    """The words before the one `<` are the post-review itself, its command word first: not a prefix canonical()
    reads through (`env`, `LC_ALL=C`), not a path, not quoted — none of those is what `Bash(fabric-pr *)` (or
    `Bash(fabric pr *)`) matches."""
    shape = BARE.fullmatch(cmd)
    words = shape.group(1).split() if shape else []
    read = canonical.canonical(words) if words else None
    return (read is not None and read[0] == COMMAND and read[1][:1] == [VERB]
            and words[0] in (COMMAND, canonical.DISPATCHER))


def refusal(cmd: str) -> str:
    """"" when the command passes, else the key of CAUSES it is refused for."""
    named = VERB in cmd
    # The trigger (header, COMMAND WORDS THE WALK CANNOT NAME): either word, or any text a command could read as input.
    if not (named or COMMAND_WORD.search(cmd) or "<" in cmd):
        return ""
    canonical = canonical_module() if named else None
    if named and bare(cmd.strip(), canonical):
        return ""
    text, dynamic = live_text(cmd)
    if dynamic or not named:
        return dynamic
    last = text.rfind(VERB)                 # a run names the subcommand after the script: `grep post-review bin/fabric-pr` runs none
    if last == -1:
        return ""
    words = LIVE_WORD.findall(text, 0, last)
    # Every live word before the last `post-review` is asked whether it starts `fabric-pr`: a text walk, not a parse of
    # command positions (the header says why), so `echo fabric-pr post-review` is over-reported as it always was. By
    # its last part, so a path outside a `bin` (`./fabric-pr`, `/opt/x/fabric-pr`) stays the script it always was here.
    return "bare" if any((read := canonical.canonical([os.path.basename(words[k]), *words[k + 1:k + NAMING_WORDS]]))
                         is not None and read[0] == COMMAND for k in range(len(words))) else ""


def refused(cmd: str) -> bool:
    return bool(refusal(cmd))


def main() -> int:
    try:
        cmd = json.loads(sys.stdin.read())["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 0
    try:
        cause = refusal(cmd) if isinstance(cmd, str) else ""
    except Exception:                       # a guard that cannot decide refuses: over-reporting costs a rephrase
        cause = "undecided"
    if cause:
        if cause == "heredoc":
            lead = HEREDOC
        else:
            lead = UNNAMED if cause in ("word", "wrapper") and not (VERB in cmd or COMMAND_WORD.search(cmd)) else REASON
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": lead + CAUSES[cause]}},
                         separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
