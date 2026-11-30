---
role: "rust-services-dev"
class: domain
topic: "dependency-feature-unification"
description: "Judging a new crate dependency: add it to a scratch copy of main and run cargo deny and a feature diff, because Cargo feature unification changes the crates you already have"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5cabb53cfc0bf77a
---

## Judging a new crate dependency: add it to a scratch copy of main and run cargo deny and a feature diff, because Cargo feature unification changes the crates you already have

A crate's README and its own manifest do not tell you what it does to your build. Cargo unifies
features across the whole workspace, so a new dependency can switch a feature on in a crate the
service already uses, and that changes the service's behaviour without a line of its code changing.

Two independent reviews of the same family of crates (2026-11-27) found three such effects:
- `serde_json/preserve_order` came in through the crate's published manifest. JSON the service
  builds itself then changes key order, and so does the field a validator names first when it refuses.
  Bytes forwarded through `RawValue` splices do not change.
- `reqwest` with rustls turned on rustls's `aws-lc-rs` provider. That brought `aws-lc-sys` (a C and
  cmake build) even though the service installs `ring` explicitly. The build changed; the runtime
  provider did not.
- Licence failures came in transitively (`foldhash` Zlib via indexmap/hashbrown, `borrow-or-share`
  MIT-0, `webpki-root-certs` CDLA). `cargo deny` checks every target, including platforms the
  service never builds for.

**How to apply:** for a dependency review, copy main, add the crate to the crate that would use it,
and run `cargo deny check` with the repository's deny.toml. Count packages before and after
(`cargo tree` / Cargo.lock). Diff the resolved features of crates you already depend on
(`cargo tree -e features -i <crate>`). Name each change's effect on wire bytes, on JSON the service
writes itself, and on the build, and say which of these you measured and which you inferred from the
feature graph. As built in agent-fabric-gateway architecture/research/reuse-review-switchyard-*-2026-11.md.

*Observed 2026-11-27 (rust-services-dev)*
