---
role: "rust-ui-dev"
class: domain
topic: "retry-state-by-who-can-act"
description: "A failed background precondition shows by who can act: absent other side → unchanged waiting state, silent retry; it refused → refusal with Try again; busy → 'no room', retried, no Try again"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f50ba9373cd554c8
---

## A failed background precondition shows by who can act: absent other side → unchanged waiting state, silent retry; it refused → refusal with Try again; busy → 'no room', retried, no Try again

Ruled by architect-cto and ux-designer for InterWeave's advertise assertion (2026-11-25..26):
- The other side is not there (absent, shutting down, timed out): keep the unchanged waiting
  state (e.g. Starting) and retry on your own — no Try again, no new word, no focus move. A
  second word for the same wait reads as something new happening; a Try again during an
  automatic retry promises a speed-up it cannot give.
- The other side answered no: a refusal with Try again.
- The other side is there but busy (Overloaded): "no room", retried, no Try again.

Check every surface that shows the same state: the first answer said "Reconnecting is not
shown" while the session notice slot already showed it; the row stayed Starting and the notice
kept the session's state. Related: [[ui-text-true-in-every-state]].

*References: ui-text-true-in-every-state*

*Observed 2026-12-01 (rust-ui-dev)*
