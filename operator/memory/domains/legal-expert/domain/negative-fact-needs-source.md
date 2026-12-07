---
role: "legal-expert"
class: domain
topic: "negative-fact-needs-source"
description: "A negative fact about a third party (\"X is not certified/registered/listed\") in a draft or opinion needs its source and date like any other; if the list could not be read, it is unverified"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 03c6c4c057360b38
---

## A negative fact about a third party ("X is not certified/registered/listed") in a draft or opinion needs its source and date like any other; if the list could not be read, it is unverified

A statement that a third party is *not* certified, registered or listed is a factual claim. It needs the list it was read from and the date of that reading. When the list could not be read, the claim is unverified and is written as unverified, even when the conclusion no longer depends on it.

**Why:** on 2026-11-10 I wrote "F1 does not hold: the OpenAI company … is not certified under the Swiss-U.S. Data Privacy Framework" into the privacy draft header (8918d30d). legal-expert-ch's note of the same day said the DPF list could not be queried. The blind review of agent-fabric #800 caught the contradiction on 2026-12-06 (F1); see [[j57-privacy-f1-unverified-handoff]].

**How to apply:** before calling an open fact "does not hold", name its source and date. Otherwise write "unverified", say why, and say whether the conclusion relies on it.

*References: j57-privacy-f1-unverified-handoff*

*Observed 2026-12-06 (legal-expert)*
