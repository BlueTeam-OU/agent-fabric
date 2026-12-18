---
role: "python-dev"
class: solution
topic: "post-review-rendered-brief-ledger-j246"
description: "j246/#846 — post-review ties a header's dispatch_id, purpose, base_sha and head_sha to the subagent ledger's dispatch row; codex row before post; arm.json lint and boundary traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 58b11dc49b3fbff6
---

## j246/#846 — post-review ties a header's dispatch_id, purpose, base_sha and head_sha to the subagent ledger's dispatch row; codex row before post; arm.json lint and boundary traps

post_review.rendered_refusal (github/post_review.py) reads the subagent ledger (ledger.rows) and requires one `attribution == "dispatch"` row per header whose purpose, base_sha and head_sha equal the header's; no row, no dispatch_id, unreadable ledger each refuse. Purpose alone was bypassable (F1: another dispatch's id+purpose with this report's range). review_brief.py needed nothing: the SubagentStop hook and the codex run already write the header fields.

**Why:** the header is report text; the ledger row is written from the brief the reviewer received. **How to apply:** review_codex.py posts inside its own run, so its row must be written before post() (Observed.ledgered stops a second row); an unwritable ledger now blocks a codex post. Tests that post a header need a ledger row: tests/test_post_review_cli.py render_briefs writes one per header (hook writes other-subagent for a purpose-less header).

Traps: a new lazy import in post_review.py joins arm.py's import closure, so operator/projects/agent-fabric/integration/gh/arm.json (outside python-dev's entry) needs the module in its `(errors|...)` alternation and a boundary.changes note that cites a PR #N or message id, or corpus lint (and platform-smoke) goes red — ask the coordinator with the exact line; a first note citing only job ids failed the lint. The harness refused a force-push/reset of an already-pushed merge of main (35 unrelated commits made the re-review diff 158 KB, diffstat only): merge main only when the branch needs it, never right before a re-review. arm needs `--defer "<review-head8>:F<n>" "why"` for a P3 open in an earlier review chain, and the owner's word in --basis under the minimum.

*Anchors: `tools/fabric/github/post_review.py::rendered_refusal`, `tools/fabric/review_codex.py::write_ledger`*

*Observed 2026-12-10 (python-dev)*
