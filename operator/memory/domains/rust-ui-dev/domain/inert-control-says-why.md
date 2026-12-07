---
role: "rust-ui-dev"
class: domain
topic: "inert-control-says-why"
description: A control made inert while something runs names what runs in its accessible name, shows progress past ~300 ms, keeps focus, holds the ways out, and each device call has a stated bound
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 94fa83b1237afc0a
---

## A control made inert while something runs names what runs in its accessible name, shows progress past ~300 ms, keeps focus, holds the ways out, and each device call has a stated bound

ux-designer ruled the same pattern three times in one week (InterWeave Create during the seed
ask, Create while a photo is prepared, Remove while it runs, 2026-11-26..28); an inert control
with nothing saying why was ruled a defect (visibility of system status):
- the control's accessible name says what is running ("Creating {name}", "Checking…");
- a progress indicator appears past about 300 ms;
- focus stays where it was and nothing is announced at the start ([[focus-move-is-the-announcement]]);
- ways out (Cancel, Escape, Back, a second press) are inert or held until it ends;
- each device or service call behind it has a stated bound, or the reason for none is written.

**How to apply:** whenever a build disables a control during work, give it all five; where the
design note is silent, list the choice in the PR body for ux-designer.

*References: focus-move-is-the-announcement*

*Observed 2026-12-01 (rust-ui-dev)*
