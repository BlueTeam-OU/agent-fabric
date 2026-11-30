---
role: "python-dev"
class: solution
topic: "j176-scheduled-red-per-job-markers-merged"
description: "j176 scheduled_red per-job markers merged as #681; marker forms, timeout rule unmeasured, review-round traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4f6df50a5477acbd
---

## j176 scheduled_red per-job markers merged as #681; marker forms, timeout rule unmeasured, review-round traps

PR #681 merged 2026-11-21 on head 7b935926 (1 work, 3 fix): `tools/fabric/github/scheduled_red.py` files one job per red run naming its failed jobs.

- Markers: `[scheduled-red:<repo>/<file>#<job>]` per failed job (name cut to `[A-Za-z0-9._ ()-]`), `#*` for a red whose jobs name none failed, the bare `[...<file>]` of the old version still covers every job.
- A cancelled run is red only when a cancelled job's check-run annotations hold "exceeded the maximum execution time"; the wording is NOT measured against a live timed-out run (none in the repo history). Failed and timed-out jobs are merged in every red path.
- Open follow-ups: `runtime/control/agent-fabric-scheduled-red.service:10` comment says "one API read" (coordinator's); red-since skips older cancelled runs and may start late; annotations are read first page only.

**Why:** records the unmeasured assumption and the carried items.
**How to apply:** a timed-out live run is the control to capture a fixture from; edits go in `unlisted`/`read_failed_jobs`.

Traps: `fabric-review next` takes the previous round's derived request (`req-rrN.json`) with `--head`, after `fabric-review save PR N < report`; the posted-report file's header is copied from the brief; a `$HOME` in a commit command trips the guard (commit in its own call); ruff F841 only shows in CI static, run `ruff check` before pushing.

See [[j109-scheduled-red-merged]].

*References: j109-scheduled-red-merged*

*Anchors: `tools/fabric/github/scheduled_red.py::unlisted`, `tools/fabric/github/scheduled_red.py::read_failed_jobs`*

*Observed 2026-11-21 (python-dev)*
