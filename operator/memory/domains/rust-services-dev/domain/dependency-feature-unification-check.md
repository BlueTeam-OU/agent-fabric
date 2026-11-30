---
role: "rust-services-dev"
class: domain
topic: "dependency-feature-unification-check"
description: "A candidate dependency can flip features on the gateway's own crates (serde_json preserve_order, tokio full); check cargo tree -e features before judging it"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric-gateway"
    working_copy: "agent-fabric-gateway"
derived_from:
  - 424a1e672283fa06
---

## A candidate dependency can flip features on the gateway's own crates (serde_json preserve_order, tokio full); check cargo tree -e features before judging it

A new dependency is judged against the gateway's whole graph, not only its own subtree.

Cargo unifies features, so a dependency's feature request turns that feature on in the single copy of the crate that every workspace crate uses. Two examples from switchyard-libsy 0.4.0, found in the j93 review (gateway PR #101, `architecture/research/reuse-review-switchyard-libsy-2026-11.md`):
- **serde_json `preserve_order`.** It changes `serde_json::Map` from a BTreeMap to an IndexMap in every crate. Key order in any JSON the gateway re-serializes changes, and text-compared fixtures can break.
- **tokio `full`.** It overrides the workspace's `default-features = false`.

Recipe:
1. Add the candidate to a scratch copy of main, keeping the committed `Cargo.lock`.
2. Run `cargo metadata`. It adds packages without upgrading any; check the lock diff for removed or changed entries.
3. Run `cargo tree -i <crate> -e features` to see which features the candidate turns on.
4. Run `cargo deny --locked check` against the gateway's own `deny.toml`.

Do not use `cargo generate-lockfile` in step 2: it re-resolves everything.

*Observed 2026-11-27 (rust-services-dev)*
