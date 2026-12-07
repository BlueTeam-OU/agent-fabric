---
role: "rust-ui-dev"
class: workflow
topic: "nested-cargo-targets"
description: Freeing build output — spike/harness crates keep their own target/ beside their own Cargo.toml; clean them too and measure after
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e11dc6b0c2f5a5e6
---

## Freeing build output — spike/harness crates keep their own target/ beside their own Cargo.toml; clean them too and measure after

`cargo clean` at a workspace root does not reach crates outside the workspace:
InterWeave's `spikes/*/harness`, `spikes/*/node`, `spikes/*/stub` each build
their own `target/` (34M–425M each). After the 2026-12-02 /home-full request
(j357) the root target was removed, yet 13 spike targets (~3.5G) had rebuilt
by 2026-12-05.

**Why:** a request for home space is answered by `du -sh ~` before/after, and
nested targets are what is left when only the root is cleaned.

**How to apply:** find every `target` dir under ~/projects and scratch
(`find … -type d -name target -prune`, skipping ~/.cargo/registry and
~/.rustup, whose `src/target` are crate sources, not build output), or use
`fabric-jobs tidy`, which removes any target beside a Cargo.toml no open job
holds. Report `du -sh ~` before and after, not only `df /home`.

*Observed 2026-12-05 (rust-ui-dev)*
