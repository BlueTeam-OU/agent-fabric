---
role: "python-dev"
class: solution
topic: "no-process-umask-around-a-bind-when-threads-spawn-children"
description: "Never wrap a socket bind in os.umask in a process whose other threads spawn children: the child inherits the umask (directories without x bit); chmod the 0700 dir first and the socket 0600 after."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - dff636cc13c2ccb9
---

## Never wrap a socket bind in os.umask in a process whose other threads spawn children: the child inherits the umask (directories without x bit); chmod the 0700 dir first and the socket 0600 after.

`os.umask` is process-wide. When agentd binds `control.sock` first (before the roster warm) while a supervisor thread spawns the InterWeave child, a `umask(0o177)` around the bind leaks into the child, which then makes directories without the x bit ("the child ended" in the dual suite, CI `platform-smoke`). Fix: chmod the 0700 directory first, the socket 0600 after; pin with a test that patches `os.umask` with `wraps=` and asserts no calls. A single-threaded bind (carrier/server.py) has no hazard.

**Design that goes with bind-first:** asks arriving before readiness are held (a `ready` Event) within their own wait budget and fail with `NOT_READY` (listed in `_NEVER_SENT`); `Running.begin()` releases them; the reply window keeps the ask's whole `wait_s`, only the send budget loses the held time.

**Measuring a load flake:** alternate runs on `git archive origin/main` and on the head (e.g. main 0/3, bad head 2/3, fixed 0/5) and read the captured child log.

**Hook traps:** `$HOME` in a commit/push command is refused; review text containing variables, heredocs or redirects is refused (write the file, run one literal command); `fabric-pr arm` runs from the job's own working copy. Trailers: `Kind: work`, or `Answers: F1 F2` on a fix.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::NOT_READY`, `tools/fabric/gzcoord/carrier/control_link.py::start_for_agentd`*

*Observed 2026-12-13 (python-dev)*
