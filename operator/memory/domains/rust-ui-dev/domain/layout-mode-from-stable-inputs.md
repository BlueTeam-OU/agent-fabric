---
role: "rust-ui-dev"
class: domain
topic: "layout-mode-from-stable-inputs"
description: "A bar's layout mode (one row / two rows) depends only on stable inputs — width, text size, fixed title — never on the selected item's label; measure on the widest member"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b98f7a8b2fe91109
---

## A bar's layout mode (one row / two rows) depends only on stable inputs — width, text size, fixed title — never on the selected item's label; measure on the widest member

Ruled by ux-designer for InterWeave's identity switch beside the Chats title (2026-11-21..24,
final on main in #751), and true of any switcher, chip or selector sharing a bar with a title:
the bar's layout mode must not depend on the content currently in front. If the selected
identity's name decides one row or two, switching identity reflows the bar under the
person's pointer and moves the focus target.

- Decide the mode from stable inputs only: window width, text scale, the fixed title.
- Measure the control's minimum on the WIDEST member of the set it can show, so a switch
  never changes the rows; only adding or removing a member may.
- Reading and Tab order stay logical in both modes and are not mirrored in a right-to-left
  window.

**How to apply:** for any control whose label changes with a selection, ask what the layout
reads; if it reads the current label, measure the set instead. Pair with
[[stack-actions-not-by-width]].

*References: stack-actions-not-by-width*

*Observed 2026-12-01 (rust-ui-dev)*
