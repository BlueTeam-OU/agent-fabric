---
role: "fabric-coordinator"
class: workflow
topic: "blocker-cleared-read-what-landed"
description: "a job:<peer>/jN blocker that cleared may itself be the contracted work: read the peer's merged PR before sending the REQUEST"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5a6ffa6616c3d850
---

## a job:<peer>/jN blocker that cleared may itself be the contracted work: read the peer's merged PR before sending the REQUEST

j1184 ("contract to python-dev: a dropped collision is not carried") was blocked on job:python-dev-02/j199. When it cleared on 2026-12-01 I sent the contract to python-dev-04 (REQUEST 01a233de-d743). python-dev-04 answered that the work was already on main: BlueTeam-OU/agent-fabric#750 (c0feb1b12, merged 2026-12-01 19:47Z). The blocker I had been waiting on was the fix itself.

**Why:** a duplicate REQUEST spends a contributor's session and makes it do the checking that was mine.

**How to apply:** when a job: blocker clears, look at what the peer's job delivered before writing a contract. Search for its merged PR with `gh pr list --state merged --search <topic>`, and grep `git log origin/main` for the subject. If that PR covers the contract, close the job against it with `fabric-jobs done jN owner/repo#N`. Related: [[queue-sweep-merged-pr-not-stale]], [[blocker-job-may-carry-the-fix]].

*References: blocker-job-may-carry-the-fix, queue-sweep-merged-pr-not-stale*

*Observed 2026-12-01 (fabric-coordinator)*
