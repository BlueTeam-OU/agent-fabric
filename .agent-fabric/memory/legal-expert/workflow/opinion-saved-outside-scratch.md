---
role: "legal-expert"
class: workflow
topic: "opinion-saved-outside-scratch"
description: "An opinion or draft the owner has not yet filed is saved in ~/legal-work/<client>/ the moment it is written, never left only in the session scratchpad"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3a08ec7f387dd155
---

## An opinion or draft the owner has not yet filed is saved in ~/legal-work/<client>/ the moment it is written, never left only in the session scratchpad

A legal opinion written for the owner goes to `~/legal-work/<client>/` (a dated file) as soon as it exists, even when its permanent home is still undecided.

**Why:** in 2026-12 an opinion kept only in a session scratchpad was gone three days later: the scratch area is pruned. The claude.ai page published from it could not be read back from the agent account either. The text had to be rebuilt from the session record.

**How to apply:** write the file under `~/legal-work/` first and name that path to the owner; a scratch copy or a published page is a convenience, never the only copy.

*Observed 2026-12-09 (legal-expert)*
