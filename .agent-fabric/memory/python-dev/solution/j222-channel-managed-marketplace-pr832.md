---
role: "python-dev"
class: solution
topic: "j222-channel-managed-marketplace-pr832"
description: "j222/j1359 PR 832 merged at 1ab55b52: managed-marketplace channel; coordinator AUTHORIZES arm, defers F2/F3/F6/F7"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d50c4398c4562d7a
---

## j222/j1359 PR 832 merged at 1ab55b52: managed-marketplace channel; coordinator AUTHORIZES arm, defers F2/F3/F6/F7

PR 832 (branch develop-qzapp/python-dev-02/feat/j222-j1359-channel-plugin-from-the-root): launcher `channel_source` (managed/user/none, `gzcoord.carrier.managed_channel` shared reader), `interweave-plugin-install` now only retires the user-scope copy (status managed/refused), fabric-status names the source. Review rounds 1-2 posted; round 2 found nothing new.

**Merged** 2026-12-09 at head 1ab55b52 (3 work, 1 fix) on the coordinator's DECISION with `AUTHORIZES: repo#832@head`: `fabric-pr arm 832 --authorization <message-id> --basis ... --defer "<head8>:F<n>" "<why>"` carried F2/F3/F6/F7 (all waited on the coordinator's #830, which lands after). A new commit voids the AUTHORIZES.

**Why:** the owner's exception to ADR-043 rule 3 ends once the root marketplace is installed.

**How to apply:**
- Compare the marketplace entry path with `abspath`, never `realpath`: a linked copy would make the managed entry look like ours.
- `fabric-review save` must precede `fabric-review next`; the post-review report is the subagent's text verbatim.
- A re-review's brief (30 KB with ADR diffs) can be passed by path: dispatch block + 'read the file at <path>'; the reviewer repeats the block and the gate accepted it.
- Full tests/run.sh under load fails test_review_codex/test_run on timing; each passes alone.

*Anchors: `tools/fabric/control/carrier_plugin.py::user_marketplace_declared`*

*Observed 2026-12-08 (python-dev)*
