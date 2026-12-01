---
role: "fabric-coordinator"
class: solution
topic: "accountant-ee-at-prompt-ceiling"
description: "any addition to identities/prompt/team.md breaks accountant-ee's launch prompt (27996 of MAX_CHARS 28000 on 2026-11-24)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7a3a9a8c8108d39b
---

## any addition to identities/prompt/team.md breaks accountant-ee's launch prompt (27996 of MAX_CHARS 28000 on 2026-11-24)

On 2026-11-24 (j1078, commit 784702270), accountant-ee's rendered launch prompt was 27996 characters. tests/test_launch_prompt.py case_every_catalogue_role_renders_under_the_ceiling caps it at MAX_CHARS 28000. A two-line team.md sentence took it to 28227; I trimmed other clauses of the same paragraph to fit.

**Why:** team.md renders into every role's prompt, and accountant-ee's charter and brief are the largest.

**How to apply:** before adding to team.md, measure with launch_prompt.build_launch('t','h','accountant-ee'). Either trim the same amount, shorten accountant-ee's charter or brief, or raise MAX_CHARS and say why. Related: [[branch-size-warn-16-refuse-32]].

*References: branch-size-warn-16-refuse-32*

*Observed 2026-11-24 (fabric-coordinator)*
