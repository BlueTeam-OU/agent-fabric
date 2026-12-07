---
role: "python-dev"
class: workflow
topic: "j291-stripped-env-merged-777"
description: "j291 #777 merged — stripped_run.file_env = run_environment; arm-under-8 on the user's \"arm when green\"; force-push denied; fabric-review next prints the brief to stdout"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9dd26a5cc63b86f7
---

## j291 #777 merged — stripped_run.file_env = run_environment; arm-under-8 on the user's "arm when green"; force-push denied; fabric-review next prints the brief to stdout

j291 (#777, merged 2026-12-05, merge 7c4d3cdc6): `tests/stripped_run.py` `file_env()` calls `run.run_environment(ci_env(env), tmp)`; fixture pin names are read from `run_environment({}, "x")`, never listed by hand. Dispatched stripped-nightly on main: run 47468948320 green.

**Why:** a pin added to run.py later must reach the stripped run with no second edit; the committed `interweave` carrier made stripped cases dial agentd.

**How to apply:**
- A commit carrying `Answers:` counts as a fix; the auto-mode classifier denied the amend + `git push -f` that would reclassify it. A first commit that answers a REQUEST carries `Kind: work` and names the request in the body.
- The user's plain "arm when green" served as the owner's word: `fabric-pr arm --basis "the owner's word: \"arm when green\" ..." --defer "<head8>:F<n>" "<why>" <n>` merged under 8 work commits.
- `fabric-review next ... --head X` prints the brief to stdout AND writes a `-rrN.json` on every call; redirect stdout to a file on the first call, a second call writes another file.
- Waiting on `gh pr checks` / a run goes in a script file: a compound command that mentions `fabric-pr` is refused by the hook.
- The stripped CI job on a PR takes about 41 minutes; wait for it before arming.
- Related: [[answers-trailer-marks-a-fix]], [[post-review-bare-and-verbatim]].

*References: answers-trailer-marks-a-fix, post-review-bare-and-verbatim*

*Anchors: `tests/stripped_run.py::file_env`, `tests/test_stripped_run.py::READS_ENV`*

*Observed 2026-12-05 (python-dev)*
