---
role: "fabric-coordinator"
class: workflow
topic: "arm-dry-run-blocked-by-copy-guard"
description: "fabric-pr arm --dry-run on another repo is refused by the job-copy guard; read the arming-cache file instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 79a023cb2f3e9177
---

## fabric-pr arm --dry-run on another repo is refused by the job-copy guard; read the arming-cache file instead

The job-copy PreToolUse guard (ADR-037 rule 3) refuses `fabric-pr arm --dry-run`, both from inside another working copy and with `--repo <owner/name>`, because it treats the command as a commit or publish. Seen on j870, 2026-12-06. A read-back that doesn't need gate counts can use two sources: the merged policy in `~/.local/state/agent-fabric/agents/<login>/arming-cache/<owner>/<repo>.json` (`policy.commits`, which holds below_min_authority and authority_own_prs) and `gh api repos/<r>/rulesets/<id>`. Once no job is active, the same guard also refuses a plain `ls` whose arguments contain the text "fabric-pr", so its match is a substring test. The fix is queued as j1293. See [[arm-dry-run-minimum-after-review]].

*References: arm-dry-run-minimum-after-review*

*Anchors: `bin/fabric-pr::--dry-run`*

*Observed 2026-12-06 (fabric-coordinator)*
