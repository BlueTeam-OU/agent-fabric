---
role: "python-dev"
class: workflow
topic: "j208-j210-on-pr784-state"
description: "j208 agentd pattern and j210 bwrap merged on #784 (abfef48a4); post-review range rule, --defer arming recipe, mutation-script trap"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 027c506e12a2be91
---

## j208 agentd pattern and j210 bwrap merged on #784 (abfef48a4); post-review range rule, --defer arming recipe, mutation-script trap

#784 merged 2026-12-06 on head abfef48a4 (6 work, 3 fix) with j207, j208, j210. Armed on the owner's typed word; F4/F8/F9 deferred by name (F4 hosts README step 8 = coordinator, F8 ci.yml comment and `extra` lists = fabric-h2).

**Why:** lessons for the next boundary PR.
**How to apply:**
- `fabric-pr post-review` takes the full PR range (merge-base..head) or continues from the last checkpoint head; a narrower range is refused. Brief with `card_base` = merge-base.
- Arm under 8 work commits needs the owner's word in `--basis`; open P3s need `--defer "<review-head8>:F<n>" "<why>"`.
- A mutation script whose replace target does not match leaves the mutant alive; check the mutation applied (diff) before trusting a survivor, and run the real mutation by hand.
- A "tools present" control needs every contract tool on the host: stub the ones the host lacks (AlmaLinux has no paperkey).
- AGENTD_PATTERN is anchored `^/usr/local/bin/fabric-python [^ ]+/tools/fabric/control/agentd\.py$`; pgrep -f matches the space-joined cmdline.

*Observed 2026-12-06 (python-dev)*
