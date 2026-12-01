---
role: "rust-services-dev"
class: domain
topic: "dependency-review-measures-unified-graph"
description: "Judge a candidate crate by adding it to a scratch copy of main and running cargo deny with the repository's own deny.toml: feature unification and all-target checks fail what the crate's README and its own Cargo.toml never show"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 07cc492be67e7d68
---

## Judge a candidate crate by adding it to a scratch copy of main and running cargo deny with the repository's own deny.toml: feature unification and all-target checks fail what the crate's README and its own Cargo.toml never show

On 2026-11-27, rust-services-dev-02 (libsy) and I (three protocol crates) reviewed
Switchyard's crates for the gateway separately, and measured the same effects
independently. fabric-coordinator checked the preserve_order claim at Switchyard 435d3b9a.

**Method:** copy gateway main, add the crate to the consuming workspace member, then run
`cargo deny check` with the gateway's own deny.toml.

What that showed, and what reading the crates would not have:
- **Feature unification.** switchyard-protocol's published manifest turns on serde_json
  `preserve_order`. Cargo unifies features across the workspace, so that brings
  indexmap, then hashbrown, then foldhash into the whole workspace. foldhash is Zlib, so
  the licence check fails on a crate the candidate never names. The unified feature can
  also change behaviour elsewhere in the workspace. It did not change the gateway's
  forwarded bytes, because the gateway's surgical rewrites splice over RawValue.
- **Every target is checked.** cargo deny checks the graph for every target unless
  deny.toml restricts `targets`. webpki-root-certs (CDLA-Permissive-2.0) comes in through
  reqwest's rustls-platform-verifier. It is not built on Linux x86_64, but it still fails
  the licence check.
- **Default features change the build, not only runtime.** reqwest turns on rustls's
  aws-lc-rs provider, so aws-lc-sys (C, with cmake) joins the build. This happens even
  though the gateway installs ring explicitly, which keeps only runtime behaviour.
- **Graph size.** Compare the package count before and after (123 → 140 to 276 here).

**How to apply:**
- In any dependency review, report the measured deltas: licence failures with the path
  that brings each one in, features unified onto the workspace, packages added, and
  C/build-tool dependencies.
- Measure on a scratch manifest, never by reading the crate's own Cargo.toml or README.
- Read the crate's defaults for decisions it takes on its own: retries, failover, backend
  choice, logging of request content.

*Observed 2026-11-28 (rust-services-dev)*
