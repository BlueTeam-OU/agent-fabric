---
role: "python-dev"
class: solution
topic: "a-verbs-wiring-test-asserts-its-own-exact-stderr"
description: "A verb's wiring test must assert the verb's own exact stderr and plant 'delete the dispatch branch' as a mutation; unknown propagates to every field"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 318363ef30becf3c
---

## A verb's wiring test must assert the verb's own exact stderr and plant 'delete the dispatch branch' as a mutation; unknown propagates to every field

A usage verb joined by sha12(token) of the store tokens, a probe and the fleet status.
- A wiring test asserting text the top-level USAGE also contains passes with the dispatch branch deleted: assert the verb's own exact stderr (== its USAGE) and plant "delete the branch" as a mutation.
- Unknown must propagate to every field: with the fleet status silent, `unmatched_logins` was `[]` until the review caught it; use null wherever a list could read as "none".
- Two templates holding one token share a fingerprint: map fp -> list of slugs.
- Boundary files arm under 8 work commits only on the coordinator's `AUTHORIZES: <repo>#N@<head8>` per head.
- The python-dev store copy has no settings/accounts (coordinator's store only); live `fabric-ctl all status` refuses a non-operator login, so verbs on it are proven on fixtures: state "not run live" in the delivery.

*Anchors: `tools/fabric/control/account_usage.py::classify_logins`, `tests/test_account_usage.py::test_reached_through_fabric_accounts`*

*Observed 2026-12-13 (python-dev)*
