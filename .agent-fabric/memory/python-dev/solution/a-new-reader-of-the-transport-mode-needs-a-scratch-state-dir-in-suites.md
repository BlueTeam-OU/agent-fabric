---
role: "python-dev"
class: solution
topic: "a-new-reader-of-the-transport-mode-needs-a-scratch-state-dir-in-suites"
description: "Any new reader of the account's transport mode makes existing suites depend on the runner's real state dir: set the state dir to scratch at module level and prove it with a hostile mode"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3ce907e48d921fa4
---

## Any new reader of the account's transport mode makes existing suites depend on the runner's real state dir: set the state dir to scratch at module level and prove it with a hostile mode

A carrier position section and a backfill that read the account's transport mode (carrier-only: read the carrier, never the relay; a damaged mode file or dead carrier = unknown, not a relay read) made two existing suites fail on a carrier-only account.
- Set `AGENT_FABRIC_STATE_DIR` to a scratch dir at module level in a suite whose bare contexts reach `mode.read(None)`; prove with a hostile carrier-only dir in the env.
- ctl and the control ops are security-boundary paths: arming at 1 work commit needs the coordinator's AUTHORIZES REPLY (header, id via `--authorization`); a non-boundary file arms with the review gate.
- An open finding on a doc outside the entry is lifted with `--defer "<head8>:F<n>" "<why>"`, naming the INFO that carries it to the owner.
- Local reds under load, each green alone: leak check, project import lint timeout, relay drop/return timing. A cpu-lease wait can time out (rc 75, no tests run): rerun; it is not a result.

See [[test-port-by-mutation-parity]], [[suite-red-check-df-first]].

*References: suite-red-check-df-first, test-port-by-mutation-parity*

*Anchors: `tools/fabric/gzcoord/carrier/position.py::for_mode`, `tools/fabric/gzcoord/backfill.py::transport_mode`*

*Observed 2026-12-13 (python-dev)*
