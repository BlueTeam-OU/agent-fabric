#!/usr/bin/env python3
"""Tests for runtime/claude-code/hooks/self-kill-guard.py: which commands
would kill the session's own claude process, judged against a planted
command line; and the hook's protocol end to end."""
from __future__ import annotations

import inspect
import json
import shutil
import os
import subprocess
import tempfile
import time
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(HERE, "runtime", "claude-code", "hooks", "self-kill-guard.py")
sys.path.insert(0, os.path.dirname(HOOK))
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("self_kill_guard", HOOK)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

# The command line that bit, as the launcher wrote it before the fix.
CLAUDE = ("claude --model claude-fable-5-1 --effort medium --append-system-prompt-file /x/launch-prompt.md -- "
          "Session start: arm your GZCoord inbox watch now, with Monitor(command: 'gzcoord-inbox --follow', "
          "description: 'gzcoord inbox watch', timeout_ms: 1800000); re-arm it at each expiry notice.")


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    refused = [
        ("the command that killed architect-cto-01",
         "pgrep -u \"$(id -un)\" -f 'gzcoord-inbox --follow' | xargs -r kill 2>/dev/null; pgrep -u \"$(id -un)\" -f 'gzcoord-inbox --follow' | wc -l"),
        ("pkill -f with a matching pattern", "pkill -f 'gzcoord-inbox --follow'"),
        ("combined short flags (-af)", "pgrep -af gzcoord-inbox | awk '{print $1}' | xargs kill"),
        ("kill $(pgrep -f …)", "kill $(pgrep -f 'inbox --follow')"),
        ("a pattern matching the model argument", "pkill -f 'claude-fable'"),
        ("killall -r", "killall -r 'claude'"),
        ("a kill behind timeout", "timeout 5 pkill -f 'gzcoord-inbox --follow'"),
        ("a kill behind sudo and env", "sudo env A=1 pkill -f 'claude-fable'"),
        ("xargs pkill", "echo x | xargs pkill -f 'gzcoord-inbox'"),
        ("a prefix option with its own argument (sudo -u)", "sudo -u root pkill -f 'gzcoord-inbox'"),
        ("timeout -s KILL 5", "timeout -s KILL 5 pkill -f 'claude-fable'"),
        ("timeout -s kill 5: a lowercase signal is a value, not the tool", "timeout -s kill 5 pkill -f 'claude-fable'"),
        ("sudo -u kill: a user named like a tool", "sudo -u kill pkill -f 'gzcoord-inbox'"),
        # A prefix's boolean flag is no value (re-review of #69, N1).
        ("sudo -E", "sudo -E pkill -f 'claude-fable'"),
        ("env -i", "env -i pkill -f 'claude-fable'"),
        ("sudo -n", "sudo -n pkill -f 'claude-fable'"),
        ("xargs -r", "echo x | xargs -r pkill -f 'claude-fable'"),
        ("xargs -t", "echo x | xargs -t pkill -f 'claude-fable'"),
        ("sudo -i", "sudo -i pkill -f 'claude-fable'"),
        ("sudo -S", "sudo -S pkill -f 'claude-fable'"),
        ("nice -n 5", "nice -n 5 pkill -f 'claude-fable'"),
        # Nested prefixes: each one's own options (re-review of #69, M1).
        ("sudo timeout -s kill 5", "sudo timeout -s kill 5 pkill -f 'claude-fable'"),
        ("sudo -u root timeout -s kill 5", "sudo -u root timeout -s kill 5 pkill -f 'claude-fable'"),
        ("env -i timeout -s kill 5", "env -i timeout -s kill 5 pkill -f 'claude-fable'"),
        ("nohup timeout -k kill 5", "nohup timeout -k kill 5 pkill -f 'claude-fable'"),
        ("timeout 5 sudo -u kill", "timeout 5 sudo -u kill pkill -f 'claude-fable'"),
        ("exec -a kill", "exec -a kill pkill -f 'claude-fable'"),
        # A '#' inside a word is literal in bash (review of #70, F2).
        ("${#…} before the kill", "n=${#PIDS[@]}; pkill -f 'claude-fable'"),
        ("a#b before the kill", "echo a#b; pkill -f 'claude-fable'"),
        # A redirection's target is not the pattern; subshells and newlines
        # separate commands (review of #70, pre-existing).
        ("a kill with 2>/dev/null", "pkill -f 'claude-fable' 2>/dev/null"),
        ("a kill with >/dev/null 2>&1", "pkill -f 'claude-fable' >/dev/null 2>&1"),
        ("a kill in a subshell", "( pkill -f 'claude-fable' )"),
        ("a kill on the next line", "git status\npkill -f 'claude-fable'"),
        # The pattern is the FIRST argument: what trails it does not
        # displace it (re-review of #70, R1, R5).
        ("a trailing comment", "pkill -f claude-fable # zzqx yyqx"),
        ("a bare trailing #", "pkill -f claude-fable #"),
        ("a comment after two spaces", "pkill -f claude-fable  # zzqx"),
        ("a redirection glued to a subshell", "(pkill -f claude-fable)>out"),
        ("a clobbering redirection", "pkill -f claude-fable >| out"),
        ("-- before the pattern", "pkill -f -- claude-fable"),
        # Compound commands and process substitution (pre-existing).
        ("a brace group", "{ pkill -f claude-fable; }"),
        ("an if's then", "if true; then pkill -f claude-fable; fi"),
        ("a leading assignment", "x=1 pkill -f claude-fable"),
        ("process substitution", "diff <(pgrep -f claude-fable) /dev/null | xargs kill"),
        # getopt takes options after the pattern, and procps has options
        # the list lacked (re-review of #70, the fifth round).
        ("-f after the pattern", "pkill claude-fable -f"),
        ("--full after the pattern", "pkill claude-fable --full"),
        ("pgrep with -f after the pattern", "pgrep claude-fable -f | xargs kill"),
        ("a second word after the first", "pkill -f zzqx claude-fable"),
        ("a cluster ending in a value option", "pkill -fu root claude-fable"),
        ("-fd ,", "pkill -fd , claude-fable"),
        ("-d , apart", "pgrep -f -d , claude-fable | xargs kill"),
        ("--delimiter", "pgrep -f --delimiter , claude-fable | xargs kill"),
        ("-q 5", "pkill -f -q 5 claude-fable"),
        ("-r S", "pkill -f -r S claude-fable"),
        ("-O 5", "pkill -f -O 5 claude-fable"),
        ("--older 5", "pkill -f --older 5 claude-fable"),
        ("--cgroup g", "pkill -f --cgroup g claude-fable"),
        ("--logpidfile takes no value", "pkill -f --logpidfile claude-fable"),
        ("a redirection before the pattern", "pkill 2>/dev/null -f claude-fable"),
        ("a redirection between -f and the pattern", "pkill -f 2>/dev/null claude-fable"),
        # A signal option is not a value option, whatever its letters
        # (re-review of #70, the sixth round).
        ("-TSTP before -f", "pkill -TSTP -f claude-fable"),
        ("-TRAP before -f", "pkill -TRAP -f claude-fable"),
        ("-int before -f", "pkill -int -f claude-fable"),
        ("-cont before -f", "pkill -cont -f claude-fable"),
        ("a signal and -f after the pattern", "pkill claude-fable -TSTP -f"),
        # A '#' after $((…))'s ')' is literal: the kill after it runs.
        ("$((…))# before the kill", "echo $((1+1))#; pkill -f claude-fable"),
        ("n=$((n+1))#x before the kill", "n=$((n+1))#x; pkill -f claude-fable"),
        ("a value that is the pattern, -d", "pgrep -f -d claude-fable | xargs kill"),
        ("--fu, a prefix of --full", "pkill --fu claude-fable"),
        # Seventh round: `--` as an option's value; a comment after a
        # subshell's ')' holding a quote.
        ("-d -- -f", "pgrep -d -- -f claude-fable | xargs kill"),
        ("--delimiter -- -f", "pgrep --delimiter -- -f claude-fable | xargs kill"),
        ("a comment after a subshell, a quote in it", "(true)# it's here\npkill -f claude-fable\necho x # '"),
        # A here-document read by a shell is code (a heredoc's body is
        # otherwise data, below).
        ("a heredoc fed to bash", "bash <<'EOF'\npkill -f claude-fable\nEOF"),
        ("a heredoc piped to sh", "cat <<EOF | sh\npkill -f claude-fable\nEOF"),
        ("a kill after a heredoc ends", "git commit -F - <<'EOF'\nmsg\nEOF\npkill -f claude-fable"),
        # Eighth round: a `<<` that is no here-document drops nothing; a
        # shell by its path reads a heredoc; a pattern without -f is a NAME.
        ("a << in arithmetic, then a kill", "echo $((1<<n))\npkill -f claude-fable"),
        ("a << in a quote, then a kill", "grep -n 'x <<EOF' README.md\npkill -f claude-fable"),
        ("a heredoc fed to /bin/sh", "/bin/sh <<EOF\npkill -f claude-fable\nEOF"),
        # Review of #612, round 2: only a quoted delimiter drops a body, so an unquoted <<- body is judged.
        ("an unquoted <<- heredoc's body", "cat <<-EOF > f\n\tpkill -f claude-fable\n\tEOF"),
        ("pkill -c by the session's name", "pkill -c claude"),
        # A value glued to its option ends the cluster: the pattern after
        # it is the pattern (tenth round).
        ("a glued -u value, then the name", "pkill -e -uuser claude"),
        ("a glued -t value, then the name", "pkill -tpts/1 claude"),
        ("a loop killing what pgrep names by the session's name", "for p in $(pgrep claude); do kill $p; done"),
        ("pkill by the session's name", "pkill claude"),
        ("killall by the session's name", "killall claude"),
        ("killall -qr, a cluster with -r", "killall -qr claud"),
        ("killall by a path to the session's binary", "killall /home/user/.local/share/claude/versions/9.9.9/claude"),
        ("env -u X", "env -u HOME pkill -f 'gzcoord-inbox'"),
        ("xargs -I {}", "pgrep -f 'inbox --follow' | xargs -I {} kill {}"),
        # Review of #902, F1: an interpreter's kill method fed by a pgrep; a `.` before kill keeps it a kill word.
        ("pgrep into python's os.kill",
         "pgrep -f claude-fable | python3 -c 'import os,sys; [os.kill(int(p), 9) for p in sys.stdin]'"),
        ("pgrep into node's process.kill",
         "pgrep -f claude-fable | node -e 'require(\"fs\").readFileSync(0,\"utf8\").split(\"\\n\").forEach(p=>process.kill(+p))'"),
        ("pgrep into ruby's Process.kill", "pgrep -f claude-fable | ruby -e 'STDIN.each{|p| Process.kill(9, p.to_i)}'"),
    ]
    for label, cmd in refused:
        check(f"refused: {label}", g.verdict(cmd, CLAUDE) is not None, g.kill_patterns(cmd))
    allowed = [
        ("listing only, no kill", "pgrep -u \"$(id -un)\" -af 'gzcoord-inbox --follow'"),
        ("a kill by a pattern the session does not match", "pkill -f 'node .*websearch-locale'"),
        ("pgrep -x by exact name, then kill", "pgrep -x node | xargs kill"),
        ("a kill by pid", "kill 12345"),
        ("an unrelated command", "git status"),
        # The fabric's own way to end a session: fabric-fresh signals its
        # session's claude by pid (SIGTERM), a command the guard must pass.
        ("fabric-fresh ending the session for its next job", "fabric-fresh --job j3"),
        ("fabric-fresh with a note that mentions a kill", 'fabric-fresh --note "stopped: pkill -f gzcoord-inbox killed the last one"'),
        # A kill phrase inside a quoted argument is text, not a command.
        ("a quoted python -c string that mentions a kill", "python3 -c 'print(\"pkill -f claude-fable\")'"),
        ("a commit message that quotes the command", "git commit -m 'fix: pgrep -f gzcoord-inbox | xargs kill no longer runs'"),
        # What a redirection brings is not a pattern: a fd, a target, `>|`.
        ("killall -r with 2>/dev/null", "killall -r zzqx 2>/dev/null"),
        ("killall -r with >|", "killall -r zzqx >| /dev/null"),
        ("pkill -f of another pattern, 2>/dev/null", "pkill -f zzqx 2>/dev/null"),
        ("a real comment naming the kill", "git status # pkill -f claude-fable"),
        ("a commit message in a heredoc quoting a kill",
         "git commit -q -F - <<'EOF'\nfix: `pgrep -d -- -f claude-fable` and pkill -f claude-fable\nEOF"),
        ("a <<- heredoc with a quoted, tab-indented delimiter", "cat <<-'EOF' > f\n\tpkill -f claude-fable\n\tEOF"),
        ("pkill by name with a short option value that is in 'claude'", "pkill -u a sleep"),
        ("a listing pgrep by the session's name, no kill anywhere",
         "for c in $(pgrep -x claude); do ls -l /proc/$c/exe; done"),
        # j1058, as refused 2026-11-23: kill inside a file name is no kill word, so the listing pgrep is not a kill's.
        ("a listing pgrep beside a file named self-kill-guard.py",
         'pgrep -u $(id -u) -f "gzcoord-inbox|claude-fable" | wc -l; grep -n "^KILLS" hooks/self-kill-guard.py'),
        ("a listing pgrep beside a file named kill.log", "pgrep -f gzcoord-inbox > kill.log"),
        # Review of #902, F1, decided: a script named kill.sh is read no more than one named stop.sh; neither is judged.
        ("a pgrep into xargs ./kill.sh", "pgrep -f claude-fable | xargs ./kill.sh"),
    ]
    for label, cmd in allowed:
        check(f"allowed: {label}", g.verdict(cmd, CLAUDE) is None, g.kill_patterns(cmd))
    check("killall -g is refused: the group it kills is not in the command", (g.decision("killall -g zzqx", CLAUDE) or ("",))[0] == "deny")
    for cmd in ('pkill -f "$P"', "pgrep -f ${PAT} | xargs kill", 'pkill -f "$(cat pattern.txt)"',
                'pkill -f "claude-$(id -un)"', "pkill -f claude-`whoami`",
                # An invalid regex in an unresolved pattern: its substring
                # fallback once matched and denied (review of #242, C5).
                'pkill -f "$PAT["', 'pkill -f "${P}("'):
        check(f"a variable pattern is refused: {cmd}", (g.decision(cmd, CLAUDE) or ("",))[0] == "deny", g.decision(cmd, CLAUDE))
    # j1541: a positional or special parameter is as unknown as `$P`; `pkill -f "$1"` in a function passed. `$$`
    # unquoted: quoted, its second `$` opens what unevaluated() reads as locale quoting, refused by that message.
    for cmd in ('pkill -f "$1"', "pkill -f $9", 'pkill -f "$@"', 'pkill -f "$*"', 'pkill -f "$#"', 'pkill -f "$?"',
                'pkill -f "$!"', "pkill -f x$$y", 'pkill -f "$-"', 'pgrep -f "$1" | xargs kill'):
        d = g.decision(cmd, CLAUDE)
        check(f"a parameter pattern is refused as unknown: {cmd}",
              d is not None and d[0] == "deny" and "held in a variable" in d[1], d)
    # A pid operand the hook cannot read is refused, like a pattern (review of
    # #242, pre-existing B); one it can read, or the command's own job,
    # does not.
    for cmd in ("kill $PPID", "kill $$", "kill -9 \"$pid\"", "kill $(head -1 /run/x.lock)", "kill `cat pidfile`",
                "kill $(pgrep -x zzqx | head -1)"):
        check(f"an unreadable pid is refused: {cmd}", (g.decision(cmd, CLAUDE, shell=False) or ("",))[0] == "deny",
              g.decision(cmd, CLAUDE, shell=False))
    # j1328: a pid read from a pidfile is refused, never read by the hook, and the refusal gives the session's own
    # program its way: cat, then the literal pid; a launch whose pidfile names the program, not setsid's wrapper.
    d = g.decision("kill $(cat /run/user/1/app.pid)", CLAUDE, shell=False)
    check("j1328: a pidfile kill is refused with the two-call way and the launch that records the program's pid",
          d is not None and d[0] == "deny" and "cat its pidfile" in d[1] and "in the next call" in d[1]
          and "echo $$ > F.pid; exec PROG" in d[1], d)
    for cmd in ("sleep 9 & kill $!", "kill -l", "kill -l 9", "echo the word kill, no number", "kill $(pgrep -x zzqx-nothing-qx)", "kill 999999999"):
        check(f"a readable or harmless kill: no decision: {cmd}", g.decision(cmd, CLAUDE, shell=False) is None,
              g.decision(cmd, CLAUDE, shell=False))
    # j1058: the listing pgrep beside a name holding kill passes, and beside a kill word it is still judged.
    for cmd in ('pgrep -u $(id -u) -f "gzcoord-inbox|claude-fable" | wc -l; grep -n x hooks/self-kill-guard.py',
                "pgrep -f gzcoord-inbox > kill.log"):
        check(f"j1058: no kill word, no decision: {cmd}", not g.kills(cmd)
              and g.decision(cmd, CLAUDE, shell=False) is None, g.decision(cmd, CLAUDE, shell=False))
    for cmd in ("pgrep -f gzcoord-inbox; echo kill", "pgrep -f gzcoord-inbox | xargs -r kill",
                "pgrep -f gzcoord-inbox; /usr/bin/kill -l", '"$x"kill -l; pgrep -f gzcoord-inbox'):
        check(f"j1058: a kill word keeps the pgrep judged: {cmd}", g.kills(cmd)
              and (g.decision(cmd, CLAUDE, shell=False) or ("",))[0] == "deny", g.decision(cmd, CLAUDE, shell=False))
    check("kill_operands: every number, its sign dropped", g.kill_operands("kill -s TERM +42 -- -43")
          == ([42, 43], []), g.kill_operands("kill -s TERM +42 -- -43"))
    # -1 is every process the user may signal, -N a process group (round 2).
    for cmd in ("kill -9 -1", "kill -- -1", "kill -1", "kill -- -4242", "kill -TERM -4242", "kill -s KILL -4242",
                "bash -c 'kill -9 -1'"):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a negative operand is refused: {cmd}", d is not None and d[0] == "deny" and "negative" in d[1], d)
    # 0 is the caller's own process group: the shell running the command (round 3).
    for cmd in ("kill 0", "kill -9 0", "kill -- 0", "kill -s TERM 0", "k''ill 0"):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a zero operand is refused: {cmd}", d is not None and d[0] == "deny" and "zero" in d[1], d)
    # Every 0 is refused, a signal value too: bash reads `kill <pid> -s 0` as group 0 (round 5); -0 passes.
    for cmd in ("kill -s 0 999999999", "kill -n 0 999999999", "kill 999999999 -s 0", "kill -9 999999999 -n 0",
                "kill -- -s 0"):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a zero is refused wherever it stands: {cmd}", d is not None and d[0] == "deny" and "zero" in d[1], d)
    check("kill -0 <pid outside> passes", g.decision("kill -0 999999999", CLAUDE, shell=False) is None)
    # A liveness probe is passed (the owner, 2026-10-17) when it is written kill -0 --: bash and util-linux both
    # read every later word as a pid given signal 0. Nothing else is a probe: the words this guard reads have lost
    # their quotes, and judging a bare variable from the command's text passed a SIGKILL to -1 twice (review of #297,
    # F1 in rounds 1 and 2). Kills: exempting any form but -0 --.
    for cmd in ('kill -0 -- "$s"', 'kill -0 -- "$a" "$b"', "kill -0 -- $x", "kill -0 -- $(cat pidfile)", "kill -0 -- -1",
                "kill -0 -- 0", "x='-s KILL -1'; kill -0 -- $x", "kill -0 $!"):
        check(f"a kill -0 -- probe passes: {cmd}", g.decision(cmd, CLAUDE, shell=False) is None,
              g.decision(cmd, CLAUDE, shell=False))
    for cmd in ("kill -0 $a $b", "kill -0 $s; kill $s", "kill -9 $s", 'kill -0 "$s" 999999999', "kill -0 -s $s $p",
                "kill -0 $s", "kill -0 ${s}", 'kill -0 "$s"', "s=$!; kill -0 $s", "x='-s KILL -1'; kill -0 $x",
                "IFS=,; x=-s,KILL,-1; kill -0 $x", "x=-sKILL; echo -1 | xargs kill -0 $x", 'echo -1 | xargs kill -0 "$x"',
                """x='-s KILL -1'; kill -0 "$x"; kill -0 $x""", 'y=$(printf x); declare "$y=-sKILL -1"; true s=$!; kill -0 $s'):
        check(f"not a probe written with --: it is refused: {cmd}", (g.decision(cmd, CLAUDE, shell=False) or ("",))[0] == "deny",
              g.decision(cmd, CLAUDE, shell=False))
    d = g.decision("kill -- -0 $s", CLAUDE, shell=False)
    check("-0 after -- is group 0 with SIGTERM, not a probe: refused", d is not None and d[0] == "deny", d)
    # An empty expansion glued to the tool's name is the tool to bash (review of #268, pre-existing 1-2): the zero
    # and negative denials and the pattern reading hold for it. Kills: judging the command word as written.
    for cmd in ('"$x"kill -9 0', "${x}kill -- -1", 'k"$x"ill 0', 'kill"$x" -9 0', 'sudo "$x"kill 0', '"$xp"kill -9 0',
                "$HOME/bin/sh -c 'kill 0'"):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a glued expansion does not hide kill: {cmd}", d is not None and d[0] == "deny", d)
    # Review of #297, P-1: any number of glued variables, at any length, before the tool's name.
    for cmd in ('"$p""$q""$r""$s"kill -1', 'x=1; "$p""$q""$r""$s"kill 0', '"$' + "v" * 62 + '"kill -1'):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"glued variables of any number or length do not hide kill: {cmd[:40]}", d is not None and d[0] == "deny", d)
    for cmd in ('"$x"pkill -f claude-fable', '${x}pk""ill -f claude-fable', '"$p""$q""$r""$s"pkill -f claude-fable',
                '"$' + "v" * 62 + '"pkill -f claude-fable'):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a glued expansion does not hide pkill: {cmd}", d is not None and d[0] == "deny", d)
    # Review of #297, P-1 (rounds 2 and 3): a word whose expansions no cut resolves but whose letters still spell kill
    # is read as kill, wherever a command word is resolved — bare, after a prefix's options, inside bash -c or eval —
    # so its operands meet the zero and negative denials. Kills: taking such a word as written, or reading it only as a
    # bare command word.
    split = 'k"$p"i"$q"l"$r"l"$t" -1'
    for cmd in ('"$p""$q""$r""$s"kil"$t"l -1', '"$p""$q"k"$r""$s"ill 0', split, 'k"$' + "v" * 67 + '"ill -1',
                "timeout 5 " + split, "nice -n 5 " + split, "sudo -u root " + split, "env -u X " + split,
                "env A=1 " + split, "xargs -n1 " + split, "exec -a foo " + split, "stdbuf -o0 " + split,
                "sudo timeout 5 " + split, "bash -c '" + split + "'", "eval '" + split + "'",
                'timeout 5 "$p""$q"k"$r""$t"ill 0'):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a kill split by expansions is read as kill: {cmd[:44]}", d is not None and d[0] == "deny", d)
    # Review of #300, F1: the split word's operands still meet the unevaluated-expansion and held-pid refusals (a brace,
    # a backslash-newline, $$, a quoted variable), bare and behind a prefix or a nested shell, one cut or several.
    # Kills: gating those refusals on the text alone, which no split name spells.
    for cmd in (split.replace(" -1", " -9 -1{,}"), split.replace(" -1", " -{1,2}"), split.replace(" -1", " -\\\n1"),
                split.replace(" -1", " $$"), split.replace(" -1", ' "$x"'), "timeout 5 " + split.replace(" -1", " -9 -1{,}"),
                "bash -c '" + split.replace(" -1", " -9 -1{,}") + "'", 'k"$p"ill -9 -1{,}', 'k"$p"ill $$', 'k"$p"ill "$x"'):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a split kill's unreadable operand is refused: {cmd[:44]!r}", d is not None and d[0] == "deny", d)
    # …and a path that only happens to hold those letters, with no pid among its operands, is no false refusal.
    for cmd in ('"$ROOT"/tools/skill_install.py --flag', 'k"$p"ill 999999999'):
        check(f"a kill-spelling word with nothing protected passes: {cmd}", g.decision(cmd, CLAUDE, shell=False) is None,
              g.decision(cmd, CLAUDE, shell=False))
    # j1103: three lines of a PR body ux-designer-01 wrote, and its own title (2026-11-26). The `--body-file $S/b.md`
    # after it keeps the body judged (the file may be run), and shlex reads one quoted span from `LOCAL-IPC's` on to
    # `form's`, across three lines and the lifted backticks, as a command word whose letters spell k…i…l…l:
    # command_names took it for kill and the next span, holding a `$(…)`, for a held pid, an ask that held the session
    # five hours. A spelled kill now counts only when bash can reach the name from the word (_reaches_kill_tool).
    # Mutation: drop `and _reaches_kill_tool(word)` from spelled() in command_names and the three openers are refused.
    prose = ("3. Why `bound` after an unknown add reads no list (LOCAL-IPC's check order: `unchanged` is decided"
             " before `bound`).\n5. The reason for keeping the key after an unknown add: the add may have landed.\n"
             "Risk taken up: the `key_missing` loop. A new outcome, \"The form's key is gone\", shows"
             " `IdentityAddKeyGone` in Create's place, with focus row F24 and acceptance 10 runs (j), and $(…)")
    gh = ("gh pr create --base main --title \"identities 6.2: #766 carried items, and the form's key gone\""
          " --body-file $S/b.md 2>&1 | tail -1")
    for opener in ("<<'EOF'", '<<"EOF"', "<<\\EOF"):
        d = g.decision(f"cat > $S/b.md {opener}\n{prose}\nEOF\n{gh}", CLAUDE, shell=False)
        check(f"j1103: a quoted heredoc's prose kept for judging spells no kill: {opener}", d is None, d)
    span = "LOCAL-IPCs check order: x$y\nkeeping it is all"
    check("j1103: …a quoted span spelling kill names no tool", g.command_names(span) == [span], g.command_names(span))
    # No length cap: a kept body gives words of tens of kB on every Bash call. One pass over 100 kB, bounded far above
    # what it takes so a loaded host does not fail it. Mutation: try every cut of a `$NAME` run (quadratic) and it fails.
    big = "k" + "x$y " * 25000 + "i$" + "v" * 50000 + "ll"
    started = time.process_time()
    check("j1103: …a 100 kB word decides in well under a second",
          not g._reaches_kill_tool(big) and time.process_time() - started < 1.0, time.process_time() - started)
    # The finding shapes of #735's three rounds, each a word bash runs as kill that a "quoted blank names no tool" rule
    # passed: a field split after an expansion ends the name whatever follows, and the name is the last path
    # component, which a glob bracket may spell. The base denied the -1 and 0 forms and asked the pid ones.
    # Mutation: drop the whole-name check at an expansion (kill$IFS…), the restart at `/` ("/tmp/a b/…"), or read
    # `[…]` as a literal (/bin/[k" "]ill…), and the cases of that shape pass.
    # Both a group operand and a held pid are denies (the owner's decision, 2026-12-18, j1547): the reason tells
    # them apart, so a misreading that turns one into the other still fails a case.
    REASON = {"deny": "negative or zero", "held": "held in a variable", "unevaluated": "does not evaluate"}
    for cmd, want in (('kill$IFS" " -1', "deny"), ('kill$IFS" " 0', "deny"), ('kill$IFS" " $PPID', "held"),
                      ('x=" "; kill$x" " $PPID', "held"), ("kill$IFS/x -1", "deny"),
                      ('"/tmp/a b/../../bin/kill"$y -1', "deny"), ('"a b/../kill"$y 0', "deny"),
                      ('"/tmp/a b/../../bin/kill"$y $PPID', "held"), ('"/tmp/a b"$y/../../bin/kill$z -1', "deny"),
                      ('/bin/[k" "]ill$y -1', "deny"), ('/bin/*[" "k]ill$y 0', "deny"), ('/bin/[k" "]ill$y $PPID', "held")):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"j1103: …a spelled kill bash reaches still kills: {cmd!r}", d is not None and d[0] == "deny"
              and REASON[want] in d[1], d)
    # What shlex leaves of bash's own spellings: `$'l'` and `$"l"` read as a `$NAME` run that is none of a variable,
    # an operator ${…} nested past its first `}` that may be any text, a backslash-newline or quoted newline left as a
    # bare newline, a brace list, a substitution's placeholder glued to a `$"…"` (k$"i"$(true)ll is kill), and the
    # NUL of `$'l\0x'`, which cuts what follows it. Mutation: drop the zero-length cut of a `$NAME` run, read a
    # backslash as a literal, or run a `$NAME` on through a placeholder, and the case of that shape passes. Each
    # newline rule is pinned further down, by the #755 F6, F11, F12 and F14 cases, and the brace list by `{kill$x,y}.`:
    # `k{i,}ll` still denies with `{` read literally, its `}` then a lone closer that may be any text.
    for cmd, want in (("ki$'l'l -1", "deny"), ('ki$"l"l 0', "deny"), ('k"${x:-${y}}"ill -1', "deny"),
                      ('"${x:-${y} }"kill $PPID', "held"), ('"$x"ki\\\nll $PPID', "unevaluated"), ('k"$x\nil"l $PPID', "held"),
                      ("k{i,}ll$x -1", "deny"), ('"$(echo p; (true))"kill $PPID', "held"), ("kil$'l\\0x' -1", "deny"),
                      ('k$"i"$(true)ll -1', "deny")):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"j1103: …bash's own spellings of kill still kill: {cmd!r}", d is not None and d[0] == "deny"
              and REASON[want] in d[1], d)
    # A field split may leave pkill or killall as the first field of a word _spells reads as kill, and bash runs it
    # with the rest as operands (the differential's finding, with x=" "). Mutation: match the name kill alone.
    for cmd in ("pkill$x/ll -1", 'pkill$x"/a b/../ik" 0', "killall$x/foo -1"):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"j1103: …a pkill or killall a field split leaves still kills: {cmd!r}", d is not None and d[0] == "deny", d)
    # A field split may also start the name: the first field is a runner outside PREFIXES and a later one is kill.
    # Mutation: drop the start the matcher adds at every expansion and this passes.
    d = g.decision('ionice$IFS"k"$y"ill" -1', CLAUDE, shell=False)
    check("j1103: …a kill in a later field behind a runner still kills", d is not None and d[0] == "deny", d)
    # A closer that was quoted text reads, quote-stripped, as the end of a bracket, a brace list or an operator ${…};
    # bash runs kill from each (the differential's finding; the last from a directory named `}` with a kill beside
    # it). Mutation: end the span at the first `]` or `}` instead of the word's last one and that shape passes.
    # A `}` with no opener in its word may close a ${…} that shlex split at a blank bash keeps inside it: bash runs
    # killall from `${x:-"}"env }killall$IFS -1` with x=" " (#755 F8: the case had a `$IFS{` after it, decided
    # before the `}` was read). Mutation: read such a `}` as a literal and that case passes. A brace list's alternatives may each be
    # the one taken (`{kill$x,y}.` runs kill with x=" "). Mutation: read a `{` before the word's last `}` as a
    # literal and it is refused as unreadable, not as a group.
    for cmd in ('/bin/["]"k]ill$y -1', '/bin/[]k]ill$y -1', '/bin/[[:lower:]k]ill$y -1', 'k{i,"}"x}ll$x -1',
                '${x:-"}"/../kill}$y -1', '${x:-"}"env }killall$IFS -1', '{kill$x,y}. -1'):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"j1103: …a quoted closer does not end the pattern: {cmd!r}", d is not None and d[0] == "deny", d)
    # A word walked past as a prefix (its cuts name command) that bash runs as the kill itself: the spelling read the
    # next word as kill, by accident but rightly, and past such a word the walk keeps that reading (bash ran kill with
    # x=" ", and pkill with x unset). Mutation: drop kill_after_prefixes's `reach` and the pkill case passes (the
    # kill case's second word is one `$NAME` run, kept by `vanishes`). A word that reaches kill by a glob or an ANSI-C
    # escape keeps it too (#755 F7). Mutation: ask _spells("kill") of the walked word as well and those pass.
    # Two more misreadings the spelling happened to cover, kept the same way: a word that may expand to nothing,
    # which bash drops so the next word is the command (bash ran `command kill -1`; Mutation: drop `vanishes`), and
    # words segments() cut out of a substitution lift() could not take (Mutation: drop `parsed`).
    for cmd in ("kill$xa${x:-${y}}lcommand $yillkillallkilla -1", '"$x"pkill$xcommand pk$xkiall$$ -1',
                "$xp_l$IFSkillalll command kill -1", 'killall $(echo p; (true))$yillll"k""]"killall$xk$xki -1',
                # A brace list glued to a variable joins its name (bash ran pkill). Mutation: drop that early True.
                '$xkienv{i,}l$xpl pkill$x$IFS"${x:-${y} }" -1',
                "$'\\x6b'ill$xcommand k.i.l.l$y -1", "/usr/bin/k?ll$xcommand k.i.l.l$y -1",
                "env /usr/bin/k?ll k.i.l.l$y -1",
                # bash drops a backslash-newline before it reads a name, so the first word is one empty variable and
                # kill runs (#755 F6). Mutation: end a `$NAME` run at a newline and it passes.
                '$xk\\\nillx k"$x"ill -1', '$xk\\\n{,x}killi k"$x"ill -1',
                # The same newline straight after the `$` (#755 F11). Mutation: drop the newline lookahead after a `$`
                # and both pass.
                '$\\\nxkillx k"$x"ill -1', '$\\\n1kill$y -1',
                # A `$` after a bare `$` is its own expansion: shlex leaves `$""` as `$` (#755 F10). Mutation: read
                # the two as `$$` and both pass.
                'k$""$1ill -1', 'k$""\\\n$1ill -1',
                # A newline with no `$` before it is dropped by the main loop, not a `$NAME` run (#755 F12).
                # Mutation: read that newline as a literal and it is refused as unreadable, not as a group.
                'k\\\nill$x -1',
                # A newline inside a `$NAME` run steps no letter: `k"$x"i\<NL>ll` is k, $xi and ll, or k, $x and ill,
                # which bash runs as kill (#755 F12, round 2). Mutation: step the run's newline as a letter and it
                # passes.
                'k"$x"i\\\nll -1',
                # A newline may vanish too, so a word of empty variables split by one still vanishes and the next word
                # is the command (#755 F14). Mutation: count a newline as text that never vanishes and it is refused as unreadable.
                '${x}\\\n$xp_l$IFSkillalll command kill -1'):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"j1103: …a misreading the spelling covered stays covered: {cmd!r}",
              d is not None and d[0] == "deny" and REASON["deny"] in d[1], d)
    # Globs stand for letters (bash expands them against the directory). The base already reads k*l$y and k?ll$y as
    # no kill (_spells wants k, i, l, l), so the matcher is pinned on its own. Mutation: read `*`, `?` or `[` literally.
    for word in ("k*l$y", "k?ll$y", "/bin/*[ k]ill$y", "/bin/[k ]ill$y"):
        check(f"j1103: …a glob may spell the name: {word!r}", g._reaches_kill_tool(word))
    for word in ("ki ll$y", "/bin/ki ll$y", "kill.$y", "kil$y-l", "kill/"):
        check(f"j1103: …a literal that never vanishes spells no name: {word!r}", not g._reaches_kill_tool(word))
    # These hold the scope of the change: a bare `kill` is named before the spelling is read. First: the prose leaves
    # a double quote open to its end, where bash too would read a later kill as text.
    real = "kill $(cat pid)\n" + prose
    for label, cmd in (("unquoted <<EOF", f"cat > $S/b.md <<EOF\n{real}\nEOF\n{gh}"),
                       ("bash <<'EOF'", f"bash <<'EOF'\n{real}\nEOF"),
                       ("quoted, then a path word", f"cat > $S/b.md <<'EOF'\n{real}\nEOF\n{gh}")):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"j1103: …the same body with a real kill is still refused: {label}", d is not None and d[0] == "deny", d)
    for cmd in ('"$x"kill -9 999999999', '"$PYTHON" t.py', "echo $skill", 'sudo -u "$x"kill 0'):
        check(f"a glued name that kills nothing protected passes: {cmd}", g.decision(cmd, CLAUDE, shell=False) is None,
              g.decision(cmd, CLAUDE, shell=False))
    # An expansion the hook does not evaluate is refused, never passes (round 4; refused, not asked, since the
    # owner's decision of 2026-12-18, j1547).
    many = "kill " + " ".join(str(900000000 + i) for i in range(g.MAX_PIDS + 5))
    for label, cmd in (("ANSI-C quoting", "ki$'l'l 999999999"), ("locale quoting", 'kill $"999999999"'),
                       ("a brace list", "kill 4321{7,}"), ("a brace range", "kill 4321{7..7}"),
                       ("a backslash-newline", "kill 99999\\\n9999"),
                       (f"more than {g.MAX_PIDS} numbers", many)):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"an unevaluated expansion is refused: {label}", d is not None and d[0] == "deny"
              and "does not evaluate" in d[1] and "\n" not in d[1], d)
    check("a brace group with no expansion in it is not refused", g.decision("{ kill 999999999; }", CLAUDE, shell=False)
          is None)
    # The text a shell runs, not the data it hands on (2026-10-15: two sessions stopped on an edit script): a
    # here-document no shell reads is data, and kill counts as a command word only, not os.kill or self_kill.
    for label, cmd in (("os.kill and a dict in a python here-document",
                        "python3 - <<'EOF'\nimport os\nd = {'a': 1, 'b': 2}\nos.kill(os.getpid(), 15)\nEOF"),
                       ("a function body beside a here-document that says kill",
                        "run(){ (timeout 300 make t); echo rc=$?; }\ncat > f <<'EOF'\n# a timeout's kill {a,b}\nEOF\nrun"),
                       ("a file named self_kill beside a brace list", "python3 tests/test_self_kill_guard.py {a,b}")):
        check(f"no kill command, nothing unevaluated: {label}", g.unevaluated(cmd) is None, g.unevaluated(cmd))
    for label, cmd in (("pkill with a brace list", "pkill -f x{a,b}"), ("killall with a brace range", "killall p{1..3}"),
                       ("kill in a here-document bash reads", "bash <<'EOF'\nkill 12{3,4}\nEOF"),
                       # Review of #268, F1: an empty expansion glued to the name, which bash runs as kill.
                       ("an empty quoted expansion glued to kill", '"$x"kill $\'\\x31\\x32\\x33\\x34\''),
                       ("an empty braced expansion glued to kill", "${x}kill $'\\x31\\x32\\x33\\x34'"),
                       ("a glued kill with a brace list", '"$x"kill 12{3,}4'),
                       # Re-review round 4, F13, the accepted cost: a function body running python3 beside a write
                       # from a here-document keeps that body judged, so its brace list is unevaluated (with `make t` it
                       # does not, above). The kept body's kill is a command line: a comment naming kill is no
                       # kill bash runs, and is no more unevaluated (j1547).
                       ("a function body running python3 beside a write",
                        "run(){ (timeout 300 python3 t.py); echo rc=$?; }\ncat > f <<'EOF'\nkill 12{3,4}\nEOF\nrun")):
        check(f"a kill tool with a brace expansion is still unevaluated: {label}", g.unevaluated(cmd) is not None, cmd)
    # A here-document a data reader takes is data for the pid and kill-word search too (j866 / OBSERVATION
    # 01a1d8ab: a gzcoord-send body reporting a watch's pid was denied as killing it). Any other reader keeps its body
    # judged as text: an interpreter may run the kill. Planted tree: the pid is an inbox watch, no live process.
    W = 987651
    watch_tree = {W: (g.INBOX, [g.INBOX, "--until-delivery"])}

    def by_pid(cmd):
        return g.decision(cmd, CLAUDE, tree=watch_tree, shell=False)
    # Only what bash runs as a kill is refused as unreadable (j1547: an ask held an unattended session 34 h; j1198,
    # j1253, j1538, j1552):
    # kill, pkill or killall as a command word of shell text, its unevaluated expansion in that command's own words.
    # An interpreter's quoted here-document program is its own language, and a quoted argument naming kill is no
    # kill. Each of these asked on the base before #906, for the reason its comment gives.
    review = ("python3 - <<'EOF'\nt='''<!-- agent-fabric-review v2 base=7931253b head=e2e90ba6 -->\n"
              "# Re-review of 7931253b..e2e90ba6 (round 3)\n"
              "- **F6: fixed.** Even if that list assertion lost the race with the ask thread, the following\n"
              "  `assertTrue(...due)` would still kill the mutant every time, because `start` replaces the ask.\n"
              "```agent-fabric-coverage v1\n"
              '{"paths":{"README.md":{"status":"read"}},"lenses":{"concurrency":"applied","protocol":"applied"}}\n'
              "```\n'''\nopen('/tmp/r5.txt','w').write(t)\nEOF\ngzcoord-send --to host/someone --file /tmp/r5.txt")
    adr = ("p = '''The guard's reading: a `kill` word with `$(pgrep zzqx)` beside it.\n"
           "kill `x`,1) is how the prose wrapped\n'''\nopen('docs/adr/x.md', 'a').write(p)\n")
    for label, cmd in (
            # A brace list in a python comment that says kill (the minimal j1547 repro).
            ("a python dict beside a comment saying kill", "python3 - <<'EOF'\nx={1,2}  # kill the mutant\nEOF"),
            # The j1547 input: review prose saying "kill the mutant" and a JSON object's braces.
            ("a python here-document writing a review, then gzcoord-send", review),
            # A quoted job title naming kill and $' (j1552): the `$'` was searched in the whole command.
            ("a quoted argument naming kill and $'",
             "fabric-jobs add \"kill guard asks on a command that is no kill: a heredoc edit with \\$'…' quoting got "
             "'This kill uses an expansion the guard does not evaluate'\" 2>&1 | tail -1"),
            # Rust source in a python here-document (j1253).
            ("Rust braces and a comment saying kill in a python here-document",
             "python3 - <<'PY'\nsrc = '''\nfn f() { let (a, b) = {a, b}; }\n// kill the old task\n'''\n"
             "open('x.rs', 'w').write(src)\nPY"),
            # ADR prose with backticks and a line starting "kill" (j1547's quoted `…,1)` pid).
            ("ADR prose with a line starting kill in a python here-document", f"python3 - <<'EOF'\n{adr}EOF"),
            # A markdown table cell starting with kill and holding backticks and $(…) (j1538).
            ("a markdown table row in a python here-document",
             "python3 - <<'PY'\nt = '''The guard's table:\n| tool | operand |\n|---|---|\n"
             "| kill `cat x.pid` | $(pgrep -f zzqx) |\n'''\nopen('t.md', 'w').write(t)\nPY"),
            # 2026-12-03: the `$"` of a grep pattern beside a commit message saying kill.
            ("a python edit, a commit message saying kill, a push filtered by grep",
             "python3 - <<'EOF'\np = 'f.py'\ns = open(p).read().replace('a', 'b')\nopen(p, 'w').write(s)\nEOF\n"
             "git commit -F - <<'EOF'\nself-kill-guard: the kill guard reads shell text\nEOF\n"
             "git push -q origin HEAD 2>&1 | grep -v -i \"vulnerab\\|dependabot\\|^remote: *$\""),
            ("perl, ruby and node programs on stdin",
             "perl - <<'X'\nkill $sig, {a,b};\nX\nruby <<'Y'\nkill `x`, $y\nY\nnode - <<'Z'\nkill ${a} {1,2}\nZ"),
            # Round 6, F18: an empty word among a shell's words crashes nothing.
            ("an empty payload", "bash -c '' x"),
            # A data reader's own words are data where no shell or runner stands (DATA_READERS, INERT_EXTRA,
            # _kill_texts).
            ("a data reader naming kill beside a brace", "grep -n kill src/{a,b}.py"),
            ("the job tool naming kill beside a brace", "fabric-jobs add 'kill guard: a {a,b} title'"),
            # A pgrep inside a substitution as tail --pid's value lists, it kills nothing, though a later path names
            # pkill (the command refused 2026-12-16, j1538; passes since #906 judged per simple command).
            ("a pgrep substitution as tail --pid, a path naming pkill after it",
             "timeout 540 tail --pid=$(pgrep -f \"tools/fabric/lint.py\" | head -1) -f /dev/null 2>/dev/null; "
             "tail -5 /home/u/.cache/x-self-kill-guard-a-pkill-whose/tasks/b.output")):
        d = g.decision(cmd, CLAUDE, shell=False, tree={})
        check(f"no kill command bash runs, no decision: {label}", d is None, d)
    # The accepted cost of judging by the word kill with a closed list of inert commands (review of #906 round 10):
    # a shell's payload naming kill beside a brace is refused though it only greps, whatever bash's options. Pinned so
    # the cost stays a conscious one; asking which ways bash runs a kill let split kills through in rounds 2-10.
    for label, cmd in (("in a bash -c payload", "bash -c 'grep kill f{1,2}.log'"),
                       ("in an sh -c payload", "sh -c 'grep -n kill src/{a,b}.py'"),
                       ("behind -c --", "bash -c -- 'grep kill f{1,2}.log'"),
                       ("behind -o pipefail", "bash -o pipefail -c 'grep kill f{1,2}.log'"),
                       ("behind -euo pipefail", "bash -euo pipefail -c 'grep kill f{1,2}.log'"),
                       ("behind -O extglob", "bash -O extglob -c 'grep kill f{1,2}.log'"),
                       ("behind --rcfile x", "bash --rcfile x -c 'grep kill f{1,2}.log'"),
                       ("piped into a shell", "grep kill f{1,2}.log | bash"),
                       # Round 12, F31: a substitution mark is read quotes and all, failing closed.
                       ("as a single-quoted substitution in a job title", "fabric-jobs add 'fix $(kill {a,b}) title'"),
                       # Round 13, F32: an inert command's substitution or newline that runs no kill keeps it judged.
                       ("in a job title beside a $(date) note",
                        "fabric-jobs add 'guard: kill on {a,b} fails' --note \"$(date)\""),
                       ("in a job title over two lines", "fabric-jobs add \"kill title\nsecond {a,b}\""),
                       ("beside echo", "echo kill {a,b}")):
        d = g.decision(cmd, CLAUDE, shell=False, tree={})
        check(f"accepted false deny, a payload naming kill beside a brace {label}", d is not None and d[0] == "deny", d)
    # j1538, the accepted cost of the pattern layer reading raw text: the word kill and an escaped `\$(pgrep -f X)`
    # in one quoted job title are read as `kill $(pgrep -f X)`, refused when X selects the session; either alone
    # passes. The title refused 2026-12-16 (its X matched that session's command line), a rephrase.
    title = ("fabric-jobs add \"self-kill-guard: a pgrep inside \\$(…) as a non-kill command's argument "
             "(tail --pid=\\$(pgrep -f gzcoord-inbox) -f /dev/null) is refused as a kill; it kills nothing\" 2>&1 "
             "| tail -2")
    d = g.decision(title, CLAUDE, shell=False, tree={})
    check("accepted false deny, a job title naming kill beside an escaped pgrep substitution",
          d is not None and d[0] == "deny", d)
    for label, cmd in (("the substitution alone", "fabric-jobs add \"a title with \\$(pgrep -f gzcoord-inbox) and no k-word\""),
                       ("the word alone", "fabric-jobs add \"a kill title with no substitution\"")):
        d = g.decision(cmd, CLAUDE, shell=False, tree={})
        check(f"a job title holding {label} passes", d is None, d)
    # Review of #906 round 10, F25: the gate does no recursion, so many shell words decide fast; past the hook's 5 s
    # timeout a hook counts as no objection.
    t0 = time.process_time()
    d = g.decision("kill $PPID; bash -c " + " ".join(["sh"] * 40), CLAUDE, shell=False, tree={})
    took = time.process_time() - t0
    check(f"forty shell words beside a held pid are refused in under 1 s ({took:.2f} s)",
          d is not None and d[0] == "deny" and took < 1.0, (took, d))
    # An unquoted delimiter stays judged: bash runs the body's backticks and $(…) before python reads it.
    d = g.decision(f"python3 - <<EOF\n{adr}EOF", CLAUDE, shell=False, tree={})
    check("an interpreter's unquoted here-document is still read as shell", d is not None and d[0] == "deny", d)
    for label, cmd in (("a kill after an interpreter's here-document", "python3 - <<'EOF'\nprint(1)\nEOF\nkill 1234{5,6}"),
                       ("kill $pid", "kill $pid"), ("kill \"$(cat pidfile)\"", 'kill "$(cat pidfile)"'),
                       ("a stored body bash runs", "cat > k.sh <<'X'\nkill $P\nX\nbash k.sh"),
                       ("bash <<'X'", "bash <<'X'\nkill $P\nX"),
                       ("ki$'l'l", "ki$'l'l 123"),
                       ("a brace in a substitution a kill reads", "kill $(echo 1{2,3})"),
                       ("a brace upstream of xargs kill", "echo 1{2,3} | xargs kill"),
                       # Behind a run-wrapper tool_commands does not walk; the old whole-text regex asked for these.
                       ("ionice -c3 kill $'…'", "ionice -c3 kill $'\\x31\\x32'"), ("doas kill 1{2,3}", "doas kill 1{2,3}"),
                       ("a brace upstream of parallel kill", "echo 1{2,3} | parallel kill"),
                       # The count backs the deny's MAX_PIDS reach, which reads an interpreter's program too.
                       (f"more than {g.MAX_PIDS} numbers in an interpreter's kill",
                        "python3 - <<'X'\nimport subprocess\nsubprocess.run(['kill', "
                        + ", ".join(f"'{900000000 + i}'" for i in range(g.MAX_PIDS + 5)) + "])\nX"),
                       # Not a program on stdin: the body is k.py's data, or -c's, and either may hand it to a shell.
                       ("python3 k.py <<'X'", "python3 k.py <<'X'\nkill $P\nX"),
                       ("python3 -c … <<'X'", "python3 -c 'import os,sys; os.system(sys.stdin.read())' <<'X'\nkill $P\nX"),
                       ("./python3 - <<'X'", "./python3 - <<'X'\nkill $P\nX"),
                       # A name the command may make a shell.
                       ("an alias", "alias python3=sh\npython3 - <<'X'\nkill $P\nX"),
                       ("a function", "python3(){ sh; }\npython3 - <<'X'\nkill $P\nX"),
                       # Review of #906, F1: the & or | of a redirection split the command before the brace.
                       ("2>&1 before the brace", "kill 2>&1 4321{7,8}"), ("&> before the brace", "kill &>/dev/null 4321{7,8}"),
                       (">&2 before the brace", "kill -9 >&2 4321{7,8}"), (">| before the brace", "kill >|/tmp/o 4321{7,8}"),
                       ("<&- before the brace", "kill 0<&- 4321{7,8}"), ("2>&1 before a range", "kill 2>&1 4321{8..8}"),
                       ("2>&1 and -- before the brace", "kill -s TERM 2>&1 -- 4321{7,8} || true"),
                       # F2: a string a shell runs: trap's action, su -c, runuser -c, sg's command.
                       ("trap's action", "trap 'kill 4321{7,8}' EXIT"), ("command trap", "command trap 'kill 4321{7,8}' EXIT"),
                       ("su -c", "su -c 'kill 4321{7,8}' me"), ("runuser -c", "runuser -c 'kill 4321{7,8}' me"),
                       ("sg's command", "sg wheel 'kill 4321{7,8}'"), ("sudo su -c", "sudo su -c 'kill 4321{7,8}'"),
                       ("a held pid in trap's action", "trap 'kill $PPID' EXIT"),
                       # F3: a program that runs its operands after bash expanded them.
                       ("find -exec kill", "find . -maxdepth 0 -exec kill 4321{7,8} \\;"),
                       ("find -exec sh -c", "find . -exec sh -c 'kill 4321{7,8}' \\;"),
                       ("busybox kill", "busybox kill 4321{7,8}"), ("unbuffer kill", "unbuffer kill 4321{7,8}"),
                       ("ssh-agent kill", "ssh-agent kill 4321{7,8}"),
                       # Review of #906, §3: an apostrophe in a kept body a non-shell reads paired with a later quote.
                       ("a quote in a kept body", "python3 k.py <<'X'\nit's\nX\nkill 'x;' 4321{7,8}\necho it's"),
                       # Review of #906 round 2, §2: the same body inside a here-document a shell reads.
                       ("a quote in a kept body inside a shell's here-document",
                        "bash <<'Z'\npython3 k.py <<'X'\nit's\nX\nkill 'x;' 4321{7,8}\necho it's\nZ"),
                       # Round 2, F2 and F3: the same strings and programs inside a NESTED payload.
                       ("su -c in a bash -c payload", "bash -c \"su -c 'kill 4321{7,8}' me\""),
                       ("busybox in a bash -c payload", "bash -c 'busybox kill 4321{7,8}'"),
                       ("find -exec kill in an sh -c payload", "sh -c 'find . -exec kill 4321{7,8} \\;'"),
                       ("busybox in an eval payload", "eval 'busybox kill 4321{7,8}'"),
                       ("busybox in a sudo bash -c payload", "sudo bash -c 'busybox kill 4321{7,8}'"),
                       # Round 4, F14: eval joins its words, so a kill split across them is one command.
                       ("a kill split across eval's words",
                        "eval 'x; find . -name' 'grep -exec kill 4321{7,8} \\;'"),
                       # Round 4, F13: a shell payload that evals "$@" or runs "$*" joins the words after it.
                       ("a kill split across a shell payload's eval of its parameters",
                        "bash -c 'eval \"$@\"' _ 'x; find . -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across a shell payload's $*",
                        "bash -c 'bash -c \"$*\"' _ 'find . -name' 'grep -exec kill 4321{7,8} \\;'"),
                       # Round 6, F18: an empty word in a shell's words crashed the hook before this deny.
                       ("a brace kill beside a shell with an empty payload", "kill 12{3,4}; bash -c '' x"),
                       ("a held pid beside a shell with an empty payload", "kill $PID; bash -c '' true"),
                       ("a brace kill beside an empty word deeper in a payload",
                        "kill 12{3,4}; bash -c \"sh -c '' x\""),
                       # Round 7, F20: a single-dash long option before the payload hides nothing.
                       ("a kill split across parameters behind -noprofile",
                        "bash -noprofile -c 'eval \"find . -name $0\"' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across parameters behind -login --rcfile",
                        "bash -login --rcfile -ooo -c 'eval \"$0 $1\"' 'find . -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across ${@} parameters",
                        "sh -c 'eval \"${@}\"' _ 'x; find . -name' 'grep -exec kill 4321{7,8} \\;'"),
                       # Rounds 8-10, F21, F23, F26: parameters reached with no literal $@, or by a script this
                       # hook cannot read. Each is refused because a simple command of its shell text names kill
                       # beside a brace and is no data reader (_kill_texts); no ` . ` makes any of them pass.
                       ("a kill split across parameters a for loop joins",
                        "bash -c 'for a do c=\"$c $a\"; done; eval $c' _ 'x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across parameters an indirect expansion reads",
                        "bash -c 'i=1; j=2; eval \"${!i} ${!j}\"' _ 'x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across a script's parameters",
                        "bash /tmp/w.sh 'x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across a script's parameters behind -norc",
                        "bash -norc /tmp/w.sh 'x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across a script's parameters after its own -c",
                        "bash /tmp/w.sh -c 'x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across parameters a sourced script reads in a subshell",
                        "bash -c '(. /tmp/w.sh)' _ 'x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across parameters a quoted source reads",
                        "bash -c 'so\"\"urce /tmp/w.sh' _ 'x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across a script's parameters behind --rcfile '#'",
                        "bash --rcfile '#' /tmp/w.sh 'x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       # Round 10, F24 and F21's remainder: dash-led payloads, scripts and parameters.
                       ("a kill split behind a dash-led payload",
                        "bash -c -- '-x 2>/dev/null; eval -- \"$0 $1\"' '-x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split across a dash-named script's parameters",
                        "bash -- -w.sh '-x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       ("a kill split behind a payload ending in a comment",
                        "bash -c 'eval -- \"$0 $1\" #' '-x; find -name' 'grep -exec kill 4321{7,8} \\;'"),
                       # j1557 (round 3 section 2): a shell fed its program on stdin.
                       ("a kill in a here-string a shell runs", "bash <<< 'kill 4321{7,8}'"),
                       ("a kill echoed into a shell", "echo 'kill 4321{7,8}' | bash"),
                       # Round 11, F27: a kill inside a substitution of an inert command; a range brace hides the
                       # pid from the pid path, so only this gate sees it.
                       ("a kill in a data reader's process substitution", "cat <(kill 4321{6..8})"),
                       ("a kill in a job title's command substitution", "fabric-jobs add \"$(kill 4321{6..8})\""),
                       ("a kill in a data reader's backticks", "wc -l `kill 4321{6..8}`"),
                       # Round 11, F28: a text the scan cannot split is judged whole, not by its first word.
                       ("a kill after a data reader's unreadable here-document",
                        "cat ${f} <<'X'\nit's\nX\nkill 4321{6..8}"),
                       # Round 11, F30: an alias or a variable shell runs an inert command's text.
                       ("a here-string piped into an aliased shell",
                        "alias g=bash\ncat <<< 'kill 4321{6..8}' | g"),
                       ("a here-string piped into $SHELL", "cat <<< 'kill 4321{6..8}' | $SHELL"),
                       # j1561: bash removes the quotes from a command word before it runs it.
                       ("a here-string piped into a double-quoted shell", "cat <<< 'kill 4321{6..8}' | \"bash\""),
                       ("a here-string piped into a single-quoted shell", "cat <<< 'kill 4321{6..8}' | 'sh'"),
                       ("a here-string piped into a shell split by empty quotes",
                        "cat <<< 'kill 4321{6..8}' | b\"\"ash"),
                       ("a here-string piped into a backslashed shell", "cat <<< 'kill 4321{6..8}' | \\bash"),
                       ("a data reader's name at a path that is no system bin", "./grep kill f{1,2}.log"),
                       # Round 12 section 2: a case arm's `)` ends lift()'s substitution early, and a subshell on a
                       # later line of a text the scan could not split; a substitution mark or a newline keeps it.
                       ("a kill in a case arm of a data reader's process substitution",
                        "cat <(case x in x) kill 4321{6..8};; esac)"),
                       ("a kill in a case arm of a here-string's substitution",
                        "grep x <<< \"$(case x in x) kill 4321{6..8};; esac)\""),
                       ("a subshell kill after a data reader's unreadable here-document",
                        "cat ${f} <<'X'\nit's\nX\n(kill 4321{6..8})"),
                       # Round 13, F33: bash 5.3's command substitution in the current shell.
                       ("a kill in a data reader's ${ cmd; } substitution", "cat ${ kill 4321{6..8}; }"),
                       ("a kill in a job title's ${ cmd; } substitution", "fabric-jobs add \"${ kill 4321{6..8}; }\"")):
        d = g.decision(cmd, CLAUDE, shell=False, tree={})
        check(f"a kill bash runs is still refused: {label}", d is not None and d[0] == "deny", d)
    # Review of #906, F4: a data file a here-document writes names no kill anything runs, however many numbers.
    data = "cat > f.txt <<'X'\nkill " + " ".join(str(900000000 + i) for i in range(600)) + "\nX\ngit add f.txt"
    d = g.decision(data, CLAUDE, shell=False, tree={})
    check("a data file naming kill beside more than MAX_PIDS numbers, no decision", d is None, d)
    d = g.decision("python3 - <<'X'\nimport subprocess\nsubprocess.run(['kill', "
                   + ", ".join(f"'{900000000 + i}'" for i in range(g.MAX_PIDS + 5)) + "])\nX", CLAUDE, shell=False, tree={})
    check("an interpreter's many numbers are refused without naming a kill command",
          d is not None and d[0] == "deny" and "This kill" not in d[1], d)
    # A trap whose action kills nothing, and the job's own pid, pass; trap's signal names are no kill operands.
    for cmd in ("trap 'rm -f \"$tmp\"' EXIT", "trap 'kill $!' EXIT", "trap 'kill' 0"):
        d = g.decision(cmd, CLAUDE, shell=False, tree={})
        check(f"a trap that kills nothing protected, no decision: {cmd}", d is None, d)
    # Behind a prefix the guard reads surely, an interpreter still reads the here-document as its program
    # (_past_prefixes). The brief's body passed on the base too (its kill is a comment); `kill $P` is the body that
    # tells: refused as a held pid on the base. Mutation: drop _past_prefixes from _feeds_interpreter and those fail.
    for pre in ("timeout 60 ", "nice -n 5 ", "env X=1 ", "command ", "ionice -c3 ", "env -i X=1 nice ",
                "sudo -u root ", "timeout -k 5 60 stdbuf -oL "):
        for body in ("x={1,2}  # kill the mutant", "x = 1\nkill $P"):
            d = g.decision(f"{pre}python3 - <<'EOF'\n{body}\nEOF", CLAUDE, shell=False, tree={})
            check(f"an interpreter behind {pre.strip() or 'nothing'} reads its program, no decision: {body[:12]!r}",
                  d is None, d)
    # Fail closed: a prefix whose chain it cannot read surely, or that may run a shell, keeps the body as shell.
    for label, cmd in (("timeout 60 bash <<'EOF'", "timeout 60 bash <<'EOF'\nkill $P\nEOF"),
                       ("env -S 'sh' <<'EOF'", "env -S 'sh' <<'EOF'\nkill $P\nEOF"),
                       ("a kill after timeout 60 python3 -", "timeout 60 python3 - <<'EOF'\nprint(1)\nEOF\nkill $P"),
                       ("env -S glued", "env -S'sh -s' python3 - <<'EOF'\nkill $P\nEOF"),
                       ("env --split-string", "env --split-string=sh python3 - <<'EOF'\nkill $P\nEOF"),
                       ("sudo -s", "sudo -s python3 - <<'EOF'\nkill $P\nEOF"),
                       ("sudo -iu root", "sudo -iu root python3 - <<'EOF'\nkill $P\nEOF"),
                       ("xargs reads the body itself", "xargs python3 - <<'EOF'\nkill $P\nEOF"),
                       ("su: a user's shell", "su python3 - <<'EOF'\nkill $P\nEOF"),
                       ("script: a shell on stdin", "script python3 - <<'EOF'\nkill $P\nEOF"),
                       ("chroot: a root, then a shell", "chroot python3 - <<'EOF'\nkill $P\nEOF"),
                       ("timeout 60 ./python3", "timeout 60 ./python3 - <<'EOF'\nkill $P\nEOF"),
                       ("timeout 60 python3 k.py", "timeout 60 python3 k.py <<'EOF'\nkill $P\nEOF"),
                       ("a duration held in a variable", "timeout $T python3 - <<'EOF'\nkill $P\nEOF"),
                       ("a duration behind nice", "nice 60 python3 - <<'EOF'\nkill $P\nEOF"),
                       ("a prefix not at a system path", "./timeout 60 python3 - <<'EOF'\nkill $P\nEOF"),
                       ("builtin", "builtin python3 - <<'EOF'\nkill $P\nEOF"),
                       ("an option's value held in a variable", "sudo -u $U python3 - <<'EOF'\nkill $P\nEOF"),
                       ("a signal held in a variable", "timeout -s $S 60 python3 - <<'EOF'\nkill $P\nEOF"),
                       # A function comes before a builtin and a program alike. Mutation: name only the interpreters
                       # in DEFINES_INTERPRETER and these pass.
                       ("a function named like a prefix", "timeout(){ sh; }\ntimeout 60 python3 - <<'EOF'\nkill $P\nEOF"),
                       ("function nice", "function nice { sh; }\nnice python3 - <<'EOF'\nkill $P\nEOF"),
                       ("a function named command", "command(){ sh; }\ncommand python3 - <<'EOF'\nkill $P\nEOF")):
        d = g.decision(cmd, CLAUDE, shell=False, tree={})
        check(f"behind a prefix it cannot read surely, the body is still shell: {label}", d is not None and d[0] == "deny",
              d)
    # The owner's decision, 2026-12-18 (j1547): what the guard cannot evaluate is refused, never asked; an unattended
    # session has no one to answer an ask. A sample of every former ask, and the source holds no ask at all.
    for cmd in ("killall -g zzqx", 'pkill -f "$P"', "kill $PPID", "kill 4321{7,}", "ki$'l'l 999999999",
                'kill $"999999999"', "kill 99999\\\n9999", "kill -0 $s", 'k"$p"ill $$', many):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"never an ask: {cmd[:30]!r}", d is not None and d[0] == "deny" and "allow it" not in d[1], d)
    check("never an ask: decision() returns no ask anywhere", '"ask"' not in inspect.getsource(g.decision))
    d = by_pid(f"python3 - <<'X'\nimport subprocess\nsubprocess.run(['kill', '{W}'])\nX")
    check("an interpreter's here-document still denies a protected pid", d is not None and d[0] == "deny", d)
    for label, cmd in (("cat > /dev/null", f"cat > /dev/null <<'X'\nkill -TERM {W}\nX"),
                       ("gzcoord-send -", f"gzcoord-send - <<'X'\nOBSERVATION: kill {W} refused\nX"),
                       ("tee /dev/null", f"tee /dev/null <<'X' >/dev/null\nkill -9 {W}\nX"),
                       ("a pipe of data readers", f"cat <<'X' | grep -v x | tee /dev/stderr | gzcoord-send -\nkill {W}\nX"),
                       # Review of #612, round 4 F15: a bare $name on the opening line is no syntax.
                       ("an unquoted $name on the opening line", f"gzcoord-send --to $P - <<'X'\nkill {W}\nX"),
                       ("two bodies, data readers joined by && and ;",
                        f"cat <<'X' >/dev/null && gzcoord-send - <<\"Y\"; wc -l\nkill {W}\nX\nkill {W}\nY"),
                       ("a quoted ; in a reader's argument", f"cat 'a;b' - <<'X' >/dev/null\nkill {W}\nX"),
                       ("a 2>&1 on the reader's line", f"cat <<'X' 2>&1\nkill {W}\nX"),
                       # Review of #612, P3: grep and its kin only print what they read.
                       ("grep -c", f"grep -c x <<'X'\nkill {W}\nX"),
                       ("wc, head, tail", f"wc -l <<'X' | head -1 | tail -1\nkill {W}\nX"),
                       ("a quoted body's $( … ) is not run", f"cat <<'X'\n$(kill {W})\nX"),
                       ("a \\-quoted delimiter", f"cat <<\\X\n`kill {W}`\nX")):
        d = by_pid(cmd)
        check(f"a data reader's here-document naming a watch's pid passes: {label}", d is None, d)
    for label, cmd in (("bash <<X", f"bash <<'X'\nkill {W}\nX"),
                       ("sh <<X", f"sh <<X\nkill {W}\nX"),
                       ("python3 - <<X running kill", f"python3 - <<'X'\nimport subprocess\nsubprocess.run(['kill', '{W}'])\nX"),
                       ("perl <<X", f"perl <<'X'\nkill 'TERM', {W};\nX"),
                       ("cat <<X | sh", f"cat <<X | sh\nkill {W}\nX"),
                       ("cat <<X | python3", f"cat <<'X' | python3\nimport os; os.system('kill {W}')\nX"),
                       ("an unknown reader", f"foo <<'X'\nkill {W}\nX"),
                       ("env cat, a prefix", f"env cat <<'X'\nkill {W}\nX"),
                       ("git, whose alias can run a shell", f"git -c alias.x='!sh' x <<'X'\nkill {W}\nX"),
                       ("git commit -F -, still judged", f"git commit -q -F - <<'X'\nfix: kill {W} was denied\nX"),
                       ("gh, whose alias can run a shell", f"gh x <<'X'\nkill {W}\nX"),
                       ("a kill after the body ends", f"cat <<'X'\nmsg\nX\nkill {W}"),
                       ("a kill on the opening line", f"cat <<'X'; kill {W}\nmsg\nX"),
                       ("a kill before, on the line above", f"kill {W}\ncat <<'X'\nmsg\nX"),
                       # Review of #612, P2: a << in a quote or a comment opens no here-document.
                       ("a quoted <<, then the kill", f"cat '<<true'\nkill {W}\ntrue"),
                       ("a commented <<, then the kill", f"cat # <<true\nkill {W}\ntrue"),
                       # Review of #612, P1: bash runs an unquoted body's substitutions.
                       ("$( … ) in an unquoted body", f"cat <<EOF\n$(kill {W})\nEOF"),
                       ("a backtick in an unquoted body", f"cat <<EOF\n`kill {W}`\nEOF"),
                       ("${ … } in an unquoted body", f"cat <<EOF\n${{x:-$(kill {W})}}\nEOF"),
                       # Review of #612, P1: a continued opening line pipes the body into sh.
                       ("a continued line into sh", f"cat <<'EOF' \\\n| sh\nkill {W}\nEOF"),
                       # Review of #612, P3: a body stored in a file a later command runs.
                       ("cat > file, then bash it", f"cat > /tmp/k.sh <<'X'\nkill {W}\nX\nbash /tmp/k.sh"),
                       ("cat >> file", f"cat >>/tmp/k.sh <<'X'\nkill {W}\nX"),
                       ("tee file, then source it", f"tee f <<X >/dev/null\nkill {W}\nX\n. f"),
                       ("a quoted redirection target", f"cat >'/dev/null' <<'X'\nkill {W}\nX"),
                       ("sort -o file", f"sort -o f <<'X'\nkill {W}\nX"),
                       # Review of #612, round 2: the drop fails closed (_drop_bodies). Each passed at 159cd3b8.
                       # Rule 1, an unquoted body is always judged: a plain kill, and bash's backslash-newline join,
                       # which moves the delimiter (`x\` NL `A` is the line xA), with a later body unquoted or quoted.
                       ("an unquoted cat <<EOF body", f"cat <<EOF\nkill {W}\nEOF"),
                       ("an unquoted tee body", f"tee /dev/null <<X >/dev/null\nkill -9 {W}\nX"),
                       ("an unquoted body joined over its delimiter",
                        f"cat <<A >/dev/null\nx\\\nA\ncat <<Y\nA\nkill {W}\nY"),
                       ("…and a quoted body after it", f"cat <<A >/dev/null\nx\\\nA\ncat <<'Y'\nA\nkill {W}\nY"),
                       # Rule 2, the whole input is data readers: a block's redirection, an exec, sort.
                       ("{ … } > k.sh, then bash it", f"{{\ncat <<'X'\nkill {W}\nX\n}} > k.sh\nbash k.sh"),
                       ("exec > k.sh, then bash it", f"exec > k.sh\ncat <<'X'\nkill {W}\nX\nexec >&2\nbash k.sh"),
                       ("sort --compress-program=sh", f"sort -S 1K --compress-program=sh <<'X'\nkill {W}\nX"),
                       ("cat | sort --compress-program=sh", f"cat <<'X' | sort -S 1K --compress-program=sh\nkill {W}\nX"),
                       # Rule 4, doubt keeps the body: ANSI-C quoting, where \' is a literal quote.
                       ("a <<true inside $'…'", f"cat $'a\\' <<true'\nkill {W}\ntrue")):
        d = by_pid(cmd)
        check(f"a here-document no data reader alone takes still denies: {label}",
              d is not None and d[0] == "deny" and "inbox watch" in d[1], d)
    # The broad drop, which the pattern reading uses, misread the same ways (review of #612, P1 and P2).
    for label, cmd in (("a quoted <<", "cat '<<true'\npkill -f claude-fable\ntrue"),
                       ("$( … ) in an unquoted body", "cat <<EOF\n$(pkill -f claude-fable)\nEOF"),
                       ("a continued line into sh", "cat <<'EOF' \\\n| sh\npkill -f claude-fable\nEOF"),
                       # Review of #612, round 2: the broad drop fails closed too (_drop_bodies).
                       ("an unquoted body", "cat <<EOF\npkill -f claude-fable\nEOF"),
                       ("an arithmetic << with its 'delimiter'", "echo $((1<<n))\npkill -f claude-fable\nn"),
                       ("a <<true inside $'…'", "cat $'a\\' <<true'\npkill -f claude-fable\ntrue"),
                       # Review of #612, round 3 F11: `<<` in the old arithmetic and in a parameter expansion.
                       ("an arithmetic << inside $[…]", "echo $[1<<\"n\"]\npkill -f claude-fable\nn]"),
                       ("a << inside ${…}", "echo ${x/<<'t'/y}\npkill -f claude-fable\nt/y}"),
                       # The allowlist, not a spelling: a subscript holds a << bash reads as a shift.
                       ("a << inside an array subscript", "a[1<<\"n\"]=5\npkill -f claude-fable\nn]=5"),
                       ("a here-document in a function body", "f() { cat <<'n'; }\npkill -f claude-fable\nn"),
                       # Review of #612, round 4 F13: a subscript opened on the line before the <<. Kills: the
                       # still-open bracket test in heredoc_operators.
                       ("a subscript split before the <<", "a[1\n<<\"n\"]=5\npkill -f claude-fable\nn]=5"),
                       ("…assigning nothing", "x[0\n<<\"n\"]=\npkill -f claude-fable\nn]="),
                       # F14: nested quotes hide ${ and $[ from the quote scan, which reads the delimiter t/y} (n]); bash reads no
                       # operator and runs the kill. Kills: each new alternative of UNREADABLE_LINE.
                       ("a << inside \"${…}\" with nested quotes", "echo \"${x/\"<<'t'\"/y}\"\npkill -f claude-fable\nt/y}"),
                       ("a << inside \"$[…]\" with nested quotes", "echo \"$[1\"<<'n'\"]\"\npkill -f claude-fable\nn]"),
                       # Round 4, pre-existing: a block piped into a shell from its closing line. A shell by name is
                       # caught twice, by the still-open test in heredoc_operators ({, () and by _runs_a_shell (any
                       # block), so these pin neither alone.
                       ("{ … } | sh", "{\ncat <<'n'\npkill -f claude-fable\nn\n} | sh"),
                       ("( … ) | sh", "(\ncat <<'n'\npkill -f claude-fable\nn\n) | sh"),
                       # Only _runs_a_shell: a keyword compound leaves nothing open on its line.
                       ("if … fi | sh", "if true; then\ncat <<'n'\npkill -f claude-fable\nn\nfi | sh"),
                       ("for … done | bash", "for i in 1; do\ncat <<'n'\npkill -f claude-fable\nn\ndone | bash"),
                       ("if … fi | sudo -u root sh", "if true; then\ncat <<'n'\npkill -f claude-fable\nn\nfi | sudo -u root sh"),
                       # Review of #694, round 1 F4: only the still-open test, each arm alone (a shell in a variable
                       # is no command word _runs_a_shell can read, and a substitution's output runs as a command
                       # with no shell named). Kills: dropping that arm from still_open.
                       ("{ … } | \"sh\"", "{\ncat <<'n'\npkill -f claude-fable\nn\n} | \"sh\""),
                       ("{ … } | $SHELL", "{\ncat <<'n'\npkill -f claude-fable\nn\n} | $SHELL"),
                       ("( … ) | $SHELL", "(\ncat <<'n'\npkill -f claude-fable\nn\n) | $SHELL"),
                       ("a block's output run from an open backtick", "`\ncat <<'n'\npkill -f claude-fable\nn\n`"),
                       # Review of #694, round 1 F1: a `$` word, which may be the shell, outside a data reader on the
                       # opening line (main denies each by its `$`). Kills: _expands_outside_reader -> False.
                       ("ionice -c3 $SHELL <<X", "ionice -c3 $SHELL <<'X'\npkill -f claude-fable\nX"),
                       ("cat <<X | ionice -c3 $SHELL", "cat <<'X' | ionice -c3 $SHELL\npkill -f claude-fable\nX"),
                       ("cat <<X | flock /tmp/l $SHELL", "cat <<'X' | flock /tmp/l $SHELL\npkill -f claude-fable\nX"),
                       ("taskset -c 0 $BASH -s <<X", "taskset -c 0 $BASH -s <<'X'\npkill -f claude-fable\nX"),
                       ("./cat $SHELL <<X, a reader's basename only", "./cat $SHELL <<'X'\npkill -f claude-fable\nX"),
                       # Review of #694, round 2 F1: a `$` in the file a data reader writes, run behind a wrapper
                       # the guard does not know (main denies each by its `$`). Kills: the redirect arm of
                       # _expands_outside_reader dropped (both cat cases), its tee arm dropped (the tee case).
                       ("cat > $f <<X, then ionice -c3 $f",
                        "f=/tmp/k; cat > $f <<'X'\npkill -f claude-fable\nX\nchmod +x $f; ionice -c3 $f"),
                       ("cat <<X >$f, then ionice -c3 $f",
                        "f=/tmp/k; cat <<'X' >$f\npkill -f claude-fable\nX\nchmod +x $f; ionice -c3 $f"),
                       ("tee $f <<X, then ionice -c3 $f", "tee $f <<'X'\npkill -f claude-fable\nX\nionice -c3 $f"),
                       # Round 3 F1: the operator glued to the file. Kills: dropping a word that holds < or >.
                       ("tee $f<<X, then ionice -c3 $f", "tee $f<<'X'\npkill -f claude-fable\nX\nionice -c3 $f"),
                       ("tee $f>/dev/null <<X, then ionice -c3 $f",
                        "tee $f>/dev/null <<'X'\npkill -f claude-fable\nX\nionice -c3 $f"),
                       # Round 3 F7's accepted cost: a program naming a shell may be the wrapper that runs it.
                       ("ls ~/sh after the body", "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\nls ~/sh"),
                       # Round 4 F8: a reader's name at a path of no system bin is any program. Kills: the basename.
                       ("if … fi | ./grep sh", "if true; then\ncat <<'n'\npkill -f claude-fable\nn\nfi | ./grep sh"),
                       # Round 5 F8: the directory whole. Kills: a prefix test of SYSTEM_BIN.
                       ("if … fi | /usr/bin/../../tmp/x/grep sh",
                        "if true; then\ncat <<'n'\npkill -f claude-fable\nn\nfi | /usr/bin/../../tmp/x/grep sh"),
                       # Round 5 F9, the safe side chosen: a reader outside SYSTEM_BIN is judged though _data_only
                       # reads it as data. Kills: /usr/sbin/ added to SYSTEM_BIN, or a basename test.
                       ("/usr/sbin/grep sh after the body",
                        "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\n/usr/sbin/grep sh notes"),
                       # Review of #694, round 2 F6: a block piped into a shell behind a wrapper the guard does not
                       # know. Kills: _runs_a_shell reading command words only; for `time -p sh`, that together with
                       # not skipping time's -p, since either reading alone finds the shell.
                       ("if … fi | ionice -c3 sh", "if true; then\ncat <<'n'\npkill -f claude-fable\nn\nfi | ionice -c3 sh"),
                       ("if … fi | time -p sh", "if true; then\ncat <<'n'\npkill -f claude-fable\nn\nfi | time -p sh"),
                       ("for … done | taskset -c 0 bash",
                        "for i in 1; do\ncat <<'n'\npkill -f claude-fable\nn\ndone | taskset -c 0 bash"),
                       # j1057 (#689 round 4, pre-existing): the Bash tool's shell expands aliases, so an alias may
                       # name the shell that reads the body or open its block. Kills: _may_alias -> False, for the
                       # alias=sh spellings, the nameref and printf -v; the others are caught by other readings too.
                       ("an alias opening the block", "alias x='{'\nx\ncat <<'n'\npkill -f claude-fable\nn\n} | sh"),
                       ("an alias naming sh", "alias x=sh\ncat <<'n' | x\npkill -f claude-fable\nn"),
                       ("a quoted alias builtin", "'al'ias x=sh\ncat <<'n' | x\npkill -f claude-fable\nn"),
                       ("builtin alias", "builtin alias x=sh\ncat <<'n' | x\npkill -f claude-fable\nn"),
                       ("BASH_ALIASES", "BASH_ALIASES[x]=sh\ncat <<'n' | x\npkill -f claude-fable\nn"),
                       ("an expanded command word", "a=alias; $a x=sh\ncat <<'n' | x\npkill -f claude-fable\nn"),
                       ("a globbed command word", "al?as x=sh\ncat <<'n' | x\npkill -f claude-fable\nn"),
                       # Review of #902, round 1 F3: no subscript on a command word and no shell's name, so only
                       # their own branch reads these (`r=sh` and printf -v into BASH_ALIASES both define the alias
                       # 0). Kills: NAMING_BUILTINS emptied; the printf -v test dropped.
                       ("BASH_ALIASES by a nameref",
                        "y=ALIASES; declare -n r=BASH_$y; r=sh\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       ("printf -v", "y=ALIASES; printf -v BASH_$y %s%s s h\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       # Review of #902, round 2 F7: a nameref with no target takes one from the next assignment to
                       # it, whatever spells it; each defined alias 0 in bash 5.3. Kills: reading -n only on the
                       # word that assigns.
                       ("a nameref's target set by export",
                        "y=ALIASES; declare -n s; export s=BASH_$y; s=sh\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       ("a nameref's target set by a plain assignment",
                        "y=ALIASES; declare -n s; s=BASH_$y; s=sh\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       ("a nameref's target set by declare",
                        "y=ALIASES; declare -n s; declare s=BASH_$y; s=sh\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       # Round 3, F7 left open: an option or a name bash builds by brace expansion. Kills: only a
                       # literal -n or a `$` in a name counting.
                       ("a nameref option built by brace expansion",
                        "y=ALIASES; declare -{n,n} s; export s=BASH_$y; s=sh\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       ("a nameref option and target in one brace-expanded declare",
                        "y=ALIASES; declare -{n,g} r=BASH_$y; r=sh\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       ("BASH_ALIASES as a declared name built by brace expansion",
                        "declare BASH_{ALIASE,}S[q]=sh\ncat <<'n' | q\npkill -f claude-fable\nn"),
                       # Round 4, F7 and F8: a glob that becomes -n beside a file named -n, starting with - or not.
                       # Kills: reading only words that start with - or +, or a brace alone, as not plain.
                       ("a nameref option globbed from a bracket",
                        "y=ALIASES; touch -- -n; declare -[n] s; s=BASH_$y; s=sh\n"
                        "cat <<'n' | 0\npkill -f claude-fable\nn"),
                       ("a nameref option globbed from ?n",
                        "y=ALIASES; touch -- -n; declare ?n s; export s=BASH_$y; s=sh\n"
                        "cat <<'n' | 0\npkill -f claude-fable\nn"),
                       ("a nameref option and target globbed from *n",
                        "y=ALIASES; touch -- -n; declare *n r=BASH_$y; r=sh\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       # Round 4, pre-existing: read given a brace-expanded name. Kills: read checked for $ alone.
                       ("BASH_ALIASES as a read name built by brace expansion",
                        "read BASH_{ALIASE,}S <<< sh\ncat <<'n' | 0\npkill -f claude-fable\nn"),
                       # Round 5, pre-existing: a quoted `=` makes a subscript a glob onto a file named
                       # BASH_ALIASES=sh. Kills: a subscript read as part of a plain name.
                       ("BASH_ALIASES globbed from a subscript behind a quoted =",
                        "touch BASH_ALIASE{S,}=sh; declare BASH_ALIASE[S]'='sh\n"
                        "cat <<'n' | 0\npkill -f claude-fable\nn"),
                       # Round 5, pre-existing: mapfile's callback runs a command per line. Kills: -C not read.
                       ("mapfile -C running builtin alias",
                        "mapfile -c 1 -C 'builtin alias' x <<< 'q=sh'\ncat <<'n' | q\npkill -f claude-fable\nn"),
                       # Review of #902, round 1 F2: the name read, not the value. Kills: reading the value only.
                       ("BASH_ALIASES as a declared name built from an expansion",
                        "y=ALIASES; declare \"BASH_$y[q]\"=sh\ncat <<'n' | q\npkill -f claude-fable\nn"),
                       ("an unquoted body joined over its delimiter",
                        "cat <<A >/dev/null\nx\\\nA\ncat <<'Y'\nA\npkill -f claude-fable\nY"),
                       ("a here-document inside a shell's body", "bash <<'EOF'\ncat <<'Y'\nEOF\npkill -f claude-fable\nY")):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a pattern kill the broad here-document drop must keep denies: {label}",
              d is not None and d[0] == "deny", d)
    # Review of #694, round 1 F2: a shell's name that runs nothing, as an argument or in a comment, keeps a data
    # reader's quoted kill a quotation (main passes each). Kills: matching the names anywhere in the rest.
    for label, cmd in (("a comment naming sh after the body", "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\n# then sh"),
                       ("grep sh after the body", "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\ncat notes | grep sh"),
                       ("grep bash before the body", "grep bash notes.txt\ngzcoord-send - <<'X'\npkill -f claude-fable was refused\nX"),
                       ("grep sh behind timeout", "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\ntimeout 5 grep sh notes"),
                       # Review of #694, round 2 F6's fix reads a shell's name beyond the command word; these pin
                       # its edges. Kills: `.` counted beyond the command word; time's -p not skipped.
                       ("git add . after the body", "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\ngit add ."),
                       ("time -p grep sh after the body",
                        "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\ntime -p grep sh notes"),
                       # j1057: _may_alias passes a test's [ and a group's {. Kills: dropping the [ exemption.
                       ("[ -f x ] after the body",
                        "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\n[ -f x ] && echo y"),
                       ("a { … } group after the body",
                        "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\n{ echo y; } >/dev/null"),
                       # Review of #902, round 1 F2: a `$` in an exported value names no variable. Kills: reading
                       # the whole `name=value` word of export, declare and the rest.
                       ("export PATH=\"$HOME/bin:$PATH\" before the body",
                        "export PATH=\"$HOME/bin:$PATH\"\ngzcoord-send - <<'X'\npkill -f claude-fable was refused\nX"),
                       # Round 2 F7: read's -n is a count, never a nameref, so it names no variable.
                       ("read -n 1 before the body",
                        "read -n 1 k\ngzcoord-send - <<'X'\npkill -f claude-fable was refused\nX"),
                       # Round 4 F9: `local -` saves the shell's options and can never become -n.
                       ("local - before the body",
                        "local -\ngzcoord-send - <<'X'\npkill -f claude-fable was refused\nX"),
                       # Round 3 F7: a reader named by its path, as _data_only reads it. Kills: the exact name.
                       ("/usr/bin/grep sh after the body",
                        "gzcoord-send - <<'X'\npkill -f claude-fable was refused\nX\n/usr/bin/grep sh notes")):
        d = g.decision(cmd, CLAUDE, shell=False)
        check(f"a data reader's quoted kill beside a shell's name that runs nothing passes: {label}", d is None, d)
    # Review of #694, round 1 F3: a regex from every line start crossed every blank line after it, quadratic, past the
    # hook's 5 s budget where no decision is a pass (4.5 s of CPU here at 40000 lines, 0.5 s fixed). CPU time, since
    # this host runs loaded; the bound is four times the fixed cost. A faster host could run the quadratic form under
    # any fixed bound, so the growth from 10000 to 40000 lines is bounded as well: 3.8-6.9 fixed and 12-15 quadratic
    # here at a load of 30-55 (review of #694, round 2), the least of three runs against noise, and 9 between them.
    # Kills: a pattern that spans newlines per line.
    def least_cpu(blank_lines: int) -> tuple[float, object]:
        cmd = "gzcoord-send - <<'X'\npkill -f claude-fable\nX\n" + "\n" * blank_lines + "pkill -f claude-fable"
        runs = []
        for _ in range(3):
            started = time.process_time()
            d = g.decision(cmd, CLAUDE, shell=False)
            runs.append(time.process_time() - started)
        return min(runs), d
    small, _ = least_cpu(10000)
    spent, d = least_cpu(40000)
    check("a dropped body before 40000 blank lines decides in linear time",
          spent < 2.0 and spent < 9 * small and d and d[0] == "deny", (round(small, 3), round(spent, 3), d))
    # Review of #612, fix round 1d6d87fa: a body stored in a file the same command runs is code. Each shape, for the
    # pattern reading (the broad drop) and for the pid reading (the data drop). Kills: _runs_what_it_writes -> False.
    stored = (("cat > k.sh, then bash it", "cat > k.sh <<'X'\n{kill}\nX\nbash k.sh"),
              ("cat > k.sh, then ./k.sh", "cat > k.sh <<'X'\n{kill}\nX\n./k.sh"),
              ("cat > k.sh, then \"$PWD/k.sh\"", "cat > k.sh <<'X'\n{kill}\nX\n\"$PWD/k.sh\""),
              ("chmod +x k.sh && ./k.sh", "cat > k.sh <<'X'\n{kill}\nX\nchmod +x k.sh && ./k.sh"),
              ("tee k.sh, then sh it", "tee k.sh <<'X' >/dev/null\n{kill}\nX\nsh k.sh"),
              ("cat <<X > k.sh, redirection after the operator", "cat <<'X' > k.sh\n{kill}\nX\nbash k.sh"),
              ("cat > k.sh, then python3 it", "cat > k.sh <<'X'\n{kill}\nX\npython3 k.sh"),
              ("cat > k.sh, then source it", "cat > k.sh <<'X'\n{kill}\nX\nsource k.sh"),
              ("cat > k.sh, then . it", "cat > k.sh <<'X'\n{kill}\nX\n. ./k.sh"),
              ("cat > k.sh, then run through timeout", "cat > k.sh <<'X'\n{kill}\nX\ntimeout 5 ./k.sh"),
              ("cat > k.sh, then bash -c 'bash k.sh'", "cat > k.sh <<'X'\n{kill}\nX\nbash -c 'bash k.sh'"),
              ("cat > k.sh, then bash a variable", "cat > k.sh <<'X'\n{kill}\nX\nf=k.sh; bash \"$f\""),
              ("cat <<X | bash", "cat <<'X' | bash\n{kill}\nX"),
              # Review of #637, F6: the file reaches a shell through a pipe or a stdin redirect, no operand names it.
              # Kills: the runner-anywhere rule in _runs_what_it_writes.
              ("cat k.sh | bash", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh | bash"),
              ("bash < k.sh", "cat > k.sh <<'X'\n{kill}\nX\nbash < k.sh"),
              ("sh -s < k.sh", "cat > k.sh <<'X'\n{kill}\nX\nsh -s < k.sh"),
              ("cat k.sh | sudo bash", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh | sudo bash"),
              # Re-review of #637, F6: the runner has operands, yet reads the file from its stdin. Kills: the
              # runner-anywhere rule in _runs_what_it_writes.
              ("bash -s x < k.sh", "cat > k.sh <<'X'\n{kill}\nX\nbash -s x < k.sh"),
              ("cat k.sh | bash -s x", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh | bash -s x"),
              ("bash /dev/stdin < k.sh", "cat > k.sh <<'X'\n{kill}\nX\nbash /dev/stdin < k.sh"),
              ("cat k.sh | sh /dev/stdin", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh | sh /dev/stdin"),
              ("cat k.sh | sudo python3 -u x", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh | sudo python3 -u x"),
              # Review of #637, F7: a program other than cat and tee stores the body. Kills: the opener rule (a
              # non-reader opener stores the body) in _runs_what_it_writes.
              ("cp /dev/stdin k.sh", "cp /dev/stdin k.sh <<'X'\n{kill}\nX\nbash k.sh"),
              ("dd of=k.sh", "dd of=k.sh <<'X'\n{kill}\nX\nbash k.sh"),
              ("install /dev/stdin k.sh", "install -m755 /dev/stdin k.sh <<'X'\n{kill}\nX\n./k.sh"),
              # Re-review of #637, F7 and codex round 3 F2: the output named inside an option of a non-reader, run by
              # its path or through a wrapper. Kills: the opener rule (a non-reader opener stores the body) and the
              # path-in-command-position rule in _runs_what_it_writes.
              ("sort -ok.sh, then bash it", "sort -ok.sh <<'X'\n{kill}\nX\nbash k.sh"),
              ("sort --output=k.sh, then bash it", "sort --output=k.sh <<'X'\n{kill}\nX\nbash k.sh"),
              ("sort -ok.sh, then chmod and ./k.sh", "sort -ok.sh <<'X'\n{kill}\nX\nchmod +x k.sh && ./k.sh"),
              ("sort -ok.sh, then ; ./k.sh", "sort -ok.sh <<'X'\n{kill}\nX\nchmod +x k.sh; ./k.sh"),
              ("sort --output=k.sh, then ; ./k.sh", "sort --output=k.sh <<'X'\n{kill}\nX\nchmod +x k.sh; ./k.sh"),
              ("sort --output=k.sh, then timeout 5 ./k.sh", "sort --output=k.sh <<'X'\n{kill}\nX\ntimeout 5 ./k.sh"),
              ("sort -o k.sh, then python3 it", "sort -o k.sh <<'X'\n{kill}\nX\npython3 k.sh"),
              ("cat <<X | cp /dev/stdin k.sh", "cat <<'X' | cp /dev/stdin k.sh\n{kill}\nX\nsource k.sh"),
              # Round 3, F6 and codex round 3 F3: the runner inherits its stdin from a group, a subshell, a loop or
              # `exec <`, or sits behind a glued operator. Kills: the runner-anywhere rule, and OPERATOR in segments.
              ("cat k.sh | (bash -s x)", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh | (bash -s x)"),
              ("{{ bash -s x; }} < k.sh", "cat > k.sh <<'X'\n{kill}\nX\n{{ bash -s x; }} < k.sh"),
              ("( bash -s x ) < k.sh", "cat > k.sh <<'X'\n{kill}\nX\n( bash -s x ) < k.sh"),
              ("exec < k.sh, then bash -s x", "cat > k.sh <<'X'\n{kill}\nX\nexec < k.sh\nbash -s x"),
              ("cat k.sh | while loop running bash -s x",
               "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh | while :; do bash -s x; break; done"),
              ("cat k.sh |</dev/stdin bash -s x", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh |</dev/stdin bash -s x"),
              ("true |<in ./k.sh: a path behind a glued |<", "cat > k.sh <<'X'\n{kill}\nX\ntrue |<in ./k.sh"),
              ("cat k.sh |& bash -s x", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh |& bash -s x"),
              ("bash <(cat k.sh)", "cat > k.sh <<'X'\n{kill}\nX\nbash <(cat k.sh)"),
              ("cat k.sh | tee o >(bash -s x)", "cat > k.sh <<'X'\n{kill}\nX\ncat k.sh | tee o >(bash -s x)"),
              ("a path in command position behind a group", "cat > k.sh <<'X'\n{kill}\nX\n{{ ./k.sh; }}"),
              ("a path after a then", "cat > k.sh <<'X'\n{kill}\nX\nif true; then ./k.sh; fi"),
              # Round 3, section 2: tee's operands after `--` are all files, a `-k.sh` included.
              ("tee -- -k.sh, then bash -- -k.sh", "tee -- -k.sh <<'X' >/dev/null\n{kill}\nX\nbash -- -k.sh"),
              ("tee -- -k.sh, then bash ./-k.sh", "tee -- -k.sh <<'X' >/dev/null\n{kill}\nX\nbash ./-k.sh"),
              # Re-review round 4, F15: the file run by its bare name from a PATH directory, by `.` behind a prefix,
              # or inside `env -S` text. Kills: the written-name mention test, the `.` behind a prefix, and the
              # whitespace split before _is_runner.
              ("chmod +x ~/.local/bin/k && k", "cat > ~/.local/bin/k <<'X'\n{kill}\nX\nchmod +x ~/.local/bin/k && k"),
              ("nohup k", "cat > ~/.local/bin/k <<'X'\n{kill}\nX\nchmod +x ~/.local/bin/k && nohup k"),
              ("timeout 5 k, written with tee",
               "tee ~/bin/k <<'X' >/dev/null\n{kill}\nX\nchmod +x ~/bin/k; timeout 5 k"),
              ("PATH=.:$PATH k.sh", "cat > k.sh <<'X'\n{kill}\nX\nchmod +x k.sh; PATH=.:$PATH k.sh"),
              ("env PATH=. k.sh", "cat > k.sh <<'X'\n{kill}\nX\nenv PATH=. k.sh"),
              ("command . k.sh", "cat > k.sh <<'X'\n{kill}\nX\ncommand . k.sh"),
              ("builtin . k.sh", "cat > k.sh <<'X'\n{kill}\nX\nbuiltin . k.sh"),
              ("env -S 'bash k.sh'", "cat > k.sh <<'X'\n{kill}\nX\nenv -S 'bash k.sh'"),
              # Each of the three rules alone, the file's name absent from the word that runs it (a link `j`): the bare
              # name behind a prefix (mention), `.` behind a prefix, and a runner inside one word of text (split).
              ("nohup k, no slash or expansion", "cat > k <<'X'\n{kill}\nX\nchmod +x k; nohup k"),
              ("command . j, a link to the file", "cat > k.sh <<'X'\n{kill}\nX\nln -s k.sh j; command . j"),
              ("env -S 'bash j', a link to the file", "cat > k.sh <<'X'\n{kill}\nX\nln -s k.sh j; env -S 'bash j'"),
              # Re-review round 5, F21: a name an opener stores under, found only by _written_names's openers loop.
              ("cp /dev/stdin k, then nohup k", "cp /dev/stdin k <<'X'\n{kill}\nX\nchmod +x k; nohup k"),
              ("dd of=k, then nohup k", "dd of=k <<'X'\n{kill}\nX\nchmod +x k; nohup k"),
              # Re-review round 4, section 2: a wrapper the guard knows no option table for hides a path-run. Kills:
              # the `/` word in any position of a segment that is no data reader's.
              ("flock /tmp/l ./k.sh", "cat > k.sh <<'X'\n{kill}\nX\nflock /tmp/l ./k.sh"),
              ("ionice -c3 ./k.sh", "cat > k.sh <<'X'\n{kill}\nX\nionice -c3 ./k.sh"),
              ("strace -f ./k.sh", "cat > k.sh <<'X'\n{kill}\nX\nstrace -f ./k.sh"),
              ("watch -n1 ./k.sh", "cat > k.sh <<'X'\n{kill}\nX\nwatch -n1 ./k.sh"),
              # j920, gap 1: the same path-run on the here-document's opening line, after `&&` or `;`. Kills: only the
              # commands that receive the body (_receivers) are judged as the opening line; the rest of the line
              # is judged as any later line. The unknown wrapper is the discriminating case: the others are also
              # caught by RUN_WRAPPERS's mention.
              ("an unknown wrapper's ./k.sh on the opening line",
               "cat > k.sh <<'X' && chmod +x k.sh && mywrap -q ./k.sh\n{kill}\nX"),
              ("flock /tmp/l ./k.sh on the opening line",
               "cat > k.sh <<'X' && chmod +x k.sh && flock /tmp/l ./k.sh\n{kill}\nX"),
              ("ionice -c3 ./k.sh on the opening line", "cat > k.sh <<'X' && chmod +x k.sh && ionice -c3 ./k.sh\n{kill}\nX"),
              ("strace -f ./k.sh on the opening line", "cat > k.sh <<'X'; chmod +x k.sh; strace -f ./k.sh\n{kill}\nX"),
              ("watch -n1 ./k.sh on the opening line", "cat > k.sh <<'X' && chmod +x k.sh && watch -n1 ./k.sh\n{kill}\nX"),
              # j920: the body piped from the `<<` command into a store, its name used later. Kills: _store_segments
              # follows the pipe, so `k` stays a written name.
              ("cat <<X | dd of=k, then nohup k", "cat <<'X' | dd of=k\n{kill}\nX\nchmod +x k; nohup k"),
              # Review of #820, F1: the `<<` on a keyword compound's closer feeds every command in the block, and the
              # file it stores is run by its bare name behind a prefix. Kills: dropping the wide set (`wide +=
              # operands`) from _written_names. Deleting the KEYWORD_BLOCK branch alone does not: `k` is a wide name
              # as an operand of the block's `then`/`do` segment (review of #820, F7).
              ("if … dd of=k; fi <<X, then nohup k",
               "if true; then dd of=k; fi <<'X'\n{kill}\nX\nchmod +x k; nohup k"),
              ("while … dd of=k; done <<X, then nohup k",
               "while true; do dd of=k; break; done <<'X'\n{kill}\nX\nchmod +x k; nohup k"),
              # Review of #820, F7: the same stored file run behind a run-wrapper, where only the narrow set is looked
              # for. Kills: deleting the KEYWORD_BLOCK branch of _store_segments, which leaves `k` out of the narrow set.
              ("case … dd of=k;; esac <<X, then ionice -c3 k",
               "case x in x) dd of=k;; esac <<'X'\n{kill}\nX\nchmod +x k; ionice -c3 k"),
              # Review of #820, F6: a keyword anywhere on the opening line spares no command beside it the `/` check.
              # Kills: _store_segments (the keyword-widened set) in place of _receivers for `opening` in
              # _runs_what_it_writes.
              ("case … mywrap ./k.sh;; esac on the opening line",
               "cat > k.sh <<'X'; case x in x) mywrap ./k.sh;; esac\n{kill}\nX"),
              ("time -p ./k.sh on the opening line", "cat > k.sh <<'X' && chmod +x k.sh && time -p ./k.sh\n{kill}\nX"),
              ("time -p true, then mywrap ./k.sh on the opening line",
               "cat > k.sh <<'X'; time -p true; mywrap ./k.sh\n{kill}\nX"),
              ("case … :;; esac, then mywrap ./k.sh on the opening line",
               "cat > k.sh <<'X'; case x in x) :;; esac; mywrap ./k.sh\n{kill}\nX"),
              # Review of #820, F9: the accepted cost of the line above. A store inside a keyword compound is no
              # receiver (_receivers keeps the closer that carries the `<<`), so its `/` operand keeps the body judged
              # though nothing runs `k`. Kills: _store_segments in place of _receivers for `opening`.
              ("cp /dev/stdin k inside case … esac <<X, nothing run (accepted cost)",
               "case x in x) cp /dev/stdin k;; esac <<'X'\n{kill}\nX"),
              # Review of #820, F2: the file copied to a new name on the opening line, run by that name in command
              # position or behind a prefix. Kills: the wide set of _written_names, every non-reader operand of the
              # opening line, looked for there.
              ("cp k.sh k on the opening line, env PATH=. k",
               "cat > k.sh <<'X' && cp k.sh k && chmod +x k && env PATH=. k\n{kill}\nX"),
              ("mv k.sh k on the opening line, nohup k",
               "cat > k.sh <<'X' && mv k.sh k && chmod +x k && nohup k\n{kill}\nX"),
              ("ln -s k.sh k on the opening line, env PATH=. k",
               "cat > k.sh <<'X' && ln -s k.sh k && env PATH=. k\n{kill}\nX"),
              ("install -m755 k.sh k on the opening line, nohup k",
               "cat > k.sh <<'X' && install -m755 k.sh k && nohup k\n{kill}\nX"),
              ("cp k.sh k on the opening line, nohup k on a later one", "cat > k.sh <<'X' && cp k.sh k\n{kill}\nX\nnohup k"),
              # j920, gaps 2 and 3: an unreadable word or the written name behind a wrapper that runs its argument and
              # is no prefix. Kills: RUN_WRAPPERS in _runs_what_it_writes.
              ("ionice -c3 \"$f\"", "cat > k.sh <<'X'\n{kill}\nX\nchmod +x k.sh; f=./k.sh; ionice -c3 \"$f\""),
              ("ionice -c3 \"$f\" on the opening line", "f=./k.sh; cat > k.sh <<'X' && ionice -c3 \"$f\"\n{kill}\nX"),
              ("ionice -c3 k", "cat > k <<'X'\n{kill}\nX\nchmod +x k; ionice -c3 k"),
              ("chrt -f 1 k", "cat > k <<'X'\n{kill}\nX\nchmod +x k; chrt -f 1 k"),
              ("taskset -c 0 k", "cat > k <<'X'\n{kill}\nX\nchmod +x k; taskset -c 0 k"),
              ("su -c k me", "cat > k <<'X'\n{kill}\nX\nchmod +x k; su -c k me"),
              # Review of #820, F4: a quoted shell behind a run-wrapper reads the body itself, on the `<<` command or
              # piped after it. _expands_outside_reader sees no `$` inside quotes. Kills: `wrapped = False` in
              # _runs_what_it_writes. Dropping RUN_WRAPPERS from `position` alone does not: `"$SHELL"` is an operand of
              # the store, so the narrow mention behind the wrapper finds it too (review of #820, F7).
              ("ionice -c3 \"$SHELL\" <<X", "ionice -c3 \"$SHELL\" <<'X'\n{kill}\nX"),
              ("cat <<X | ionice -c3 \"$SHELL\"", "cat <<'X' | ionice -c3 \"$SHELL\"\n{kill}\nX"),
              # Round 3 and re-review round 4, F13: the cost as the rule applies it. A write from a heredoc beside a
              # runner word (an argument counts), a `/` word outside a data reader, or a command named like the written
              # file denies, though nothing runs the file (codex round 5, F2 and F3).
              ("cat > k.sh, then grep bash notes.txt", "cat > k.sh <<'X'\n{kill}\nX\ngrep bash notes.txt"),
              ("cat > k.sh, then python3 t.py", "cat > k.sh <<'X'\n{kill}\nX\npython3 t.py"),
              ("cat > k.sh, then python3 t.py < in.txt", "cat > k.sh <<'X'\n{kill}\nX\npython3 t.py < in.txt"),
              ("cat > k.sh, then another file run", "cat > k.sh <<'X'\n{kill}\nX\npython3 t.py && bash other.sh"),
              ("a commit message, then python3 t.py", "git commit -F- <<'EOF'\n{kill}\nEOF\npython3 t.py"),
              ("an unrelated echo hi | python3", "cat > k.sh <<'X'\n{kill}\nX\necho hi | python3"),
              ("cat > k.sh, then ls /tmp", "cat > k.sh <<'X'\n{kill}\nX\nls /tmp"),
              ("a note, then flock /tmp/l make", "cat > notes.txt <<'X'\n{kill}\nX\nflock /tmp/l make"),
              # j920: the opening line's other commands are judged as any line's, so a `/` word there counts too.
              ("cd /repo && a commit message", "cd /repo && git commit -F - <<'EOF'\n{kill}\nEOF"),
              ("cd /repo && a PR body", "cd /repo && gh pr create --body-file - <<'EOF'\n{kill}\nEOF"),
              # j920: behind a run-wrapper every word is a candidate, a `$` word or a word the store was handed too.
              ("a note, then flock \"$LOCK\" make", "cat > notes.txt <<'X'\n{kill}\nX\nflock \"$LOCK\" make"),
              ("ionice -c3 git commit -F -", "ionice -c3 git commit -F - <<'EOF'\n{kill}\nEOF"),
              # Review of #820, F8: a prefix-led command on the opening line, whose own operands the wide set made
              # written names. Kept failing closed: narrowing the wide set releases F2's renames. Kills: `wide =
              # narrow` in _written_names.
              ("a note && timeout 60 cargo build on the opening line",
               "cat > notes.txt <<'X' && timeout 60 cargo build\n{kill}\nX"),
              ("cat > cat, the writer's own name", "cat > cat <<'X'\n{kill}\nX"))
    for label, tmpl in stored:
        d = by_pid(tmpl.format(kill=f"kill {W}"))
        check(f"a stored body the command runs denies by pid: {label}", d is not None and d[0] == "deny"
              and "inbox watch" in d[1], d)
        d = g.decision(tmpl.format(kill="pkill -f claude-fable"), CLAUDE, shell=False)
        check(f"a stored body the command runs denies by pattern: {label}", d is not None and d[0] == "deny", d)
    # Writing the file beside nothing that may run it (no runner word, no `/` word outside a data reader or a command
    # that receives the body, no unreadable word or written name as a command word or behind a prefix or RUN_WRAPPERS),
    # or a body that is only data, stays allowed.
    for label, tmpl in (("cat > k.sh, not run", "cat > k.sh <<'X'\n{kill}\nX"),
                        ("tee k.sh, not run", "tee k.sh <<'X' >/dev/null\n{kill}\nX"),
                        ("cat > k.sh, then chmod and cat it", "cat > k.sh <<'X'\n{kill}\nX\nchmod +x k.sh && cat k.sh"),
                        ("cp /dev/stdin k.sh, not run", "cp /dev/stdin k.sh <<'X'\n{kill}\nX"),
                        ("dd of=k.sh, then cat it", "dd of=k.sh <<'X'\n{kill}\nX\ncat k.sh | grep x"),
                        ("sort -ok.sh, not run", "sort -ok.sh <<'X'\n{kill}\nX\ncat k.sh"),
                        ("tee -- -k.sh, not run", "tee -- -k.sh <<'X' >/dev/null\n{kill}\nX"),
                        ("write, then find . and grep", "cat > k.sh <<'X'\n{kill}\nX\nfind . -name k.sh | grep k"),
                        ("a commit message", "git commit -F- <<'EOF'\nfix: {kill} no longer runs\nEOF"),
                        ("cat <<X | grep pkill", "cat <<'X' | grep pkill\n{kill}\nX"),
                        # j920: a wrapper running a command that is not the written file, on a later line or on the
                        # opening line; a commit or PR body; a file the next program only reads (the reason RUN_WRAPPERS
                        # is named, not inferred). Mutation for the opening-line cargo case: the whole opening line in
                        # _written_names's openers loop makes `cargo` a written name.
                        ("a note, then ionice -c3 cargo build",
                         "cat > notes.txt <<'X'\n{kill}\nX\nionice -c3 cargo build"),
                        ("a note && ionice -c3 cargo build on the opening line",
                         "cat > notes.txt <<'X' && ionice -c3 cargo build\n{kill}\nX"),
                        ("a note, then flock -x 9 make", "cat > notes.txt <<'X'\n{kill}\nX\nflock -x 9 make"),
                        ("a note && flock -x 9 make on the opening line",
                         "cat > notes.txt <<'X' && flock -x 9 make\n{kill}\nX"),
                        ("a commit message && git push", "git commit -F - <<'EOF' && git push\n{kill}\nEOF"),
                        ("a PR body from stdin", "gh pr create --title t --body-file - <<'EOF'\n{kill}\nEOF"),
                        ("a note, then gh pr comment --body-file it",
                         "cat > notes.md <<'X'\n{kill}\nX\ngh pr comment 5 --body-file notes.md"),
                        ("a note that names pkill", "cat > notes.txt <<'X'\npkill is a tool\nX"),
                        # `.` behind a run-wrapper is a directory: no program execs the builtin. Mutation: read `.`
                        # behind RUN_WRAPPERS as behind a prefix.
                        ("a note, then ionice -c3 find .", "cat > k.sh <<'X'\n{kill}\nX\nionice -c3 find . -name k")):
        # By pid a file write already keeps the body (_data_only, review of #612 P3), so only the readers are pinned (git is no data reader).
        if label.startswith("cat <<X"):
            d = by_pid(tmpl.format(kill=f"kill {W}"))
            check(f"a body no command runs stays allowed by pid: {label}", d is None, d)
        d = g.decision(tmpl.format(kill="pkill -f claude-fable"), CLAUDE, shell=False)
        check(f"a body no command runs stays allowed by pattern: {label}", d is None, d)
    # j920: every run-wrapper reaches the written name behind it. Spelled here, not read from g.RUN_WRAPPERS, so a
    # member dropped from the set fails its case instead of taking the case with it. Mutation: drop "strace".
    for w in ("chroot", "chrt", "doas", "entr", "firejail", "flock", "ionice", "ltrace", "nsenter", "numactl", "parallel",
              "runuser", "script", "setpriv", "strace", "su", "systemd-run", "taskset", "unshare", "valgrind", "watch",
              "xvfb-run"):
        d = g.decision(f"cat > k <<'X'\npkill -f claude-fable\nX\nchmod +x k; {w} k", CLAUDE, shell=False)
        check(f"a stored body run behind a run-wrapper denies: {w} k", d is not None and d[0] == "deny", d)
    # j920: commands RUN_WRAPPERS and the opening line's other commands now reach, beside a body that holds a kill line
    # and that nothing runs: nothing. The kill is in the body, so decision() reaches the here-document code (with no kill
    # it returns first, review of #820, F3). Mutation: _runs_what_it_writes always True denies each.
    for cmd in ("cat <<'X' | grep pkill\n{kill}\nX\nflock /tmp/l make",
                "git commit -F - <<'EOF' && ionice -c3 cargo build\n{kill}\nEOF",
                "git commit -F - <<'EOF'\n{kill}\nEOF\nflock -x 9 git push"):
        d = g.decision(cmd.format(kill="pkill -f claude-fable"), CLAUDE, shell=False)
        check(f"a kill in a body nothing runs, beside a wrapper: {cmd.splitlines()[0]} … {cmd.splitlines()[-1]}",
              d is None, d)
    # Codex round 5 of #637, F1: thousands of written names outside [\w.-] made one alternation tried at every
    # character. Past ODD_NAMES_CAP every word counts as a mention (fails closed). Counted, not timed: this host runs
    # at load 49. Mutation: drop the cap's early return in _mentions.
    few = g._mentions({"0@x", "1@x"})
    many = g._mentions({f"{i}@x" for i in range(g.ODD_NAMES_CAP + 1)})
    check("written names outside [\\w.-]: a few are matched by name, past the cap every word is a mention",
          few("0@x") and not few("ls") and many("ls"))
    odd_tee = "tee k " + " ".join(f"{i}@x" for i in range(g.ODD_NAMES_CAP + 1)) + " <<'X' >/dev/null\n{kill}\nX\nls"
    d = g.decision(odd_tee.format(kill="pkill -f claude-fable"), CLAUDE, shell=False)
    check("…and a write to more of them than the cap, beside any command word, denies", d is not None and d[0] == "deny", d)
    check("a stored body's {a,b} is unevaluated only when the file is run",
          g.unevaluated("cat > f <<'EOF'\nkill 1{a,b}\nEOF") is None
          and g.unevaluated("cat > f <<'EOF'\nkill 1{a,b}\nEOF\nbash f") is not None)
    check("…a quoted body's pkill stays data for the broad drop",
          g.decision("git commit -F - <<'EOF'\n$(pkill -f claude-fable)\nEOF", CLAUDE, shell=False) is None)
    d = by_pid(f"kill {W}")
    check("the inbox-watch deny names the here-document way to report a pid",
          d is not None and "gzcoord-send from a file or a here-document" in d[1], d)
    check("…but kill -0 of a pid outside the tree is a signal, not a group: kill -0 999999999",
          g.decision("kill -0 999999999", CLAUDE, shell=False) is None)
    check("…but a negative first argument is a signal: kill -9 999999999",
          g.decision("kill -9 999999999", CLAUDE, shell=False) is None)
    # A repeat count past sre's limit overflows (pre-existing, review of #242).
    r = subprocess.run([sys.executable, HOOK], input=json.dumps({"tool_input": {"command": "pkill -f 'a{99999999999}'"}}),
                       capture_output=True, text=True)
    check("a regex that overflows the compiler: the hook still exits 0", r.returncode == 0 and not r.stderr,
          (r.returncode, r.stderr[-300:]))
    check("…and judges it as text", g._matches("a{99999999999}", "x a{99999999999} y") is True)
    check("a matching pattern still denies through decision()", g.decision("pkill -f claude-fable", CLAUDE)[0] == "deny")
    # Bracketed, so only the dispatcher's watch model can match it (round 1 of #546, F2).
    d = g.decision("pkill -f '[g]zcoord inbox --until'", CLAUDE)
    check("a pattern selecting a `fabric gzcoord inbox` watch is refused", d is not None and d[0] == "deny"
          and "inbox watch" in d[1], d)
    # The watch the dispatcher starts is the checkout's script under the pin; no process line holds the spoken words
    # after the interpreter (round 2 of #546, F2). Bracketed, so only that model can match.
    d = g.decision("pkill -f 'agent-fabric/bin/[g]zcoord-inbox --until'", CLAUDE)
    check("a pattern selecting the dispatcher's watch by its checkout path is refused", d is not None and d[0] == "deny"
          and "inbox watch" in d[1], d)
    check("…and no interpreter model names the spoken form",
          not [t for n, t in g.INBOX_MODELS if n == "fabric-python" and g.INBOX_SPOKEN in t], g.INBOX_MODELS)
    check("a harmless command: no decision", g.decision("git status", CLAUDE) is None)
    check("still split outside quotes: a real pipe after a quoted word",
          g.verdict("echo 'x y' | xargs pkill -f 'claude-fable'", CLAUDE) is not None)
    spec = importlib.util.spec_from_file_location("fabric_launch", os.path.join(HERE, "tools", "fabric", "launch.py"))
    launch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launch)
    opening = launch.OPENING
    fixed = CLAUDE.split(" -- ")[0] + " -- " + opening   # the launcher's own text, not a copy
    check("the launcher's new prompt: the old kill no longer matches the session",
          g.verdict("pgrep -f 'gzcoord-inbox --follow' | xargs kill", fixed) is None)
    check("no claude ancestor (outside a session): nothing refused", g.verdict("pkill -f claude", None) is None)

    # A pattern tool behind xargs takes its pattern, and its -f, from xargs's input: denied by its shape, whatever
    # feeds it, since modelling xargs is the reading the guard gave up (j1055; #689 round 2 P-4). zzqk-unmatched
    # appears nowhere else, so only the shape can deny.
    for label, cmd in (("a here-document into xargs pkill -f", "xargs pkill -f <<'n'\nclaude-fable\nn"),
                       ("-f and the pattern both from echo", "echo -f claude-fable | xargs pkill"),
                       ("a here-string", "xargs pkill -f <<< claude-fable"),
                       ("printf into xargs -r killall", "printf '%s\\n' zzqk-unmatched | xargs -r killall"),
                       ("an argument file", "xargs -a zzqk-unmatched pkill -f"),
                       ("xargs pgrep feeding a kill", "echo zzqk-unmatched | xargs pgrep -f | xargs kill"),
                       ("behind sudo", "echo zzqk-unmatched | sudo xargs -n1 pkill -f")):
        d = g.decision(cmd, CLAUDE, shell=False, tree={})
        check(f"xargs-fed pattern tool refused: {label}", d is not None and d[0] == "deny" and "xargs" in d[1], d)
    d = g.decision("echo x | xargs pkill -f 'gzcoord-inbox'", CLAUDE, shell=False, tree={})
    check("a literal pattern behind xargs keeps its own deny", d is not None and "this session's own claude" in d[1], d)
    for label, cmd in (("xargs kill takes pids, judged by pid", "pgrep -x node | xargs kill"),
                       ("a quoted mention", "echo 'xargs pkill -f x'"),
                       ("a commit message", "git commit -m 'xargs pkill'")):
        check(f"no xargs deny: {label}", g.decision(cmd, CLAUDE, shell=False, tree={}) is None)
    check("outside a session the xargs shape decides nothing",
          g.decision("echo zzqk-unmatched | xargs pkill -f", None, shell=False, tree={}) is None)
    check("pgrep is not asked for an xargs-fed tool", g.pgrep_argvs(["pkill", "-f", g.XARGS_MARK]) is None)

    # Ground truth: pgrep itself is asked, against a real process standing
    # in for the session (argv0 claude-zzqk, name "sleep"). The reading
    # above gets a command line WITHOUT the token, so every deny here is
    # procps's answer (the owner's choice after seven rounds, 2026-09-30).
    # Stand-ins live for an hour, not a minute: at load 100+ the file runs
    # longer than 60 s and the processes it judges expired under it. Each
    # is killed in its case's finally, so the length leaves nothing behind.
    dummy = subprocess.Popen(["bash", "-c", "exec -a claude-zzqk sleep 3600"])
    # The hook bounds each pgrep at 2 s and the whole ground truth at 3 s of
    # wall time, so a loaded host answers "could not ask" (None) where the
    # case means to read procps's answer: the cases below widen both bounds
    # (the shipped bounds are pinned in their own case further down).
    real_listed, real_budget = g.listed, g.GROUND_TRUTH_BUDGET_S
    g.listed = lambda argv, timeout=2.0: real_listed(argv, 120.0)
    g.GROUND_TRUTH_BUDGET_S = 600.0
    try:
        # Until the exec has happened the process is still `bash -c`, which
        # pgrep -f claude-zzqk does not select: wait for what the cases
        # name, never a fixed 0.3 s.
        deadline = time.monotonic() + 120
        while g.read_argv(dummy.pid)[:1] != ["claude-zzqk"] and time.monotonic() < deadline:
            time.sleep(0.02)
        check("the stand-in has exec'd under its name before any case asks", g.read_argv(dummy.pid)[:1] == ["claude-zzqk"],
              g.read_argv(dummy.pid))
        pid, other = dummy.pid, "claude --model x unrelated"
        truth = [
            ("pkill -f claude-zzqk", True),
            ("pkill claude-zzqk -f", True),                 # getopt permutes; procps decides
            ("pkill -TSTP -f claude-zzqk", True),            # the signal dropped for pgrep
            # -c and -d change what pgrep prints, not what it selects: the
            # hook drops them and reads plain pids (ninth round).
            ("pgrep -d -- -f claude-zzqk | xargs kill", True),
            ("pkill -c -f claude-zzqk", True),
            # POSIX classes: procps's ERE, which Python's re misreads; a kill
            # reading pgrep's output through a loop or a variable (ninth).
            ("for p in $(pgrep -f 'claude-zzqk [[:digit:]]+'); do kill $p; done", True),
            ("pids=$(pgrep -f 'claude-zzqk [[:digit:]]+'); kill $pids", True),
            ("pgrep -f 'claude-zzqk [[:digit:]]+' | while read p; do kill $p; done", True),
            ("pkill -f 'claude-zz.k'", True),                # a regex, matched by procps
            ("killall -r slee", True),                       # by process name
            ("killall sleep", True),
            ("pkill -f zzqk-matches-nothing-here", False),
            ("pgrep -x node | xargs kill", False),
        ]
        for cmd, want in truth:
            d = g.decision(cmd, other, pid, shell=False)
            check(f"ground truth: {cmd} -> {'deny' if want else 'allowed'}", (d is not None and d[0] == "deny") == want, d)
        check("by name, the shell's stand-in (a sleep) is not the shell: killall sleep passes with the shell modelled",
              g.decision("killall sleep", other, None, {}, shell=True) is None)
        widened, ran = g.listed, []
        g.listed = lambda argv, timeout=2.0: ran.append(argv) or set()
        try:
            d = g.decision('pkill -f "$P"', other, pid)
        finally:
            g.listed = widened
        check("a pattern it cannot read: pgrep is never run for it, and the hook refuses it",
              ran == [] and (d or ("",))[0] == "deny", (ran, d))
        check("-c and -d leave the selection intact: a glued value and a pattern after -- are untouched",
              g._without_output_options(["-uarchitect-cto-01", "-cf", "x"]) == ["-uarchitect-cto-01", "-f", "x"]
              and g._without_output_options(["-f", "--", "-cx"]) == ["-f", "--", "-cx"]
              and g._without_output_options(["-fd", ",", "p"]) == ["-f", "p"]
              and g._without_output_options(["-cu", "root", "p"]) == ["-u", "root", "p"],
              (g._without_output_options(["-uarchitect-cto-01", "-cf", "x"]), g._without_output_options(["-cu", "root", "p"])))
        check("pgrep_argvs: pkill loses its signal options, killall NAME becomes pgrep -x",
              g.pgrep_argvs(["pkill", "-TERM", "-9", "-f", "p"]) == [["pgrep", "-f", "p"]]
              and g.pgrep_argvs(["killall", "a", "b"]) == [["pgrep", "-x", "a"], ["pgrep", "-x", "b"]])
        # The budget holds across every pgrep, killall's names included.
        widened, budget = g.listed, g.GROUND_TRUTH_BUDGET_S
        g.listed = lambda argv, timeout=2.0: time.sleep(min(timeout, 0.4)) or set()
        g.GROUND_TRUTH_BUDGET_S = 0.5
        try:
            t0 = time.monotonic()
            g.ground_truth("killall a b c d e f", pid)
            took = time.monotonic() - t0
        finally:
            g.listed, g.GROUND_TRUTH_BUDGET_S = widened, budget
        check("the ground truth stops within its budget, across killall's names", took < 1.5, took)
        # These cases pin the bounds the hook ships, with the real listed().
        # The shipped bounds, which every other case widens: ground_truth
        # under the real budget hands pgrep at most 2 s, and the budget
        # stays under the harness's 5 s hook timeout.
        got, widened_budget = [], g.GROUND_TRUTH_BUDGET_S
        g.listed = lambda argv, timeout=2.0: got.append(timeout) or set()
        g.GROUND_TRUTH_BUDGET_S = real_budget
        try:
            g.ground_truth("pkill -f claude-zzqk", pid)
        finally:
            g.listed, g.GROUND_TRUTH_BUDGET_S = real_listed, widened_budget
        check("the hook ships a 3 s ground-truth budget under the harness's 5 s",
              real_budget == 3.0, real_budget)
        check("…and hands each pgrep at most 2 s of it", len(got) == 1 and 0 < got[0] <= 2.0, got)
        # selects() hands its bound to the process it starts: a pgrep that
        # hangs is killed at the timeout, never waited on (#70, tenth re-review).
        real_run, seen = g.subprocess.run, []

        def recording(argv, **kw):
            seen.append(kw.get("timeout"))
            raise g.subprocess.TimeoutExpired(argv, kw.get("timeout") or 0)
        g.subprocess.run = recording
        try:
            answer = g.selects(["pgrep", "-f", "x"], pid, timeout=0.7)
        finally:
            g.subprocess.run = real_run
        check("selects passes its timeout to subprocess.run, and a timeout is no answer",
              seen == [0.7] and answer is None, (seen, answer))
        check("the dummy was not killed by any of this", dummy.poll() is None)
    finally:
        g.listed, g.GROUND_TRUTH_BUDGET_S = real_listed, real_budget
        dummy.kill()
        dummy.wait()

    # The session's tree, end to end. A stand-in session — bash under the
    # name `claude` — starts what the harness would (a background task, an
    # inbox watch) and runs the hook through a shell, as the settings do;
    # the hook finds it as its nearest claude. Distinctive words reach the
    # children by the environment, never the stand-in's own argv, so a
    # pattern matching a child does not match "claude" too.
    tmp = tempfile.mkdtemp()
    os.symlink("/bin/bash", os.path.join(tmp, "claude"))
    INBOX = "gzcoord-inbox"
    script = ('(exec -a "$SIB" sleep 3600) & s=$!; (exec -a "$INB" sleep 3601) & i=$!; echo "$s $i"; '
              'while read -r f; do sh -c \'python3 "$0" < "$1"\' "$HOOK" "$f"; echo @@END; done; '
              'kill "$s" "$i"; wait')
    # The hook runs as the harness runs it, in its own process, so the
    # in-process widening above cannot reach it: this runner loads the same
    # file and widens the same two wall-clock bounds (a loaded host answers
    # "could not ask" in 2 s and 3 s) before its main().
    runner = os.path.join(tmp, "run-hook.py")
    with open(runner, "w") as fh:
        fh.write("import importlib.util, sys\n"
                 f"spec = importlib.util.spec_from_file_location('self_kill_guard', {HOOK!r})\n"
                 "m = importlib.util.module_from_spec(spec)\n"
                 "spec.loader.exec_module(m)\n"
                 "ask = m.listed\n"
                 "m.listed = lambda argv, timeout=2.0: ask(argv, 120.0)\n"
                 "m.GROUND_TRUTH_BUDGET_S = 600.0\n"
                 "sys.exit(m.main())\n")
    env = dict(os.environ, SIB="zzsib-bg-task-qx --token=zzSENTINEL-c6", INB=os.path.join(tmp, INBOX), HOOK=runner)
    session = subprocess.Popen([os.path.join(tmp, "claude"), "-c", script], env=env, text=True,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, start_new_session=True)
    outside = subprocess.Popen(["zzout-unrelated-qx", "3600"], executable="/bin/sleep")
    try:
        sib, inbox = map(int, session.stdout.readline().split())
        # Both subshells are `bash` until their exec -a lands (the inbox
        # stand-in is no symlink: a multi-call sleep may not run under that
        # name, so its comm is `sleep`; is_inbox reads argv): the cases read
        # their argv from /proc, so wait for those, not a fixed 0.2 s.
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline and not (
                "".join(g.read_argv(sib)[:1]).startswith("zzsib-bg-task-qx") and g.is_inbox(g.read_argv(inbox))):
            time.sleep(0.02)
        check("the sibling and the inbox stand-in have exec'd under their names before any case asks",
              "".join(g.read_argv(sib)[:1]).startswith("zzsib-bg-task-qx") and g.is_inbox(g.read_argv(inbox)),
              (g.read_argv(sib), g.read_argv(inbox)))
        reasons: list[str] = []

        def hook_in_session(cmd: str) -> tuple[str, str] | None:
            path = os.path.join(tmp, "payload.json")
            with open(path, "w") as fh:
                json.dump({"tool_input": {"command": cmd}}, fh)
            session.stdin.write(path + "\n")
            session.stdin.flush()
            out = []
            for line in session.stdout:
                if line.strip() == "@@END":
                    break
                out.append(line)
            if not "".join(out).strip():
                return None
            o = json.loads("".join(out))["hookSpecificOutput"]
            reasons.append(o["permissionDecisionReason"])
            return o["permissionDecision"], o["permissionDecisionReason"]

        tree_cases = [
            # (a) Only the shell the command runs in: the harness's
            # `bash -c '… eval …'` carries the pattern. Then the same, seen
            # only by procps: Python reads [[:alpha:]] as a set, so the
            # first layer misses and the stand-in shell is asked about.
            ("a pattern only the command's own shell carries", "pkill -f zzshell-only-qx", "own shell"),
            ("…the same through pgrep and the stand-in shell",
             "pkill -f 'zz[[:alpha:]]hell-qx' # zzshell-qx", "own shell"),
            # (b) A background process the session started.
            ("a sibling background task by [x]-pattern", "pgrep -f '[z]zsib-bg' | xargs kill", f"pid {sib}"),
            ("…the same through pgrep alone", "pkill -f '[z]zsib-[[:alpha:]]+-task'", f"pid {sib}"),
            # (c) An inbox watch: by pattern, by name, by explicit pid.
            ("gzcoord-inbox by pattern", "pkill -f gzcoord-inbox", "Never kill an inbox watch: it ends by itself at its next delivery or at its deadline"),
            ("gzcoord-inbox by a pattern the shell does not carry", "pkill -f '[g]zcoord-inbox'",
             "Never kill an inbox watch"),
            ("gzcoord-inbox by its pid", f"kill {inbox}", "Never kill an inbox watch"),
            ("gzcoord-inbox by its pid, with a signal", f"kill -s TERM {inbox}", "Never kill an inbox watch"),
            ("gzcoord-inbox through $(pgrep -x)", "kill $(pgrep -x gzcoord-inbox)", "Never kill an inbox watch"),
            # A literal pid of the session's own: its root, a descendant,
            # spelt with a sign or behind -- (review of #242, C1, C2).
            ("the claude process by its pid", f"kill {session.pid}", "own claude process"),
            ("a background task by its exact pid", f"kill {sib}", f"pid {sib}"),
            ("a background task by +pid", f"kill +{sib}", f"pid {sib}"),
            ("a background task by pid behind -9 --", f"kill -9 -- {sib}", f"pid {sib}"),
            # A nested shell's literal payload is a command (review of #242, C3).
            ("a watch killed inside bash -c", f"bash -c 'kill {inbox}'", "Never kill an inbox watch"),
            ("a watch killed inside sudo sh -lc", f'sudo sh -lc "kill -9 {inbox}"', "Never kill an inbox watch"),
            ("a watch killed inside eval", f"eval 'kill {inbox}'", "Never kill an inbox watch"),
            ("a watch killed two shells deep", f"""bash -c "sh -c 'kill {inbox}'" """, "Never kill an inbox watch"),
            ("a sibling by pattern inside sh -c", "sh -c \"pkill -f '[z]zsib-bg'\"", f"pid {sib}"),
            # Every number in a command holding the word kill counts, whatever
            # option order bash would read (round 2, K1).
            ("a sticky -s 0 before -s TERM", f"kill -s 0 -s TERM {inbox}", "Never kill an inbox watch"),
            ("a sticky -0 before -s TERM", f"kill -0 -s TERM {inbox}", "Never kill an inbox watch"),
            ("kill -0 of a background task (no exemption)", f"kill -0 {sib}", f"pid {sib}"),
            ("/bin/kill", f"/bin/kill {sib}", f"pid {sib}"),
            ("command kill", f"command kill {sib}", f"pid {sib}"),
            ("builtin kill", f"builtin kill -9 {sib}", f"pid {sib}"),
            ("a protected number beside the word kill, even printed", f"bash -c 'echo kill {inbox}'",
             "Never kill an inbox watch"),
            # A pid spliced from quoted or escaped pieces, which bash joins
            # (round 3, S1); and the word kill itself built that way
            # (round 3, quoted-kill).
            ("a pid spliced with ''", f"kill {str(sib)[:2]}''{str(sib)[2:]}", f"pid {sib}"),
            ("a pid spliced with \"\"", f"kill \"{str(sib)[:2]}\"{str(sib)[2:]}", f"pid {sib}"),
            ("a pid spliced with a backslash", f"kill {str(sib)[:2]}\\{str(sib)[2:]}", f"pid {sib}"),
            ("a spliced pid inside bash -c", f"bash -c \"kill {str(sib)[:2]}''{str(sib)[2:]}\"", f"pid {sib}"),
            ("k''ill", f"k''ill {sib}", f"pid {sib}"),
            ("k\"ill\"", f"k\"ill\" {sib}", f"pid {sib}"),
            ("\\kill", f"\\kill {sib}", f"pid {sib}"),
            # A backslash-newline, which bash drops (round 4).
            ("a pid split by a backslash-newline", f"kill {str(sib)[:3]}\\\n{str(sib)[3:]}", f"pid {sib}"),
            ("the word kill split by a backslash-newline", f"ki\\\nll {sib}", f"pid {sib}"),
            # Wherever the payload stands among the shell's options (round 2, K2).
            ("a watch killed inside bash -o pipefail -c", f"bash -o pipefail -c 'kill {inbox}'",
             "Never kill an inbox watch"),
            ("a watch killed inside bash -c --", f"bash -c -- 'kill {inbox}'", "Never kill an inbox watch"),
            ("a sibling by pattern inside bash -e -o pipefail -c", "bash -e -o pipefail -c \"pkill -f '[z]zsib-bg'\"",
             f"pid {sib}"),
        ]
        for label, cmd, want in tree_cases:
            d = hook_in_session(cmd)
            check(f"in a session, refused: {label}",
                  d is not None and d[0] == "deny" and want in d[1] and "\n" not in d[1], d)
        # (d) What lies outside the tree passes, by pattern or by pid; the
        # same pattern unbracketed is refused, for the shell carries it.
        for label, cmd in (("a pattern matching only an unrelated process", "pgrep -f '[z]zout-unrelated' | xargs kill"),
                           ("an unrelated process by its pid", f"kill {outside.pid}"),
                           ("an unrelated process by +pid", f"kill +{outside.pid}"),
                           ("an unrelated process by pid inside bash -c", f"bash -c 'kill {outside.pid}'"),
                           ("a nested shell that only prints a kill", f"bash -c 'echo kill {outside.pid}'"),
                           ("kill -l, which lists signals", "kill -l")):
            d = hook_in_session(cmd)
            check(f"in a session, allowed: {label}", d is None, d)
        d = hook_in_session("pkill -f zzout-unrelated")
        check("in a session, refused: the unrelated pattern unbracketed (the shell carries it)",
              d is not None and "own shell" in d[1], d)
        check("an inbox watch by pid is refused outside a session too",
              (g.decision(f"kill {inbox}", None) or ("",))[0] == "deny")
        # A watch by its pid, however it was started: after any number of
        # interpreter options (C4), under timeout, nohup or setsid, run by
        # sh, behind an option that takes a value (round 2, N1, N2).
        flags = os.path.join(tmp, "flags")
        os.makedirs(os.path.join(flags, "sh"))
        py, sh = os.path.join(flags, INBOX), os.path.join(flags, "sh", INBOX)
        with open(py, "w") as fh:
            # Ends when the test closes its end of the pipe: `timeout` forks
            # the watch off as a child, and a kill of the Popen child would leave it.
            fh.write(f"#!{sys.executable}\nimport sys\nsys.stdin.read()\n")
        os.chmod(py, 0o755)
        with open(sh, "w") as fh:
            # A builtin read, not `sleep`: killing the shell must not orphan a
            # child that outlives the suite.
            fh.write("read -r line\n:\n")
        spellings = (("python3 -I -u -B -X utf8 <path>", [sys.executable, "-I", "-u", "-B", "-X", "utf8", py, "--wait"]),
                     ("timeout 600 <path>", ["timeout", "600", py, "--until-delivery"]),
                     ("nohup <path>", ["nohup", py, "--until-delivery"]),
                     ("setsid <path>", ["setsid", py, "--until-delivery"]),
                     ("sh <path>", ["sh", sh]),
                     ("python3 --check-hash-based-pycs default <path>",
                      [sys.executable, "--check-hash-based-pycs", "default", py, "--until-delivery"]))
        watches = [(label, subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL)) for label, argv in spellings]
        try:
            time.sleep(0.5)
            for label, w in watches:
                d = g.decision(f"kill {w.pid}", None)
                check(f"an inbox watch run as {label}: refused by its pid",
                      d is not None and d[0] == "deny" and "inbox watch" in d[1], (d, g.read_argv(w.pid)))
        finally:
            for _, w in watches:
                w.kill()
                w.wait()
                w.stdin.close()
            os.unlink(py)
            os.unlink(sh)
            os.rmdir(os.path.join(flags, "sh"))
            os.rmdir(flags)
        for argv, want in ((["/usr/bin/env", "python3", "-I", "/x/gzcoord-inbox"], True),
                           (["fabric-python", "-I", "-u", "-B", "-W", "ignore", "/x/gzcoord-inbox", "--wait"], True),
                           (["python3", "--check-hash-based-pycs", "default", "/x/gzcoord-inbox"], True),
                           # The dispatcher's spelling, and the harness's shell running either (round 1 of #546, F2).
                           (["fabric-python", "-I", "/x/bin/fabric", "gzcoord", "inbox", "--until-delivery"], True),
                           (["/bin/bash", "-c", f"{g.SHELL_HEAD}fabric gzcoord inbox --until-delivery{g.SHELL_TAIL}"], True),
                           (["/bin/bash", "-c", f"{g.SHELL_HEAD}gzcoord-inbox --until-delivery{g.SHELL_TAIL}"], True),
                           # Wrappers before the dispatcher's spelling inside the harness's eval: the eval is asked
                           # from each of its words (round 1 of #546, F4; round 1 of #747).
                           (["/bin/bash", "-c",
                             f"{g.SHELL_HEAD}X=1 env command fabric gzcoord inbox --until-delivery{g.SHELL_TAIL}"], True),
                           (["/bin/bash", "-c", f"{g.SHELL_HEAD}env -i fabric gzcoord send m.txt{g.SHELL_TAIL}"], False),
                           (["fabric-python", "-I", "/x/bin/fabric", "gzcoord", "send", "m.txt"], False),
                           (["vim", "/x/notes.txt"], False),
                           (["sleep", "60"], False)):
            check(f"is_inbox {argv}: {want}", g.is_inbox(argv) is want)
        # Wrappers and assignments before the dispatcher's spelling (round 1 of #546, F4), read by the table and,
        # with the table unreadable, by the spelled name (F5): the same answer either way.
        class _Unreadable:
            def canonical(self, *a, **k):
                raise ValueError("unreadable table")
        wrapped = ((["X=1", "env", "command", "fabric", "gzcoord", "inbox"], True),
                   (["env", "-i", "fabric", "gzcoord", "inbox", "--until-delivery"], True),
                   (["command", "gzcoord-inbox"], True),
                   (["/x/bin/fabric", "gzcoord", "inbox"], True),
                   (["timeout", "600", "fabric", "gzcoord", "inbox", "--wait"], True),
                   (["env", "-i", "fabric", "gzcoord", "send", "m.txt"], False),
                   (["command", "fabric", "gzcoord"], False),
                   # The same inside the harness's eval, which was asked from its first word only, so a
                   # wrapper hid the watch from both readings (round 1 of #747, pre-existing 1).
                   (["/bin/bash", "-c", f"{g.SHELL_HEAD}X=1 env command fabric gzcoord inbox{g.SHELL_TAIL}"], True),
                   (["/bin/bash", "-c", f"{g.SHELL_HEAD}timeout 600 fabric gzcoord inbox --wait{g.SHELL_TAIL}"], True),
                   (["/bin/bash", "-c", f"{g.SHELL_HEAD}nohup gzcoord-inbox --wait{g.SHELL_TAIL}"], True),
                   (["/bin/bash", "-c", f"{g.SHELL_HEAD}env -i fabric gzcoord send m.txt{g.SHELL_TAIL}"], False))
        saved = list(g._CANONICAL)
        try:
            for table, label in ((saved, "table read"), ([_Unreadable()], "table unreadable")):
                g._CANONICAL[:] = table
                for argv, want in wrapped:
                    check(f"is_inbox ({label}) {argv}: {want}", g.is_inbox(argv) is want)
        finally:
            g._CANONICAL[:] = saved
        # A long argv is asked in linear time: the whole tail per word made 20,000 words take 5 s, the
        # hook's timeout, after which the harness lets the kill run unjudged (round 1 of #747, F1).
        # Measured: 50,000 words 0.2 s with the window, 39 s without; the bound leaves room for a loaded host.
        long_words = [str(i) for i in range(50000)]
        for label, argv in (("argv", ["sleep", "600", *long_words]),
                            ("eval", ["/bin/bash", "-c", f"{g.SHELL_HEAD}sleep 600 {' '.join(long_words)}{g.SHELL_TAIL}"])):
            # CPU time, not wall clock: a loaded host stretched this row to 2.31 s of wall time (#747 round 2).
            started = time.process_time()
            named = g.is_inbox(argv)
            took = time.process_time() - started
            check(f"fast: is_inbox on a 50,000-word {label} answers in under 3 s", not named and took < 3, took)
        # A process is named by pid and name, never by its argv, which may
        # carry a token (review of #242, C6): the sibling's sentinel is in
        # no reason, though the sibling is refused by name in several.
        check("no reason quotes a protected process's argv",
              any(f"pid {sib}" in r for r in reasons) and not any("zzSENTINEL" in r for r in reasons),
              [r for r in reasons if "zzSENTINEL" in r])
        check("the processes the hook judged are all alive",
              session.poll() is None and outside.poll() is None
              and all(os.path.exists(f"/proc/{p}") for p in (sib, inbox)))
    finally:
        outside.kill()
        outside.wait()
        try:
            session.stdin.close()
            session.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            os.killpg(session.pid, 9)
        except OSError:
            pass
        session.wait()
        for name in ("claude", INBOX, "payload.json", "run-hook.py"):
            if os.path.lexists(os.path.join(tmp, name)):
                os.unlink(os.path.join(tmp, name))
        os.rmdir(tmp)

    # session_tree on a planted /proc: claude (10) has the hook's shell (20)
    # and the hook (30), which the command outlives, and a task (40) with a
    # child (50); 60 is another session's.
    with tempfile.TemporaryDirectory() as proc:
        for pid, comm, ppid in ((10, "claude", 5), (20, "sh", 10), (30, "python3", 20), (31, "pgrep", 30),
                                (40, "bash", 10), (50, "sleep", 40), (60, "sleep", 1)):
            os.makedirs(os.path.join(proc, str(pid)))
            open(os.path.join(proc, str(pid), "stat"), "w").write(f"{pid} ({comm}) S {ppid} 0 0\n")
            open(os.path.join(proc, str(pid), "cmdline"), "wb").write(f"{comm}\0x".encode())
        tree = g.session_tree(10, proc=proc, me=30)
        check("session_tree: the descendants, without the hook, its shell and its children",
              sorted(tree) == [40, 50] and tree[50] == ("sleep", ["sleep", "x"]), tree)
    check("the shell model escapes single quotes as the harness does",
          g.shell_texts("echo 'a'")[0].endswith("eval 'echo '\"'\"'a'\"'\"'' < /dev/null && pwd -P >| /tmp/claude-cwd"))
    # The fabric's own part of the shell: the session's SessionStart env
    # files, in their order, else the fabric's lines rebuilt (review of #242).
    with tempfile.TemporaryDirectory() as cfg:
        sid = "0000-planted-session"
        envd = os.path.join(cfg, "session-env", sid)
        os.makedirs(envd)
        for n, text in ((10, "unset X  # ten\n"), (2, "export ZZ_PLANTED=/zz-planted-root\n")):
            with open(os.path.join(envd, f"sessionstart-hook-{n}.sh"), "w") as fh:
                fh.write(text)
        real_cfg = os.environ.get("CLAUDE_CONFIG_DIR")
        os.environ["CLAUDE_CONFIG_DIR"] = cfg
        try:
            check("shell_prefix: the session's env files, in numeric order",
                  g.shell_prefix(sid) == "export ZZ_PLANTED=/zz-planted-root\nunset X  # ten\n", g.shell_prefix(sid))
            d = g.decision("pkill -f '[z]z-planted-root'", CLAUDE, shell=True, session_id=sid)
            check("a pattern only the session's env file carries: the shell is refused",
                  d is not None and "own shell" in d[1], d)
            check("…and not without the env file", g.decision("pkill -f '[z]z-planted-root'", CLAUDE, shell=True,
                                                              session_id="no-such-session") is None)
            fallback = g.shell_prefix("no-such-session")
            check("shell_prefix without env files: session-seal.py's seal",
                  "unset CLAUDE_CODE_OAUTH_TOKEN" in fallback and "no secret in the session shell" in fallback, fallback)
            check("shell_prefix: a session id that is a path is not followed", g.shell_prefix("..") == fallback)
        finally:
            if real_cfg is None:
                os.environ.pop("CLAUDE_CONFIG_DIR", None)
            else:
                os.environ["CLAUDE_CONFIG_DIR"] = real_cfg
    d = g.decision("pkill -f '[s]hopt -u extglob'", CLAUDE, shell=True)
    check("a pattern only the harness's guards carry: the shell is refused", d is not None and "own shell" in d[1], d)

    # The ancestor walk, on a planted /proc: hook (30) -> bash (20) -> claude (10).
    with tempfile.TemporaryDirectory() as proc:
        for pid, comm, ppid, cmd in ((30, "python3", 20, "python3 hook"), (20, "bash", 10, "bash -c x"), (10, "claude", 5, CLAUDE)):
            os.makedirs(os.path.join(proc, str(pid)))
            open(os.path.join(proc, str(pid), "stat"), "w").write(f"{pid} ({comm}) S {ppid} 0 0\n")
            open(os.path.join(proc, str(pid), "cmdline"), "wb").write(cmd.replace(" ", "\0").encode())
        found = g.own_claude_cmdline(proc=proc, pid=30)
        check("the walk finds the nearest claude ancestor's command line", found == CLAUDE, found)
        open(os.path.join(proc, "10", "stat"), "w").write("10 (node) S 5 0 0\n")
        check("…and none when no ancestor is claude", g.own_claude_cmdline(proc=proc, pid=30) is None)
    # 2.1.322's bg-pty-host layout (j836): hook -> bash -> session (comm its version) -> bg-pty-host -> daemon. The
    # guard's command line is the session's, never that of a comm-`claude` harness process above it.
    with tempfile.TemporaryDirectory() as proc:
        for pid, comm, ppid, cmd in ((30, "python3", 20, "python3 hook"), (20, "bash", 15, "bash -c x"),
                                     (15, "2.1.322", 12, "2.1.322 --session-id s"), (12, "claude", 10, "claude bg-pty-host"),
                                     (10, "claude", 5, "claude daemon run")):
            os.makedirs(os.path.join(proc, str(pid)))
            open(os.path.join(proc, str(pid), "stat"), "w").write(f"{pid} ({comm}) S {ppid} 0 0\n")
            open(os.path.join(proc, str(pid), "cmdline"), "wb").write(cmd.replace(" ", "\0").encode())
        # bg-pty-host's title is one string in argv[0], as measured (operator/docs/live-checks/2026-12-06-bg-pty-host-process-tree.md).
        open(os.path.join(proc, "12", "cmdline"), "wb").write(b"claude bg-pty-host\0")
        found = g.own_claude(proc=proc, pid=30)
        check("bg-pty-host layout: the session is found, not the daemon", found == (15, "2.1.322 --session-id s"), found)
        # The harness above the session ends it too (review of #612, P1): bg-pty-host and the daemon are guarded.
        tree = g.guarded_tree(15, proc=proc, me=30)
        check("guarded_tree: bg-pty-host and the daemon beside the descendants", sorted(tree) == [10, 12], tree)
        for cmd in ("kill 12", "kill -TERM 10", "pkill -f '[b]g-pty-host'", "pkill -f '[c]laude daemon'"):
            d = g.decision(cmd, "2.1.322 --session-id s", pid=15, tree=tree, shell=False, comm="2.1.322")
            check(f"bg-pty-host layout: a kill of the harness above the session denies: {cmd}",
                  d is not None and d[0] == "deny", d)
        open(os.path.join(proc, "10", "cmdline"), "wb").write(b"claude\0run")
        # No daemon above it (review 6207925488 of #795, j1294): bg-pty-host still ends the session, so it stays
        # guarded; the comm-`claude` process past it is no helper and is not.
        check("…and with no daemon above it, bg-pty-host alone is guarded",
              sorted(g.harness_ancestors(15, proc=proc)) == [12], g.harness_ancestors(15, proc=proc))
        open(os.path.join(proc, "15", "stat"), "w").write("15 (claude) S 13 0 0\n")
        os.makedirs(os.path.join(proc, "13"))
        open(os.path.join(proc, "13", "stat"), "w").write("13 (bash) S 12 0 0\n")
        open(os.path.join(proc, "13", "cmdline"), "wb").write(b"bash\0")
        check("…and a process above the session that is no helper ends the run: nothing above it is guarded",
              g.harness_ancestors(15, proc=proc) == {}, g.harness_ancestors(15, proc=proc))
        # bg-spare is the other helper title. No measured tree puts one above a session (a claimed spare is the session
        # itself, under its bg-pty-host): this fixture is synthetic, and holds the title's entry in the helper rule.
        open(os.path.join(proc, "13", "stat"), "w").write("13 (2.1.322) S 12 0 0\n")
        open(os.path.join(proc, "13", "cmdline"), "wb").write(b"claude bg-spare\0--bg-spare\0/nonexistent/x.claim.sock\0")
        check("…and a bg-spare in the helper run, no daemon above it, is guarded with bg-pty-host",
              sorted(g.harness_ancestors(15, proc=proc)) == [12, 13], g.harness_ancestors(15, proc=proc))
    # The tree `claude --bg` makes, as measured (operator/docs/live-checks/2026-12-06-bg-pty-host-process-tree.md): every
    # harness process has the version comm, bg-pty-host's argv[0] is the one string `claude bg-pty-host`, and the
    # daemon sits under `systemd --user`. A stop on a comm-`claude` daemon walked past it to pid 1 (j888).
    V = "/home/u/.local/share/claude/versions/2.1.322"
    with tempfile.TemporaryDirectory() as proc:
        for pid, comm, ppid, argv in ((30, "python3", 20, ["python3", "hook"]), (20, "bash", 15, ["bash", "-c", "x"]),
                                      (15, "2.1.322", 12, [V, "--session-id", "s"]),
                                      (12, "2.1.322", 10, ["claude bg-pty-host", "--bg-pty-host", "/tmp/p.sock", "200",
                                                           "50", "--", V, "--session-id", "s"]),
                                      (10, "2.1.322", 9, [V, "daemon", "run", "--origin", "transient"]),
                                      (9, "systemd", 1, ["/usr/lib/systemd/systemd", "--user"])):
            os.makedirs(os.path.join(proc, str(pid)))
            open(os.path.join(proc, str(pid), "stat"), "w").write(f"{pid} ({comm}) S {ppid} 0 0\n")
            open(os.path.join(proc, str(pid), "cmdline"), "wb").write("\0".join(argv).encode() + b"\0")
        found = g.own_claude(proc=proc, pid=30)
        check("claude --bg layout: the session is found", found[0] == 15, found)
        tree = g.guarded_tree(15, proc=proc, me=30)
        check("claude --bg layout: bg-pty-host and a version-comm daemon are guarded", sorted(tree) == [10, 12], tree)
        for cmd in ("kill 12", "kill -TERM 10"):
            d = g.decision(cmd, f"{V} --session-id s", pid=15, tree=tree, shell=False, comm="2.1.322")
            check(f"claude --bg layout: a kill of the harness above the session denies: {cmd}",
                  d is not None and d[0] == "deny", d)
        # The daemon stopped (the live check's "The signals" step 2): the session and its bg-pty-host live on under
        # `systemd --user`. A SIGTERM to bg-pty-host still ends the session, and nothing resumes it now (j1294).
        shutil.rmtree(os.path.join(proc, "10"))
        open(os.path.join(proc, "12", "stat"), "w").write("12 (2.1.322) S 9 0 0\n")
        tree = g.guarded_tree(15, proc=proc, me=30)
        check("claude --bg layout, daemon gone: bg-pty-host under systemd --user is guarded", sorted(tree) == [12], tree)
        for cmd in ("kill 12", "kill -TERM 12", "pkill -f '[b]g-pty-host'"):
            d = g.decision(cmd, f"{V} --session-id s", pid=15, tree=tree, shell=False, comm="2.1.322")
            check(f"claude --bg layout, daemon gone: a kill of bg-pty-host denies: {cmd}", d is not None and d[0] == "deny", d)
    # The session's own comm (a version under 2.1.322) is judged as a name too, so layer 1 refuses a kill by it
    # without the pgrep ground truth (review of #612, pre-existing A).
    VCMD = "2.1.322 --session-id s --model x"
    for cmd in ("pkill 2.1.322", "killall 2.1.322", "pkill -x 2.1.322"):
        check(f"version comm refused by name: {cmd}", g.verdict(cmd, VCMD, "2.1.322") is not None, g.kill_patterns(cmd))
    check("…and `pkill claude` still refused beside it", g.verdict("pkill claude", VCMD, "2.1.322") is not None)
    check("…an unread comm ('?') adds no name", g.verdict("pkill '?'", VCMD, "?") is None)
    r = subprocess.run([sys.executable, HOOK], input=json.dumps({"tool_input": {"command": "git status"}}),
                       capture_output=True, text=True)
    check("the hook: a harmless command prints nothing and exits 0", r.returncode == 0 and not r.stdout.strip(), r.stdout)
    r = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True)
    check("the hook: unreadable input is passed, never blocked", r.returncode == 0 and not r.stdout.strip(), r.stdout)
    print(f"\n{'FAILED' if fails else 'all passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
