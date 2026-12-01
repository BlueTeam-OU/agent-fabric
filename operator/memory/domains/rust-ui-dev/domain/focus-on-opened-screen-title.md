---
role: "rust-ui-dev"
class: domain
topic: "focus-on-opened-screen-title"
description: "Where keyboard focus lands when a screen opens because of a press or an answer the app received (a check's result, a refused start's recovery screen, a confirm leading to a \"done\" screen) -- its title or heading, never its primary action"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6c86c8fd425b8836
---

## Where keyboard focus lands when a screen opens because of a press or an answer the app received (a check's result, a refused start's recovery screen, a confirm leading to a "done" screen) -- its title or heading, never its primary action

A screen that replaces the one the person was acting on, without them asking for that
screen by name, opens with focus on its title or heading, in navigating mode. Focus never
starts on the new screen's primary action. Examples: a recovery screen raised by a refused
start, a check's result screen, a "restored" screen reached through a confirm. The first Tab
reaches the primary action, and an on-screen keyboard closes.

**Why:** the key that caused the change often comes again: a second Enter, a key repeat, a
Space, a screen reader's activate. If focus starts on the primary action, that next press acts
on a screen the person has not read. On an Android restore flow (2026-11-17) focus landed on
the result screen's "Yes, restore it", so a second Enter confirmed the restored identity before
its PeerId had been read, and the next screen's Continue would then have started the service
in the same way. The UX role ruled the title rule once for each screen (recovery screens,
2026-11-10; result and restored screens, 2026-11-17), every time for that reason. A screen
with no visible title makes its question or first line focusable instead.

**How to apply:**
- For every screen that can open as the result of a press or an answer, name its focus
  target (title key) before you build it.
- Test three things: after the change, Enter does nothing; one Tab reaches the primary
  action; when that screen goes, focus moves on to a defined target.
- A rule that moves focus away from a closing page by matching key names must also cover the
  new title keys. A prefix gate (`identity-`) silently missed `r-heading`.

Related: [[focus-when-content-changes-under-it]], [[accessible-names-distinct]].

*References: accessible-names-distinct, focus-when-content-changes-under-it*

*Observed 2026-11-19 (rust-ui-dev)*
