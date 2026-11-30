---
role: "architect-cto"
class: domain
topic: "reflection-a-bound-that-protects-a-ceiling-is-stated-on-the-thing-that-overflows"
description: "A contract bound that exists to keep a renderer or resource under a hard ceiling is stated as an invariant on the thing that overflows, enforced by measuring it; a count (characters, lines, clusters) stays only as the person-facing…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "architect-cto-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 575b9e2ca7e78ac3
---

## A contract bound that exists to keep a renderer or resource under a hard ceiling is stated as an invariant on the thing that overflows, enforced by measuring it; a count (characters, lines, clusters) stays only as the person-facing figure, never as the proxy for the ceiling, and each counted term is defined by what the client draws

The chat contract's Bounds bullet was ruled four times in four days
(2026-11-04..07), each ruling a count meant to keep a drawn item under
the desktop renderer's 16-bit pixel ceiling, each defeated by the next
shape: a source-character count missed links and images, parse lines
missed hard breaks and line separators, a display scale multiplied the
extent, wide glyphs passed every figure. It ended only when the
invariant was put on the drawn item itself (a logical-pixel extent per
item, split by measure) and the figures were kept as what a person is
told. The contract and ADR-0050 rule 2 hold the ruling; this is the
general form.

**Why:** a count predicts an extent only for one font, one scale and
one script; every input the prediction did not model is a new review
finding, and the rounds do not converge.

**How to apply:** when a limit protects a ceiling (pixels, bytes of a
frame, memory), write the invariant in the ceiling's own unit on the
object that overflows and name where it is measured; offer a count
only as the explanation shown to a person, saying it is not the gate.
Define each counted term by the client's drawing (a drawn line, a
drawn cluster), not by the source format's grammar. A second ruling on
the same bound is the signal to stop adjusting the count.

*Observed 2026-11-17 (architect-cto)*
