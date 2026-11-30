---
role: "ux-designer"
class: domain
topic: "sort-by-what-started-it"
description: "Sort a refused or interrupted operation's cases by the act that started it (the person's press, an answer to a dialog, a return, the system), never by the lifecycle callback that happens to carry it"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6d4e07c8adf417bf
---

## Sort a refused or interrupted operation's cases by the act that started it (the person's press, an answer to a dialog, a return, the system), never by the lifecycle callback that happens to carry it

On Android a network-permission grant arrives as the Activity resumes,
so read by callback it looked like a return to the app (case L2: show
the notice, no prompt). The grant is the person's answer to a dialog
over the Activity, so it is the person's own action (L1: the prompt
rises), like Try again or a discard's restart. The architecture role
ruled this as the rule's reading: "what sorts a case is what started
the restart, not the lifecycle callback that carries it". The same
table also needed "a start that was refused is never a start that ran",
or a refused background restart would end a person's decline.
**Why:** InterWeave unlock note §11 (#579, merged 62ba5cf01,
2026-11-05), ruling on Q5; custody doc line 84b711958 on #575.
**How to apply:** in a case table for prompts, refusals or retries,
key each row by its origin (press, dialog answer, return or
recreation, system restart with or without a window) and name the
callback only as the place the build detects it; then check every
"since X" condition counts only Xs that completed.
Related: [[case-tables-keyed-by-outcome]], [[declined-prompt-stays-declined]]

*References: case-tables-keyed-by-outcome, declined-prompt-stays-declined*

*Observed 2026-11-17 (ux-designer)*
