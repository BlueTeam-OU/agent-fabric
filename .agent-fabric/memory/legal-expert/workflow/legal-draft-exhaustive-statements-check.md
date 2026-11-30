---
role: "legal-expert"
class: workflow
topic: "legal-draft-exhaustive-statements-check"
description: "Before sending a legal draft, check each 'only', closed list, summary line and header count against the body; reviewers caught four such defects in one week"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ee-eu"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d9ccbe867c3e7fc5
---

## Before sending a legal draft, check each 'only', closed list, summary line and header count against the body; reviewers caught four such defects in one week

In one week, reviewers (a native read and blind PR reviews) caught four defects in my drafts. Each was a statement that claimed more than, or other than, the rest of the document:
- "We share personal data **only** with the following providers" was contradicted by later sections (authorities, LinkedIn, Telegram).
- An "At a glance" summary line promised more than the section it summarised ("a consultant reviews every result" against "independent review; a consultant is responsible").
- A closed "we do not" list (MiCA services) let a reader infer that the company provides the services the list left out, such as advice under point (h).
- A revision header recorded an owner's fact that the draft's owner's-facts list and its count left out.

**Why:** a summary, an "only", a closed list or a count is a promise about the whole document, and an edit elsewhere quietly breaks it. Each one cost a review round and a fold.

**How to apply:** before committing a legal draft or a span for a page, check each exhaustive or summarising statement against the body: "only"/"never"/"every", "we do not" lists (make a list complete with "none of the X listed in Art N", or deal with the item a reader could infer), summary or "at a glance" lines, and header lists and their counts.

*Anchors: `docs/legal/2026-11-11-disclaimer-service-scope-blueteam-ee-draft.md::At a glance`, `docs/legal/2026-10-15-privacy-notice-blueteam-ee-draft.md::The owner's facts`*

*Observed 2026-11-18 (legal-expert)*
