---
role: "python-dev"
class: solution
topic: "j264-primary-failure-line-merged-673"
description: "j264 merged as #673 — MirrorLog `as` field; outcome from CarrierError.state, not never_reached_it; boundary arm needed the owner's word"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ac616573d9c9b7a0
---

## j264 merged as #673 — MirrorLog `as` field; outcome from CarrierError.state, not never_reached_it; boundary arm needed the owner's word

#673 (2026-11-21): gzcoord-mirror.jsonl lines carry `as` primary|mirror (absent = mirror); send.py logs a carrier primary's failure before via_mirrors; parity leads the cause with "did not accept it at send".

- Outcome of a primary failure comes from `CarrierError.state` (the adapter's Post.state), never from `never_reached_it`: that flag is False for answered refusals and partial records, which a mirror logs `failed`; round-1 F1 (P2) was exactly that. Strict-path OSError is now Post "no-answer".
- Row-shape checks that use `set(r) == KEYS` must accept the old and new key sets (op daemons from before the field).
- Arming: 1 work commit + a security-boundary file (carrier_evidence.py) = the owner's word ("arm 673"); an `AUTHORIZES:` line in a body grants nothing (header only). A P3 carried with `--defer "<head8>:F<n>"` avoids moving the head.
- Carried P3: adapter.py:57 `Post.state` comment still says no-answer is fail_open only.

**Why:** a fix commit after the review moves the head the word names.
**How to apply:** defer a P3 comment finding rather than commit again while an arm word is pending.

*Anchors: `tools/fabric/gzcoord/send.py::refused_log`, `tools/fabric/gzcoord/carrier/adapter.py::CarrierError`*

*Observed 2026-11-21 (python-dev)*
