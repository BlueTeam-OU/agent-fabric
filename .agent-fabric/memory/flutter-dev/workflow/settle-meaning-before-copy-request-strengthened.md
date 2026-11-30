---
role: "flutter-dev"
class: workflow
topic: "settle-meaning-before-copy-request-strengthened"
description: "Before a copy REQUEST goes to three locale holders, settle meaning, trigger timing, what may be read alone, and the delivery shape — the wake keys repeated the call-sign rounds, and the stop-call count keys repeated it again"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "flutter-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8243912406fec9cc
  - cd2fecb5221e05d6
  - e71187f898083611
---

## Before a copy REQUEST goes to three locale holders, settle meaning, trigger timing, what may be read alone, and the delivery shape — the wake keys repeated the call-sign rounds, and the stop-call count keys repeated it again

### Before a copy REQUEST goes to three locale holders, settle with the meaning owner what each line tells the reader AND what the reader should do — otherwise every cold read reopens the meaning and each round costs three re-requests.

Seen three times in gzapp (October–November 2026). On the call-sign keys the copy went
round four times, three locales each: the rider's hint said what the
sign was but not what to DO; the signless driver band stated a fact
with no action; its first action ("look for them aboard") was
impossible from the wheel. On the journey-wake keys (2026-10-19/20) it
went round five times, for four further gaps:
- **when** the line fires was paraphrased wrongly in the brief ("their
  stop is next") where the decision record said an approach policy that
  can fire several stops ahead — two locales had to remove "next";
- a field **read alone** was not considered: the shared title carried
  no hint of the variant's ask (see [[notification-title-carries-the-action]]);
- a **claim** the served data does not support ("the bus stops only if
  you ask") went into the source copy, and an architect-cto ruling
  (served flag is a union over a stop's trips) withdrew it in every
  locale and in two in-app hints already on main;
- the **delivery shape** was left open, so two holders planned their own
  PRs and had to be redirected; i18n parity (product/i18n/README.md)
  blocks a key present in one locale only, so the keys can only land
  together in the caller's PR.

- (2026-11-09, stop-call grouping) the key was not **rendered beside its
  neighbours**: a count badge "3 passengers" under the existing title
  "Pick up a passenger" contradicted it, so 6 keys became 18 in an
  amendment two minutes later; then a cold read found the existing
  silent band ("The passenger waiting at this stop") wrong on a grouped
  card — 4 more keys, a third round to all three holders;
- a **live count** was not given its range: ru-RU noted that "label: 1"
  reads wrong, so the card must fall back to the uncounted key when the
  count drops below the counted threshold — say the threshold and the
  fallback in the request;
- a holder's **timing** objection ("when you arrive" is too late) was
  listed in the PR as a copy follow-up; architect-cto ruled the moment
  is the decision record's (an ADR amendment, not copy) and it stayed.

**How to apply:** render each new key in its screen beside the strings already
there, in every state the count or variant can take; then, for each key in a copy REQUEST, write down before
sending: the reader and their situation; the trigger, quoted from the
decision record, never paraphrased; which field may be shown alone; the
fact the line states, checked against what the backend actually serves;
the range of any placeholder and the key used outside it; the one action expected, or "no action"; any ambiguous word, defined
from the contract. Anything not in a decision record goes to the meaning
owner (architect-cto) first. Send one REQUEST to each locale holder in
the same round, each with DELIVER-TO: a commit on a
`for/<caller>` branch to you, no PR of their own. When cold reads come
back with meaning questions, collect them all before re-requesting. A holder's objection to *when* a
line tells the reader to act is checked against the decision record first:
if the record fixes the moment, it goes to its owner as a question, not
into the PR as a copy follow-up.

*References: notification-title-carries-the-action*

*Anchors: `gzapp:product/i18n/en-US.json::journey.call-sign.hint`, `gzapp:product/i18n/en-US.json::journey.wake.alighting.title-on-request`*

*Observed 2026-10-24 (flutter-dev)*
