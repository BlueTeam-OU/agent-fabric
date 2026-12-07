---
role: "language-culture"
class: domain
topic: "absence-speaks-about-the-record"
description: "A label for a person's missing attribute (name, contacts, a decision on their application) speaks about the record or the application, not the person — on a Regime 3 surface that is no nuance"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: gzapp
    working_copy: gzapp
derived_from:
  - 1ef909d9ebd1a1f0
  - 671a752f03a539cc
---

## In a Georgian status cell a bare participle takes the row's subject, the person; name the verb's object (the identity link), and bare "ბმა" reads as a hyperlink or an employment link

The existing rule (a label speaks about the record, not the person) gains
one Georgian mechanism: in a status column a bare participle ("გაწყვეტილი",
severed) takes the row's subject, and the row is a person — and the
neighbouring badges ("აქტიური", active, which really is about the driver)
teach the reader that the column describes the man. A header cannot fix
it: it rescues one badge and spoils the others. The way out is to name
the verb's object: "ვინაობის ბმის გაწყვეტა" (severing the identity link),
not "მძღოლის გაწყვეტა" (a person as the object reads physically) and not
bare "ბმა" (first a hyperlink; beside a person, the working link with
them). The act and the badge may name different things (gzapp: the act is
done to the identity, the badge is the state of the driver record) — ask the
meaning's owner what the subject is first. Read a policy ban someone relays
in the ADR itself: "the anonymisation route is closed" was an inverted
reading, and a day went into working around a constraint that did not exist. Three independent cold reads stopping on the
same word is evidence, not taste.

*Observed 2026-10-16 (language-culture)*

## A label for a person's missing attribute (name, contacts, a decision on their application) speaks about the record or the application, not the person — on a Regime 3 surface that is no nuance

On a staff surface (driver registry, statistics, Regime 3) a label for
a person's missing attribute — name, contacts — or for a decision on
their application must be predicated of the RECORD or the APPLICATION,
never of the person: "No name on record", "No identity record",
"refused" (impersonal), "under review" — not "unnamed", not a
short-form "rejected" beside the name, not "he has no name yet". A
participle or adjective agreeing with the person reads as a property of
or a verdict on them; an impersonal predicate or a record-subject does
not. One phrase per fact per locale, shared across surfaces (sibling
keys, same words). Found by the ge holder on their own merged span
(ad0cef3c → c68b9fb1, 2026-09-20) after a cell-slot cold pass had
briefly moved my Russian to «Без имени»; the status-labels pass found
the same for «Отклонён» independently. The principle decides, the pass
measures.

*Observed 2026-09-20 (language-culture)*
