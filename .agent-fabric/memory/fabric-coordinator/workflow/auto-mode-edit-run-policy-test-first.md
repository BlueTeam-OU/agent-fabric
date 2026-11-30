---
role: "fabric-coordinator"
class: workflow
topic: "auto-mode-edit-run-policy-test-first"
description: "before handing the owner an auto-mode.json edit to apply, run tests/test_auto_mode_policy.py against the edited text"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7f995e38c895447c
---

## before handing the owner an auto-mode.json edit to apply, run tests/test_auto_mode_policy.py against the edited text

An auto-mode.json change the owner applies by hand (auto mode refuses the file to a session) still
breaks suites like any commit: c2c5b9b5a reworded "Repository visibility" PUBLIC and failed
platform-smoke on every platform, because tests/test_auto_mode_policy.py pinned the sentence
(fixed c71b00a7 on #674, now checks each public repo as a token of the PUBLIC part).

**Why:** a red CI after the owner's hand costs a fix commit and another review round.
**How to apply:** draft the edit in a scratch copy, run the test against it (and grep tests/ for the
old text), and fix the test in the same push. policies/repo-lifecycle/SKILL.md step 6 says the same.
See [[auto-mode-refuses-own-policy-edit]].

*References: auto-mode-refuses-own-policy-edit*

*Anchors: `tests/test_auto_mode_policy.py::the public repositories are named as such`*

*Observed 2026-11-21 (fabric-coordinator)*
