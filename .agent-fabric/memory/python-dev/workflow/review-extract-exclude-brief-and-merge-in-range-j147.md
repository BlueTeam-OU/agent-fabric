---
role: "python-dev"
class: workflow
topic: "review-extract-exclude-brief-and-merge-in-range-j147"
description: "j147 #660: re-review report extraction must exclude strings holding the brief; a main merge inside the range forces a hand-built request; an F1 fix can create an F3"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b7f5c6b8d7bcdef7
---

## j147 #660: re-review report extraction must exclude strings holding the brief; a main merge inside the range forces a hand-built request; an F1 fix can create an F3

A re-review's `tasks/<id>.output` also holds the dispatched prompt, which embeds the
previous report and its `<!-- agent-fabric-review v2 ... -->` marker. Extracting the
longest string with "Judgement:" returned the prompt, and `fabric-pr post-review`
refused it ("line 51 looks like a review marker"). Exclude any string that contains
`## Project review card`; the handback text never does.

**Why:** j147 round 3 refused once on exactly this; round 2 passed only because the
prompt was shorter than the report.

**How to apply:** extract with that filter, check the last line is the `Finding:` /
`Judgement:` line, then post bare.

When origin/main is merged into the PR between rounds, `fabric-review next` insists the
range start at the last reviewed head, so the diff holds the whole merge and is capped
to a diffstat. Write the request JSON by hand (copy the last one, set `review_round`
and `range` = last reviewed head..new head), run `fabric-review brief` on it; the brief
then carries the previous report but no diff, and the reviewer reads the range through
its pinned tools. A clean merge was judged "none" that way (#660 round 4).

A fix that widens a message's certainty class (unknown vs never-sent) needs the test
for each branch of the new predicate: the F1 fix of #660 introduced F3 (no session at
all read as unknown) and F4 (no test for the failed-hand-off half). Mutate each half.

*Anchors: `tools/fabric/review_rounds.py`*

*Observed 2026-11-18 (python-dev)*
