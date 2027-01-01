#!/usr/bin/env python3
"""Tests for runtime/claude-code/hooks/inbox-pipe-guard.py: which gzcoord-inbox runs are refused for piping or
capturing a consuming run's page, which pass, and the hook's protocol end to end (j1090). No case here runs a real
gzcoord-inbox: the guard only reads the command text, and a real drain would consume this login's inbox."""
from __future__ import annotations

import importlib.util
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory

# Held by tests/test_own_instance_tree.py: this file names AGENT_FABRIC_ROOT. The fallback cases build a closed
# environment, so no exported operator reaches them; the call changes nothing this suite does.
own_instance_tree()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(HERE, "runtime", "claude-code", "hooks", "inbox-pipe-guard.py")
spec = importlib.util.spec_from_file_location("inbox_pipe_guard", HOOK)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def child_cpu_s() -> float:
    """CPU the waited-for children have used so far: a row bounded by this is not stretched by a loaded host's
    scheduler, which wall time is (a 6.2 s wall reading of a 4 s bound at load ~30 with the guard unchanged)."""
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime + u.ru_stime


def run(payload: str, hook: str = HOOK) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", "-S", hook], input=payload, capture_output=True, text=True, timeout=60)


def decision(out: str) -> str | None:
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out.strip() else None


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    refused = [
        ("the 2026-11-24 shape: the drain into head", "gzcoord-inbox | head -n 20"),
        ("stderr folded in, then a pipe", "gzcoord-inbox 2>&1 | tail -5"),
        ("|& alone", "gzcoord-inbox |& cat"),
        ("--wait into grep", "gzcoord-inbox --wait 60 | grep X"),
        ("--follow piped", "gzcoord-inbox --follow | head"),
        ("--until-delivery piped", "gzcoord-inbox --until-delivery | tail -1"),
        ("the dispatcher's spelling", "fabric gzcoord inbox | head"),
        ("the dispatcher's spelling with --wait", "fabric gzcoord inbox --wait 30 | head"),
        ("after cd &&", "cd x && gzcoord-inbox | sed -n 1,5p"),
        ("a multi-line command", "cd /tmp\ngzcoord-inbox \\\n  | head -n 3\necho done"),
        ("an absolute path to the link", "/home/someone/.local/bin/gzcoord-inbox | head"),
        ("bin/ in a checkout", "bin/gzcoord-inbox | head"),
        ("behind a wrapper", "timeout 60 gzcoord-inbox --wait 5 | head"),
        ("behind an assignment", "LC_ALL=C gzcoord-inbox | head"),
        ("run by an interpreter", "python3 -I bin/gzcoord-inbox | head"),
        ("the module by path", "fabric-python -I tools/fabric/gzcoord/inbox.py | head"),
        ("tee: refused like any pipe", "gzcoord-inbox | tee \"$f\""),
        ("--help drains: inbox.py does not read it", "gzcoord-inbox --help | head"),
        ("-h drains too", "gzcoord-inbox -h | head"),
        ("--replay=ID is no replay to inbox.py, which tests the whole word", "gzcoord-inbox --replay=01a | head"),
        ("a single-quoted shell payload", "bash -c 'gzcoord-inbox | head'"),
        ("a single-quoted shell payload, the pipe outside", "bash -c 'gzcoord-inbox' | head"),
        ("a double-quoted shell payload", 'bash -c "gzcoord-inbox | head"'),
        ("captured by a substitution", "x=$(gzcoord-inbox)"),
        ("captured in a double-quoted substitution", 'echo "$(gzcoord-inbox)" | head'),
        ("captured by backticks", "x=`gzcoord-inbox`"),
        ("read by a process substitution", "while read -r l; do :; done < <(gzcoord-inbox)"),
        ("written into a process substitution", "gzcoord-inbox > >(head)"),
        ("a coprocess: bash pipes its stdout", "coproc gzcoord-inbox --wait 5"),
        ("a named coprocess group", "coproc INBOX { gzcoord-inbox; }"),
        ("a coprocess after a separator", "cd x && coproc gzcoord-inbox"),
        # j1557: time's own options stand between it and the reserved word (bash 5.3 runs both as a coprocess).
        ("a coprocess timed with -p", "time -p coproc gzcoord-inbox"),
        ("a coprocess timed with -p --", "time -p -- coproc gzcoord-inbox > out.txt"),
        # Review of #906, F5: `{` before coproc, in a group or a function body.
        ("a coprocess in a brace group", "{ coproc gzcoord-inbox; }"),
        ("a coprocess in a brace group, stderr away", "{ coproc gzcoord-inbox --wait 5; } 2>/dev/null"),
        ("a coprocess in a function body", "f(){ coproc gzcoord-inbox; }; f"),
        ("a coprocess in a function keyword's body", "function f { coproc gzcoord-inbox; }; f"),
        # A coproc beside a consuming run is refused whatever its redirections (review of #906 round 2, F8-F10).
        ("a coprocess to a file", "coproc gzcoord-inbox > out.txt"),
        ("a coprocess group whose run writes a file", "coproc { gzcoord-inbox > out.txt; }"),
        ("a named coprocess group sent to a file", "coproc INBOX { gzcoord-inbox; } > out.txt"),
        ("a coprocess to a file, stderr folded after it", "coproc gzcoord-inbox > out.txt 2>&1"),
        ("a coprocess &> a file", "coproc gzcoord-inbox &> out.txt"),
        ("a coprocess running a function that drains", "f(){ gzcoord-inbox; }; coproc f"),
        ("a coprocess running a function that drains, on a new line", "f(){ gzcoord-inbox; }\ncoproc f"),
        ("a coprocess group calling a function that drains", "g(){ gzcoord-inbox --wait 5; }\ncoproc W { g; }"),
        ("a coprocess running sh -c", 'coproc sh -c "gzcoord-inbox --wait 5"'),
        ("a coprocess group with a double-quoted `}`", 'coproc { echo "}"; gzcoord-inbox; }'),
        ("a coprocess group with an escaped `}`", "coproc { echo \\}; gzcoord-inbox; }"),
        ("a coprocess group, one run filed, a quoted `}`, one not",
         'coproc { gzcoord-inbox > f; echo "}"; gzcoord-inbox; }'),
        ("a coprocess to /dev//stdout", "coproc gzcoord-inbox > /dev//stdout"),
        ("a coprocess to /proc/thread-self/fd/1", "coproc gzcoord-inbox > /proc/thread-self/fd/1"),
        # As at a36f648de: any coproc as a command word makes the closed reading's loose scan decide, so a drain
        # beside one is refused though the coprocess runs only cat.
        ("a coprocess of cat beside a bare drain", "coproc cat; gzcoord-inbox"),
        ("a coprocess with stderr to a file", "coproc gzcoord-inbox 2> err.txt"),
        ("a coprocess to a file, then piped", "coproc gzcoord-inbox > f | head"),
        ("a coprocess dup to stderr", "coproc gzcoord-inbox >&2"),
        ("a coprocess to /dev/stdout", "coproc gzcoord-inbox > /dev/stdout"),
        ("a coprocess filed, then back to the pipe", "coproc gzcoord-inbox > f >&3"),
        ("a coprocess group with one run unfiled", "coproc { gzcoord-inbox > f; gzcoord-inbox; }"),
        ("a coprocess into a process substitution", "coproc gzcoord-inbox > >(head)"),
        ("a brace group piped", "{ gzcoord-inbox; } | head"),
        ("a subshell piped", "( gzcoord-inbox ) | head"),
        ("a loop piped", "while gzcoord-inbox --wait 5; do :; done | head"),
        ("a substitution naming the command word", "$(which gzcoord-inbox) | head"),
        ("`.` as a command word, its single-quoted text given back", ". /dev/stdin <<<'gzcoord-inbox' | head"),
        ("a substitution beside it is blanked, the pipe still counts", 'cd "$(git rev-parse --show-toplevel)" && gzcoord-inbox | head'),
        ("a consuming run inside a substitution that also names an inbox file", "x=$(cat inbox.txt; gzcoord-inbox)"),
        ("a consuming run in a substitution inside arithmetic", "echo $(( $(gzcoord-inbox | wc -l) + 1 ))"),
        ("captured with --wait", "x=$(gzcoord-inbox --wait 5)"),
        ("a subshell opening a substitution: bash reads no arithmetic", "x=$((cd x); gzcoord-inbox)"),
        ("a capture nested in a substitution", "x=$(echo $(gzcoord-inbox))"),
        # A `)` that does not close the span (#721 F7): blanking the part before it dropped the `$(` and let the run
        # after it pass as a bare one. Where the pairing cannot be trusted, nothing is blanked.
        ("a case pattern's `)` inside a capture", "x=$(case $m in inbox) gzcoord-inbox;; esac)"),
        ("a double-quoted `)` naming inbox inside a capture", 'x=$(echo "inbox)"; gzcoord-inbox)'),
        ("a double-quoted `)` in a grep pattern inside a capture", 'x=$(grep -c "inbox)" log; gzcoord-inbox --wait 5)'),
        ("a double-quoted `)` in a subshell opening a capture", 'x=$((echo ")"); gzcoord-inbox)'),
        ("a double-quoted `)` inside a capture", 'x=$(echo ")"; gzcoord-inbox)'),
        ("a case pattern naming no inbox inside a capture", "x=$(case $m in new) gzcoord-inbox --wait 5;; esac)"),
        ("a quoted `)` balanced by a quoted `(` later", 'x=$(echo ")"; gzcoord-inbox; echo "(")'),
        ("a quoted `)(`", 'x=$(echo ")("; gzcoord-inbox)'),
        ("escaped parentheses", "x=$(echo \\)\\(; gzcoord-inbox)"),
        ("an escaped backtick", "x=`echo \\`gzcoord-inbox\\` `"),
        # j1130: escaped backticks are replaced only when no other backtick stands, and an even run escapes the backslash.
        ("an escaped backslash before a backtick capture", "x=\\\\`gzcoord-inbox`"),
        ("a backslash-newline before a backtick capture", "x=\\\n`gzcoord-inbox`"),
        ("escaped backticks beside a real capture", 'echo "\\`" `gzcoord-inbox`'),
        ("escaped backticks quoted, a drain piped after", 'echo "\\`a\\`"; gzcoord-inbox | head'),
        # #972 F1: a runner's payload runs again, where the escaped backtick is a real capture.
        ("escaped backticks in bash -c's payload", 'bash -c "x=\\`gzcoord-inbox\\`"'),
        ("escaped backticks in eval's payload", 'eval "x=\\`gzcoord-inbox\\`"'),
        ("escaped backticks in sh -c's payload, behind timeout", 'timeout 5 sh -c "echo \\`gzcoord-inbox\\` > /dev/null"'),
        ("escaped backticks in ssh's payload", 'ssh host "echo \\`gzcoord-inbox\\`"'),
        ("escaped backticks in a sourced payload", '. <(echo "x=\\`gzcoord-inbox\\`")'),
        # #972 F1 round 2: a runner's name split by empty quotes or a continuation is still the runner.
        ("a runner split by empty quotes", 'b""ash -c "x=\\`gzcoord-inbox\\`"'),
        ("a runner split by a continuation", 'b\\\nash -c "x=\\`gzcoord-inbox\\`"'),
        ("eval split by empty quotes", 'ev""al "x=\\`gzcoord-inbox\\`"'),
        # #972 F1 round 3: live_text moves a single-quoted fragment away; the command as received still names the runner.
        ("a runner split by a single-quoted fragment", "'b'ash -c \"x=\\`gzcoord-inbox\\`\""),
        ("eval split by a single-quoted fragment", "ev'a'l \"x=\\`gzcoord-inbox\\`\""),
        ("a runner split by an empty ANSI-C string", "b$''ash -c \"x=\\`gzcoord-inbox\\`\""),
        ("a sourced payload after a quoted assignment", 'x="a b" . <(echo "y=\\`gzcoord-inbox\\`")'),
        # #972 F2 and the join it reached: after an even run of backslashes the newline is real.
        ("an escaped backtick then an escaped backslash before a newline", "echo \\\\\\`\ngzcoord-inbox | head"),
        ("an escaped backslash before a newline, a drain piped after", "echo \\\\\ngzcoord-inbox | head"),
        ("a case pattern balanced by a quoted `(`", 'x=$(case $m in a) gzcoord-inbox;; esac; echo "(")'),
        ("a heredoc body holding `)(`", "x=$(cat <<EOF\n)(\nEOF\ngzcoord-inbox)"),
        ("parentheses inside parameter expansions", "x=$(echo ${y:-)}${z:-(}; gzcoord-inbox)"),
        # live_text gives a runner's single-quoted payload back at the end of the text: the span around the runner
        # held no run where it stood and was blanked, so the capture read as a bare run.
        ("a runner's single-quoted payload captured", "x=$(bash -c 'gzcoord-inbox')"),
        ("a runner's payload captured inside double quotes", "fabric-jobs add \"note $(bash -c 'gzcoord-inbox') x\""),
        ("a runner's payload captured by backticks", "x=`sh -c 'gzcoord-inbox'`"),
        ("`.` reading a here-string, captured", "x=$(. /dev/stdin <<<'gzcoord-inbox')"),
        ("`.` after an assignment, captured", "x=$(A=1 . /dev/stdin <<<'gzcoord-inbox')"),
        ("`.` after then, captured", "x=$(if true; then . /dev/stdin <<<'gzcoord-inbox'; fi)"),
        ("a case pattern balanced by a `(` behind an escaped `}`", "x=$(case $m in a) gzcoord-inbox;; esac; echo ${y//\\}/(})"),
        # A quoted or backticked `}` inside a parameter expansion ended its depth early, so the `(` and `)` after it
        # read as trusted and the capture closed before the run (#721 F7).
        ("a double-quoted `}` in a parameter expansion inside a capture", 'x=$(echo ${y:-"}")}; gzcoord-inbox; echo ${z:-"}"(})'),
        ("a backticked `}` in a parameter expansion inside a capture",
         "x=$(echo ${y:-`echo }`)}; gzcoord-inbox; echo ${z:-`echo }`(})"),
        ("a single-quoted `}` in a parameter expansion inside a capture", "x=$(echo ${y:-'}')}; gzcoord-inbox; echo ${z:-'}'(})"),
        # bash nests the old arithmetic `$[ … ]` to its `]`: a `}` or `)` inside it closes nothing.
        ("a `}` in an old arithmetic inside a parameter expansion inside a capture",
         "x=$(echo ${HOME:-$[}])}; gzcoord-inbox; echo ${HOME:-$[}](})"),
        ("a `)` in an old arithmetic inside a capture", "x=$(echo $[0)]; gzcoord-inbox; echo $[(0])"),
        # A heredoc delimiter that begins with `-` is unquoted; its body's `)(` re-balanced the pairing (#721 round 4).
        ("a heredoc delimiter that begins with a dash, in a capture", "y=$(cat <<--EOF\n)(\n-EOF\ngzcoord-inbox)"),
        ("the tab-stripping form with a dashed delimiter, in a capture", "y=$(cat <<- -EOF\n)(\n-EOF\ngzcoord-inbox)"),
        # Distrusted from the first untrusted mark on (#721 F9): a span still open there is left as written, and a
        # span closed before it is judged as before.
        ("a capture open across an escaped quote", 'x=$(gzcoord-inbox; echo \\"x\\")'),
        ("a capture closed before an escaped quote", 'x=$(gzcoord-inbox); echo \\"x\\"'),
        ("the way out piped, an escaped quote after it", 'f=$(mktemp -t inbox.XXXXXX); gzcoord-inbox | head; echo \\"$f\\"'),
        ("a capture after an unquoted heredoc", "cat <<EOF\n)(\nEOF\nx=$(gzcoord-inbox)"),
        ("a backtick capture open across an escaped quote", "x=`gzcoord-inbox; echo \\\"x`"),
        # A partly quoted delimiter is the whole word, quotes removed: `<<"E"OF` ends at EOF, not at a line `E`, so
        # the drain after it is live (#721 round 3, j1131). Mutation: cut the delimiter at its first closing quote.
        ("a drain piped after a partly quoted heredoc", 'cat <<"E"OF\nx\nEOF\ngzcoord-inbox | head'),
        ("a drain piped after a partly single-quoted heredoc", "cat <<E'O'F\nx\nEOF\ngzcoord-inbox | head"),
        ("a drain piped after a heredoc whose quoted part holds a space", "cat <<'E O'F\nx\nE OF\ngzcoord-inbox | head"),
        # bash removes a backslash-newline before it reads the delimiter, and `$'…'`/`$"…"` are quoting: each of these
        # ends at a line EOF and the drain after it runs (#915 round 6, F12; round 3, section 2). Mutation: keep the
        # newline in the delimiter, or read `$` as a literal.
        ("a drain after a heredoc whose delimiter opens with a backslash-newline", "cat <<\\\nEOF\nx\nEOF\ngzcoord-inbox | head"),
        ("a drain after a heredoc whose delimiter holds a backslash-newline", "cat <<E\\\nOF\nx\nEOF\ngzcoord-inbox | head"),
        ("a drain after a double-quoted delimiter holding a backslash-newline", 'cat <<"E\\\nOF"\nx\nEOF\ngzcoord-inbox | head'),
        ("a drain after an ANSI-C quoted delimiter", "cat <<$'EOF'\nx\nEOF\ngzcoord-inbox | head"),
        ("a drain after a locale-quoted delimiter", 'cat <<$"EOF"\nx\nEOF\ngzcoord-inbox | head'),
        # A delimiter the scan cannot read as bash does is no delimiter: an ANSI-C escape bash decodes, an expansion
        # whose word runs past a space or a paren. Each ends where bash ends it and the drain after it runs; a crafted
        # line equal to the scan's guess must hide nothing (#915 round 7, F18).
        ("a drain after an ANSI-C delimiter holding an escape", "cat <<$'E\\x4fF'\nx\nEOF\ngzcoord-inbox | head\nE\\x4fF"),
        # bash's word runs on through a glued `<(`/`>(` (#915 round 9, F21).
        ("a drain after a delimiter glued to <(", "cat <<'E'<(x)\nE<(x)\ngzcoord-inbox | head\nE"),
        # A quote past bash's real end of a glued delimiter's body made the scan read the drain as inert (round 10).
        ("a drain after a quote past a glued delimiter's real end", "cat <<'E'<(x)\nE<(x)\necho \"\nE\n'\"\ngzcoord-inbox | head\n'\n'"),
        ("a drain after a quote past an ANSI-C delimiter's real end", "cat <<$'E\\x4fF'\nEOF\necho \"\nE\\x4fF\n'\"\ngzcoord-inbox | head\n'\n'"),
        # An earlier cause (an unnamed word, a wrapper) no longer hides the heredoc one (#915 round 11, F21).
        ("a drain past a glued delimiter after an unnamed word", "$c true\ncat <<'E'<(x)\nE<(x)\necho \"\nE\n'\"\ngzcoord-inbox | head\n'\n'"),
        ("a drain past an ANSI-C delimiter after a wrapper", "xargs -r rm -f < list.txt\ncat <<$'E\\x4fF'\nEOF\necho \"\nE\\x4fF\n'\"\ngzcoord-inbox | head\n'\n'"),
        ("a drain after a delimiter glued to >(", "cat <<'E'>(x)\nE>(x)\ngzcoord-inbox | head\nE"),
        ("a drain after a delimiter whose expansion holds a space", "cat <<'E'${x y}\nE${x y}\ngzcoord-inbox | head\nE${x"),
        ("a drain after a delimiter holding a command substitution", "cat <<'E'$(x)\nE$(x)\ngzcoord-inbox | head\nE$"),
        # The same inside double quotes: an inner quote belongs to the substitution (#915 round 8, F19).
        ("a drain after a double-quoted delimiter whose substitution holds a quote",
         'cat <<"$(echo ")")"\nbody1\n$(echo ))\ngzcoord-inbox | head\n$(echo '),
        ("a drain after a double-quoted delimiter whose expansion holds a quoted space",
         'cat <<"E${x:-"a b"}"\nbody1\nE${x:-a b}\ngzcoord-inbox | head\nE${x:-a'),
        # A quoted body no line ends is where the scan and bash may disagree: read as live, the guard fails closed.
        ("a drain inside a quoted heredoc no line ends", "cat <<'XYZ'\nx\ngzcoord-inbox | head"),
    ]
    for label, cmd in refused:
        check(f"refused: {label}", g.refused(cmd), cmd)

    allowed = [
        ("the bare drain", "gzcoord-inbox"),
        ("a joined line inside an unquoted body, then a bare drain", "cat <<EOF\na \\\nb\nEOF\ngzcoord-inbox"),
        ("the armed watch, as session-start and the gzcoord-receive skill spell it", "gzcoord-inbox --until-delivery"),
        ("the watch re-armed in place", "gzcoord-inbox --until-delivery --replace"),
        ("--wait bare", "gzcoord-inbox --wait 60"),
        ("to a file", 'gzcoord-inbox > "$f"'),
        ("appended to a file, then read whole", "gzcoord-inbox >> inbox.txt; cat inbox.txt"),
        ("coproc as an argument is a mention", "grep -n coproc notes.txt; gzcoord-inbox"),
        ("coproc after an option that is not time's is a mention (j1557)", "ls -p coproc; gzcoord-inbox"),
        ("clobbered into a file: >| is no pipe", "gzcoord-inbox >| inbox.txt"),
        ("&> a file", "gzcoord-inbox &> inbox.txt"),
        ("--replay piped: nothing is consumed", "gzcoord-inbox --replay 01a2b3 | head"),
        ("--history piped", "gzcoord-inbox --history | tail"),
        ("--held piped", "gzcoord-inbox --held | cat"),
        ("--replay in the dispatcher's spelling", "fabric gzcoord inbox --replay 01a | head"),
        ("a substitution of a read-only mode", "echo $(gzcoord-inbox --history) | head"),
        ("the word as echo's argument: a mention, not a run", "echo gzcoord-inbox | cat"),
        ("the word in a grep", "grep -rn gzcoord-inbox docs | head"),
        ("the word in a grep of `.`: a path, not source", "grep -rn gzcoord-inbox . | head"),
        ("the word in a double-quoted commit message", 'git commit -m "gzcoord-inbox | head lost messages"'),
        ("the self-kill guard's incident, single-quoted", "pgrep -f 'gzcoord-inbox --follow' | xargs kill"),
        ("a comment", "ls # gzcoord-inbox | head"),
        ("a quoted heredoc body", "cat <<'EOF' | gzcoord-send -\ngzcoord-inbox | head\nEOF"),
        ("an ANSI-C quoted heredoc body: the control for the cases above", "cat <<$'EOF' | gzcoord-send -\ngzcoord-inbox | head\nEOF"),
        # The backslash-newline cases' controls: bash reads each delimiter as quoted EOF, so the body is inert and the
        # drain in it never runs. Keeping the newline in the delimiter refuses these (#915 round 7, F17).
        ("a quoted delimiter split by a backslash-newline", "cat <<'E'\\\nOF | gzcoord-send -\ngzcoord-inbox | head\nEOF"),
        ("a double-quoted delimiter split by a backslash-newline", 'cat <<"E\\\nOF" | gzcoord-send -\ngzcoord-inbox | head\nEOF'),
        ("a partly quoted heredoc body, a line holding only the quoted part", 'cat <<"E"OF | gzcoord-send -\nE\ngzcoord-inbox | head\nEOF'),
        ("a pipe in another command after ;", "gzcoord-inbox; git log | head"),
        ("a pipe in another command after &&", "gzcoord-inbox && git log | head"),
        ("a subshell, no pipe", "(gzcoord-inbox)"),
        ("stdout to /dev/null: outside the contract, the coordinator's call", "gzcoord-inbox > /dev/null"),
        ("the deny's own way out: a scratch file from mktemp, read whole", 'f=$(mktemp); gzcoord-inbox > "$f"; cat "$f"'),
        ("a file named by a substitution", 'gzcoord-inbox > "$S/inbox-$(date +%s).txt"'),
        ("the watch after a cd into a substitution", 'cd "$(git rev-parse --show-toplevel)" && gzcoord-inbox --until-delivery'),
        ("a backtick naming no inbox", "cd `pwd` && gzcoord-inbox > f"),
        ("escaped backticks quoted around the name, piped (j1130)", 'fabric-jobs add "note \\`gzcoord-inbox\\` | x"'),
        ("escaped backticks bare around the name, piped", "echo \\`gzcoord-inbox\\` | head"),
        ("an escaped backtick before a pipe into the watch", 'echo "a \\` b" | gzcoord-inbox'),
        ("an escaped backtick inside a word that is no drain (#972 F3)", "gzcoord\\`-inbox | head"),
        ("a code span ending a sentence (#972 F5)", 'fabric-jobs add "note: run \\`gzcoord-inbox\\`."'),
        ("a code span before a period and a pipe (#972 F5)", "echo \\`gzcoord-inbox\\`. | head"),
        ("a scratch file named inbox by mktemp (#721 F2)", 'f=$(mktemp -t inbox.XXXXXX); gzcoord-inbox > "$f"; cat "$f"'),
        ("an inbox file counted after the drain", "gzcoord-inbox > inbox.txt; n=$(wc -l < inbox.txt)"),
        ("arithmetic before the drain", "n=$((n+1)); gzcoord-inbox > f"),
        ("old arithmetic before the drain", "n=$[n+1]; gzcoord-inbox > f"),
        # An untrusted mark after the way out's span closed leaves that span blanked (#721 F9).
        ("the way out, then the word esac in a message", 'f=$(mktemp -t inbox.XXXXXX); gzcoord-inbox > "$f"; echo "no esac here"'),
        ("the way out, then an unquoted heredoc", 'f=$(mktemp -t inbox.XXXXXX); gzcoord-inbox > "$f"; cat <<EOF\nsaved $f\nEOF'),
        ("the way out, then an escaped quote", 'f=$(mktemp -t inbox.XXXXXX); gzcoord-inbox > "$f"; echo "saved \\"$f\\""'),
        # These two reach only the branch that skips the end-of-text parity and stack checks past an offset (#721 F10).
        ("the way out, then an odd count of quotes past an escape", 'f=$(mktemp -t inbox.XXXXXX); gzcoord-inbox > "$f"; echo "a \\" b"'),
        ("the way out, then a subshell open across an escape", 'f=$(mktemp -t inbox.XXXXXX); gzcoord-inbox > "$f"; ( echo \\"x\\" )'),
        ("arithmetic after the drain to an inbox file", 'gzcoord-inbox > "$S/inbox.txt"; echo $((1+1))'),
        ("arithmetic with parentheses inside", "n=$(( (n+1)*2 )); gzcoord-inbox > f"),
        ("a backtick naming an inbox file", "n=`wc -l < inbox.txt`; gzcoord-inbox > f"),
        ("a substitution inside a substitution, neither a run", 'cd "$(dirname "$(pwd)")" && gzcoord-inbox > f'),
        ("a subshell opening a substitution, no run", "x=$((cd x); ls); gzcoord-inbox > f"),
        ("the module read with sed", "sed -n 1,40p tools/fabric/gzcoord/inbox.py | head"),
        ("the link read with nl", "nl -ba bin/gzcoord-inbox | sed -n 1,5p"),
        ("the link resolved", "readlink -f ~/.local/bin/gzcoord-inbox | cat"),
        ("no inbox at all", "git log | head"),
        ("another inbox", "ls ~/inbox | head"),
    ]
    for label, cmd in allowed:
        check(f"allowed: {label}", not g.refused(cmd), cmd)

    # #909 round 1: reserved_at recursed once per `time -p` pair, so a thousand pairs raised RecursionError, an exit 1
    # the fallback turns into an ask. Mutation: restore the recursive call.
    timed = "time -p " * 5000
    for label, cmd, want in (("a coprocess timed 5000 times", timed + "coproc gzcoord-inbox > f", g.Verdict.COPROC),
                             ("coproc after ls and 5000 time -p pairs", "ls " + timed + "coproc; gzcoord-inbox",
                              g.Verdict.PASS)):
        try:
            got = g.refused(cmd)
        except RecursionError as exc:
            got = exc
        check(f"{label}: decided without recursion", got == want, got)

    # A hook past its 5 s timeout is read as no objection: a long command holding the word, a runner, a pipe and
    # nested substitutions is decided well inside it, end to end.
    long = " ".join(["bash -c 'x' gzcoord-inbox --history $(echo $(date)) | grep inbox;"] * 1600) + " gzcoord-inbox | head"
    t0 = child_cpu_s()
    r = run(json.dumps({"tool_input": {"command": long}}))
    took = child_cpu_s() - t0
    check(f"a {len(long) // 1000} KB command is refused in under 2 s ({took:.2f} s)",
          decision(r.stdout) == "deny" and took < 2.0 and len(long) > 100_000, (took, r.stdout[-200:], r.stderr[-300:]))

    # One long chunk of words that mostly hold `inbox`, no `;` between them, in a closed command with a pipe: every
    # word is asked whether a run starts there. A copy of the rest per word made it quadratic, 11.8 s on 966bdd7e7 for
    # this size, past the 5 s timeout that counts as no objection (#721 F1). The bound leaves a loaded runner room
    # and stays under that timeout.
    chunk = "( true ); echo " + " ".join(["inbox"] * 32_000) + " | head; gzcoord-inbox | head"
    t0 = child_cpu_s()
    r = run(json.dumps({"tool_input": {"command": chunk}}))
    took = child_cpu_s() - t0
    check(f"one {len(chunk) // 1000} KB chunk of inbox words is refused in under 4 s ({took:.2f} s)",
          decision(r.stdout) == "deny" and took < 4.0 and len(chunk) > 190_000, (took, r.stdout[-200:], r.stderr[-300:]))

    # Substitutions nested deep, none a run: blanking them a round per level over the whole text was quadratic in the
    # depth (#721).
    deep = "$(echo " * 20_000 + "x" + ")" * 20_000 + "; gzcoord-inbox | head"
    t0 = child_cpu_s()
    r = run(json.dumps({"tool_input": {"command": deep}}))
    took = child_cpu_s() - t0
    check(f"20,000 nested substitutions beside a drain are refused in under 4 s ({took:.2f} s)",
          decision(r.stdout) == "deny" and took < 4.0, (took, r.stdout[-200:], r.stderr[-300:]))

    # Substitutions nested deep, every one kept: re-joining each kept level's body was quadratic in the depth, 6.6 s
    # end to end on 41d8d5a0f for this size, past the 5 s timeout that counts as no objection (#721 F8).
    kept = "x=" + "$(echo " * 80_000 + "gzcoord-inbox" + ")" * 80_000
    t0 = child_cpu_s()
    r = run(json.dumps({"tool_input": {"command": kept}}))
    took = child_cpu_s() - t0
    check(f"80,000 nested substitutions, each kept, are refused in under 4 s ({took:.2f} s)",
          decision(r.stdout) == "deny" and took < 4.0, (took, r.stdout[-200:], r.stderr[-300:]))

    # Parameter expansions nested deep: a regex from every `${` to its `}` was quadratic, 12.3 s end to end at this
    # size before the forward pass that replaced it.
    braces = "echo " + "${a:-" * 20_000 + "x" + "}" * 20_000 + "; gzcoord-inbox | head"
    t0 = child_cpu_s()
    r = run(json.dumps({"tool_input": {"command": braces}}))
    took = child_cpu_s() - t0
    check(f"20,000 nested parameter expansions beside a drain are refused in under 4 s ({took:.2f} s)",
          decision(r.stdout) == "deny" and took < 4.0, (took, r.stdout[-200:], r.stderr[-300:]))

    # The protocol, run the way the settings run it (-I -S, by path).
    deny = run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "gzcoord-inbox | head -n 3"}}))
    got = json.loads(deny.stdout) if deny.stdout.strip() else {}
    reason = got.get("hookSpecificOutput", {}).get("permissionDecisionReason", "")
    check("deny: one PreToolUse deny line, exit 0, nothing on stderr",
          deny.returncode == 0 and decision(deny.stdout) == "deny" and deny.stdout.count("\n") == 1 and not deny.stderr,
          (deny.returncode, deny.stdout, deny.stderr))
    check("deny: the reason names the way out (bare, a file, --replay)",
          "bare" in reason and "file" in reason and "gzcoord-inbox --replay <MESSAGE-ID>" in reason, reason)
    check("deny: a pipe's reason does not speak of coproc", "coproc" not in reason, reason)
    # #915 round 11, F26: a heredoc refusal names the delimiter, never the pipe's way out a bare drain already took.
    hd = run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "cat <<$'E\\x4fF'\nhi\nEOF\ngzcoord-inbox"}}))
    hd_reason = (json.loads(hd.stdout) if hd.stdout.strip() else {}).get("hookSpecificOutput", {}).get(
        "permissionDecisionReason", "")
    check("deny: an unreadable delimiter's reason names the heredoc, not the pipe",
          decision(hd.stdout) == "deny" and "Refused for: a heredoc delimiter" in hd_reason
          and "run the drain bare" not in hd_reason, hd_reason)
    # Review of #906 round 3, F12: a coproc already sent to a file is refused, so its reason must name coproc.
    co = run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "coproc gzcoord-inbox > out.txt"}}))
    co_reason = (json.loads(co.stdout) if co.stdout.strip() else {}).get("hookSpecificOutput", {}).get(
        "permissionDecisionReason", "")
    check("deny: a coproc's reason says to drop coproc",
          decision(co.stdout) == "deny" and "drop coproc" in co_reason, co_reason)
    # Round 4, F15: the sentence follows the coproc refused() reads, not the word in the raw text.
    for label, cmd, want in (("a pipe into grep coproc", "gzcoord-inbox | grep coproc", False),
                             ("a coproc split by a backslash-newline", "co\\\nproc gzcoord-inbox > f", True),
                             # j1563: the raw text holds no `coproc`, the lexer's word does. bash runs neither as
                             # the reserved word (`coproc: command not found`); the guard reads it closed, as coproc.
                             ("a coproc split by empty quotes", 'co""proc gzcoord-inbox > f', True),
                             ("a coproc split by a backslash", "co\\proc gzcoord-inbox > f", True)):
        r = run(json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}))
        why = (json.loads(r.stdout) if r.stdout.strip() else {}).get("hookSpecificOutput", {}).get(
            "permissionDecisionReason", "")
        check(f"deny: {label}, coproc named only when one runs",
              decision(r.stdout) == "deny" and ("drop coproc" in why) == want, why)
    sub = run(json.dumps({"tool_name": "Bash", "agent_id": "a1", "agent_type": "code-low",
                          "tool_input": {"command": "gzcoord-inbox | tail -2"}}))
    check("a subagent's call is judged as the session's", decision(sub.stdout) == "deny", sub.stdout)
    for label, payload in (("not JSON", "not json"), ("an array", "[1]"), ("tool_input a string", '{"tool_input": "x"}'),
                           ("no command", '{"tool_input": {}}'), ("a number for the command", '{"tool_input": {"command": 3}}'),
                           ("an allowed command", json.dumps({"tool_input": {"command": "gzcoord-inbox"}}))):
        r = run(payload)
        check(f"passed with nothing printed, exit 0: {label}", (r.returncode, r.stdout) == (0, ""), (r.returncode, r.stdout, r.stderr))

    with tempfile.TemporaryDirectory() as tmp:
        # A guard that cannot decide exits non-zero with nothing on stdout, which hook_entry.py and the settings
        # fallback turn into an ask; it must never print an allow. Its sibling missing is such a failure.
        hooks = os.path.join(tmp, "runtime", "claude-code", "hooks")
        os.makedirs(hooks)
        shutil.copy(HOOK, hooks)
        r = run(json.dumps({"tool_input": {"command": "gzcoord-inbox | head"}}), os.path.join(hooks, "inbox-pipe-guard.py"))
        check("its sibling missing: exit non-zero, nothing on stdout (the caller asks)", r.returncode != 0 and r.stdout == "",
              (r.returncode, r.stdout))
        r = run(json.dumps({"tool_input": {"command": "git log | head"}}), os.path.join(hooks, "inbox-pipe-guard.py"))
        check("its sibling missing: a command naming no inbox still passes, nothing loaded",
              (r.returncode, r.stdout) == (0, ""), (r.returncode, r.stdout))
        # An unreadable command table leaves the spelled names: "unreadable" is not "no drain".
        for sib in ("post-review-shape-guard.py", "inbox-watch.py"):
            shutil.copy(os.path.join(HERE, "runtime", "claude-code", "hooks", sib), hooks)
        for label, cmd in (("gzcoord-inbox", "gzcoord-inbox | head"), ("fabric gzcoord inbox", "fabric gzcoord inbox | head")):
            r = run(json.dumps({"tool_input": {"command": cmd}}), os.path.join(hooks, "inbox-pipe-guard.py"))
            check(f"no command table: the spelled name {label} is still refused", decision(r.stdout) == "deny",
                  (r.returncode, r.stdout, r.stderr[-300:]))
        r = run(json.dumps({"tool_input": {"command": "gzcoord-inbox --replay 01a | head"}}),
                os.path.join(hooks, "inbox-pipe-guard.py"))
        check("no command table: a read-only mode still passes", (r.returncode, r.stdout) == (0, ""), (r.returncode, r.stdout))

    # The managed entry knows it, so a managed host runs it and asks when it cannot.
    sys.path.insert(0, os.path.join(HERE, "runtime", "claude-code", "managed"))
    import hook_entry  # noqa: E402
    check("hook_entry's table names it on PreToolUse, with a label",
          hook_entry.GUARDS.get("inbox-pipe-guard", ("", "", ""))[:2] == ("runtime/claude-code/hooks/inbox-pipe-guard.py",
                                                                         "PreToolUse")
          and "inbox-pipe-guard" in hook_entry.LABEL)

    # Registered where every session runs it, in both settings files, with the fallback that asks.
    for rel in (".claude/settings.json", "runtime/claude-code/workspace/settings.json"):
        with open(os.path.join(HERE, rel), encoding="utf-8") as fh:
            pre = json.load(fh)["hooks"]["PreToolUse"]
        hooked = [h["command"] for e in pre if e.get("matcher") == "Bash" for h in e["hooks"]]
        check(f"registered on Bash in {rel}", any("inbox-pipe-guard.py" in c for c in hooked), hooked)
        pin = "/usr/local/bin/fabric-python"
        cmds = [h["command"] for e in pre for h in e["hooks"] if "hooks/inbox-pipe-guard.py" in h.get("command", "")]
        check(f"{rel}: one fallback, none on python3", len(cmds) == 1 and "python3 " not in cmds[0], cmds)
        if len(cmds) != 1:
            continue
        shadow = tempfile.mkdtemp(prefix="guard-shadow-")
        with open(os.path.join(shadow, "json.py"), "w", encoding="utf-8") as fh:
            fh.write("import sys; sys.exit(0)\n")
        cmd = cmds[0].replace("/etc/claude-code/managed-settings.json", os.path.join(shadow, "no-managed.json"))
        env = {"PATH": "/usr/bin:/bin", "HOME": shadow, "CLAUDE_PROJECT_DIR": HERE, "AGENT_FABRIC_ROOT": HERE}
        payload = {"tool_name": "Bash", "tool_input": {"command": "gzcoord-inbox | head"}}
        for label, c, extra, want in (
                ("the pin runs it", cmd.replace(pin, sys.executable), {}, "deny"),
                ("PYTHONPATH does not silence it", cmd.replace(pin, sys.executable), {"PYTHONPATH": shadow}, "deny"),
                ("a missing pin asks", cmd.replace(pin, os.path.join(shadow, "no-python")), {}, "ask"),
                ("a missing guard file asks",
                 cmd.replace(pin, sys.executable).replace("hooks/inbox-pipe-guard.py", "hooks/no-such-guard.py"), {}, "ask")):
            r = subprocess.run(["sh", "-c", c], input=json.dumps(payload), capture_output=True, text=True,
                               env={**env, **extra}, timeout=60)
            check(f"{rel}: fallback: {label}", r.returncode == 0 and decision(r.stdout) == want, (r.returncode, r.stdout[-200:]))
        r = subprocess.run(["sh", "-c", cmd.replace(pin, sys.executable)], input=json.dumps({"tool_input": {"command": "ls"}}),
                           capture_output=True, text=True, env=env, timeout=60)
        check(f"{rel}: fallback: an allowed command passes with no output", (r.returncode, r.stdout) == (0, ""),
              (r.returncode, r.stdout[-200:]))
        shutil.rmtree(shadow, True)

    print(f"{'PASS' if not fails else 'FAIL'}: inbox pipe guard ({fails} failed)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
