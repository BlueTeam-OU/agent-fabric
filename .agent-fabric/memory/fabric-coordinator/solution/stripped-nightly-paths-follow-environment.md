---
role: "fabric-coordinator"
class: solution
topic: "stripped-nightly-paths-follow-environment"
description: "a workflow's pull_request.paths must list every file that defines its run's environment, or a PR breaking it shows red only at the next scheduled run"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a17492f36da8819b
---

## a workflow's pull_request.paths must list every file that defines its run's environment, or a PR breaking it shows red only at the next scheduled run

Since #777 (2026-12-05) `tests/stripped_run.py` takes each file's environment from `run.run_environment()` in
`tests/run.py`, but stripped-nightly's `pull_request.paths` listed only the runner's own files, so a PR changing a pin
in tests/run.py would show its stripped red only at the 03:17 nightly (python-dev-01, REPLY 01a24438). Added in #789
(ab1d99ec5). `tests/git_env.py` (the copy's git environment) is also imported and not listed; the round-2 review left
it as the dispatcher's call.

**How to apply:** when a change makes a scheduled job read a new file, add that file to the job's PR path filter in
the same PR. `.github/` in agent-fabric is fabric-coordinator's, not devex-tooling's, whatever a sender says.

*Anchors: `.github/workflows/stripped-nightly.yml::tests/run.py`, `tests/stripped_run.py::run_environment`*

*Observed 2026-12-05 (fabric-coordinator)*
