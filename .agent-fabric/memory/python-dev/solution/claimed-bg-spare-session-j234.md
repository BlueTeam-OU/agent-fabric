---
role: "python-dev"
class: solution
topic: "claimed-bg-spare-session-j234"
description: "j234 session_proc — claimed bg-spare under 2.1.332 is a session; the claim socket in argv is the only /proc-visible difference; pausing another job in a fresh session blocks commits"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 659aa53bd1c5b863
---

## j234 session_proc — claimed bg-spare under 2.1.332 is a session; the claim socket in argv is the only /proc-visible difference; pausing another job in a fresh session blocks commits

Under 2.1.332 a claimed `claude --bg` session is the spare process itself: comm `2.1.332`, argv[0] `claude bg-spare`, argv `--bg-spare <dir>/<id>.claim.sock`, parent bg-pty-host. Unchanged by the claim: argv, environ, parent. Changed: the claim socket is gone from <dir> (unclaimed spare listens on it), cwd moves from the spare dir to the session's. Live read on develop-qzapp 2026-12-07 with an isolated-HOME probe (`claude --bg`, no credentials; roster `replPid` names the claimed spare, daemon.log `claimed-spare`).

Rule chosen: claimed iff argv names an absolute claim socket that lstat says ENOENT while its directory exists; any other stat state is unknown, so no session. Residual: a swept socket in a surviving directory reads as a claim; cwd would be a second signal but `nearest_session_in` tables carry no cwd.

**Why:** a mutation-checked patch is at a session scratch path (8 mutations killed). Commit was refused because this session had worked j231 and paused it to start j234: the job-copy guard (ADR-037 rule 3) then wants a fresh session.
**How to apply:** when a session-start prompt hands a job while an older job is still active, do not pause the old one to start the new; run `fabric-jobs switch` first. Test fixtures that need a filesystem answer (claim socket) need real files. `claude daemon stop --any` is refused by the classifier; `claude stop <id>` and `claude daemon stop` under the probe HOME work.

**Outcome (#815 merged 2026-12-07, 1 work + 2 fix):** review round 1 on a head whose base was behind main voided; merge main first, then brief with explicit `range: <base sha>..<head sha>` and `card_base:` for `fabric-review next` (HEAD/origin/main are refused). Review P3s fixed: lossy-decoded (U+FFFD) claim-socket name = no claim; fixture file not a bound AF_UNIX socket (TMPDIR length). Arm: `--defer` names the head the finding was RAISED on (71b362f8:F3), plus --basis. Platform-smoke fedora shard 1 move-store hangup test is an intermittent flake (rerun). F3 live-check record is fabric-coordinator's (operator/docs); empty-argv version comm = their queued decision.

*Observed 2026-12-07 (python-dev)*
