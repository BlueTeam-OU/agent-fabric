---
role: "fabric-coordinator"
class: workflow
topic: "shell-guard-review-does-not-converge"
description: "a blind review of a bash-parsing guard (post-review-shape-guard live_text) finds one new edge shape per round; read back each claim with a touch marker, and stop at the first round with no P1/P2 by asking the owner to arm with defers"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ff5078ebb7331c2c
---

## a blind review of a bash-parsing guard (post-review-shape-guard live_text) finds one new edge shape per round; read back each claim with a touch marker, and stop at the first round with no P1/P2 by asking the owner to arm with defers

#786 (j39, 2026-12-04/05) took 13 blind review rounds on runtime/claude-code/hooks/post-review-shape-guard.py: each
round found one or two new shapes, most of them opened by the previous round's fix (a `{` reset dropped env/-S state,
keeping `plain` hid a `for ((…)) {` body, SCRIPT_READERS let `eval . <(…)` through). Reviewers trace parse.y without
running bash and are sometimes wrong (F7 was raised four times; bash ran neither shape). Round 13 had no P1/P2; the owner
chose to arm with two defers (F7 by read-back, F20 a P3) and a follow-up job (j42) for the remaining shapes.

**Why:** the walk models an open-ended grammar; every narrowing (to cut an over-report) can open a hole, and every
widening an over-report. Rounds are costly (a ~250-line verbatim brief each).
**How to apply:** for every finding, run the shape in bash with a side-effect marker before changing code
([[bash-probe-marker-must-have-side-effect]]); prefer fixes that keep state over fixes that reset it; when a round has
no P1/P2, ask the owner (AskUserQuestion) to arm with `--defer` for the rest instead of dispatching another round.

*References: bash-probe-marker-must-have-side-effect*

*Anchors: `runtime/claude-code/hooks/post-review-shape-guard.py::def live_text`*

*Observed 2026-12-05 (fabric-coordinator)*
