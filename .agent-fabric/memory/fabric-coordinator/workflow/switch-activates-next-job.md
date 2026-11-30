---
role: "fabric-coordinator"
class: workflow
topic: "switch-activates-next-job"
description: "fabric-jobs switch makes the job it picks active at once; to run a different job next, raise that job's priority BEFORE switching, or you must pause the picked one (and switch then asks for a memory)"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2288ee14e2c6ff1b
---

## fabric-jobs switch makes the job it picks active at once; to run a different job next, raise that job's priority BEFORE switching, or you must pause the picked one (and switch then asks for a memory)

2026-11-17: I paused j689 and ran `fabric-jobs switch` to move to j924, the owner's accountant agent. switch picked j872
by priority and made it active immediately. Raising j924 to blocking afterwards did not help. switch then refused, because
j872 was "still active". Pausing j872 made switch refuse again: my memory had not changed "during j872".

**How to apply:** when the owner wants a particular job next, run `fabric-jobs prio <job> blocking` first, then
`fabric-jobs switch`. Read what switch printed before running the `fabric-fresh` it suggests.

*Anchors: `tools/fabric/jobs.py::fabric-jobs switch`*

*Observed 2026-11-17 (fabric-coordinator)*
