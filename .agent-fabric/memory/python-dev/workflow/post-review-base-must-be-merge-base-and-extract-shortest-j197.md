---
role: "python-dev"
class: workflow
topic: "post-review-base-must-be-merge-base-and-extract-shortest-j197"
description: "j197 #809 — post-review refuses a range whose base is not main's merge-base; extract a report with the shortest match that excludes the brief; a coordinator commit in policies/ is by message"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 89303ec8bbf09592
---

## j197 #809 — post-review refuses a range whose base is not main's merge-base; extract a report with the shortest match that excludes the brief; a coordinator commit in policies/ is by message

A first review whose range base is the PR's old base (28ea6adf), not the merge-base with main, is refused by `fabric-pr post-review` ("a narrower range is not the review of the PR"): render the request with the merge-base before dispatching, not after.

Extracting a re-review report from the subagent's transcript: the longest string containing the heading can be the dispatch prompt or the whole hand-back; take the shortest candidate that has the heading and the last Judgement line and lacks "Your complete ... brief".

A fix in policies/ (here a dated line in a skill, lint-refused by ADR-016) is the coordinator's: REQUEST with the exact edit; it pushed one line onto my branch fast-forward, and the one-line range was re-reviewed. A coordinator ADR amendment for a code behaviour (--no-memory) answered a P2 "code and ADR disagree" without code change.

**Why:** #809 took three posted reviews and two dispatches wasted on these.
**How to apply:** pin base = `git merge-base origin/main HEAD` in the request first; check the CI red cause in `gh run view --log-failed` before assuming a flake.

*Anchors: `tools/fabric/github/post_review.py::a narrower range is not the review of the PR`*

*Observed 2026-12-07 (python-dev)*
