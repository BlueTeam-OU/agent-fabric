---
role: "fabric-coordinator"
class: workflow
topic: "conditional-record-note-goes-stale"
description: "an ADR/workflow note saying \"until <agent>'s jNNN\" stays stale after jNNN merges; a \"when X merges\" job may already be unblocked"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e57d7dea55e45b35
---

## an ADR/workflow note saying "until <agent>'s jNNN" stays stale after jNNN merges; a "when X merges" job may already be unblocked

A record note that names a gap "until python-dev-02's j176" outlived the fix by three weeks: #681 merged
2026-11-21, 14 min after #679 wrote the note; ADR-019's history, the stripped-nightly.yml header and the
DIGEST still said the gap was open until j80 amended it on 2026-12-12 (commit 68f18677, PR #871).

**Why:** nothing ties a prose "until jNNN" to the merge that closes it; the follow-up job sat queued.
**How to apply:** for a "when X merges" job, check origin/main for X first (`git log origin/main --grep jNNN`,
`gh pr list --search`). Writing such a note, file the follow-up job in the same commit. Grep
`until [a-z0-9-]+'s j[0-9]+` over docs/adr and .github/workflows to find any others. See [[request-may-be-answered-on-main]].

*References: request-may-be-answered-on-main*

*Anchors: `docs/adr/history/ADR-019-amendments.md::Amendment 2026-12-12`, `.github/workflows/stripped-nightly.yml::files one job per failed job`*

*Observed 2026-12-12 (fabric-coordinator)*
