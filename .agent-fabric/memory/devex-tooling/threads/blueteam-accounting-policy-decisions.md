---
role: "devex-tooling"
class: threads
topic: "blueteam-accounting-policy-decisions"
description: "j345 split into j346 (settings policy) and j347 (CI); owner chose auto mode, required check \"fabric\", accountant-ee min 1"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6b78685bbe6cdcb8
---

## j345 split into j346 (settings policy) and j347 (CI); owner chose auto mode, required check "fabric", accountant-ee min 1

j345 (REQUEST 01a1ea55, import of BlueTeam-OU/blueteam-accounting) was split on 2026-11-17 because the job guard
refuses commits outside a job's own working copy (see [[settings-repo-job-needs-own-working-copy]]):
- j346, in ~/projects/agent-fabric-settings-BlueTeam-OU: AGENT_FABRIC_REF >= 74fb25d3, plus repos/blueteam-accounting.json.
- j347, in ~/projects/blueteam-accounting (cloned 2026-11-17; it held only an initial README commit, fe53f47): the CI.

The owner answered in session on 2026-11-17: **mode auto** (a ruleset; arm.json says every change is a PR),
**required_checks [{context: "fabric", app: "github-actions"}]**, and **commits.roles accountant-ee min 1**.
The CI job in j347 must be `name: fabric` so that it matches the policy. Apply the policy only after j347's CI merges.
The CI follows the owner's .agent-fabric/ PR (fabric-ref) in that repository.
Use InterWeave ci.yml `tree-checks` (the fabric-ref read, then a checkout of the public BlueTeam-OU/agent-fabric,
moved to RUNNER_TEMP, then python_pin install) as the model.
Neither stated model worked: blueteam.brand is direct with no CI, and blueteam-fabric has no policy file
(so it runs on the fleet default).
REPLY 01a1ea5c sent to the requester. j345 is blocked on j346 and j347 and ends with verify plus a REPLY naming both PRs.

*References: settings-repo-job-needs-own-working-copy*

*Observed 2026-11-17 (devex-tooling)*
