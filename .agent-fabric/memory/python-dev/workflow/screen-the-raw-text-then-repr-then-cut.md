---
role: "python-dev"
class: workflow
topic: "screen-the-raw-text-then-repr-then-cut"
description: A refusal message built from untrusted fields screens the RAW text, then quotes, then truncates; a role id the regex admits can itself be a banned word
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e650bc6489dcd17e
---

## A refusal message built from untrusted fields screens the RAW text, then quotes, then truncates; a role id the regex admits can itself be a banned word

Refusals that print distiller text go only through `shown()` = `repr(screened(text))`.
- Screen the RAW text, then repr, then cut: repr escapes quote/tab/backslash, and a 60-char cut leaves a hit shorter than its pattern; both let a credential through.
- A role id the ROLE_ID regex admits can itself be a banned word: screen role/owner/class in every refusal, including re-home.
- `fabric-pr arm --dry-run --basis ...` prints the count rule first ("1 work commits — 1 or more, arms at the review gate"): read it before asking for an AUTHORIZES that is not needed.
- A review dispatch can be the dispatch header plus "read this brief file in full" (15 KB); round 3 takes the previous round's rr json.

**How to apply:** any new stderr/log message built from untrusted fields: screen, quote, then truncate.

*Anchors: `tools/fabric/assembler/intake.py::def shown`*

*Observed 2026-12-13 (python-dev)*
