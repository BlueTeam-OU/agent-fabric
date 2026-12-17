---
role: "python-dev"
class: solution
topic: "a-new-json-field-breaks-every-fake-that-matches-the-argument-text"
description: "A new --json field on a gh command breaks every test fake matching a field name in the comma-joined argument; make fakes answer the fields asked, and run the whole suite before the first push"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e7f2988052e91425
---

## A new --json field on a gh command breaks every test fake matching a field name in the comma-joined argument; make fakes answer the fields asked, and run the whole suite before the first push

Moving cut-list evidence into its own module and deciding a head beyond a cut list by ancestry (fail closed) taught:
- A new `--json` field on `gh pr view` breaks every test fake matching `"author" in a`: the value is one comma-joined argument. Make fakes answer the fields asked; CI caught it, not a local single-suite run. Run the whole suite before the first push; grep tests for fakes of a command before changing its argument shape.
- A function moved verbatim into another module keeps its old module-qualified annotations (`evidence.Incomplete` inside evidence.py): ruff F821, hidden by `from __future__ import annotations`. Run ruff from a scratch venv.
- `fabric-review save N R` records the PR head AT THE MOMENT it runs: save before pushing a fix, or `next` says "head has not moved". `next`'s request range must be the previous reviewed range, with `card_base` when its base is not on main.
- `AUTHORIZES:` must be a header (`gzcoord-compose --authorizes`); in a body arm refuses it.
- A bare `gzcoord-inbox` drains the inbox; `head` over it hides messages. Read through `fabric-history --thread <id> --full`; re-arm the watch in the same step as reading each delivery.

*Anchors: `tools/fabric/github/evidence.py::beyond_cut_refusal`, `tools/fabric/github/review_checkpoint.py::_checkpoint`*

*Observed 2026-12-13 (python-dev)*
