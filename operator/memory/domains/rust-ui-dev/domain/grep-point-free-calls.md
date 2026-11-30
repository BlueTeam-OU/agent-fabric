---
role: "rust-ui-dev"
class: domain
topic: "grep-point-free-calls"
description: "Before claiming a function has no callers, grep for its point-free uses (`.map(Type::fn)`) too, not only `fn(`"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 6b0a83e5d95fae5b
---

## Before claiming a function has no callers, grep for its point-free uses (`.map(Type::fn)`) too, not only `fn(`

A grep for `EndpointId::parse(` reported human-store free of the transitional parser. Three `.map(EndpointId::parse)` calls in crates/human/store/src/store.rs (:2157, :2201, :2294) were still there. p2p-network-dev-01 found them after my supply cf88710ed was folded (j127, 2026-11-23).

**Why:** a function passed by name has no `(` after it, so `fn(` misses it. The acceptance I agreed to ("git grep finds nothing") was then met only on paper.

**How to apply:** when removing or replacing a function, search for `Path::fn([^_a-z]|$)` with `git grep -nE`, which matches both calls and point-free uses. Better still, delete the function locally and let the compiler list every user before reporting "none left". The same goes for briefing an agent: give it the wide pattern, not `fn(`.

*Observed 2026-11-23 (rust-ui-dev)*
