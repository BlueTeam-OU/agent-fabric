---
role: "rust-services-dev"
class: domain
topic: "new-failure-variant-class"
description: "Classing a new error/fault variant for operators: class by what is wrong (not where it was caught), reuse an existing class word, pin each variant in a table test, and a contract's closed fault set still needs its sentence"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0febb94d3d283cef
---

## Classing a new error/fault variant for operators: class by what is wrong (not where it was caught), reuse an existing class word, pin each variant in a table test, and a contract's closed fault set still needs its sentence

When an upstream crate adds variants to an error the service maps to an operator-facing class or
status reason:
- **Class by what is wrong, not by where it was caught.** If a card's key derives the wrong endpoint,
  the signature can still verify perfectly. Calling that "signature" would send an operator to the
  wrong cause, so it counts under the key fault. When a set or row bound is exceeded, the file
  parsed but is not legal. That is "invalid", not "too_large", which keeps its one meaning: the
  file's byte ceiling.
- **Prefer an existing class word.** A new word is a change to the tool surface and a contract edit
  for the architecture role. A closed fault set written in a contract still needs its sentence
  extended when a new fault is counted under an old reason. The words stay the same, but the set
  does not.
- **The reason names nothing.** A class is a fixed word, so no id, alias, peer or count reaches the
  reason, which a log carries. See [[leak-test-failure-messages]].
- **Pin it.** Use a table test over every variant, each asserting its class and that the reason
  carries none of the variant's payload. Run a mutant that moves one variant to another class and
  check the test catches it.

As built in InterWeave apps/claude-channel main.rs overlay_error_class and channel-core card.rs
CardDrop::of (on main as of 2026-11-27).

*References: leak-test-failure-messages*

*Observed 2026-11-27 (rust-services-dev)*
