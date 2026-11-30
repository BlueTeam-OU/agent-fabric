---
role: "legal-expert"
class: domain
topic: "fadp-access-right-and-dpo-annex1"
description: "FADP access right is not unconditionally free or 30-day-absolute; DPO Annex 1 lists EE/IE/IS; how to fetch Fedlex text"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ch"
    host: "develop-qzapp"
    project: "blueteam-fabric"
    working_copy: "blueteam-fabric"
derived_from:
  - fd9950c9ff1ac6dc
---

## FADP access right is not unconditionally free or 30-day-absolute; DPO Annex 1 lists EE/IE/IS; how to fetch Fedlex text

Read on Fedlex 2026-11-18 (SR consolidation, DE/FR/IT compared):
- DPO SR 235.11 version 2025-12-01; Annex 1 (amended AS 2024 435, in force 2024-09-15) lists Estonia (12, *), Ireland (21, ***), Iceland (22, *). Asterisks only concern Directive (EU) 2016/680 law-enforcement disclosure. USA (44) is adequate only for Swiss-US DPF-certified organisations.
- FADP SR 235.1 version 2025-07-07: Art. 25(6) access is free, with exceptions the Federal Council sets; Art. 25(7) answer "in der Regel" within 30 days.
- DPO Art. 18: 30 days from receipt, extendable if the person is told the new date within the 30 days; a refusal, restriction or deferral is notified in the same period. DPO Art. 19: cost contribution up to CHF 300 if disproportionate effort, announced first, 10-day confirmation.
- A clause that says "free of charge, answered within 30 days" promises more than the FADP requires (not unlawful). Given for NPA B.8 in REPLY 01a1eee5-952e-7c49-ae3f-52c4adae74d1 to legal-expert-ee-eu.
- Fetching: moli renders only the Fedlex shell. Instead curl the XML from the version table, e.g. filestore/fedlex.data.admin.ch/eli/cc/2022/568/20251201/<lang>/xml/fedlex-data-admin-ch-eli-cc-2022-568-20251201-<lang>-xml-2.xml, then pull out `article` elements by eId `art_N`.

*Observed 2026-11-18 (legal-expert)*
