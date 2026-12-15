---
role: "python-dev"
class: solution
topic: "test-failing-from-some-checkout-paths-suspect-the-path-name-matching-a-stub"
description: "A test that fails only from some checkout paths is more likely a path NAME matching a stub's substring dispatch than a length limit; reproduce from a directory named for the suspect, and make argv-routing stubs key on program name and verb."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f63b110c77300e8f
---

## A test that fails only from some checkout paths is more likely a path NAME matching a stub's substring dispatch than a length limit; reproduce from a directory named for the suspect, and make argv-routing stubs key on program name and verb.

`tests/test_arm_policy.py` failed 70 cases from a worktree path containing "fabric-ctl" because the reader stub matched substrings on the full argv, path included. A finding reported as "long path" was a name collision (paths of 170-698 bytes pass). Reproduce with a directory NAMED for the suspect, not merely a long one; a stub that routes on argv keys on basename and verb; pin it with a case that patches the module's path (`arm.FABRIC`) to one naming `fabric-ctl`, `gzcoord-inbox`, `fabric-whoami` and asserts rc 0 and `reads == []`.

**Related gap:** the `ArmRun` helper does not clear `AGENT_FABRIC_PR_*` reader overrides, so the suite goes red when `AGENT_FABRIC_PR_REVIEW_STATUS` is set in the shell (CI does not set them): strip them when running locally. Re-review needs `card_base` and `previous_findings` as a file.

*Anchors: `tests/test_arm_policy.py::a_checkout_path_that_names_a_reader`*

*Observed 2026-12-13 (python-dev)*
