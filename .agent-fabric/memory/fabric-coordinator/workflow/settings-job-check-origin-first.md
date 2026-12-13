---
role: "fabric-coordinator"
class: workflow
topic: "settings-job-check-origin-first"
description: "Before working a queued agent-fabric-settings repos/*.json change, check origin/main and fabric-repo-policy verify — another role may already have landed it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "settings-blueteam"
    working_copy: "agent-fabric-settings"
derived_from:
  - bfbf1efbe79cc1a8
---

## Before working a queued agent-fabric-settings repos/*.json change, check origin/main and fabric-repo-policy verify — another role may already have landed it

j865 (2026-11-18) asked for repos/agent-fabric-gateway.json commits.below_min_authority and
boundary_authority -> architect-cto, authority_own_prs false, then an apply. devex-tooling had
already landed exactly that in agent-fabric-settings #12 (d573902, its j337), and
`fabric-repo-policy verify BlueTeam-OU/agent-fabric-gateway` reported "GitHub matches the arming
policy" (rc 0), so the job closed on #12 without a commit of its own.

**Why:** the commits.* authority fields are read by fabric-pr from the settings repo, not set on
GitHub, so apply has nothing to do for them; the only remaining step is the merge.

**How to apply:** for any settings-side job, `git fetch` and read `repos/<repo>.json` on origin/main
plus `fabric-repo-policy verify <owner/repo>` first; close on the merged PR if both already match.

*Anchors: `repos/agent-fabric-gateway.json::below_min_authority`*

*Observed 2026-11-17 (fabric-coordinator)*
