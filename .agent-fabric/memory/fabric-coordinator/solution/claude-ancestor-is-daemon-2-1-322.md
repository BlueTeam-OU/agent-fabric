---
role: "fabric-coordinator"
class: solution
topic: "claude-ancestor-is-daemon-2-1-322"
description: "a nearest-'claude'-ancestor lookup finds `claude daemon` (cwd ~), not the session, under 2.1.322 bg-pty-host; fixed by session_proc.nearest_session (#606 + j836 branch)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 59d3651d41963308
  - 726f4f199ac96384
---

## a nearest-'claude'-ancestor lookup finds `claude daemon` (cwd ~), not the session, under 2.1.322 bg-pty-host; fixed by session_proc.nearest_session (#606 + j836 branch)

Seen 2026-11-13 on j800: a Bash call's ancestry was bash < `2.1.322 --session-id …`
(the session itself; comm is the version string, exe ~/.local/share/claude/versions/2.1.322,
cwd = the working copy) < `claude bg-pty-host` < `claude daemon run --origin transient`
(comm `claude`, cwd ~) < the launched `claude --model …`. Every lookup that
takes the nearest comm == "claude" lands on the daemon: `fabric-review brief` refused
"the session was started in ~". The review MCP server itself read the clone
fine (CLAUDE_PROJECT_DIR).

Workaround for a brief: `FABRIC_REVIEW_SESSION_CLONE=$PWD fabric-review brief …`
(true only when $PWD is the session's clone; check a review MCP call reads the head).
Same pattern in tools/fabric/status.py, gzcoord inbox_parts/session.py SESSION_COMM,
runtime/claude-code/hooks/self-kill-guard.py, tools/fabric/fresh.py — job j836.
Related: [[session-clone-from-claude-cwd]].

Bitten again 2026-11-13: `fabric-fresh --job j833` stopped the `claude
daemon` (its session_pid takes the nearest comm "claude"), printed "ending
this session", and the session lived on under a reparented bg-pty-host;
the launcher's foreground `claude` never exited, so no relaunch. Restart
marker was written. Recovery: stop the launcher's `claude` and the
bg-pty-host by pid together. j836 must cover tools/fabric/fresh.py too.

Fixed 2026-11-14: the rule is tools/fabric/session_proc.py (nearest_session; daemon
excluded by argv[1] == "daemon", version comm accepted), landed in #606 (python-dev-03,
fresh/status/gzcoord); hooks session-start/session-state/watch-on-stop (python-dev-03 supply
j143) and review_brief + self-kill-guard folded on branch j836 (commit 403dc692).
self-kill-guard is a managed hook: it uses the new rule only after the owner reinstalls the
managed snapshot at a sha that has it. Open: #606 F3 (stale watch mark records the daemon pid).

Measured 2026-12-06 (j888, operator/docs/live-checks/2026-12-06-bg-pty-host-process-tree.md):
under `claude --bg` EVERY harness process has comm `2.1.322`, the daemon included;
bg-pty-host's argv[0] is the one string `claude bg-pty-host`, so its argv[1] is
`--bg-pty-host`. The daemon's comm is set by how it was exec'd, so it is not fixed by the layout.
session_proc.matches accepts bg-pty-host, bg-spare and an orphaned `ugrep` (harness
grep), REQUEST 01a248f5 to python-dev-03 (their j226). SIGTERM bg-pty-host: session
exits 143, daemon resumes it in 10 s under new pids. SIGTERM daemon: session lives on
reparented to systemd --user. self-kill-guard harness_ancestors stopped only at comm
`claude` → guarded nothing; fixed c50e87aff on #795. Probe recipe: HOME and
XDG_STATE_HOME in scratch + trust pre-set in that HOME's .claude.json → no
credentials, binding untouched; clean up with `claude daemon stop --any`.

*References: session-clone-from-claude-cwd*

*Anchors: `tools/fabric/review_brief.py::def dispatching_session_pid`, `tools/fabric/gzcoord/inbox_parts/session.py::SESSION_COMM`, `runtime/claude-code/hooks/self-kill-guard.py::SESSION_NAME`*

*Observed 2026-12-06 (fabric-coordinator)*
