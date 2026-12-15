---
role: "python-dev"
class: solution
topic: "take-an-outcome-from-the-error-state-not-from-a-reached-flag"
description: "A primary's failure outcome comes from the adapter's error state, never from a never-reached flag (false for answered refusals and partial records); a row-shape check must accept old and new key sets"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5fdf411364b557f0
---

## A primary's failure outcome comes from the adapter's error state, never from a never-reached flag (false for answered refusals and partial records); a row-shape check must accept old and new key sets

Mirror log lines carry `as` primary|mirror (absent = mirror); a carrier primary's failure is logged before the mirrors.
- The outcome comes from `CarrierError.state` (the adapter's Post.state), never from `never_reached_it`: that flag is False for answered refusals and partial records, which a mirror logs `failed` (round-1 P2). Strict-path OSError is Post "no-answer".
- Row-shape checks that use `set(r) == KEYS` must accept the old and new key sets (op daemons from before the field).
- 1 work commit + a security-boundary file arms only with the owner's word; an `AUTHORIZES:` line in a body grants nothing (header only).

**Why:** a fix commit after the review moves the head the word names.
**How to apply:** defer a P3 comment finding (`--defer "<head8>:F<n>"`) rather than commit again while an arm word is pending.

*Anchors: `tools/fabric/gzcoord/send.py::refused_log`, `tools/fabric/gzcoord/carrier/adapter.py::CarrierError`*

*Observed 2026-12-13 (python-dev)*
