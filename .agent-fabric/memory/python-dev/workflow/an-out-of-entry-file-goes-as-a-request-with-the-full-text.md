---
role: "python-dev"
class: workflow
topic: "an-out-of-entry-file-goes-as-a-request-with-the-full-text"
description: "A file outside python-dev's entry: a patch in a REPLY queues nothing; send a REQUEST with key, reader, exact text and locales, push the branch first, and check locale lint before opening"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 238c8194ac1ea5cf
---

## A file outside python-dev's entry: a patch in a REPLY queues nothing; send a REQUEST with key, reader, exact text and locales, push the branch first, and check locale lint before opening

A fix line that names a new command needed an en-US text outside python-dev's authority entry; the commit hook refuses it. A patch sent in a REPLY queued nothing on the coordinator's list; only a REQUEST (key, reader, exact text, locales needed) does, and the branch must be pushed first. Lint's wire-word check fails the other locales the moment en-US carries an identifier they lack: the locale lines are required for the PR, not optional. This cost a day of waiting on an unqueued REPLY.

**How to apply:** out-of-entry file -> REQUEST with the full text; push the branch first; check locale lint before opening. `fabric-pr arm --dry-run` printed the count rule (1 or more, arms at the review gate), so my own review gate armed. A stray `gzcoord-inbox ... &` from the shell is a detached watch that swallows deliveries; `--replace` ends it. Carried: the two locale texts are not pinned by a test beyond lint.

*Observed 2026-12-13 (python-dev)*
