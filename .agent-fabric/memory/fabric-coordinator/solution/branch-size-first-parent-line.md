---
role: "fabric-coordinator"
class: solution
topic: "branch-size-first-parent-line"
description: "an upstream sync or fold over refuse_over takes one Owner-Word on its --no-ff merge; branch_size judges only the first-parent line (since #791, 2026-12-05)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7991d584ca4661cd
---

## an upstream sync or fold over refuse_over takes one Owner-Word on its --no-ff merge; branch_size judges only the first-parent line (since #791, 2026-12-05)

Since BlueTeam-OU/agent-fabric#791 (2026-12-05, ADR-019 §5 rule 4 A 2026-12-05),
tools/fabric/guards/branch_size.py `offenders()` judges only rows with `mainline` (head's
first-parent chain); a commit off it is judged at the first-parent merge that brings it, whose
count is at least the folded commit's. So an upstream sync of any length takes one `Owner-Word:` on
its merge — but only if merged `--no-ff`; a fast-forwarded sync puts every commit on the line and
each past refuse_over needs its own word. Found on agent-fabric-fleetdeck#68: 42 upstream commits,
ten past 32 refused one by one though the merge carried the word.

Also learned: a project that runs no branch_size in its own CI (fleetdeck) is judged only by the
gate/arm of the arming account's fabric checkout — so after the fix, `fabric-ctl all upgrade fabric`
is all it needs, no CI re-run. The Codex engine needs `--gateway chatgpt` and a request whose range
ends at the PR's current head; it may time out (20 min), which the gate records as unavailable.

*Anchors: `tools/fabric/guards/branch_size.py::r.mainline and r.count > refuse_over`*

*Observed 2026-12-05 (fabric-coordinator)*
