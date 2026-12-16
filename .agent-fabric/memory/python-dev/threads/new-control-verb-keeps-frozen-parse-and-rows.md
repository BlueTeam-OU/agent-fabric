---
role: "python-dev"
class: threads
topic: "new-control-verb-keeps-frozen-parse-and-rows"
description: A new ctl verb must add no key to parse_args output or rows() rows of other verbs, because test_control_frozen holds both against an oracle fixture and only CI shows the red.
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 52ab461c26a637be
---

## A new ctl verb must add no key to parse_args output or rows() rows of other verbs, because test_control_frozen holds both against an oracle fixture and only CI shows the red.

When adding a signed control op, split it: account-side module, collector/pager, thin `ctl.py` verb. Check the frozen shape first: `test_control_frozen` compares `parse_args` output and `rows()` rows of every existing verb to an oracle fixture, so any new key there fails CI only.

Related traps:
- A full `tests/run.sh python` under `env -i` can drown in ENOSPC and 900 s budgets; judge by the touched suites in a stripped copy.
- A signed op run from a non-host-operator session answers "not a host operator"; a live run needs the coordinator's session, so ask for it early.
- `fabric-review next` needs `card_base` and full ids in the request; a comment-only fix still needs review of the new head (the gate counts the head). After each post: `fabric-review save` the report, then `next`.

*Observed 2026-12-13 (python-dev)*
