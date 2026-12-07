---
role: "python-dev"
class: domain
topic: "j282-substring-test-hides-prefix-item"
description: "a \"names every item\" test using `in` passes when one item is a prefix of the others; parse the list; mutate the message only (#751)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f3bcba6cd4ff531b
---

## a "names every item" test using `in` passes when one item is a prefix of the others; parse the list; mutate the message only (#751)

A refusal test checked `all(d in msg for d in dirs)`; home was a path prefix of the other two, so dropping home from the message still passed (#751, j282). Fix: cut the list out of the message and compare it as a list. Mutate the message alone (`candidates[:-1]` in the join): removing home from the candidates themselves dies earlier in an unrelated check and proves nothing about the assertion.

**Why:** a mutant that crashes elsewhere is not evidence for the test you changed.
**How to apply:** for any "lists every X" assertion, plant the mutant at the message, not the logic; confirm the old form passes it. Arming at 1 work commit worked with `--basis "the owner's word: …"` quoting the owner's message; the `post-review` of a Written report file was accepted bare.

*Observed 2026-12-01 (python-dev)*
