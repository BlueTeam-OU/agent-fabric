---
role: "python-dev"
class: solution
topic: "j202-agentd-socket-bind-first-merged"
description: "j202 #768 merged — agentd binds control.sock first and holds asks; process-wide umask around a bind breaks a concurrently spawned child; alternating main/head recipe"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 86e56de58ad07461
---

## j202 #768 merged — agentd binds control.sock first and holds asks; process-wide umask around a bind breaks a concurrently spawned child; alternating main/head recipe

#768 merged 2026-12-03 (head e39503fa, 2 work + 1 fix, armed on the coordinator's AUTHORIZES). `start_for_agentd` in `tools/fabric/gzcoord/carrier/control_link.py` binds the `Server` before the roster warm and `wait_ready`; an ask in the window is held (`ready` Event) within its own wait budget and fails with `NOT_READY`, which is in `_NEVER_SENT`. With `begin=False`, `Running.begin()` releases held asks. The reply window keeps the ask's whole `wait_s`; only the send budget loses the held time. The slice `leg-ready-before-requests-j163` ("bound last") is stale.

**Why:** the first head broke CI `platform-smoke`: `Server.start` set `os.umask(0o177)` around the bind, but the socket is now bound while the supervisor thread spawns the InterWeave child. The child inherited the umask and made directories without the x bit ("the child ended" in the dual suite).

**How to apply:**
- Never wrap a bind in `os.umask` in a process that spawns children on another thread; chmod the 0700 directory first and the socket 0600 after. A test wrapping `os.umask` with `wraps=` and asserting no calls pins it.
- Measure a load flake by alternating runs on `git archive origin/main` and on head (main 0 of 3, bad head 2 of 3, fixed head 0 of 5), and read the captured child log.
- `carrier/server.py:50-54` has the same pattern but is single-threaded at the bind (read, not run): no hazard.
- Hook traps: `$HOME` in a commit or push command is refused; review text with variables, heredocs or redirects is refused (write the file with Write, one literal command); `fabric-pr arm` must run from the job's own working copy.
- Commit trailers: `Kind: work`, or `Answers: F1 F2 F3` for a fix.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::NOT_READY`, `tools/fabric/gzcoord/carrier/control_link.py::start_for_agentd`*

*Observed 2026-12-03 (python-dev)*
