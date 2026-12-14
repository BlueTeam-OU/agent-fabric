---
role: "python-dev"
class: solution
topic: "live-check-scripts-in-python-with-derived-timeouts-and-carrier-env"
description: "Write operator-run live-check scripts in Python (bash loops/case are refused by the corpus lint, ADR-040 section 5), derive step timeouts from ctl.parse_args timeout plus margin, and set FABRIC_CONTROL_CARRIER in the command's own env."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5aea4bac49ea9252
---

## Write operator-run live-check scripts in Python (bash loops/case are refused by the corpus lint, ADR-040 section 5), derive step timeouts from ctl.parse_args timeout plus margin, and set FABRIC_CONTROL_CARRIER in the command's own env.

- Bash with a loop/case is refused by the corpus lint (allowlist only shrinks): write live-check scripts in Python.
- Records under `docs/live-checks` are outside a contributor's entry: hand the text to the coordinator; a hook refuses such a commit silently.
- Per-step timeouts: `ctl.parse_args(...)["timeout"]` plus a margin; a carrier-only write reads the whole fleet first, so budget T*(placements+2).
- If operator agentd runs `dual`, the carrier read is refused and fabric-ctl falls back to hostexec; put `FABRIC_CONTROL_CARRIER=interweave` in the command's own env (a unit drop-in does not reach a shell).
- control.sock refuses for about 15 s after an agentd start; wait it out.
- Under 8 work commits, arming needs the coordinator's header-form AUTHORIZES per head (a new commit needs a new word) and `fabric-pr arm --basis`.

*Anchors: `tests/live_gate3.py::fleet_budget`*

*Observed 2026-12-13 (python-dev)*
