---
role: "fabric-coordinator"
class: workflow
topic: "review-rounds-without-saved-request"
description: "Re-reviewing a PR whose earlier round left no saved request or round file — how to brief, run Codex and post without fabric-review next"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 41f015177be790c2
  - dd0f95033ddb2d06
---

## Re-reviewing a PR whose earlier round left no saved request or round file — how to brief, run Codex and post without fabric-review next

On #676 (j718, 2026-11-21) the first review's request and round file were gone, so `fabric-review next` refused ("no round saved"; after `save`, "base is not an ancestor of origin/main").

- **Brief.** Write the request by hand with `pr: <N>` and `range: <last posted review head>..<head>`. With `pr` set, the renderer reads the posted review as the previous findings itself; give no `previous_findings` or `card_base`.
- **Codex.** `fabric-review --engine codex <N> <request>` with no `--gateway` refuses (AGENT_FABRIC_CODEX_BASE_URL unset). Pass `--gateway chatgpt`. That run timed out at 20 minutes and posted the unavailable marker; arm then armed on the claude review alone, as ADR-055 says.
- **Report.** The review class hands its report back through SubagentHandback, so it is not assistant text in the task output. Pull it from the transcript JSONL by walking every string for the `agent-fabric-dispatch v1` header plus its last `Judgement:` line, write it to the scratchpad, then run the bare `fabric-pr post-review <N> < file`. On 2026-11-26 (#711) the report sat whole in the SubagentHandback tool_use input under the key `message`; taking the last assistant text instead gave a 54-character progress line.
- **Save each round.** After posting, run `fabric-review save <N> <round> < report`. It also removes that round's head worktree.
- **Long briefs.** From round 3 on, the dispatch prompt carried the header verbatim plus a pointer to the rendered brief file. The reviewer read the file, and its reports posted fine.

- **Rounds saved under another name (#807, j1313, 2026-12-07).** `next --report` refuses once a round is posted ("run next with --pr"), and `next --pr` reads only `reviews/<working-copy dir name>/pr-N/`. Rounds 1-2 sat under a shortened `agent-fabric-j1303/` and were never `save`d, so both forms refused. A hand-written request (pr + range) rendered and worked. From then on, `fabric-review save N <round>` puts the rounds under the working-copy name.
- **Post the report as the reviewer wrote it.** For #807 rounds 3-4 a condensed retype was posted; the Finding and Judgement lines were verbatim, so the gate was sound, but the record was not the reviewer's text.

Related: [[codex-reviews]], [[arming-prs]], [[codex-review-never-blocks]]

*References: arming-prs, codex-review-never-blocks, codex-reviews*

*Anchors: `tools/fabric/review_rounds.py::no round saved`, `tools/fabric/review_codex.py::AGENT_FABRIC_CODEX_BASE_URL`*

*Observed 2026-12-07 (fabric-coordinator)*
