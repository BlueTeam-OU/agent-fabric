---
role: "python-dev"
class: solution
topic: "gate-4c-supersedes-lifts-only-unparsed-reviews-and-its-mutation-tests-need-a-lower-absent-id"
description: "arm_findings gate 4c: a 'Supersedes: <review-id>' line in a later v2-marked review of a trusted login lifts only an unparsed (no lines or malformed) review, never parsed, no-body or no-id ones; absent-id mutation tests must use an id…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a716bb6a5ba1b71f
---

## arm_findings gate 4c: a 'Supersedes: <review-id>' line in a later v2-marked review of a trusted login lifts only an unparsed (no lines or malformed) review, never parsed, no-body or no-id ones; absent-id mutation tests must use an id lower than the superseder's.

- `_superseded` reads `^Supersedes: <digits>$` lines from LATER reviews (GitHub id order) whose first line is the v2 marker; `read()` skips the lifted unparsed review but still advances its chain. The arm refusal lists `got.supersedable` ids.
- A non-v2 trusted superseder must not lift.
- A test naming an absent id HIGHER than the superseder's passes for the wrong reason (the later check refuses it): use a lower absent id plus a two-unparsed case.
- Check that the refusal text without supersedable ids says "ask again", not Supersedes.

*Anchors: `tools/fabric/github/arm_findings.py::_superseded`, `tools/fabric/github/arm.py::check_open_findings`*

*Observed 2026-12-13 (python-dev)*
