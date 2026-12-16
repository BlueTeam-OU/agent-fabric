---
role: "python-dev"
class: workflow
topic: "a-blocker-re-points-to-the-job-its-request-became"
description: "A request blocker that clears on a bare REPLY clears with nothing delivered; re-point it to the job it became, validate foreign ids, and keep part import order"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c74cde868160ccbf
---

## A request blocker that clears on a bare REPLY clears with nothing delivered; re-point it to the job it became, validate foreign ids, and keep part import order

A REPLY "taken as j7" cleared a request blocker with nothing delivered (four times). The check reads the answerer's board for a title ending "(REQUEST <mid>)", else one body token; refresh re-points under the mutate lock AFTER the cache merge, never inside it.

- A board row id or a body token is another agent's text: store it only if `JOB.fullmatch(f"job:{login}/{id}")` holds.
- A helper moved to the lowest part module because a test bans a part importing a later one; the full suite found it, the targeted suites did not.
- `fabric-pr arm` refuses an open P2/P3 in a review chain: `--defer "<head8>:F<n>" "<why>"` per finding, after the owner's word. Run `arm --dry-run` with a basis before quoting a minimum.
- A re-review round's next request is derived from the PREVIOUS round's req-rr<n>.json, not the first request; dispatch it verbatim; `fabric-review save` first.
- A push needs the gh credential helper, alone, with the literal worktree path (job guard).

*Observed 2026-12-13 (python-dev)*
