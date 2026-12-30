#!/usr/bin/env python3
"""Tests for runtime/claude-code/hooks/post-review-shape-guard.py: which
`fabric-pr post-review` calls are refused as not bare, which pass, and the
hook's protocol end to end (j540)."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory

# Held by tests/test_own_instance_tree.py: this file names AGENT_FABRIC_ROOT. The fallback cases build a closed
# environment, so no exported operator reaches them; the call changes nothing this suite does.
own_instance_tree()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(HERE, "runtime", "claude-code", "hooks", "post-review-shape-guard.py")
spec = importlib.util.spec_from_file_location("post_review_shape_guard", HOOK)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


def run(payload: str) -> str:
    return subprocess.run([sys.executable, HOOK], input=payload, capture_output=True, text=True, check=True).stdout


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    refused = [
        ("python-dev-01's call on #449, refused twice as [Self-Approval]",
         "cd /home/python-dev-01/projects/agent-fabric-j195 && fabric-pr post-review 449 --model fable "
         "< /home/python-dev-01/scratchpad/review1.md 2>&1 | tail -8"),
        ("fabric-coordinator's on 2026-10-27, with a command after it",
         "cd /home/user/projects/agent-fabric-x && fabric-pr post-review 437 < r.md; git log --oneline -1"),
        ("a pipe alone", "fabric-pr post-review 12 < r.md | tail -3"),
        ("2>&1 alone", "fabric-pr post-review 12 < r.md 2>&1"),
        ("a command before it on its own line", "cd /x\nfabric-pr post-review 12 < r.md"),
        ("an env assignment", "LC_ALL=C fabric-pr post-review 12 < r.md"),
        ("the script by path", "bin/fabric-pr post-review 12 < r.md"),
        ("a variable for the report", 'fabric-pr post-review 12 < "$f"'),
        ("a heredoc", "fabric-pr post-review 12 <<'EOF'\nreport\nEOF"),
        ("an option before the subcommand, then a pipe", "fabric-pr --repo o/n post-review 3 < r | cat"),
        ("inside a substitution", "out=$(fabric-pr post-review 12 < r.md)"),
        ("after ||", "false || fabric-pr post-review 12 < r.md"),
        # Wrappers with no separator before the script (review of #451, F1).
        ("a brace group", "{ fabric-pr post-review 12 < r.md; } 2>&1"),
        ("time", "time fabric-pr post-review 12 < r.md"),
        ("timeout with a duration", "timeout 60 fabric-pr post-review 12 < r.md"),
        ("timeout with a signal and a duration", "timeout -s KILL 60 fabric-pr post-review 12 < r.md"),
        ("env", "env X=1 fabric-pr post-review 12 < r.md"),
        ("sudo with a user", "sudo -u x fabric-pr post-review 12 < r.md"),
        ("nohup", "nohup fabric-pr post-review 12 < r.md"),
        ("negated", "! fabric-pr post-review 12 < r.md"),
        ("inside if/then", "if true; then fabric-pr post-review 12 < r.md; fi"),
        ("bash -c", 'bash -c "fabric-pr post-review 12 < r.md"'),
        ("sudo sh -lc", "sudo sh -lc 'fabric-pr post-review 12 < r.md'"),
        ("bash -c --", 'bash -c -- "fabric-pr post-review 12 < r.md"'),
        ("eval", 'eval "fabric-pr post-review 12 < r.md"'),
        ("a backslash before the name", "\\fabric-pr post-review 12 < r.md"),
        ("the name quoted", '"fabric-pr" post-review 12 < r.md'),
        ("in backticks", "x=`fabric-pr post-review 12 < r.md`"),
        ("wrapped, with an unclosed quote", "cd /x && fabric-pr post-review 12 < 'r.md"),
        # Round 2 of #451: a quoted substitution (F5), and the wrappers a parse of command positions missed (F1).
        ("a quoted substitution assigned", 'out="$(fabric-pr post-review 12 < r.md)"; echo "$out"'),
        ("a quoted substitution echoed", 'echo "$(fabric-pr post-review 12 < r.md)"'),
        ("quoted backticks", 'x="`fabric-pr post-review 12 < r.md`"'),
        ("time -p", "time -p fabric-pr post-review 12 < r.md"),
        ("sudo -E bash -c", 'sudo -E bash -c "fabric-pr post-review 12 < r.md"'),
        ("env -i bash -c", 'env -i bash -c "fabric-pr post-review 12 < r.md"'),
        ("nice -10 bash -c", 'nice -10 bash -c "fabric-pr post-review 12 < r.md"'),
        # Mutation: post-review-shape-guard.py bare(), drop its `read[1][:1] == [VERB]` clause (an option before the verb is not bare)
        ("an option before the subcommand, no pipe", "fabric-pr --repo o/n post-review 3 < r.md"),
        ("the same through the dispatcher", "fabric pr --repo o/n post-review 3 < r.md"),
        ("a heredoc fed to bash", "bash <<EOF\nfabric-pr post-review 12 < r.md\nEOF"),
        ("a quoted heredoc fed to bash", "bash <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF"),
        # bash removes a backslash-newline before it reads the delimiter: the heredoc ends at EOF and the post-review
        # after it runs (#915 round 6, F12). Mutation: keep the newline in the delimiter.
        ("a post-review after a delimiter that opens with a backslash-newline",
         "cat <<\\\nEOF\nx\nEOF\nfabric-pr post-review 1 < r.md | tee log"),
        ("a post-review after an ANSI-C quoted delimiter", "cat <<$'EOF'\nx\nEOF\nfabric-pr post-review 1 < r.md | tee log"),
        # Delimiters the scan cannot read as bash does (#915 round 7, F18): read as none, the post-review after is live.
        ("a post-review after an ANSI-C delimiter holding an escape",
         "cat <<$'E\\x4fF'\nx\nEOF\nfabric-pr post-review 1 < r.md | cat\nE\\x4fF"),
        ("a post-review after a delimiter whose expansion holds a space",
         "cat <<'E'${x y}\nE${x y}\nfabric-pr post-review 1 < r.md | cat\nE${x"),
        ("a post-review after a delimiter holding a command substitution",
         "cat <<'E'$(x)\nE$(x)\nfabric-pr post-review 1 < r.md | cat\nE$"),
        # A double-quoted part holding an expansion (#915 round 8, F19), and the lines an unsure delimiter would
        # swallow unwalked: a runner and an expanded command word (F20). Each refused for the heredoc itself.
        ("a post-review after a double-quoted delimiter whose substitution holds a quote",
         'cat <<"$(echo ")")"\nbody1\n$(echo ))\nfabric-pr post-review 1 < r.md | cat\n$(echo '),
        ("a runner after an unsure delimiter", "cat <<$'E\\x4fF'\nx\nEOF\nbash -c 'fabric-pr post-review 1 < r.md'\nE\\x4fF"),
        ("an expanded command word after an unsure delimiter", "cat <<$'E\\x4fF'\nx\nEOF\n$c post-review 1 < r.md\nE\\x4fF"),
        # A `<(`, `>(` or extglob `@(` glued to the delimiter is part of bash's word, which then ends at `E<(x)`, not at
        # the scan's `E` (#915 round 9, F21); an unquoted body's backslash-newline ends it at `EO\` + `F` (section 2).
        ("a post-review after a delimiter glued to <(", "cat <<'E'<(x)\nE<(x)\nfabric-pr post-review 1 < r.md | cat\nE"),
        ("a post-review after a delimiter glued to >(", "cat <<'E'>(x)\nE>(x)\nfabric-pr post-review 1 < r.md | cat\nE"),
        ("an expanded word after an unquoted delimiter glued to <(", "cat <<E<(x)\nE<(x)\n$c post-review 1 < r.md\nE"),
        ("an expanded word after an extglob delimiter", "cat <<E@(a b)\nx\nE@(a b)\n$c post-review 1 < r.md\nE@"),
        ("an expanded word after a body a backslash-newline ended", "cat <<EOF\nx\nEO\\\nF\n$c post-review 1 < r.md\nEOF"),
        # An even run of backslashes joins nothing: bash ends the body at `EOF` after `x\\\\` (#915 round 10, F24).
        ("an expanded word after a body whose even backslash run joined nothing", "cat <<EOF\nx\\\\\nEOF\n$c post-review 1 < r.md\nEOF"),
        ("a runner after a body a backslash-newline ended", "cat <<EOF\nx\nEO\\\nF\nbash -c 'fabric-pr post-review 1 < r.md'\nEOF"),
        # Mutation S10 (j830): `<<<` stepped one character at a time, so `<< 'x'` at i+1 opened a heredoc that hid the
        # next line; bash reads a here-string, and the line after it runs.
        ("a quoted here-string, then the command", "cat <<< 'x'\nfabric-pr post-review 1 < r.md"),
        ("a double-quoted here-string, then the command", 'cat <<< "a b"\nfabric-pr post-review 1 < r.md'),
        ("a quoted here-string with no space, then the command", "cat <<<'x'\nfabric-pr post-review 1 < r.md"),
        ("single quotes piped to a shell", "printf '%s' 'fabric-pr post-review 12 < r.md' | sh"),
        ("1500 nested evals (F7)", "eval " * 1500 + "fabric-pr post-review 1"),
        # Round 3 of #451: quoting read differently from bash hid a later call (F10), and runners it did not name.
        ("ANSI-C quoting with an escaped quote", "echo $'it\\'s' ; fabric-pr post-review 12 < r.md"),
        ("an indented delimiter inside a quoted heredoc",
         "cat > d.md <<'EOF'\n  EOF\nit's\nEOF\nfabric-pr post-review 12 < r.md"),
        ("an indented delimiter after <<- is spaces, not tabs", "cat <<-'EOF'\n  EOF\nit's\n\tEOF\nfabric-pr post-review 1|x"),
        ("su -c", "su -c 'fabric-pr post-review 12 < r.md' me"),
        ("ssh", "ssh h 'fabric-pr post-review 12 < r.md'"),
        ("the shell's name quoted", "\"bash\" -c 'fabric-pr post-review 12 < r.md'"),
        ("source as a command word", ". /dev/stdin <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF"),
        ("a quote left open over the words", "cd /x; 'fabric-pr post-review 12 < r.md"),
        # `.` reading stdin where the command word was misread (j543, #451 round 4 F11): a brace group, an elif, a
        # case arm, a leading redirection.
        ("source in a brace group", "{ . /dev/stdin <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF\n}"),
        ("source after elif", "if false; then :; elif . /dev/stdin <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF\nthen :; fi"),
        ("source in a case arm", "case x in x) . /dev/stdin <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF\n;; esac"),
        ("source after a leading redirection", "2>/dev/null . /dev/stdin <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF"),
        # A runner by path is one only as a command word (j543, F12); by bare name it still counts anywhere.
        ("a shell by path as the command word", "/bin/bash -c 'fabric-pr post-review 12 < r.md'"),
        ("a shell by path after a wrapper", "sudo /usr/bin/bash -c 'fabric-pr post-review 12 < r.md'"),
        ("a bare shell name as an argument: find -exec", "find . -exec bash -c 'fabric-pr post-review 1' \\;"),
        # A shell by path where the walk misreads the command word: refused unless a reader is the command
        # (review of #501 round 4, F6: each passed at 393cd13c).
        ("a shell by path after sudo -u", "sudo -u root /bin/bash -c 'fabric-pr post-review 12 < r.md'"),
        ("a shell by path after a leading redirection", "2>/dev/null /bin/bash -c 'fabric-pr post-review 12 < r.md'"),
        ("a shell by path after timeout 5s", "timeout 5s /bin/sh -c 'fabric-pr post-review 12 < r.md'"),
        ("a shell by path after timeout -s KILL 60", "timeout -s KILL 60 /bin/bash -c 'fabric-pr post-review 12 < r.md'"),
        ("source -- after a leading redirection (round 4 risk)",
         "2>/dev/null . -- /dev/stdin <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF"),
        ("source of another fd's heredoc (round 4 risk)", "2>/dev/null . /dev/fd/3 3<<'EOF'\nfabric-pr post-review 12 < r.md\nEOF"),
        ("a heredoc fed to a shell by path after 2>&1",
         "2>&1 /usr/bin/bash <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF"),
    ]
    # A command word the walk cannot name, with post-review text or an input on the line (#631 reviews F1, F2; j830).
    # Mutation: post-review-shape-guard.py refused(), `return dynamic` made `return False` (and live_text's flag ignored).
    held = "read -r c <<< 'fabric-pr post-review 1'; "
    unnameable = [
        # What the reviews of #631 named.
        ("a command held in a variable", "x='fabric-pr post-review 1'; $x < r.md"),
        ("read into a variable, run", held + "$c"),
        ("$SHELL -c", "$SHELL -c 'fabric-pr post-review 1 < r.md'"),
        ("an expansion glued to a letter", "read -r c <<< 'abric-pr post-review 1'; f$c < r.md"),
        ("an expansion glued to a letter, the text after it", "c=val; e$c 'fabric-pr post-review 1 < r.md'"),
        ("after timeout 5s", held + "timeout 5s $c < r.md"),
        ("after sudo -u root", held + "sudo -u root $c < r.md"),
        ("after a leading redirection", held + "2>/dev/null $c < r.md"),
        ("after setsid, a wrapper nobody listed", held + "setsid $c < r.md"),
        ("after stdbuf -oL", held + "stdbuf -oL $c < r.md"),
        ("xargs with another replace string", "xargs -0 -I X env -S X <<< 'fabric-pr post-review 1'"),
        ("xargs with {} and env", "xargs -0 -I{} env {} <<< 'fabric-pr post-review 1'"),
        ("the name in a variable, the verb after it", "c='fabric-pr'; \"${c}\" post-review 1"),
        ("a redirection before an expansion holding the whole line", "c='fabric-pr post-review 1'; 2>/dev/null $c"),
        ("an expansion in the shell's path", "c=bash; /bin/${c} -c 'fabric-pr post-review 1'"),
        # Review of #637, F1: a word with a mark anywhere outside single quotes is unnamed, a `/` before it included.
        ("a slash in a substitution operator", held + "${c/z/z} < r.md"),
        ("a slash in a trailing-slash strip", held + "${c%/} < r.md"),
        ("a slash in a prefix strip", held + "${c##*/} < r.md"),
        ("a slash after a word-split expansion", "c='fabric-pr post-review 1 .'; $c/ < r.md"),
        ("a slash inside a double-quoted operator", held + '"${c//z/z}" < r.md'),
        ("a slash in a default, after the word split", held + "${d:-x/y}$c/ < r.md"),
        ("an unquoted root before the script", "R='fabric-pr post-review 1 .'; $R/bin/fabric-pr < r.md"),
        ("a slash after the marks of a brace list", "{fabric-pr,'post-review',--repo,o/n,1} < r.md"),
        ("a slash in ANSI-C text, the name spelled by escapes", "$'/x/\\x66abric-pr' post-review 1 < r.md"),
        ("a slash in ANSI-C text, a shell", "$'/bin/\\x62ash' -c 'fabric-pr post-review 1 < r.md'"),
        # Costs of failing closed: a quoted root names the script no more than an unquoted one.
        ("a double-quoted root before the script", 'cd /x && "$R"/bin/fabric-pr arm 3 --dry-run < r.md'),
        ("a double-quoted expansion before the slash", 'c=x; "${c}"/bin/fabric-pr arm 3 < /dev/null'),
        ("an unquoted root, beside the name only", 'cd "$d" && $ROOT/bin/fabric-pr arm 3 --dry-run'),
        # F2, F10: the walk does not know an option's value from the command, so a word after an option is never the
        # PLAIN command, and an unnamed word counts whether or not it is a value.
        ("env -u with a plain value", held + "env -u echo $c < r.md"),
        ("exec -a with a plain value", held + "exec -a echo $c < r.md"),
        ("sudo -u with a plain value", held + "sudo -u test $c < r.md"),
        ("xargs -I with a plain replace string", "xargs -I echo env -S echo <<< 'fabric-pr post-review 1'"),
        ("timeout -s with a plain value", held + "timeout -s true 5 $c < r.md"),
        ("nice -n then exec, with a plain value", held + "nice -n true exec -a printf $c"),
        ("env with an option cluster", held + "env -vu echo $c < r.md"),
        ("sudo with an option cluster", held + "sudo -Eu test $c < r.md"),
        ("xargs with an option cluster", "xargs -rI echo env -S echo <<< 'fabric-pr post-review 1'"),
        ("env with an abbreviated long option", held + "env --uns echo $c < r.md"),
        ("a wrapper nobody listed, with an option value", held + "strace -o echo $c < r.md"),
        ("env with a flag before -u", held + "env -E -u echo $c < r.md"),
        ("sudo --user=value", held + "sudo --user=test $c < r.md"),
        ("env -u with the value held", held + "env -u $c < r.md"),
        ("sudo -u with the value held", held + "sudo -u $c < r.md"),
        ("timeout -s with the value held", held + "timeout -s $c < r.md"),
        ("exec -a with the value held", held + "exec -a $c < r.md"),
        ("nice -n with the value held", held + "nice -n $c < r.md"),
        ("env -u with a glob and the value held", held + "env -u *$c < r.md"),
        # Codex round 3 of #637, F1: an assignment word and a word starting with `-` are never a command's name, a
        # path-valued one included. Mutation: post-review-shape-guard.py end_word(), drop the `full[:1] == "-" or
        # ASSIGN.match(full)` branch.
        ("env with a path-valued assignment", held + "env TAG=/tmp/echo $c < r.md"),
        ("env with a second path-valued assignment", held + "env A=1 B=/usr/bin/true $c < r.md"),
        ("env with a glued long option", held + "env --chdir=/tmp/echo $c < r.md"),
        ("env with a glued short option value", held + "env -C/tmp/echo $c < r.md"),
        # Extglob: the shell picks the letters of a word with `@(`, `+(`, `!(`, `?(` or `*(` in it, and the walk reads
        # `(` as a separator. Mutation: drop the `if c == "(" and s.uq and s.uq[-1] in "@+!?*"` mark in live_text().
        ("an extglob @( in the command word", "shopt -s extglob\n/tmp/b/fabric-p@(r) post-review 1 < r.md"),
        ("an extglob +( in the command word", "shopt -s extglob\n/tmp/b/fabric-p+(r) post-review 1 < r.md"),
        ("an extglob !( in the command word", "shopt -s extglob\n/tmp/b/fabric-pr!(x) post-review 1 < r.md"),
        ("an extglob @( in a path-less command word", "shopt -s extglob\nfabric-pr@(x) post-review 1 < r.md"),
        # A wrapper's positional operand is no command: a PLAIN name there does not end the open phase. Mutation:
        # post-review-shape-guard.py end_word(), drop the `s.phase == "open" and s.operands` branch.
        ("sg with a plain group name", held + "sg test $c < r.md"),
        # #637 F16: an option-led operand then a non-PLAIN command still sets env's and xargs's flags. Mutation:
        # drop the `literal(s, name, full)` call in the operands branch of end_word().
        ("runuser -u, then env -S", "runuser -u me env -S 'fabric-pr post-review 1' < r.md"),
        ("chroot --userspec, then env -S", "chroot --userspec=me:me / env -S 'fabric-pr post-review 1' < r.md"),
        ("runuser -u, then xargs", "runuser -u me xargs -r fabric-pr < list"),
        ("chroot --userspec, then xargs", "chroot --userspec=me:me / xargs -r fabric-pr < list"),
        # #637 F19/F16: a find swallowed as an operand (the operand named like a wrapper, or after an option-led one)
        # still has its -exec judged. Mutation: drop the `full in EXEC_FLAGS and s.phase == "open"` line in end_word()
        # and all three pass.
        ("chroot to a directory named ip, find -exec {}",
         "chroot /srv/ip find /x -name 'fabric-pr' -exec {} post-review 1 \\; < r.md"),
        ("sg su, find -execdir {}", "sg su find /x -name 'fabric-pr' -execdir {} post-review 1 \\; < r.md"),
        ("runuser -u, find -exec {}", "runuser -u me find /x -name 'fabric-pr' -exec {} post-review 1 \\; < r.md"),
        # #637 round 6, F22: a real wrapper in the operand slot after an option-led operand takes its own operand, so
        # the expansion after it is the command. Mutation: restore the operand count after the operands-branch
        # literal() and all four pass.
        ("runuser -u, then sg GROUP $c", "runuser -u me sg test \"$c\" post-review 1 < r.md"),
        ("runuser -u, then ip netns exec NAME $c", "runuser -u me ip netns exec test \"$c\" post-review 1 < r.md"),
        ("chroot --userspec, then sg GROUP $c", "chroot --userspec=me:me / sg test \"$c\" post-review 1 < r.md"),
        ("runuser -u, then su USER -c $c", "runuser -u me su test -c \"$c\" < r.md"),
        ("chroot with a plain directory name", held + "chroot test $c < r.md"),
        ("ip netns exec with a plain name", held + "ip netns exec test $c < r.md"),
        ("ip -n netns exec with a plain name", held + "ip -n netns exec echo $c < r.md"),
        ("runuser with a plain user", held + "runuser test $c < r.md"),
        ("runuser -u with a value and a plain operand", held + "runuser -u test echo $c < r.md"),
        # F3: a second `-exec` is judged as the first is.
        ("a second find -exec of an expansion",
         "c='fabric-pr post-review 1'; find . -maxdepth 0 -exec true \\; -exec $c \\;"),
        ("a third find -exec of an expansion",
         "c='fabric-pr post-review 1'; find . -exec true \\; -exec echo {} + -exec $c \\;"),
        # F4: the dispatcher runs its noun as a command.
        ("the dispatcher with its noun held", "read -r c <<< 'pr post-review 1'; fabric $c < r.md"),
        ("the dispatcher with the whole line held", "read -r c <<< 'pr post-review 1'; fabric \"$c\" < r.md"),
        # Shapes they did not name.
        ("a command substitution as the command word", "$(echo fabric-pr) post-review 12 < r.md"),
        ("backticks as the command word", "`printf fabric-pr` post-review 12 < r.md"),
        ("ANSI-C quoting spelling the name", "$'\\x66abric-pr' post-review 12 < r.md"),
        ("a glob in the command word", "fabric-p? post-review 12 < r.md"),
        ("a bracket glob in the command word", "/opt/bin/fabric-p[r] post-review 12 < r.md"),
        ("a brace expansion in the command word", "{fabric-pr,x} post-review 12 < r.md"),
        ("xargs feeding a wrapper", "xargs env <<< 'fabric-pr post-review 1'"),
        ("xargs with a command it does not name", "xargs nice -n 5 <<< 'fabric-pr post-review 1'"),
        ("find -exec of an expansion", "c='fabric-pr post-review 1'; find . -maxdepth 0 -exec $c \\;"),
        ("find -exec of a wrapper", "find . -maxdepth 0 -exec env -S 'fabric-pr post-review 1' \\;"),
        ("env -S", "env -S 'fabric-pr post-review 1 < r.md'"),
        ("a loop over quoted lines", "for c in 'fabric-pr post-review 1'; do $c < r.md; done"),
        ("a substitution held in a variable", "cmd=$(echo 'fabric-pr post-review 1'); $cmd < r.md"),
        ("an expansion after exec and nice", held + "nice -n 5 exec $c"),
        ("a parameter operator in the command word", held + "${c%% *} 1 < r.md"),
        ("an expansion in a pipeline's second command", "echo 'fabric-pr post-review 1' | $SHELL"),
        ("after a here-string and a brace group", "{ read -r c <<< 'fabric-pr post-review 1'; }; \"$c\""),
        ("a substitution glued into the name", "fabric-$(echo pr) post-review 12 < r.md"),
    ]
    # Mentions the shell may run, refused on purpose: the deny names the way through (single quotes, a quoted heredoc,
    # a file). Pinned so a change to what is over-reported is a decision, not a drift.
    over_reported = [
        ("an unquoted echo", "echo fabric-pr post-review 12"),
        ("an unquoted echo after a separator", "cd /x && echo fabric-pr post-review 12"),
        ("an unquoted heredoc body", "cat > doc.md <<EOF\nPost with\nfabric-pr post-review 12 < r.md\nEOF"),
        ("a double-quoted commit message", 'git commit -m "post-review: bare form\n\nfabric-pr post-review 12 < r.md"'),
        ("a double-quoted grep", 'grep -E "arm|fabric-pr post-review" docs'),
        ("a redirection target named post-review", "fabric-pr arm 3 > post-review.log"),
        # Review of #637, F12: the costs of failing closed, pinned as decisions. xargs, parallel, find -exec and env -S
        # are refused beside a `<` or the words, an expansion or not; a root before the script whenever the line
        # holds fabric-pr.
        ("xargs -r of rm, an input and no expansion", "xargs -r rm -f < list.txt"),
        ("xargs -n1 after an input", "grep -c x < f | xargs -n1 echo"),
        ("xargs -0 of grep over the words", "git ls-files -z | xargs -0 grep -l 'post-review'"),
        ("a quoted root before the script, no post-review", '"$R"/bin/fabric-pr gate 12'),
        ("a quoted root before the script, after a cd", 'cd "$WT" && "$WT"/bin/fabric-pr arm 3'),
        ("sudo -n of grep with an expanded argument", "sudo -n grep -n x \"$f\" < /dev/null"),
        ("a bare runner name as an argument", "grep -rn 'fabric-pr post-review' bash"),
    ]
    allowed = [
        ("the bare form", "fabric-pr post-review 449 --model fable < /home/a/scratchpad/review1.md"),
        ("with --repo", "fabric-pr post-review --repo BlueTeam-OU/agent-fabric-gateway 75 --model fable < report"),
        ("surrounding whitespace", "  fabric-pr post-review 12 < r.md\n"),
        ("a quoted path with spaces", "fabric-pr post-review 12 < '/home/a/my report.md'"),
        ("no report redirected", "fabric-pr post-review 12"),
        # Controls for #915 rounds 9-10: a backslash-newline inside an unquoted body that joins two text lines, and a
        # `<(` after a space, a redirection beside the delimiter, not part of it.
        ("a joined line inside an unquoted body", "cat <<EOF\na \\\nb\nEOF\necho done"),
        ("a <( after a space beside a quoted delimiter", "cat <<'E' <(x)\nE\necho done"),
        ("another fabric-pr subcommand, wrapped", "cd /x && fabric-pr arm 12 --dry-run 2>&1 | tail -5"),
        ("post-review before fabric-pr", "grep -n post-review bin/fabric-pr"),
        # Mentions the shell never runs (review of #451, F2 and F8).
        ("a single-quoted grep", "grep -rn 'fabric-pr post-review' docs/ | head"),
        ("a single-quoted echo with a separator", "echo 'x; fabric-pr post-review 12'"),
        ("a single-quoted gh comment body", "gh pr comment 1 --body '(fabric-pr post-review 12)'"),
        ("a quoted heredoc body, then a command", "cat > d.md <<'EOF'\nx; fabric-pr post-review 1\nEOF\ngit add d.md"),
        ("the commit idiom: a quoted heredoc in a quoted substitution",
         "git commit -F- <<'EOF'\nit's the bare form\n\nfabric-pr post-review 12 < r.md\nEOF"),
        ("the commit idiom with -m \"$(cat <<'EOF' … )\"",
         "git commit -m \"$(cat <<'EOF'\nit's the bare form: fabric-pr post-review 12 < r.md\nEOF\n)\""),
        ("a comment with an apostrophe", "cd x\n# don't use fabric-pr post-review wrapped\nls"),
        ("${VAR} before single-quoted words", "printf %s ${A} 'fabric-pr post-review'"),
        # `.` as an argument is a path, not source (review of #451, F9).
        ("a single-quoted grep of .", "grep -rn 'fabric-pr post-review' ."),
        ("rg of .", "rg 'fabric-pr post-review' ."),
        ("git grep -- .", "git grep -n 'fabric-pr post-review' -- ."),
        ("chroot DIR, then find -exec grep", "chroot /srv/x find . -name x -exec grep -l y {} \\; < /dev/null"),
        ("find . piped to xargs grep", "find . -name '*.md' | xargs grep -l 'fabric-pr post-review'"),
        ("git add . then a quoted-heredoc commit", "git add . && git commit -F- <<'EOF'\nfabric-pr post-review 12\nEOF"),
        ("a <<- heredoc ended by a tab-indented delimiter", "cat <<-'EOF'\n\tfabric-pr post-review 1\n\tEOF\nls"),
        # Each decided by one reading alone, so each is pinned on its own (the F10 cases above fall to the open quote too).
        ("ANSI-C quoting, then a single-quoted mention", "echo $'a\\'b' 'fabric-pr post-review'"),
        ("an indented line like the delimiter inside a quoted heredoc", "cat <<'EOF'\n  EOF\nfabric-pr post-review 1\nEOF\nls"),
        # A path whose last part names a runner, as an argument, runs nothing (j543, #451 round 4 F12).
        ("a single-quoted grep of a directory named ssh", "grep -rn 'fabric-pr post-review' runtime/ssh"),
        ("a single-quoted grep of tests/bash/", "grep -rln 'fabric-pr post-review' tests/bash/x.sh docs/flock"),
        ("git log of a path ending in sh", "git log -S 'fabric-pr post-review' -- policies/watch"),
        # Expansions that are arguments, or a command the walk can name, beside text that mentions the words.
        ("xargs of a plain command", "xargs grep -n foo"),
        ("xargs of grep over the words", "git ls-files | xargs grep -ln 'fabric-pr post-review'"),
        ("fabric-pr gate", "fabric-pr gate 12"),
        ("fabric-pr with an expanded argument", 'fabric-pr arm "$n" --dry-run'),
        ("a script path under a literal directory, an expanded argument", 'cd "$d" && bin/fabric-pr arm 3 --dry-run'),
        ("an ordinary pipeline", "git log --oneline | head -5 | wc -l"),
        ("an ordinary pipeline with an input and expansions", 'sort < "$f" | uniq -c | head -3'),
        ("a while-read loop over a file", 'while read -r l; do echo "$l"; done < list.txt'),
        ("a commit message from a heredoc in a substitution, the words in it",
         "git commit -m \"$(cat <<'EOF'\nfabric-pr post-review 12 < r.md\nEOF\n)\" && git status"),
        ("an assignment from a substitution", "x=$(date +%s) && git log -S 'post-review' -- docs"),
        ("sudo of a plain command with an expansion", 'sudo grep -n \'fabric-pr post-review\' "$f"'),
        ("timeout of a plain command with an expansion", 'timeout 60 grep -rn \'post-review\' "$d"'),
        ("find -exec of grep with an expanded -name", 'find . -name "$p" -exec grep -l \'fabric-pr post-review\' {} +'),
        ("gh comment with an expanded number", 'gh pr comment "$n" --body \'fabric-pr post-review 12\''),
        ("a for loop over an expansion", 'for f in $files; do grep -l \'post-review\' "$f"; done'),
        ("sed over a variable file", 'sed -i \'s/post-review/x/\' "$f"'),
        ("the test builtin with a glob-looking bracket", "[ -f x ] && grep -n 'post-review' x < /dev/null"),
        ("a stderr redirect before a plain command", "2>/dev/null grep -n 'post-review' bin/fabric-pr"),
        # F5: `[[` is the test builtin, as `[` is.
        ("the [[ test beside post-review text", "[[ -f x ]] && grep -n 'post-review' x"),
        ("the [[ test beside a redirection", "[[ -f x ]] && cat < x"),
        # F1, F2 and F3 must not refuse what they name correctly. F11's case (an operator's slash in an argument) is
        # dropped, and nothing replaces it: a word with a mark is unnamed wherever its slash stands, so no passing case
        # can tell a slash rule from none.
        ("sg with a group, then a plain command", 'sg test grep -n \'post-review\' "$f"'),
        ("an env assignment, then a plain command", 'env TAG=1 grep -n \'post-review\' "$f"'),
        ("sudo -u with a value, then a plain command", 'sudo -u test grep -n \'post-review\' "$f"'),
        ("a second find -exec of grep", "find . -exec true \\; -exec grep -l 'post-review' \"$f\" {} +"),
        # j880: a login whose name begins with the command's is not the command. Each of these was refused while the
        # trigger was a substring check. Mutation: COMMAND_WORD.search(cmd) made `COMMAND in cmd` refuses all three.
        ("a login named fabric-probe beside a substitution",
         "ssh -o BatchMode=yes $(python3 -c 'print(1)') 'id fabric-probe'"),
        ("fabric-probe-h2 in a double-quoted subject, an expanded path",
         'gzcoord-compose INFO --subject "fabric-probe-h2 renamed" -o $S/msg.txt'),
        ("fabric-probe beside a command word from a variable", 'id fabric-probe; $D/check.sh'),
    ]
    # The trigger (`fabric-pr` not followed by a word character or `-`) still holds the invariant for the command's own name, wherever a word ends.
    unnameable += [
        ("bin/fabric-pr beside a command word from a variable", 'x=1; $D/run gate bin/fabric-pr'),
        ("fabric-pr followed by a dot beside an expansion", 'echo fabric-pr. ; $c 1'),
        # Review 1 of #733, F5: the shell cuts the text before the name, so no left edge is asked for.
        # Mutation: COMMAND_WORD given back its lookbehind `(?<![\w-])` passes these.
        ("an ANSI-C escape letter glued before the name", "c=$'\\tfabric-pr'; $c \"$1\""),
        ("a word character glued before the name", 'c=xfabric-pr; ${c#x} "$1"'),
    ]
    # The right edge is what keeps a longer name passing. Mutation: dropping `-` from the lookahead refuses this.
    allowed += [("a login with a hyphen suffix beside an expansion", 'id fabric-pr-x; $D/check.sh')]
    # j36: an expanded argument of a command known not to run its arguments, beside a heredoc or a `<`. Each shape was
    # refused in a session. Mutation: post-review-shape-guard.py live_text()'s `plain` made PLAIN refuses the
    # fabric commands; `fabric-python` dropped from PLAIN refuses the fabric-python ones.
    allowed += [
        ("fabric-python reading a heredoc, an expanded argument",
         "fabric-python -I - \"$S/trace.json\" <<'EOF'\nprint(1)\nEOF"),
        ("fabric-python, an expanded argument, stdin from /dev/null", 'fabric-python -I - "$f" < /dev/null'),
        ("gzcoord-send of an expanded path after a quoted heredoc",
         "python3 - \"$S/m.txt\" <<'EOF'\nprint(1)\nEOF\ngzcoord-send $S/m.txt"),
        ("gzcoord-inbox in a while-read loop", 'while read m; do gzcoord-inbox --replay "$m"; done < $S/mids.txt'),
        ("fabric-review of an expanded path beside an input", "fabric-review brief $S/req.yaml < /dev/null"),
        ("fabric-ctl with an expanded login beside an input", "fabric-ctl $l jobs < /dev/null"),
        ("a path naming the guard as an argument", "fabric-python $S/x.py runtime/claude-code/hooks/post-review-shape-guard.py"),
        # j1133: the two shapes refused in session d51419ab (2026-11-28), both passed since j36, kept as written there.
        ("a review request written by an unquoted heredoc, then fabric-review brief",
         "S=/x && cat > $S/rr.yaml <<EOF\nmode: re-review\nrepository: $PWD\nEOF\n"
         "fabric-review brief $S/rr.yaml > $S/b.md 2>$S/b.err; echo rc=$?; cat $S/b.err"),
        ("gzcoord-compose, a quoted heredoc editing its file, gzcoord-send",
         "S=/x && gzcoord-compose REPLY --to h/l --subject \"s\" -o $S/r.txt >/dev/null && "
         "python3 - \"$S/r.txt\" <<'EOF'\nimport sys\nEOF\ngzcoord-send $S/r.txt"),
    ]
    # j36: the table's commands that run another command stay unnamed after them: `not_allowed` is what says so.
    # Mutation: fabric_plain() ignoring `not_allowed` passes all three.
    unnameable += [
        ("fabric-lease of an expansion", "fabric-lease x -- $c < r"),
        ("fabric-secret-run of an expansion", "fabric-secret-run -- $c < r"),
        ("fabric-host run of an expansion", "fabric-host run h $c < r"),
    ]
    # j36, j22's probe: `$(( … ))` is arithmetic, no command, when `))` closes it; a lone `)` makes it `$( (…) …)`, which
    # bash runs. Mutation: end_word's arithmetic return dropped refuses the substitution in arithmetic; the lone-`)`
    # branch dropped passes the two lone-`)` cases.
    allowed += [
        ("arithmetic over a substitution, beside an input", 'echo "$(( ($(date +%s%N)-s)/1000000 )) ms" < /dev/null'),
        ("a shift and a comparison in arithmetic, then a grep", 'echo $(( 1 << 3 )) $(( a < b ))\ngrep -n "$x" f < g'),
    ]
    unnameable += [
        ("a lone ) makes $(( a command substitution", "echo $(($c) < r)"),
        ("the same in double quotes", 'echo "$(($c) < r)"'),
        ("a substitution inside arithmetic is read as ever", "echo $(( $($c < r) ))"),
    ]
    # Review of #778, F1: a `#` in arithmetic is no comment (bash refuses that command and runs the next line), and an
    # arithmetic left open at the end names nothing. Mutation: the comment rule's `top != "A"` dropped passes the
    # second, whose later `))` closes what the comment held open; the end-of-input `dynamic` dropped passes the third;
    # both dropped, as at 18ae44b8, pass all three.
    unnameable += [
        ("a # in arithmetic, then an expanded command word", "echo $((x #))\n$c post-review 1 < r"),
        ("a # in arithmetic, a later )) after the command word", "echo $((x #))\n$c post-review 1 < r\necho ))"),
        ("arithmetic left open over an expanded command word", "echo $(( x\n$c post-review 1 < r"),
    ]
    refused += [("the words inside arithmetic stay live text", "echo $((fabric-pr post-review 1))")]
    # Review of #778, F2: in arithmetic a `<<` is a shift, never a heredoc whose delimiter swallows the next line; the
    # passing grep above was vacuous without these. Mutation: the arithmetic `<>` branch dropped passes both.
    unnameable += [
        ("a shift in arithmetic, then an expanded command word", "echo $(( 1 << 3 ))\n$c post-review 1 < r"),
        ("a shift and a comparison in arithmetic, then an expanded command word beside a <",
         'echo $(( 1 << 3 )) $(( a < b ))\n$g -n "$x" f < g'),
    ]
    # PR 778 round-2 review §2, j39: bash's other matched pairs hold `<<` as a shift or a pattern too, and bash 5.2 runs
    # the next line after each (read back on fabric-h2, 2026-12-05). Mutations: the `((` branch dropped passes the first
    # two; R or P never opened, or R's brackets uncounted, passes its case; `#` a comment in P passes `${#` and refuses
    # the grep; P's `<(` branch dropped passes the process substitution. The lone-`)` case keeps a refusal the walk had.
    unnameable += [
        ("a shift in a (( )) command, then an expanded command word", "(( x = 1 << 3 ))\n$c post-review 1 < r"),
        ("a # in a (( )) command, then an expanded command word", "(( a #)); $c post-review 1 < r"),
        ("a shift in $[ ], then an expanded command word", "echo $[ a[1] << 3 ]\n$c post-review 1 < r"),
        ("a << in ${ }, then an expanded command word", "echo ${x:-<<3}\n$c post-review 1 < r"),
        ("a ${# }, a later } after the command word", "echo ${#x}\n$c post-review 1 < r\necho }"),
        ("a process substitution in ${ } runs", "echo ${x:-<($c post-review 1 < r)}"),
        ("a lone ) makes (( a subshell", "(($c post-review 1) < r)"),
    ]
    # Review of #786: bash reads a heredoc's body at the next newline of the frame it was queued in. Each case below
    # was read back in bash 5.2 with a marker only running the line leaves (a file it creates); `echo` was not one. F1: a newline inside
    # one of these groups is no end of line, so the body comes after the group (the same in $(( )), pre-existing). F3:
    # a $( ) keeps its own heredocs (parse_comsub saves the outer ones), inside a group too; and the same for a bare
    # $( ) or backtick (pre-existing). F2: bash pairs `$$` first, so `$${` and `$$[` open no group. In double quotes
    # `"${x:-"<<3"}"` is one word (pre-existing), where no `<(` runs. `${ ` is a matched pair to bash 5.2 and a
    # command substitution to 5.3, so it names nothing. Mutations:
    # reading every pending heredoc at any newline passes the four group cases and the bare $( ) and backtick (the two
    # F3 cases pass under round 1's one floor for all, 78daa3097). F4: bash gathers a $( )'s unread heredocs at the
    # very next newline, in any frame, before that frame's own; a top-level <( ) is a frame too. F5: inside "…", through $[ ] or
    # $(( )) as well, no `<(` runs, and `"${ "` is 5.3's command substitution. F6: a `'` is a quote even there
    # (bash 5.2: `"${x:-'}"` is an open quote). F8: a top-level <( ) names no command word.
    # Mutations: close_sub dropping a $( )'s unread heredocs passes the two F4 cases and refuses the passing ones;
    # reading them only at a newline outside a group, or not in "…", refuses the matching passing case; the
    # top-level `<(` frame dropped passes its case; `dq` not inherited through R passes the `$[` one; a `'` read as a
    # character in a double-quoted group passes the F6 case; the frame marking its word refuses `comm`; D's `${ `
    # cause dropped passes the last; either `$$` branch dropped passes its two; D's
    # group branch dropped passes the nested quotes; P's `<(` taken in "…" passes the `$[` one; `${ `'s word cause
    # dropped passes the 5.2 one.
    unnameable += [
        ("a heredoc queued before a ${ } across a newline", "cat <<'E' ${x:-\n}\nE\n$c post-review 1 < r\necho }"),
        ("a heredoc queued before a $[ ] across a newline", "cat <<'E' $[1+\n0]\nE\n$c post-review 1 < r\necho ]"),
        ("a heredoc queued before a (( )) across a newline", "cat <<'E'; ((1+\n0))\nE\n$c post-review 1 < r\n# ))"),
        ("a heredoc queued before a $(( )) across a newline", "cat <<'E' $((1+\n0))\nE\n$c post-review 1 < r\n# ))"),
        ("$${ opens no group", "echo $${a; $c post-review 1 < r; echo }"),
        ("$$[ opens no group", "echo $$[ ; $c post-review 1 < r; echo ]"),
        ("$${ in double quotes opens no group", 'echo "$${a"\n$c post-review 1 < r\necho "}"'),
        ("$$[ in double quotes opens no group", 'echo "$$["; $c post-review 1 < r; echo "]"'),
        ("quotes nested in a double-quoted ${ }", 'echo "${x:-"<<3"}"\n$c post-review 1 < r'),
        ("a $( ) heredoc inside a ${ }, after an outer heredoc",
         "cat <<'A' ${x:-$(cat <<'B'\nA\nB\n)}\nA\n$c post-review 1 < r"),
        ("a $( ) heredoc inside a $[ ], after an outer heredoc",
         "cat <<'A' $[$(cat <<'B'\nA\nB\n)]\nA\n$c post-review 1 < r"),
        ("a $( ) across a newline, after a heredoc", "cat <<'A' $(\n$c post-review 1 < r\nA\n)\nA"),
        ("a backtick across a newline, after a heredoc", "cat <<'A' `\n$c post-review 1 < r\nA\n`\nA"),
        ("a $( )'s unread heredoc is read after it, so a ' in it hides nothing",
         "echo $(cat <<'B')\necho '\nB\n$c post-review 1 < r\necho '"),
        ("the same for a <( ) in a ${ }", "echo ${x:-<(cat <<'B')}\necho '\nB\n$c post-review 1 < r\necho '"),
        ("a top-level <( ) across a newline, after a heredoc", "cat <<'A' <(\n$c post-review 1 < r\nA\n)\nA"),
        ("no <( pairs in a ${ } under a $[ ] in double quotes", 'echo "$[${y+<(echo }]"\n$c post-review 1 < r\necho ")}]"'),
        ("a ' is a quote even in a double-quoted ${ }", 'echo "${x:-\'}" \'}"\n$c post-review 1 < r\necho \''),
        ("${ in double quotes (bash 5.3 runs it)", 'echo "${ $c post-review 1 < r; }"'),
        ("${ , a group to bash 5.2 and a command substitution to 5.3", "echo ${ <<'E' }\n$c post-review 1 < r\nE"),
        # F9: a runner reads a process substitution as its script, and text glued to one makes another word. Read
        # back: `bash <(…)`, `source <(…)` and `. <(…)` run it. Mutation: `whole` ignoring the runner passes the three;
        # the glued mark dropped passes the last (at the command word the frame marks its word anyway).
        ("bash reads a process substitution", 'bash <(echo "$c post-review 1 < r")'),
        ("source reads one", 'source <(echo "$c post-review 1 < r")'),
        (". reads one", '. <(echo "$c post-review 1 < r")'),
        ("a process substitution glued into the command word", "ec<(:)ho $c post-review 1 < r"),
        ("text glued after an argument's process substitution", "foo <(:)ho post-review 1 < r"),
        # Round 6: a runner behind a wrapper's operand or an unlisted wrapper reads it too (read back: all three run).
        # Mutation: `whole` keyed on `s.command` again passes the three.
        ("setsid bash reads one", 'setsid bash <(echo "$c post-review 1 < r")'),
        ("env -u HOME bash reads one", 'env -u HOME bash <(echo "$c post-review 1 < r")'),
        ("timeout -s KILL 60 bash reads one", 'timeout -s KILL 60 bash <(echo "$c post-review 1 < r")'),
        # F14: a `.` after eval or watch (CMDLINE_RUNNERS) sources it (`eval . <(…)`, `watch . <(…)`), and `coproc` is a wrapper whose
        # next word is the command. Read back: all run. Mutation: `.` counted only as the command word passes the eval
        # and watch cases; `coproc` out of WRAPPERS passes the last.
        ("eval . reads one", 'eval . <(echo "$c post-review 1 < r")'),
        ("eval -- . reads one", 'eval -- . <(echo "$c post-review 1 < r")'),
        ("watch . reads one", 'watch -g . <(echo "$c post-review 1 < r")'),
        ("coproc . reads one", 'coproc . <(echo "$c post-review 1 < r")'),
        # Round 10: a lone `{` after `function f` or `coproc N` opens a group whose first word is the command (read back:
        # both run). Mutation: the `{` reset dropped passes both.
        ("function f { . reads one", 'function f { . <(echo "$c post-review 1 < r"); }; f'),
        ("coproc N { . reads one", 'coproc N { . <(echo "$c post-review 1 < r"); }'),
        # F16: a `{` as an option value or argument keeps what the walk knew of the command. Mutation: the `{` calling
        # reset() passes all three.
        ("env -S behind a -u { option value", "env -u HOME -u { -S 'fabric-pr post-review 1' < r.md"),
        ("find -exec env -u { -S", "find . -maxdepth 0 -exec env -u { -S 'fabric-pr post-review 1' \\;"),
        ("bash -c with a { argument before a <(", 'bash -c \'. "$2"\' { x <(echo "$c post-review 1 < r")'),
        # F18: a `{` after a PLAIN command (`for ((…))`) opens the loop's body, whose words are commands. Read back: bash
        # runs `for ((…)) { $c; }` and `select x in 1; { $c; }`. Mutation: the `{` keeping the phase `plain` passes the
        # first two; the third never reaches it (its `;` ends the command, j42).
        ("a for (( )) body in braces", "for ((i=0;i<1;i++)) { $c post-review 1 < r.md; }"),
        ("a for (( )) body in braces sourcing a <(", 'for ((i=0;i<1;i++)) { . <(echo "$c post-review 1 < r"); }'),
        ("a select body in braces", "select x in 1; { $c post-review 1 < r.md; }"),
        # j42: a `do` with no `;` before it ends the loop's head as `{` does. Read back on bash 5.2: `for ((…)) do $c;
        # done` and `for x do $c; done` run $c. Mutation: the `do` branch dropped passes both.
        ("a for (( )) do body", "for ((i=0;i<1;i++)) do $c post-review 1 < r.md; done"),
        ("a for x do body", "for x do $c post-review 1 < r.md; done"),
        # j42: a runner reads an unnameable stdin as its script. Read back: `bash < <(…)`, `bash 0< <(…)`, `bash <<<
        # "…"` and `< <(…) bash` run it; `bash 3< <(…)` does not. Mutation: the redirection target dropped unjudged, as
        # before, passes all five.
        ("bash reads a process substitution on stdin", 'bash < <(echo "$c post-review 1 < r")'),
        ("sudo bash reads one on stdin", 'sudo bash < <(echo "$c post-review 1 < r")'),
        ("bash reads one on fd 0", 'bash 0< <(echo "$c post-review 1 < r")'),
        ("bash reads a here-string it cannot name", 'bash <<< "$c post-review 1 < r"'),
        ("a stdin redirection before the runner", '< <(echo "$c post-review 1 < r") bash'),
        # #789 F1: a nested loop counts its own head (read back: `for x do for y do $c` runs it). Mutation: loop_words
        # not reset in literal() passes both.
        ("a nested for x do body", "for x do for y do $c post-review 1 < r.md; done; done"),
        ("a for x do inside a for (( )) do", "for ((i=0;i<1;i++)) do for x do $c post-review 1 < r.md; done; done"),
        # #789 F2: an option and its value are no script operand (read back: `bash -o pipefail < <(…)` and `bash -s
        # < <(…)` run stdin). Mutation: option_value dropped passes the first; any word counted an operand both.
        ("a shell option's value is no script", 'bash -o pipefail < <(echo "$c post-review 1 < r")'),
        ("bash -s reads stdin", 'bash -s < <(echo "$c post-review 1 < r")'),
        # #789 review §2: a `<(` that is a redirection's target is that target, so the next word is a command word
        # (read back: `setsid -w < <(…) bash` runs it). Mutation: `whole` ignoring s.redir passes this.
        ("a stdin <( before a runner after an unlisted program", 'setsid < <(echo "$c post-review 1 < r") bash'),
        ("a <( target, then an unnamed command word after an unlisted program", "setsid < <(x) $c post-review 1 < r"),
        # #789 round 2 F1-F3: by bash's option grammar, these still run stdin (read back on bash 5.2 with a marker, all
        # but su, which asks a password here; `su USER` without -c runs a shell on stdin). Mutations: script_given()
        # without its su return passes the two su cases; counting no `o` passes the -euo one; stdin_flag
        # dropped the -s one; SHELL_VALUE_LONG emptied the --rcfile one; `stdin` ignored the three stdin paths.
        ("su USER reads stdin", 'su root < <(echo "$c post-review 1 < r")'),
        ("sudo su - USER reads a here-string", 'sudo su - me <<< "$c post-review 1 < r"'),
        ("a clustered -o takes a value", 'bash -euo pipefail < <(echo "$c post-review 1 < r")'),
        ("-s makes the operands positional", 'bash -s x < <(echo "$c post-review 1 < r")'),
        ("--rcfile takes a value", 'bash --rcfile f < <(echo "$c post-review 1 < r")'),
        ("bash /dev/stdin", 'bash /dev/stdin < <(echo "$c post-review 1 < r")'),
        (". /dev/stdin with a here-string", '. /dev/stdin <<< "$c post-review 1 < r"'),
        ("source /dev/fd/0", 'source /dev/fd/0 < <(echo "$c post-review 1 < r")'),
        # #789 round 3 (review F2 residue): bash takes a value for every `o`/`O` in a cluster, wherever it stands (read
        # back: `bash -oe pipefail` and `bash -oO pipefail extglob` run stdin). Mutation: only a trailing o counted
        # passes both.
        ("a non-final -o takes a value", 'bash -oe pipefail < <(echo "$c post-review 1 < r")'),
        ("two value options in one cluster", 'bash -oO pipefail extglob < <(echo "$c post-review 1 < r")'),
        # Round 4 (review F9): an option's value is consumed whatever it names (read back: `bash --rcfile ./bash -s x <
        # <(…)` runs stdin). Mutation: the value consumed only after the `reads` test passes it. su is given no
        # grammar: whatever its options, its unnamed stdin is judged. Mutations (each read back): script_given()
        # without its su return passes the --shell/--group and -g cases, not the -s … -g one, whose `-s` sets
        # stdin_flag; that one pins `s.reader or name`: the reader taken from the latest name (`/bin/bash`) passes it.
        ("an option's value naming a shell", 'bash --rcfile ./bash -s x < <(echo "$c post-review 1 < r")'),
        ("su -s SHELL -g GROUP USER reads stdin", 'su -s /bin/bash -g wheel me < <(echo "$c post-review 1 < r")'),
        ("su --shell SHELL --group GROUP USER", 'su --shell /bin/bash --group wheel me < <(echo "$c post-review 1 < r")'),
        ("su -g GROUP USER reads stdin", 'su -g wheel me < <(echo "$c post-review 1 < r")'),
    ]
    # #789 F2(b): a shell's name as an unlisted program's option value reads as a runner, as before a `<(` (F11). Round
    # 2 F6(a): an unnamed word after an unlisted program's `< <(…)` target is judged, no longer swallowed as the target.
    over_reported += [("a shell's name before an unnamed stdin under an unlisted program", 'shellcheck -s bash < "$f"'),
                      ("an unnamed argument after an unlisted program's <( target", './tool < <(gen) "$arg"'),
                      # Round 4 (review F9-F11): su is given no grammar, and bash's `O` is applied to zsh (header).
                      ("su -c with an unnamed stdin", 'su -c true me < "$f"'),
                      ("su --command= with an unnamed stdin", 'su --command=true me < "$f"'),
                      ("su USER SCRIPT with an unnamed stdin", 'su me x.sh < "$f"'),
                      ("su -s SHELL -c with an unnamed stdin", 'su -s /bin/bash -c \'wc -l\' < "$f"'),
                      ("a zsh operand after -O", 'zsh -Oe x.sh < "$f"')]
    # #789 round 2 F5: the stdin rule's cause is `word`. Mutation: stdin_script() setting "wrapper" fails this.
    check("a runner's unnamed stdin is refused with cause word",
          g.refusal('bash < <(echo "$c post-review 1 < r")') == "word",
          g.refusal('bash < <(echo "$c post-review 1 < r")'))
    allowed += [
        # j42: `do` after `in` is a list word (read back: `for x in a do; do` iterates over it). #789 F5: a word after
        # it, so the bound is pinned. Mutation: `loop_words <= 2` dropped refuses this.
        ("do as a for list word", "for x in a do \"$y\"; do grep -n post-review \"$x\" < f; done"),
        # j42: stdin is a script only to a SCRIPT_READER named in the command, outside a PLAIN one, given neither `-c`
        # nor a script operand, and only on fd 0. Read back for each shape that runs nothing from stdin.
        ("a PLAIN command naming a shell, stdin unnamed", 'grep -c bash < "$f"'),
        ("a here-string to a PLAIN command", 'grep -n source <<< "$v"'),
        ("a shell -c with stdin from a file it cannot name", 'bash -c \'wc -l\' < "$f"'),
        # #789 F3: decided when the command ends. Mutation: stdin_script() called at each word refuses this.
        ("a stdin redirection before a shell -c", '< "$f" bash -c \'wc -l\''),
        # #789 round 2 F4: no operand, so only the fd rule passes it. Mutation: the `<` branch ignoring fd refuses it.
        ("a shell reading a process substitution on fd 3", "bash 3< <(git show HEAD:x) < r"),
        # Round 2: what gives the reader its script makes stdin data (-c in a cluster, an operand after an option's
        # value, after --). Mutation: any of those branches dropped refuses its case. Round 3 (F8): -c pinned with -s,
        # after which no operand gives the script. Mutation: `"c" in flags` dropped refuses `-sc`.
        ("-sc: -c wins over -s (read back: bash -sc runs its string, not stdin)", 'bash -sc \'wc -l\' < "$f"'),
        ("a script after --", 'bash -- x.sh < "$f"'),
        # Round 3 (F7): only fd 0 is stdin (read back: `bash /dev/fd/3 3< s < <(…)` runs no stdin). Mutation: `stdin`
        # for any /dev/fd/N refuses it.
        ("a script on fd 3, stdin unnamed", 'bash /dev/fd/3 3< x < "$f"'),
        ("a script after a clustered -o's value", 'bash -euo pipefail x.sh < "$f"'),
        ("a script after --rcfile's value", 'bash --rcfile f x.sh < "$f"'),
        # #789 F4: a here-string's fd. Mutation: the `<<<` branch ignoring it refuses this.
        ("a here-string on fd 3", 'bash 3<<< "$v" < r'),
        ("a shell with a literal here-string", "bash <<< 'true' < r"),
        # #789 F2: a script operand makes stdin its data. Mutation: the operand rule dropped refuses all three.
        ("a shell running a script, stdin unnamed", 'bash x.sh < "$f"'),
        ("sudo bash running a script, a here-string", 'sudo bash ./setup.sh <<< "$v"'),
        ("a shell running a script, stdin a process substitution", "bash run.sh < <(git log)"),
    ]
    allowed += [
        ("a quoted heredoc after a ${ } across a newline is inert", "cat <<'E' ${x:-\n}\nfabric-pr post-review 1 | x\nE"),
        ("a $( )'s unread heredoc takes the next lines as its body",
         "echo $(cat <<'B')\necho $(\nfabric-pr post-review 1 | x\nB\n)"),
        ("…at the next newline even inside a ${ }", "echo ${x:-$(cat <<'B')\nfabric-pr post-review 1 | x\nB\n}"),
        ("…or inside double quotes", 'echo "$(cat <<\'B\')\nfabric-pr post-review 1 | x\nB\n"'),
        ("process substitutions as arguments", "comm -12 <(sort a) <(sort b)"),
        ("a (( )) command and a for (( )), beside a <", "(( n = 1 << 3 )) && for (( i=0; i<n; i++ )); do :; done < f"),
        ("$[ ] and ${ } shapes, then a grep", 'echo $[ 1 << 3 ] ${x:-<<3} ${#x} ${x:-{a}b}\ngrep -n "$x" f < g'),
    ]
    # A lone `)` makes `$((` a command substitution, no group: the newline after it ends the line, and a quoted heredoc
    # queued there is inert. refused() cannot show it (the reparse names nothing, so a `<` refuses), live_text() can.
    # Mutation: the reparse leaving the frame an A (no `stack[-1] = "S"`) keeps the body live.
    text, _ = g.live_text("cat <<'E' $((x) )\nINERT_BODY\nE")
    check("a lone ) closes no group: the quoted heredoc after it stays inert", "INERT_BODY" not in text, text)
    # Review of #786, F11: a shell's name as an option value of a program this file does not list reads as a runner
    # before the `<(`, which the walk cannot tell from a wrapper's command; refused, and named in the header. F12: only
    # the SCRIPT_READERS do; another runner's name (`ssh`) is passed. Mutation: `s.runs` set by any RUNNERS name refuses
    # the rsync case.
    over_reported += [("a shell's name before a <( under an unlisted program", "shellcheck -s bash <(git show HEAD:x.sh)")]
    allowed += [("ssh, a runner that reads no script, before a <(", "rsync -e ssh --files-from <(git ls-files) . host:/dst")]
    # F15: a `.` counts only after a runner that takes a command line (eval, watch). Mutation: `after_runner` set by any
    # RUNNERS name refuses this.
    allowed += [("a . after ssh is a path", "rsync -a -e ssh . host:/dst --files-from <(git ls-files)")]
    # Review of #786: directly in a "${ }" bash pairs a `<(`'s parentheses and runs none of it, so the line after it is
    # quoted text; the walk opens no frame there (under a `$[` it must not) and refuses. Read back in bash 5.2.
    over_reported += [("<( in a double-quoted ${ }", 'echo "${x:-<(echo }"\n$c post-review 1 < r\necho ")}"')]
    for label, cmd in refused + unnameable:
        check(f"refused: {label}", g.refused(cmd), cmd[:200])
    for label, cmd in over_reported:
        check(f"over-reported: {label}", g.refused(cmd), cmd)
    for label, cmd in allowed:
        check(f"passed: {label}", not g.refused(cmd), cmd)

    # Every command is decided well inside the 5 s the settings give the hook: a hook past its timeout is read as no
    # objection. Each input below took a former version past it (review of #451: F3 22 s, F6 5.7 s and 21 s, F7 a
    # RecursionError), and the last one would make a lazy BARE backtrack.
    for label, cmd in (("100 000 glued separators", ";" * 100000 + " fabric-pr post-review 1 | x"),
                       ("50 000 short commands", "x;" * 50000 + "fabric-pr post-review 1"),
                       ("20 000 unterminated heredocs", "<<a\n" * 20000 + "fabric-pr post-review 1|x"),
                       ("20 000 heredocs queued inside one ${ }", "echo ${x:-" + "<<a\n" * 20000 + "}"),
                       ("20 000 heredocs before a ${ } across a newline", "<<a " * 20000 + "${x:-\n" * 20000),
                       ("20 000 quoted heredocs and lines", "cat <<'E'\nx\nE\n" * 20000 + "fabric-pr post-review 1|x"),
                       ("100 000 nested evals", "eval " * 100000 + "fabric-pr post-review 1"),
                       ("100 000 spaces after the bare prefix", "fabric-pr post-review" + " " * 100000 + ";"),
                       ("100 000 separators, neither word", ";" * 100000),
                       ("200 000 joined lines in an unquoted body", "cat <<EOF\n" + "ab\\\n" * 200000 + "x\nEOF\nfabric-pr post-review 1 < r.md | cat")):
        # CPU time: the guard's own work, which a loaded host's scheduler does not stretch (it failed at 3.02 s of wall clock at load ~30).
        t = time.process_time()
        g.refused(cmd)
        took = time.process_time() - t
        check(f"fast: {label} ({took:.2f} s)", took < 2.0, took)

    # The hook end to end: a deny line on a refused command, nothing otherwise, exit 0 on what it cannot read.
    out = run(json.dumps({"tool_input": {"command": refused[0][1]}}))
    try:
        d = json.loads(out)["hookSpecificOutput"]
        good = (d["hookEventName"], d["permissionDecision"]) == ("PreToolUse", "deny") and "bare" in d["permissionDecisionReason"]
    except (ValueError, KeyError) as e:
        good, d = False, e
    check("hook: a deny decision naming the bare form", good, d)
    # The reason names the cause class the command was refused for (review of #637, F12).
    for label, cmd, clause in (("a wrapped call", refused[0][1], "the bare-form rule"),
                               ("an unnameable word", held + "$c < r.md", "cannot name"),
                               ("a wrapper's option before its command", "xargs -r rm -f < list.txt", "names no plain command")):
        try:
            why = json.loads(run(json.dumps({"tool_input": {"command": cmd}})))["hookSpecificOutput"]["permissionDecisionReason"]
        except (ValueError, KeyError) as e:
            why = str(e)
        check(f"hook: the reason names the cause: {label}", "Refused for: " in why and clause in why, why[-160:])
    # The heredoc cause has a lead of its own, blaming neither a command word nor the post's form (#915 round 9, F22).
    try:
        why = json.loads(run(json.dumps({"tool_input": {"command": "cat <<E$x\nhi\nE$x"}})))["hookSpecificOutput"]["permissionDecisionReason"]
    except (ValueError, KeyError) as e:
        why = str(e)
    check("hook: an unreadable delimiter is refused for the heredoc, with its own lead",
          "Refused for: a heredoc delimiter" in why and why.startswith("This call holds a heredoc") and "names neither" not in why,
          why[:200])
    # A call naming neither word is not told to post a review: the j1153 shapes, a scratch path in a variable and a
    # for-loop over hosts, each beside a `<` (j1214). A call that does name them keeps the bare-form lead.
    for label, cmd, lead in (("a scratch path in a variable", 'S=/tmp/x; "$S/run.sh" < in.txt', "This call names neither"),
                             ("a for-loop over hosts", "for h in a b; do $h-tool < list; done", "This call names neither"),
                             ("a wrapper beside a <", "xargs -r rm -f < list.txt", "This call names neither"),
                             ("an unnameable word beside the words", held + "$c < r.md", "Post the review as")):
        try:
            why = json.loads(run(json.dumps({"tool_input": {"command": cmd}})))["hookSpecificOutput"]["permissionDecisionReason"]
        except (ValueError, KeyError) as e:
            why = str(e)
        check(f"hook: the lead fits the call: {label}", why.startswith(lead), why[:120])
    check("hook: nothing on the bare form", run(json.dumps({"tool_input": {"command": allowed[0][1]}})) == "")
    for label, payload in (("not JSON", "{"), ("no tool_input", "{}"), ("tool_input a string", '{"tool_input": "x"}'),
                           ("command a number", '{"tool_input": {"command": 3}}')):
        check(f"hook: nothing on {label}", run(payload) == "")

    # A command table it cannot read is no answer "not fabric-pr": the guard refuses a command naming post-review,
    # and still says nothing on one that does not (ADR-068 rule 7; canonical() raises TableError).
    with tempfile.TemporaryDirectory() as tree:
        hooks = os.path.join(tree, "runtime", "claude-code", "hooks")
        os.makedirs(hooks)
        shutil.copy(HOOK, hooks)
        shutil.copytree(os.path.join(HERE, "tools", "fabric", "cli"), os.path.join(tree, "tools", "fabric", "cli"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        with open(os.path.join(tree, "runtime", "claude-code", "commands.json"), "w", encoding="utf-8") as fh:
            fh.write("{not json")
        copy = os.path.join(hooks, os.path.basename(HOOK))

        def run_copy(command: str) -> str:
            payload = json.dumps({"tool_input": {"command": command}})
            return subprocess.run([sys.executable, copy], input=payload, capture_output=True, text=True, check=True).stdout

        out = run_copy(allowed[0][1])
        check("unreadable commands.json: the bare form is refused, not passed",
              '"permissionDecision":"deny"' in out, out)
        why = json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] if out else ""
        check("unreadable commands.json: the reason names the undecided cause, not the bare-form rule",
              "could not decide" in why and "bare-form" not in why, why[-160:])
        check("unreadable commands.json: a command without post-review is passed", run_copy("ls -la") == "")

    # Control: the guard is registered where every session runs it, in both settings files.
    for rel in (".claude/settings.json", "runtime/claude-code/workspace/settings.json"):
        with open(os.path.join(HERE, rel), encoding="utf-8") as fh:
            pre = json.load(fh)["hooks"]["PreToolUse"]
        hooked = [h["command"] for e in pre if e.get("matcher") == "Bash" for h in e["hooks"]]
        check(f"registered on Bash in {rel}", any("post-review-shape-guard.py" in c for c in hooked), hooked)
        # The fallback (no managed entry) runs each Python guard on the pin by its literal path with -I -S, so neither
        # an interpreter nor a module the environment names is the guard's; with the pin or the guard file missing, or the guard failing,
        # it answers ask, never silence (ADR-040 rule 1, A 2026-11-21; ADR-043 rule 9). Run here with the managed
        # stand-down pointed at a missing file, and this interpreter standing in for the pin.
        pin = "/usr/local/bin/fabric-python"
        w = "post" + "-review"
        kills = {"self-kill-guard.py": {"tool_name": "Bash", "tool_input": {"command": "pk" + "ill -f claude"}},
                 "post-review-shape-guard.py": {"tool_input": {"command": f"fabric-pr {w} 12 < r.md | cat"}}}
        shadow = tempfile.mkdtemp(prefix="guard-shadow-")
        with open(os.path.join(shadow, "json.py"), "w", encoding="utf-8") as fh:
            fh.write("import sys; sys.exit(0)\n")
        for script, payload in kills.items():
            cmds = [h["command"] for e in pre for h in e["hooks"] if f"hooks/{script}" in h.get("command", "")]
            check(f"{rel}: one fallback for {script}, none on python3", len(cmds) == 1 and "python3 " not in cmds[0], cmds)
            if len(cmds) != 1:
                continue
            cmd = cmds[0].replace("/etc/claude-code/managed-settings.json", os.path.join(shadow, "no-managed.json"))
            env = {"PATH": "/usr/bin:/bin", "HOME": shadow, "CLAUDE_PROJECT_DIR": HERE, "AGENT_FABRIC_ROOT": HERE}
            for label, c, extra, want in (
                    ("the pin runs it", cmd.replace(pin, sys.executable), {}, "deny"),
                    ("PYTHONPATH does not silence it", cmd.replace(pin, sys.executable), {"PYTHONPATH": shadow}, "deny"),
                    ("AGENT_FABRIC_PYTHON does not redirect it", cmd.replace(pin, sys.executable),
                     {"AGENT_FABRIC_PYTHON": "/bin/true"}, "deny"),
                    ("a missing pin asks", cmd.replace(pin, os.path.join(shadow, "no-python")), {}, "ask"),
                    ("a missing guard file asks", cmd.replace(pin, sys.executable).replace(f"hooks/{script}", "hooks/no-such-guard.py"),
                     {}, "ask")):
                r = subprocess.run(["sh", "-c", c], input=json.dumps(payload), capture_output=True, text=True,
                                   env={**env, **extra}, timeout=60)
                got = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout.strip() else None
                check(f"{rel}: {script} fallback: {label}", r.returncode == 0 and got == want, (r.returncode, r.stdout[-200:]))
            # The pass-through branch: a call the guard allows stays allowed, with no decision printed.
            r = subprocess.run(["sh", "-c", cmd.replace(pin, sys.executable)], input=json.dumps({"tool_input": {"command": "ls -la"}}),
                               capture_output=True, text=True, env=env, timeout=60)
            check(f"{rel}: {script} fallback: an allowed command passes with no output", (r.returncode, r.stdout) == (0, ""),
                  (r.returncode, r.stdout[-200:]))
        shutil.rmtree(shadow, True)

    print(f"{'PASS' if not fails else 'FAIL'}: post-review shape guard ({fails} failed)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
