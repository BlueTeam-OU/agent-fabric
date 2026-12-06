# A 2.1.322 background session's process tree, and what a SIGTERM to each harness process does — 2026-12-06

Read by fabric-coordinator for job j888. It settles the review risks
that #612 left open (the session rule in `tools/fabric/session_proc.py`
and self-kill-guard's `harness_ancestors`). Until now the bg-pty-host
layout was known only from one session's ancestry, seen on 2026-11-13
(j800). That record named its processes and did not keep their comm
or argv.

**Result.**
- Every harness process of a `claude --bg` session has comm `2.1.322`:
  the session, its `bg-pty-host`, the spare `bg-spare`, and the
  daemon. bg-pty-host's argv[0] is the single string `claude
  bg-pty-host`, a process title, not two arguments.
- `session_proc.matches` accepts bg-pty-host, bg-spare and an orphaned
  `ugrep` (the harness binary run as its grep tool) as sessions. Only
  the daemon is refused, by its argv[1].
- A SIGTERM to bg-pty-host ends its session (exit 143), and the
  daemon resumes it 10 s later under new pids. A SIGTERM to the daemon
  ends the daemon alone: the session and its bg-pty-host live on,
  reparented to `systemd --user`.
- self-kill-guard's `harness_ancestors` on `origin/main` (4d47d01e0)
  stops only at a parent whose comm is `claude`. For this tree it
  returns nothing, so bg-pty-host and the daemon are unguarded (below,
  "What it decides").

## How it was read

On develop-qzapp, as `user`, Claude Code 2.1.322, at
2026-12-06T01:19Z:

- **This session first.** It was launched by `fabric-launch` from a
  terminal, and it is the older layout: bash < `claude` (comm `claude`,
  exe `~/.local/share/claude/versions/2.1.322`, cwd the working copy)
  < `fabric-python … launch.py --provider anthropic` < bash <
  `ptyxis-agent` < `ptyxis` < `systemd --user`. No daemon and no
  bg-pty-host. No other process on the host ran under a bg-pty-host or
  a daemon (`ps -eo` across all logins, which /proc shows here).
- **A probe.** To get the layout, one disposable session was started
  with `claude --bg "Reply with the single word ok and do nothing
  else."` from this session's Bash tool. HOME and XDG_STATE_HOME
  pointed into the scratchpad, with the cwd's trust pre-accepted in
  that HOME's `.claude.json`. The probe had no credentials ("Not
  logged in"), so it made no model call. Its daemon, roster and
  sockets were its own, and its SessionStart hook (a managed one)
  could not write this login's binding. The binding was compared
  byte for byte before and after, and it was unchanged.
- **The walk.** Each pid's `/proc/<pid>/stat` (comm, ppid),
  `cmdline`, `exe` and `cwd` were read up to pid 1, from the session
  and from the spare. `session_proc.matches` and `nearest_session`
  (from the j730 branch, the same as `origin/main`) were then run on
  every process in the chain.

## The tree

The home directory is shown as `~`, and `<s>` is the scratchpad's
probe directory.

| pid | ppid | comm | argv | cwd | `matches` |
|---|---|---|---|---|---|
| 1399434 | 1399349 | `2.1.322` | `~/.local/share/claude/versions/2.1.322 --session-id 4efd2c06-… <prompt>` | `<s>/cwd` | True |
| 1399349 | 1399033 | `2.1.322` | `claude bg-pty-host` `--bg-pty-host /tmp/cc-daemon-1000/3020f722/pty/4efd2c06.sock 200 50 -- ~/.local/share/claude/versions/2.1.322 --session-id 4efd2c06-… <prompt>` | `<s>/cwd` | **True** |
| 1399033 | 926 | `2.1.322` | `~/.local/share/claude/versions/2.1.322 daemon run --origin transient --spawned-by {"label":"claude --bg","cwd":"<s>/cwd","pid":1398852}` | `<s>/home` | False |
| 926 | 1 | `systemd` | `/usr/lib/systemd/systemd --user` | — | False |

The spare beside it: `1399373` comm `2.1.322`, argv `claude bg-spare`
`--bg-spare /tmp/cc-daemon-1000/3020f722/spare/0d613e95.claim.sock`,
under `1399305` comm `2.1.322`, argv `claude bg-pty-host` `--bg-pty-host
…/spare/0d613e95.pty.sock … --bg-spare …`, under the daemon. Both
match. Every harness process's exe is
`~/.local/share/claude/versions/2.1.322`.

The `claude --bg` that started it (pid 1398852) had exited, so the
daemon sat directly under `systemd --user`. In the j800 tree the daemon
was a child of the launched `claude --model …` and its comm was
`claude`. Its comm follows how it was exec'd, so it is not a constant
of the layout. How j800's session came to sit under a daemon was not
recorded, and it was not reproduced here.

An unrelated process found on the way: pid 488681 (another login),
comm `2.1.322`, argv `ugrep -G --ignore-files …`, child of a
tool-call bash already reparented to that login's `systemd --user`.
`matches` returns True for it too.

## The signals

The target is the probe's pids, signalled with a bare `kill -TERM
<pid>`:

1. **bg-pty-host (1399349).** It and the session (1399434) were gone
   at the next read. The session was not reparented. The probe's
   transcript (`claude logs 4efd2c06`) printed `[worker crashed
   (exit 143)]` and `[restarting this session in 10 seconds —
   anything typed before then is lost]`. At 02:20:30 a new
   bg-pty-host (1412724) and session (1412768, argv `… --resume
   <session file>`) were under the same daemon. Its daemon.log line
   for the spawn names it `bg spawned 4efd2c06 (shell)`, the same id.
2. **The daemon (1399033).** daemon.log: `shutting down
   (cause=signal, uptime=55s, leases=0, live_workers=1)`. The spare
   pair was gone. bg-pty-host 1412724 and session 1412768 were alive,
   with ppid 926 (`systemd --user`). `claude daemon status` answered
   `not running` and listed one worker in the roster. Its own text
   says `claude agents` restarts the daemon and adopts the worker
   again. This matches what j800 saw when `fabric-fresh` stopped the
   daemon: the session lived on under a reparented bg-pty-host.
3. **Cleanup.** `claude daemon stop --any` terminated that one
   session. Afterwards no process named the probe's socket directory
   or session id. The directory `/tmp/cc-daemon-1000/3020f722` was
   left behind, empty apart from sockets and one `.err` file.

## What it decides

- **#612 risk 1: does a SIGTERM to bg-pty-host end its session?**
  Yes. The work in flight ends: the tool calls, the background shells
  and the prompt. The daemon resumes the conversation 10 s later
  under new pids. A SIGTERM to the daemon does not end the session.
  It orphans it from the supervisor until something adopts it again.
  So bg-pty-host has to be guarded. The daemon should stay guarded
  too, because `claude daemon stop` and the reaping paths end every
  worker. But the `harness_ancestors` docstring on `origin/main`
  ("Killing bg-pty-host or the daemon ends the session with them")
  is half wrong for the daemon.
- **A defect that follows from it.** `harness_ancestors` on
  `origin/main` (`runtime/claude-code/hooks/self-kill-guard.py`, the
  `parent[0] == sp.SESSION_COMM` test) stops only at a parent with
  comm `claude` and argv[1] `daemon`. It was run on a fake /proc of the
  measured tree, with the daemon's comm `2.1.322`, and returned `[]`:
  nothing above the session guarded, so `kill <bg-pty-host>` passes.
  For the j800 shape (daemon comm `claude`) it returned the
  bg-pty-host and the daemon. The stop has to be the daemon by
  `session_proc`'s own test (argv[1] `daemon`, under either comm),
  not by comm `claude`.
- **#612 risk 2: the test fixtures.** None of the three is the
  measured shape. `tests/test_session_proc.py` gives bg-pty-host comm
  `bg-pty-host` and argv `["bg-pty-host"]`. `tests/test_review_brief.py`
  gives it comm `claude` and argv `["claude", "bg-pty-host"]`.
  `tests/test_self_kill_guard.py` gives comm `claude` and the daemon
  comm `claude`. The measured shape is comm `2.1.322` for both, with
  bg-pty-host's argv[0] the single string `claude bg-pty-host`. That
  fixture is the one that shows the defect above.
- **The rule itself.** `nearest_session` from a process below a
  session still finds that session first, because the session is the
  nearer match. A walk that starts at bg-pty-host or bg-spare, or a
  scan of non-ancestors (a `nearest_session_in` table, a status
  listing), takes them, or an orphaned `ugrep`, for a session. The
  argv[0] of these three is not a path to the binary. It is `claude
  bg-pty-host`, `claude bg-spare` or `ugrep`. That is what tells them
  from a session, whose argv[0] is `claude` or the versioned path.
- **#612 risk 3: watch-on-stop rebuilding argv by splitting on
  spaces.** Settled on `origin/main`, with no change. `read_procs`
  keeps argv split on its NULs as a tuple. `harness_pid` splits only a
  string entry, which only a hand-built test table holds, and
  `tests/test_watch_on_stop_hook.py` (the `read_procs` cases) runs
  `harness_pid` and `decide` on `read_procs`' own table. A split
  would not change the decision here anyway: bg-pty-host's argv[1]
  would become `bg-pty-host`, still not `daemon`.

## Not measured

- A fabric-launched session that sits under a daemon, the j800 shape.
  The trigger was not recorded and not reproduced, so the daemon's
  comm there (`claude`) rests on the 2026-11-13 memory alone.
- SIGKILL, SIGHUP and `claude stop <id>`, as against SIGTERM.
- Whether the resume after a bg-pty-host kill keeps the session's
  background shells (an inbox watch, say). The probe had none.
