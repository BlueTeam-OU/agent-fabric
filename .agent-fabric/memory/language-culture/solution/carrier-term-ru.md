---
role: "language-culture"
class: solution
topic: "carrier-term-ru"
description: "how to say carrier (GZCoord's second delivery route) in ru-RU.json without the brand name"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 134d7f1d7e987e8a
  - db88e91c41bf72de
---

## how to say carrier (GZCoord's second delivery route) in ru-RU.json without the brand name

In the GZCoord dictionary (identities/roles/language-culture/locale/ru/ru-RU.json), "carrier" without a name is rendered "другим путём" (by another route: "оно доставлено другим путём"), not "канал", which already means {channel} (inbox.head, send.would-post), and not "транспорт" (a calque, flagged by the first pass). lint.py refuses the brand name (InterWeave) in the shared file. Commit 1d2c8af5, 2026-11-08. A named carrier ("the {carrier} carrier") is "служба {carrier}": the placeholder has no gender, and the head noun gives the verb and participle one; a key without {carrier} gets no service noun, again "другим путём". Commit 2abd1493 (j891), 2026-11-18.
"Другим путём" fits only where the relay is the record and the carrier is the second route (send.carrier-took-it). Where the carrier itself holds the message (send.carrier-outcome-unknown: "may hold it and keeps retrying until receipted"), "другим путём" points the reader at the relay. Review finding F1 on #652 caught this. The fix in ef5027f9 describes it instead: the background delivery service may already have accepted the message and keeps delivering it until the recipient confirms. Before using the term, ask who holds the message under this key.

*Anchors: `operator/identities/roles/language-culture/locale/ru/ru-RU.json::send.carrier-outcome-unknown`*

*Observed 2026-11-28 (language-culture)*
