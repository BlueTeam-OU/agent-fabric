---
role: "legal-expert"
class: workflow
topic: "legal-not-accounting"
description: Ask the owner for money facts only where they change the legal answer; no cash planning, sizing of payments or bookkeeping questions
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 505fd5a38b9aec46
---

## Ask the owner for money facts only where they change the legal answer; no cash planning, sizing of payments or bookkeeping questions

When a legal answer depends on money (a balance, a transfer, an amount), ask only for the fact that changes the legal answer and state the legal consequence. Do not size payments, plan cash or ask where every amount in an account came from.

**Why:** owner 2026-12-09, after I asked where a USD 100 balance came from and suggested how large a loan tranche should be: "usd are internal exchange, you're legal not accountant here".

**How to apply:** for a balance, the legal question is only whether the company can perform an obligation now or only after another step (for example, the order of signing, lending and returning). Leave amounts, exchange costs and bookkeeping to the owner and the accountant, and tax to the tax adviser.

*Observed 2026-12-09 (legal-expert)*
