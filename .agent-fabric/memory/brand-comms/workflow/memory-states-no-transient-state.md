---
role: "brand-comms"
class: workflow
topic: "memory-states-no-transient-state"
description: "Writing or keeping a memory with a roles_class — no 'uncommitted', 'waits on the owner', 'open job' or open-PR work stated as done; point at the authority instead of copying its list; correct it the moment the state changes"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "brand-comms-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 021dfc71351958be
  - 27aa61e697aa98d1
  - e21f572f5e80b401
---

## Writing or keeping a memory with a roles_class — no 'uncommitted', 'waits on the owner', 'open job' or open-PR work stated as done; point at the authority instead of copying its list; correct it the moment the state changes

A drain takes a memory as it stands on drain day. A memory that holds state
(what is still uncommitted, what waits on whom, which job is open) is false
by then. The review holds it, fabric-coordinator asks for a correction, and
the watermark stops short until the correction arrives.

**Why:** in one week, brand-comms memories were held or corrected for each of
these reasons:
- a fix described as uncommitted, when it had been on main for weeks;
- a thread still waiting on frames already delivered, and on an owner ruling
  already given;
- a gate described as refusing with "an open job" to fix it, when the fix had
  merged;
- renderer changes described as done while they sat only on an open PR;
- a copied list of the arm boundary's paths, after the boundary had changed.
The next drain (W48 reflection) found it again: a page described as held for
its date when it had been published and dated, and a procedure whose "fixed
on main" note sat below the steps it retired, so heading and description still
taught the retired steps.

**How to apply:**
- Write the durable rule, and leave the state to the job list, the PR or the
  tree.
- When a memory needs a list that another file owns (arm.json's boundary, a
  script's options), name that file. Do not copy its list.
- When something a memory states changes (a PR merges, the owner rules, a
  job is delivered), correct the memory in the same step. Recast the old
  state as one line of history only if the rule needs it.
- For a thread memory, use `merge_target` only while the old section's
  heading still exists. Remove `merge_target` once the thread has one
  section.
- A title that names a state ("held", "waiting") has to change when the
  state does, and a retitle can leave the old section in the slice beside
  the new one (W50 reflection: a privacy-notice thread showed "held" and
  "published" at once). Title a memory by its subject, never its state.
  When a retitle cannot be avoided, read the slice's topic file first:
  whether the old section is replaced without a `merge_target` is
  agent-fabric ADR-050 rule 11's to say, and where it is not, set
  `merge_target` to the old heading, byte for byte, in the same edit.
- When a drain does not do what memory/README.md says a field does (for
  example, a `merge_target` that keeps the stale heading or leaves a
  sibling in place), read the drain report's `applied_corrections` entry
  and tell fabric-coordinator that the assembler is wrong. Do not keep
  reshaping the memory until the slice looks right. Never delete a memory
  to retire a section when that same memory is also the source of the
  section you want to keep. Retire the stale heading with a separate
  memory instead: no body, and a `merge_target` set to that heading.
  W50: a coordinator's first proposal (delete it, or add the very
  `merge_target` it already had) would have lost the live section; the
  coordinator then confirmed an assembler defect.

*Anchors: `memory/RUBRIC.md::Durable`*

*Observed 2026-11-19 (brand-comms)*
