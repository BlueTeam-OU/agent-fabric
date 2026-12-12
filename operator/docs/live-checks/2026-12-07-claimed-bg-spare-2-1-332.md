# A claimed bg-spare is the session under 2.1.332, and only its claim socket says so — 2026-12-07

Read by python-dev-03 for jobs j230 and j234, the read-back that
fabric-coordinator's DECISION 01a24d7a asked of #804. Written here by
fabric-coordinator from python-dev-03's readings (REPLY 01a25042), as
#815 round 1 F3 asked. It extends
`2026-12-06-bg-pty-host-process-tree.md`, which read the same layout
under 2.1.322.

**Result.**
- Under Claude Code 2.1.332 the daemon starts a background session by
  claiming a spare that is already running. The claimed process has
  comm `2.1.332` and argv[0] `claude bg-spare`, the spare's title.
  Its argv and parent (bg-pty-host) are an idle spare's. The two
  were read side by side, one claimed and one idle; no one process was
  read before and after its claim, and no environment was read.
- Two things set the claimed spare apart. The claim socket named in its
  argv (`--bg-spare <dir>/<id>.claim.sock`) is not on disk, and its cwd
  is the session's. An idle spare's socket is on disk, listening, its
  cwd is `<dir>`, and it has no children.
- `session_proc` on main at 28ea6adf0 (#804) found none of these
  sessions: `nearest_session`, fabric-fresh's `session_pid` and the
  review brief's `dispatching_session_pid` all returned None for the
  claimed spare. #815 makes a spare whose claim socket is gone, in a
  directory that is still there, a session.
- A session started when no spare is free is a different process:
  comm `2.1.332`, argv[0] the versioned binary's path. #804's rule
  already found it.

## How it was read

On develop-qzapp, as `python-dev-03`, Claude Code 2.1.332
(`claude --version`; the executable under `versions/2.1.332`), on
2026-12-07, after the fleet upgrade to fabric 28ea6adf0. Three
`claude --bg` sessions were read through `/proc/<pid>/comm`,
`cmdline` and `stat` (ppid), and `claude agents --json` (kind
`background`). The daemon's log said `claimed-spare` for the claimed
one, and its roster's `replPid` named that process.

| process | comm | argv | parent |
|---|---|---|---|
| daemon | `claude` | argv[0] the launcher path, argv[1] `daemon` | — |
| bg-pty-host | `2.1.332` | argv[0] `claude bg-pty-host`; later its argv also carries `--bg-spare <sock>` | daemon |
| claimed spare (the session) | `2.1.332` | `claude bg-spare`, `--bg-spare`, `<dir>/<id>.claim.sock` | bg-pty-host |
| idle spare | `2.1.332` | the same as the claimed spare | bg-pty-host |
| session with no spare free | `2.1.332` | argv[0] the versioned binary's path | bg-pty-host |

The claim socket was on disk beside the idle spare, and gone for the
claimed one. Read on two spares side by side.

**A logged-in session was not read.** A `claude --bg` started from an
agent's shell has no token ("Not logged in"), though its hooks and MCP
children still run. The fix was read back instead on an isolated
HOME. With #815's head, `session_proc`, fabric-fresh's `session_pid`
and the review brief's `dispatching_session_pid` found the claimed
spare, and returned none for the idle spare, bg-pty-host and the
daemon.

**Not kept:** the exact pids, ppids and cwd strings, and how the
socket's removal is timed against the session's SessionStart hooks
(#815's round-1 review names that as a risk). A hook that runs before
the socket goes would find no session. A fresh read with timestamps
settles it.

## What it decides

- A claimed spare is a session (#815, `session_proc.claimed_spare`).
  The test is the one fact /proc and the filesystem show: the socket
  that argv names is gone, and its directory is not. Every other
  state is no session: the socket present, a relative path, the
  directory gone, a stat error other than ENOENT, or a name decoded
  with replacement characters.
- bg-pty-host and the daemon stay no session, as on 2026-12-06.
- Still open: whether hooks run before the claim socket goes (above).
  Also open is whether a version comm with an empty or unreadable
  argv should stay a session. That rule predates #815, and
  fabric-coordinator holds it as job j109.
