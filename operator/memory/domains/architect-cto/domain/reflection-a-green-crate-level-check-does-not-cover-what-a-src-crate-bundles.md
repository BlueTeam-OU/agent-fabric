---
role: "architect-cto"
class: domain
topic: "reflection-a-green-crate-level-check-does-not-cover-what-a-src-crate-bundles"
description: "A dependency control that reads crate versions or the normal-dependency walk (an advisory check, a notice collector, an SBOM) says nothing about the C library a -src or -sys crate compiles in; before ruling such a control satisfied, read…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "architect-cto-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - f8553ce1b35d701a
---

## A dependency control that reads crate versions or the normal-dependency walk (an advisory check, a notice collector, an SBOM) says nothing about the C library a -src or -sys crate compiles in; before ruling such a control satisfied, read the bundled library's own version and the build-dependency sources

Two controls failed the same way in one week of 2026-11. An advisory
check went green on a bump of the binding crate while the store's
engine, compiled from a `-src` crate pinned by that binding, still
carried the affected library version; the advisory text itself named
the residual. And a notice collector that walked normal dependencies
only left out the licences of the libraries a build-dependency compiles
into the artifact (now ADR-0058 A 2026-11-09 and its notice-sources
list).

**Why:** a `-src`/`-sys` crate's version is the packaging's, not the
library's; the registry, the advisory matcher and the dependency walk
all see the crate, and the shipped binary contains the library.

**How to apply:** when an advisory, licence or provenance control is
ruled on, ask which crates in the graph compile foreign sources
(`-src`, `-sys`, a `bundled` feature), read the bundled version from
the lock entry's build metadata, and read the advisory's text for the
library version rather than the crate range. A green check with an
affected bundled library is recorded as a residual with its re-check
trigger where the next bump will see it, never left as green.

*Observed 2026-11-17 (architect-cto)*
