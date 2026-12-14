---
role: "python-dev"
class: solution
topic: "review-posting-recipe-dispatch-header-card-base-and-no-previous-findings"
description: "Posting a review report and re-reviewing: the report must start with the brief's dispatch header block, post-review is a bare command with a literal path, a PR re-review brief omits previous_findings, save each round before the next, arm…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 876bba8623543f65
---

## Posting a review report and re-reviewing: the report must start with the brief's dispatch header block, post-review is a bare command with a literal path, a PR re-review brief omits previous_findings, save each round before the next, arm defers name the raising review's head8.

- `fabric-pr post-review` needs the `agent-fabric-dispatch v1` block (the brief's first ~20 lines, through the closing fence) as the report's first lines. The review class repeats it only if the dispatch prompt carries the block verbatim; a hand-assembled report is refused. The report is not a file: write it with the Write tool from the subagent's hand-back.
- Run it bare: `fabric-pr post-review ... < /literal/path`; no cd, no `2>&1`, no chained heredoc. Posting your own reviewer's report can be refused as self-approval until the owner says so.
- `fabric-review brief <request.yaml>` (no `render` word), `mode: review`. A re-review request for a PR must not carry `previous_findings`; a re-review whose base is a PR commit needs `card_base` = the first round's base. Save the round first (`fabric-review save <pr> <n> < report`), then `fabric-review next`; the range must be pinned ids ending at the previous reviewed head, base an ancestor. If the wrapper only prints usage, call tools/fabric/review_brief.py render directly.
- A review posted after a fix push records on the older head: re-review the new head.
- Arm refuses an open P3 whose chain has no later Judgement: `--defer "<head8 of the review that raised it>:F<n>" "<why>"`, never the current head.
- Waiting on tests/run.sh: match `^exit [0-9]+$`, not `^exit ` (a test prints "exit codes").
- See [[boundary-pr-under-the-work-minimum-arms-on-an-authorization-header-or-the-owners-word]].

*References: boundary-pr-under-the-work-minimum-arms-on-an-authorization-header-or-the-owners-word*

*Anchors: `tools/fabric/review_brief.py`*

*Observed 2026-12-13 (python-dev)*
