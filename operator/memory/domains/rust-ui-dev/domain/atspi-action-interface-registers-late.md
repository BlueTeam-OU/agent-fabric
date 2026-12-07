---
role: "rust-ui-dev"
class: domain
topic: "atspi-action-interface-registers-late"
description: "an AT-SPI read of a freshly drawn accesskit node can show name/description with no actions; the Action interface is registered after Accessible"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 28390525e6fd4404
---

## an AT-SPI read of a freshly drawn accesskit node can show name/description with no actions; the Action interface is registered after Accessible

accesskit_unix 0.22 `Bus::register_interfaces` (src/atspi/bus.rs:119-136) puts a new
node on D-Bus one interface at a time, awaited in turn: Accessible first, then Action,
Component, Text... A reader in between sees the node's role, name and description
while GetActions fails (no such interface). A reader that maps that error to "no
actions" reads a pressable control as unpressable. Slint (i-slint-backend-winit
accesskit.rs ~915) adds Click to every item with `accessible-action-default`,
statically, so an empty action list on such a control is this race, not app state.

Met 2026-12-02 on #815's CI run 46933924498: desktop-e2e
removing::remove_is_offered_on_neither_the_first_nor_the_default read the first
identity's row, drawn anew by Back, with `actions: []`. Fixed in j193 (branch
develop-qzapp/rust-ui-dev-02/fix/j193-desktop-e2e-removing-test-red-on): `Window::activate`
in tests/desktop-e2e/tests/human_app/a11y.rs asks the element's path again for the
action until PATIENCE runs out. Predicates that already require `actions == ["click"]`
inside `until` were the per-case workaround for the same race.

**How to apply:** an absence assertion on actions ("offers no click") is not proved
by one read of a new node; a presence wait is. A label never gets the Action interface
at all, so "GetActions failed" cannot be read as "element not ready" in general.

Related: [[slint-accessible-action-static]], [[desktop-e2e-needs-with-display]]

DONE: #826 MERGED 725539a17 (2w/0f) on architect-cto word 01a23b29; reviews 6166554776, 6166630104 clean. Follow-ups: j206 clipboard deadline under load, j207 no method_timeout on the AT-SPI connection.

*References: desktop-e2e-needs-with-display, slint-accessible-action-static*

*Observed 2026-12-03 (rust-ui-dev)*
