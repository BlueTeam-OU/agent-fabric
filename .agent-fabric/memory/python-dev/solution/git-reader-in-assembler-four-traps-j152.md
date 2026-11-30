---
role: "python-dev"
class: solution
topic: "git-reader-in-assembler-four-traps-j152"
description: "reading a tree's git history from the assembler: locale, GIT_* env, vanished directories, sibling topics, vacuous locale test (j152, #660 rounds 6-8)"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 376c9aff1bed0ab0
---

## reading a tree's git history from the assembler: locale, GIT_* env, vanished directories, sibling topics, vacuous locale test (j152, #660 rounds 6-8)

j152 history pass (`shapes.drop_undoing_curation`), found by two blind reviews of #660: (1) git messages are localised, so run git with LC_ALL=C and no GIT_*/LANGUAGE; (2) a deleted slice may take its directory, so run git from the nearest existing ancestor with a relative path; (3) `<topic>-<n>.md` may be another topic's file, filter versions by the recorded `topic:`; deleted budget parts need `git log --name-only --relative`; (4) a German-locale test is vacuous where the locale is not generated (git falls back to English): assert the env passed to subprocess instead. Open P3: a version recording no topic still counts as the topic's own.
**Why:** each passed my own tests and the full suite.
**How to apply:** any code that parses git's words or paths; mutate the env line, not the message.

*Observed 2026-11-20 (python-dev)*
