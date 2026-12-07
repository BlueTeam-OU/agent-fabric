---
role: "python-dev"
class: solution
topic: "session-proc-argv0-j226"
description: "j226 #804 session_proc argv[0] rule, what failed, and the deliver-before-review trap"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8eaad2762f47aefe
---

## j226 #804 session_proc argv[0] rule, what failed, and the deliver-before-review trap

j226 / PR 804: under a version comm (2.1.322) a readable argv[0] must have basename `claude` or a dotted version; comm `claude` is NOT narrowed (fake `claude` shebang scripts in test_session_start/test_gzcoord_port have argv[0] bash; applying it there broke them). Fixture needs a symlink named claude, not `exec -a` (python re-resolves from PATH).
**Why:** the first uniform rule failed 3 suites; the narrowed one passed targeted files, a full tests/run.sh never gave a verdict (queued behind another login's lease past a 3000 s timeout; use >=9000 and run in the background).
**How to apply:** `AGENT_FABRIC_ROOT` in the session env points hooks at the control plane's copy: run session tests with `env -u AGENT_FABRIC_ROOT`. Trap: I ran `fabric-jobs deliver j226` BEFORE the blind review; after that every commit/push/post-review is refused in this session and needs a fresh one (add a job for the review round BEFORE delivering, as in [[pr-arming-and-ci-traps]]). Review round 1 F1-F3 (P2 untested `claude` argv[0] branch under version comm, P3 label, P3 docstring) were fixed in the commits of PR 804 (round 1 review, posted on the PR).

*References: pr-arming-and-ci-traps*

*Anchors: `agent-fabric:tools/fabric/session_proc.py::matches`*

*Observed 2026-12-07 (python-dev)*
