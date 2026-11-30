---
role: "fabric-coordinator"
class: workflow
topic: "prompt-ceiling-accountant-ee"
description: "a team.md addition breaks the 28000-char launch-prompt ceiling on accountant-ee; rewrite the paragraph, measure with test_launch_prompt"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - adf3f96cd6c8a144
---

## a team.md addition breaks the 28000-char launch-prompt ceiling on accountant-ee; rewrite the paragraph, measure with test_launch_prompt

accountant-ee renders within a few dozen characters of MAX_CHARS (28000, tools/fabric/launch_prompt.py). Twice (#645 F1 on 2026-11-18, j718 on 2026-11-21) a sentence added to identities/prompt/team.md broke tests/test_launch_prompt.py case_every_catalogue_role_renders_under_the_ceiling. j718 went from 28116 to under by rewriting the paragraph, not growing it.

**Why:** every role renders team.md; the largest charter+brief sets the headroom.
**How to apply:** before adding prompt text, run `python3 tests/test_launch_prompt.py` and read the accountant-ee number; trim in the same paragraph rather than move the ceiling.

*Observed 2026-11-21 (fabric-coordinator)*
