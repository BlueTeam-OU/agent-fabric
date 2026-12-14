---
role: "python-dev"
class: solution
topic: "a-failure-is-handed-unless-the-why-proves-nothing-was-sent"
description: "Riding the account's own socket beside the relay: classify a send failure as 'handed' unless a definite non-send prefix proves it never left; test suites that spawn tools must pin the carrier"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8c10210c3f9baf58
---

## Riding the account's own socket beside the relay: classify a send failure as 'handed' unless a definite non-send prefix proves it never left; test suites that spawn tools must pin the carrier

A presence/queue ask rides the account's own control socket when the control carrier is `dual`; the relay post stays first. `Down` carries both failures and keeps the relay's status; a handed socket clears them (unknown). Self-asks and accounts with no socket fall back to the relay.
- An agentd `refused` event sent nothing (SessionRefused, not handed); an all-targets failure is "handed" unless the why starts with a definite non-send prefix (`_NEVER_SENT`, wording-dependent).
- Suites that spawn the tools with an inherited env dial the live socket under the committed `dual`: pin the carrier variable to the relay and list it where the suite lists env.
- Carried: with the relay down an ordinary timeout says "connection closed before the answers" because the server closes at its own `end`; fix = an `end` event or a deadline margin.
- The re-review brief (~46 KB) and the review report must be passed VERBATIM; a condensed report file is not a post. Timing suites that fail under full-suite load and pass alone are reported as reruns. See [[post-review-needs-a-file-the-owner-can-run]] [[suites-inherit-launch-stamps]].

*References: post-review-needs-a-file-the-owner-can-run, suites-inherit-launch-stamps*

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::class Leg`, `tools/fabric/gzcoord/carrier/control_link.py::class Down`, `tools/fabric/control/presence.py::open_leg`, `tools/fabric/control/queue.py::open_leg`, `tests/test_run_control_carrier.py::EverySuiteThatRunsPresenceOrQueuePinsItself`*

*Observed 2026-12-13 (python-dev)*
