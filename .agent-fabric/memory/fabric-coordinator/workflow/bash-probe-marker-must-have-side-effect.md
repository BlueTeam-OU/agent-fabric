---
role: "fabric-coordinator"
class: workflow
topic: "bash-probe-marker-must-have-side-effect"
description: when testing whether bash RUNS a hidden line (guard work, parser questions), the marker must leave a side effect (touch a file); an echoed word also shows up when the line is merely quoted text
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 389ed9cb4b834539
---

## when testing whether bash RUNS a hidden line (guard work, parser questions), the marker must leave a side effect (touch a file); an echoed word also shows up when the line is merely quoted text

On PR #786 (j39, 2026-12-05) I probed "does bash 5.2 run line 2?" by replacing the hidden command with `echo REACHED`
and grepping stdout. Twice that was wrong: when bash took the line as quoted text or a heredoc body (`"${x:-'}"…`,
`cat <<'B'` read later), the text was printed and REACHED appeared anyway. I shipped a guard rule (a `'` as a character
in double-quoted groups) on that false positive; the blind review caught it as a P2 regression, and `printf %s RE""ACHED`
fails too inside double quotes (bash drops the `""` when it expands).

**Why:** a marker that is just text cannot tell "executed" from "printed as part of a word".
**How to apply:** make the hidden line `touch <dir>/ran` and test the file's existence after `bash -c`; run every new
refused/passed case through that before asserting what bash does (scratchpad all-cases.py pattern: read the cases from
the test file with ast, replace the `$c post-review` line, report HOLE where bash runs it and the guard passes).
Related: [[post-review-guard-false-word-refusal]].

*References: post-review-guard-false-word-refusal*

*Anchors: `tests/test_post_review_shape_guard.py::a marker only running the line leaves`*

*Observed 2026-12-04 (fabric-coordinator)*
