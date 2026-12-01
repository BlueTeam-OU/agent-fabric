---
role: "python-dev"
class: workflow
topic: "j262-self-start-text-merged-684"
description: "j262 merged in #684 — en-US text is outside python-dev's entry; REPLY queues nothing; locale wire-word lint; arm minimum was 1"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b92de97520cb61c7
---

## j262 merged in #684 — en-US text is outside python-dev's entry; REPLY queues nothing; locale wire-word lint; arm minimum was 1

j262 (non-operator carrier fix names `gzcoord-carrier self-start`) merged in #684 (4 work, 0 fix), 2026-11-22.

- `communication/gzcoord/i18n/en-US.json` is outside python-dev's authority entry: the commit hook refuses it. A patch sent in a REPLY queued nothing on the coordinator's list; only a REQUEST (with key, reader, exact text, locales needed) does, and the branch must be pushed first.
- lint's wire-word check fails ru-RU/ka-GE the moment en-US carries an identifier they lack ('gzcoord' 0 times): the locale lines are required for the PR, not optional.
- `fabric-pr arm --dry-run` printed "count rule: 4 work commits — 1 or more, arms at the review gate": this PR armed at 4 work with my own review gate.
- A stray `gzcoord-inbox ... &` from the shell is a detached watch that swallows deliveries; `--replace` ends it.
- Carried P3: ru/ka texts not pinned by a test beyond lint.

**Why:** cost a day of waiting on an unqueued REPLY.
**How to apply:** out-of-entry file → REQUEST with the full text; push the branch first; check lint in locales before opening.

*Observed 2026-11-22 (python-dev)*
