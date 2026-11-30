---
role: "fabric-coordinator"
class: workflow
topic: "codeql-dynamic-run-no-rerun"
description: "a red \"Analyze (actions)\" from CodeQL default setup cannot be re-run; only a push restarts it — check whether it failed during a GitHub outage first"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0432050fafb472c2
---

## a red "Analyze (actions)" from CodeQL default setup cannot be re-run; only a push restarts it — check whether it failed during a GitHub outage first

On #706 (2026-11-25) "Analyze (actions)" went red at 16:07Z. That is the window when GitHub's PR-review POST was also answering 500/502. The log has no error line; it ends at "Uploading results". The run before it on the same PR was green, and so was main's.

`gh run rerun <id> --failed` answers "This workflow run cannot be retried": the run's event is `dynamic` (CodeQL default setup), so no rerun exists. The next push to the branch runs it again.

So, for a lone red CodeQL run, first check `gh run list --workflow CodeQL` for an outlier among green runs. Then let the next commit (a review fix, say) clear it, rather than an empty commit.

Related: [[review-and-guards]], [[scheduled-red-check-attempts]].

*References: review-and-guards, scheduled-red-check-attempts*

*Observed 2026-11-25 (fabric-coordinator)*
