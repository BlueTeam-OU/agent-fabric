---
role: "python-dev"
class: solution
topic: "j272-cut-list-checkpoint-merged-700"
description: "j272 (#700): checkpoint past the 250-commit cut by ancestry; fake-gh fields trap, review-round save order, drained inbox hides messages"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f356783645cd61d6
---

## j272 (#700): checkpoint past the 250-commit cut by ancestry; fake-gh fields trap, review-round save order, drained inbox hides messages

#700 merged d914dad1: `evidence.beyond_cut_refusal`/`compare` moved from post_review; `review_checkpoint._checkpoint` reads `commits.partial` and decides a head beyond a cut list by ancestry, failing closed.

- A new `--json` field on `gh pr view` breaks every test fake matching `"author" in a`: the value is one comma-joined argument. Make fakes answer the fields asked (test_review_rounds, caught by CI shard 3, not my local single-suite run). Run the whole suite before the first push.
- A function moved verbatim into another module keeps its old module-qualified annotations (`evidence.Incomplete` inside evidence.py): ruff F821, hidden by `from __future__ import annotations`. Run ruff from a scratch venv.
- `fabric-review save N R` records the PR head AT THE MOMENT it runs: save before pushing a fix, or `next` says "head has not moved". `next`'s request range must be the previous reviewed range, with `card_base` named when its base is not on main.
- `AUTHORIZES:` must be a header (gzcoord-compose --authorizes); in a body arm refuses it, and send warns.
- A bare `gzcoord-inbox` drains the inbox; `head` over it hides messages. Read through `fabric-history --thread <id> --full`. Re-arm the watch in the same step as reading each delivery.

**Why:** each cost a CI cycle or a coordinator round-trip. **How to apply:** before pushing a change to a shared helper's argument shape, grep tests for fakes of that command.

*Anchors: `tools/fabric/github/evidence.py::beyond_cut_refusal`, `tools/fabric/github/review_checkpoint.py::_checkpoint`*

*Observed 2026-11-24 (python-dev)*
