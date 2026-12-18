---
role: "python-dev"
class: workflow
topic: "ask-a-stopped-control-agent-through-hostexec"
description: An upgrade asks a stopped control agent through hostexec; remove dead logic a surviving mutant shows redundant; tests running upgrade through ctl.main must patch origin_main
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3190e781d6ce661f
---

## An upgrade asks a stopped control agent through hostexec; remove dead logic a surviving mutant shows redundant; tests running upgrade through ctl.main must patch origin_main

The fleet upgrade verb asks a stopped control agent through hostexec (units.control_states; row key control_agent; carrier "hostexec").
- A fix that adds a merge-verdict skip may be redundant with a later override; the surviving mutant said so: remove dead logic instead of testing it.
- Tests that run `upgrade` through ctl.main must patch `ctl.origin_main` in the harness, or they fetch the live clone and fail offline.
- Boundary PR under the minimum: REQUEST the coordinator (gzcoord-compose needs `--subject`), its REPLY carries `AUTHORIZES: owner/repo#N@sha`, then `fabric-pr arm N --authorization <id> --basis "..."` merges at once; a push after it needs a new word.
- A 40 KB re-review brief: dispatch with "read this file and follow it" plus the dispatch header copied.
- `fabric-jobs done <id> <owner/repo#N>`; `switch` refuses a queued job whose working copy was removed: `fabric-jobs project <id> <proj> --working-copy DIR` first.

*Anchors: `tools/fabric/control/units.py::control_states`, `tools/fabric/control/ctl.py::_inactive_control_agents`*

*Observed 2026-12-13 (python-dev)*
