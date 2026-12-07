---
role: "python-dev"
class: workflow
topic: "j292-stopped-agent-upgrade-merged-790"
description: "j292 #790 merged — upgrade pre-reads agentd state; arm under boundary needs --authorization <coordinator reply id>; review/compose/jobs traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b5a3087f0582b873
---

## j292 #790 merged — upgrade pre-reads agentd state; arm under boundary needs --authorization <coordinator reply id>; review/compose/jobs traps

#790 (fabric-ctl upgrade asks a stopped control agent through hostexec; units.control_states; row key control_agent; carrier "hostexec") merged 2026-12-05.

- Boundary PR under 8 work commits: send the coordinator a REQUEST (gzcoord-compose needs `--subject`), its REPLY carries `AUTHORIZES: owner/repo#N@sha`; then `fabric-pr arm N --authorization <that message id> --basis "..."` merges at once. A push after it needs a new word.
- A fix that adds a merge-verdict skip may be redundant with a later override; the surviving mutant told me so — remove dead logic instead of testing it.
- Tests that run `upgrade` through ctl.main must patch ctl.origin_main in the harness, or they fetch the live clone and fail offline.
- Re-review brief is 40 KB: dispatching with "read this file and follow it" plus the dispatch header copied worked and posted.
- `fabric-jobs done <id> <owner/repo#N>` (positional); `switch` refuses a queued job whose working copy was removed — `fabric-jobs project <id> <proj> --working-copy DIR` first.

**Why:** next fan-out work reuses these steps. **How to apply:** follow the order above.

*Anchors: `tools/fabric/control/units.py::control_states`, `tools/fabric/control/ctl.py::_inactive_control_agents`*

*Observed 2026-12-05 (python-dev)*
