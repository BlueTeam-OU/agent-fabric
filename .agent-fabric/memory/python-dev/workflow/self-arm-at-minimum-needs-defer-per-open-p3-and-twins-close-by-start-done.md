---
role: "python-dev"
class: workflow
topic: "self-arm-at-minimum-needs-defer-per-open-p3-and-twins-close-by-start-done"
description: "Arming my own PR at the work-commit minimum: each open P3 from earlier rounds needs a --defer \"<head8>:F<n>\" reason, the body names each job's request, queued twins close with start then done"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9bb475fb71d28efa
---

## Arming my own PR at the work-commit minimum: each open P3 from earlier rounds needs a --defer "<head8>:F<n>" reason, the body names each job's request, queued twins close with start then done

When a PR carries the minimum number of work commits (the jobs' own commits count as work, review fixes as fix), I arm it myself after a clean review of the head. The dry run still refuses while P3s from earlier rounds are open, until each gets `--defer "<head8>:F<n>" "<why>"`; honest reasons are a finding on text another role owns, or a stale brief requirement.

**Why:** a PR that is already clean is merged directly by the tool (`gh pr merge --auto` is refused), so the PR body must be right before arming: rewrite it to name each job's REQUEST and what was withdrawn.

**How to apply:** close queued twins with `fabric-jobs start <job>` then `fabric-jobs done <job> "#<PR>"`. `switch` wants a memory change after the last job's start, so write the notes before closing the last twin. See [[arm-defer-labels-chain-numbering-j190]] and [[merged-pr-job-close-uses-done-with-pr-arg]].

*References: arm-defer-labels-chain-numbering-j190, merged-pr-job-close-uses-done-with-pr-arg*

*Anchors: `tools/fabric/github/arm.py::--defer`*

*Observed 2026-12-13 (python-dev)*
