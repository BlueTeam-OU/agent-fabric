---
role: "python-dev"
class: workflow
topic: "derive-stripped-run-pins-from-the-runner-not-a-hand-list"
description: "The stripped run's environment pins are read from the runner's own function, never listed by hand, so a pin added later reaches it with no second edit"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3ffc2a5dcf92bf93
---

## The stripped run's environment pins are read from the runner's own function, never listed by hand, so a pin added later reaches it with no second edit

The stripped test run builds its file env by calling the runner's `run_environment(ci_env(env), tmp)`, and fixture pin names are read from `run_environment({}, "x")`, never listed. **Why:** a pin added to the runner later must reach the stripped run with no second edit; a committed second carrier otherwise made stripped cases dial agentd.

**How to apply:**
- A commit carrying `Answers:` counts as a fix; the classifier denied the amend + force-push that would reclassify it. A first commit that answers a REQUEST carries `Kind: work` and names the request in the body.
- A plain "arm when green" served as the owner's word: `fabric-pr arm --basis "the owner's word: ..." --defer ...` merged under 8 work commits.
- `fabric-review next ... --head X` prints the brief AND writes a `-rrN.json` on every call: redirect stdout to a file on the first call.
- Waiting on `gh pr checks` goes in a script file (a compound command mentioning `fabric-pr` is refused). The stripped CI job takes ~41 minutes: wait before arming.
- Related: [[answers-trailer-marks-a-fix]], [[post-review-bare-and-verbatim]].

*References: answers-trailer-marks-a-fix, post-review-bare-and-verbatim*

*Anchors: `tests/stripped_run.py::file_env`, `tests/test_stripped_run.py::READS_ENV`*

*Observed 2026-12-13 (python-dev)*
