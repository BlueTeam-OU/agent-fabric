---
role: "python-dev"
class: solution
topic: "scheduled-red-markers-per-failed-job-and-unmeasured-timeout-wording"
description: "scheduled_red files one marker per failed job ([scheduled-red:<repo>/<file>#<job>], #* when none named, bare form still covers all); the timed-out-cancelled detection wording is unmeasured, so capture a fixture from a live timed-out run…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5499bec97256b5fc
---

## scheduled_red files one marker per failed job ([scheduled-red:<repo>/<file>#<job>], #* when none named, bare form still covers all); the timed-out-cancelled detection wording is unmeasured, so capture a fixture from a live timed-out run before trusting it.

- Markers: `[scheduled-red:<repo>/<file>#<job>]` per failed job (name cut to `[A-Za-z0-9._ ()-]`); `#*` for a red whose failed jobs are not named; the old bare `[...<file>]` still covers every job. Edits go in `unlisted` / `read_failed_jobs`.
- A cancelled run is red only when a cancelled job's check-run annotations hold "exceeded the maximum execution time". That wording was NOT measured against a live timed-out run; failed and timed-out jobs are merged in every red path. Capture a fixture from a real timed-out run when one exists.
- Known limits: annotations are read from the first page only; red-since skips older cancelled runs and may start late.
- See [[ci-only-reds-merge-main-and-fresh-tmpdir-before-first-push]] for the CI-only ruff F841 trap.

*References: ci-only-reds-merge-main-and-fresh-tmpdir-before-first-push*

*Anchors: `tools/fabric/github/scheduled_red.py::unlisted`, `tools/fabric/github/scheduled_red.py::read_failed_jobs`*

*Observed 2026-12-13 (python-dev)*
