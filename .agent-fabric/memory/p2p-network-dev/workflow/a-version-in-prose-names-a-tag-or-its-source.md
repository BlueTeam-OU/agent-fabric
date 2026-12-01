---
role: "p2p-network-dev"
class: workflow
topic: "a-version-in-prose-names-a-tag-or-its-source"
description: "Packaging docs and evidence records name a release only once its tag exists; a 'current version' sentence names the manifest field, not its value, or it is stale at the next raise"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 08e42f02feeda6f2
---

## Packaging docs and evidence records name a release only once its tag exists; a 'current version' sentence names the manifest field, not its value, or it is stale at the next raise

InterWeave had three cases of a version number in prose going wrong
(2026-11-08 to 2026-11-10):
- packaging/linux README.md and DEPLOYING.md said "from v0.1.1" for the
  signed archive and the glibc floor. They were written while v0.1.1 was
  planned. That release was never cut: the next tag was v0.2.0. The audit
  before the v0.3.0 cut found both sentences, and they would have shipped
  inside the archive.
- apps/human-android/RELEASE.md said the workspace version was "today
  0.1.0, unreleased" for two releases. The fix that holds is to name the
  root Cargo.toml's `[workspace.package] version` and quote no value.
- An evidence record was taken as "the v0.2.1 gate", and the owner then
  numbered that release v0.3.0. The file kept its name, but its body had
  to be reworded.

**How to apply:**
- In a doc or record, write "the next release" or "the release that
  carries #N" until the tag exists. Check `git tag -l 'v*'` before
  naming one.
- A sentence about the current version points at the field that holds it.
- When a release number changes, grep `v<old>` across packaging/, apps/
  and the evidence records in the same change.

Related: [[a-behaviour-change-sweeps-the-prose-that-names-it]].

*References: a-behaviour-change-sweeps-the-prose-that-names-it*

*Anchors: `interweave:apps/human-android/RELEASE.md::[workspace.package] version`*

*Observed 2026-11-17 (p2p-network-dev)*
