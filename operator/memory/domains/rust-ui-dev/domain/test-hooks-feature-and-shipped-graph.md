---
role: "rust-ui-dev"
class: domain
topic: "test-hooks-feature-and-shipped-graph"
description: "Test-only hooks in Rust behind a cargo feature that no shipped build can resolve, and how to read the shipped feature graph (cargo tree -e normal -f '{p}|{f}', not -e features)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 98829c44616f3858
  - ed558fc59d88f629
  - f522039e8cd26695
---

## Test-only hooks in Rust behind a cargo feature that no shipped build can resolve, and how to read the shipped feature graph (cargo tree -e normal -f '{p}|{f}', not -e features)

When a UI acceptance check needs a hook (force a read failure, set a tiny ceiling, show a page
that is otherwise unreachable), put it behind a feature that the shipped binary cannot carry:
- declare `test-hooks = []` in the crate that holds the hooks; never in `default`;
- enable it only through a dev-dependency on the crate itself or from a test crate, never from a
  shipped binary's `[dependencies]` (cargo unifies features: one normal edge turns it on for all);
- gate the hook code with `cfg(feature = "test-hooks")`, so a shipped build contains none of it.
Prefer the model layer when a case is cheaper and complete there; the rendered proof is the gate's.

To show a shipped build does not carry it, read the RESOLVED features per package:
`cargo tree -p <bin> -e normal -f '{p}|{f}'` (and the Android library with the release's exact
cargo-ndk target/flags). `cargo tree -e features` shows a feature only where a dependent turns
it on, so a root package's own feature never appears there — a check built on it can pass a
binary that ships the hook. Say in the PR which cases are proven headless and which over the
platform's accessibility stack. In InterWeave this is now CI
(tools/checks/check_shipped_test_hooks.sh, #514); elsewhere, add the same guard with a mutation
self-test.

The guard holds features by NAME. A second test-only feature (in InterWeave, ui-slint's
`ui-trace`, the trace an e2e driver reads) escaped a guard that matched `test-hooks` alone: a
shipped crate's `[dependencies]` turning it on would have passed every check. When you add or
first rely on a test-only feature, put it in the guard's set with its own positive control in
the same change (InterWeave's check holds the set since PR 679, and refuses a listed feature no
member declares, so a rename moves the set too).

**Reflection, 2026-11-25..28:** an e2e that spawns the shipped daemon binary cannot reach a dev-only
hook, by design. Plan fail and block cases as in-process tests on a composed runtime behind the
real IPC server; a fault switch in a shipped binary (env var, flag) is a boundary decision for the
architecture role, never a peer's favour. Say in the PR body which cases are observed only below
the daemon.

*Observed 2026-12-01 (rust-ui-dev)*
