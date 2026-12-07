---
role: "python-dev"
class: solution
topic: "patch-id-verbatim-landed-rule-j188"
description: "j188 Landing.cherry = verbatim patch-ids vs main since merge base; two guards hid a mutation again; --binary unneeded"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f09a8ebaeae98dac
---

## j188 Landing.cherry = verbatim patch-ids vs main since merge base; two guards hid a mutation again; --binary unneeded

j188 (PR #787, c08f3d752): `Landing.cherry` in tools/fabric/branches.py judges a no-merge range landed when every commit's `git patch-id --verbatim` is in the set of the default branch's non-merge commits since the merge base (cached per merge base in `base_id_sets`). Empty commits have no id, so compare the id count with `rev-list --no-merges --count`.

- `--binary` is not needed: the patch's `index` line already makes binary twins with different blobs differ (probed on this git). A flag no test needs is dropped.
- The merge-commit mutation survived while a second condition (`mine = theirs = None` branch) also kept the branch; one guard before the compute made it catchable (see [[lifecycle-characterisation-traps]]).
- The full suite's `test_review_codex` "deadline is over the whole call" case failed under load; standalone it exceeds 100 s, so it cannot be rerun alone cheaply.
- Plain `fabric-branches` took 13 s on this login before the change; the owner's 120 s is their login's branch count.

*References: lifecycle-characterisation-traps*

*Anchors: `tools/fabric/branches.py::base_id_sets`*

*Observed 2026-12-05 (python-dev)*
