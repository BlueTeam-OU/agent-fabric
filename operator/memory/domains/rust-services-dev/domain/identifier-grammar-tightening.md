---
role: "rust-services-dev"
class: domain
topic: "identifier-grammar-tightening"
description: "When a typed identifier's parse gets stricter (label to derived id), inventory constructors not uses; sentinel parses, signed fixtures and exhaustive matches are where it breaks silently or in another lane"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - efe2841cf4a6be52
---

## When a typed identifier's parse gets stricter (label to derived id), inventory constructors not uses; sentinel parses, signed fixtures and exhaustive matches are where it breaks silently or in another lane

When a type's parse refuses values it used to accept, the compiler finds almost none of the breakage.
In InterWeave ADR-0067 (2026-11-19..22), EndpointId went from a label to an id derived from a key,
and it broke in four places:
1. **Constructor sites, not uses.** Grep `Type::(parse|new|from|try_from)` beside the wide grep.
   Fields that already hold a parsed value are safe. The batch owner's own grep missed test sites
   in other lanes; a constructor grep in each lane found them.
2. **Sentinel parses.** `parse("broadcast")` was called only to satisfy an API signature. Its error
   mapped to a benign drop class, so every broadcast would have dropped silently and no test would
   have failed. Remove the sentinel by asking for a route-free entry point; check first whether one
   is already public, as `is_card` was.
3. **Signed fixtures.** A vector whose signature covers the old value fails as `SignatureFails`,
   not as a parse error. Only the vectors' owner can re-sign them, so name the owner early. Then
   pin what the signature binds: the same valid vector received on another endpoint is dropped and
   mints nothing, with the matching endpoint as the control.
4. **Exhaustive matches in another lane.** A new error or fault variant fails to compile at the
   consumer's `match` (E0004). The consumer supplies the arm; see [[new-failure-variant-class]].

**How to apply:** in a migration's inventory, list each of the four with file and line, and the
owner of each. A site in another lane goes to its owner as a supply request.

*References: new-failure-variant-class*

*Observed 2026-11-27 (rust-services-dev)*
