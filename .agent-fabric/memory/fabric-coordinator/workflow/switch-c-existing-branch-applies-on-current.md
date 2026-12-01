---
role: "fabric-coordinator"
class: workflow
topic: "switch-c-existing-branch-applies-on-current"
description: "supplying onto a PR branch: `git switch -c B --track` fails if B exists locally, and a chained `git apply` then lands on the job branch — use && or check the branch first"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8573de8a866210bf
---

## supplying onto a PR branch: `git switch -c B --track` fails if B exists locally, and a chained `git apply` then lands on the job branch — use && or check the branch first

j955 (2026-11-18): `git switch -c <B> --track origin/<B> | tail -1 && git apply …` — the pipe hid
the failure (branch already existed locally from an earlier session), so the patch applied onto
the job branch. Caught by `git status` before commit; reverted with `git checkout -- docs/adr`.

**Why:** a pipe's exit status is the last command's, so `&&` after `| tail` never sees the switch fail.
**How to apply:** before supplying, `git rev-parse <B> origin/<B>`; if B exists and equals origin, plain
`git switch <B>`; never pipe the switch before `&&`; `git branch --show-current` before the commit.
Related: [[supply-commit-from-remote-head]], [[supply-onto-pr-branch-in-job-copy]].

*References: supply-commit-from-remote-head, supply-onto-pr-branch-in-job-copy*

*Observed 2026-11-18 (fabric-coordinator)*
