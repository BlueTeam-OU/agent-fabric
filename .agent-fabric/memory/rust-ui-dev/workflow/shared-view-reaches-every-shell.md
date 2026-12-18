---
role: "rust-ui-dev"
class: workflow
topic: "shared-view-reaches-every-shell"
description: "Saying an action is \"not built\" or \"not reachable\" on one platform shell of a shared-core client (Android vs desktop) -- an item in the shared view or behind a shared capability flag reaches the person there ungated; trace it, then test…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c084220c2d60a42e
---

## Saying an action is "not built" or "not reachable" on one platform shell of a shared-core client (Android vs desktop) -- an item in the shared view or behind a shared capability flag reaches the person there ungated; trace it, then test it or ask for a gate

Three times in one week (InterWeave, 2026-12-04..06) the plan and a PR said an action was not on
Android while a person could already reach it there: Turn off/on (since #836 turned on
`can_change` for Remove and Make default), Replace of an added identity (same flag), and Join a
channel (an unconditional menu item in the shared ui-slint view). Each was found by a review
reading the code, not by the Android tests, because none existed.

- A platform shell that builds the shared View, or turns on a shared capability flag for the acts
  it was built for, inherits every act the shared crates later add behind that view or flag, with
  no gate. "Not built on Android" is a claim about the tree, so answer it by tracing: the shared
  view's condition (an `if` on the item), the flag, the press -> intent -> act mapping, and every
  hop on the shell's side (hub, facade) for a filter on the act's kind. No filter = reachable.
- Then either test it on that shell (host test through the shell's own loop, then the phone), or
  bring the gate to the architecture role as a choice; never hide an item locally to make a claim
  true. The inherited item exposes the shell's own differences: Android's loop took change acts
  only before the turn, so a Leave made inside the turn stalled on a quiet window, as the
  desktop's had (fixed by handing the turn's acts over in the same turn, with a host test that
  fails without it).
- When enabling a shared flag, or after a shared merge, list the act enum's variants and say per
  variant whether the shell is tested for it. Comments that enumerate the acts go stale with the
  flag: sweep by the enum's type and its outcome variants (a "Make default" grep missed a comment
  that listed outcomes), not by the old act names.

Related: [[state-machine-signals-read-back]] [[device-tests-host-first]]

*References: device-tests-host-first, state-machine-signals-read-back*

*Anchors: `interweave:crates/human/ui-model/src/identities.rs::overflow`, `interweave:crates/human/android-platform/src/view_side.rs::changing`*

*Observed 2026-12-07 (rust-ui-dev)*
