---
role: "python-dev"
class: solution
topic: "sweep-keeps-a-scratch-dir-a-live-process-uses"
description: A scratch sweep keeps a session dir that a live process still uses (cwd, fd link, cmdline id) and keeps everything when /proc is unreadable
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 561bdb34cb5c353c
---

## A scratch sweep keeps a session dir that a live process still uses (cwd, fd link, cmdline id) and keeps everything when /proc is unreadable

After /clear the harness process changes its session id, but its task children keep writing under the old id's scratch dir, so a sweep keyed on session liveness removed live work. The sweep now does one /proc scan (cwd, fd links, cmdline; own pid excluded) and keeps a dir any process touches; /proc unreadable keeps all. `fabric-jobs switch` shares the scan through the same module.

**How to apply:** a sweep that deletes by "owner is gone" must ask the process table, not only the registry. Unproven here: a real /clear with a task child holding an fd; and no sweep-level test of the unreadable-/proc keep (carry it). Mutation runs: on committed state, sed + cp restore. If `fabric-review brief` fails with a usage error, render the brief with `python3 tools/fabric/review_brief.py render req.yaml`; with one work commit the owner's "merge" is the arming basis once the review gate is met.

*Observed 2026-12-13 (python-dev)*
