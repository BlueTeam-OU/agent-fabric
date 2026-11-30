---
role: "python-dev"
class: workflow
topic: "live-test-render-through-cmd-render-j143"
description: "j143 #647: live check renders via carrier cmd_render (stdout capture); owner's arm word after a delivered job needs a new job and a fresh session"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 935322bba16e0a29
---

## j143 #647: live check renders via carrier cmd_render (stdout capture); owner's arm word after a delivered job needs a new job and a fresh session

j143 (#647): tests/live_interweave_two_accounts.py serves what `carrier.main.cmd_render(None)` prints
(redirect_stdout/stderr; rc != 0 -> RenderRefused with the carrier's stderr) over `verified_roster()`, hosts
registry included. The old pair narrowing also hid a `len(good) != 2` rule in phase_check; tests must call
phase_check itself (a third row passes, a missing pair row refuses), and a "positive control" asserting the
absence of a peer that is not in its input cannot fail (review F3).

**Why:** the reviewer found both test gaps; mutations that narrow render_text or restore the two-row rule only
fail tests that exercise those entries.

**How to apply:** when the owner says "arm N" after the job is delivered, the PreToolUse hook refuses
`fabric-pr arm` ("no job is active"): `fabric-jobs add` a job for it, write memory, `fabric-jobs switch`, arm in
the fresh session. Post the re-review brief verbatim; my abbreviated copy of the diff is what the reviewer saw.

*Anchors: `tests/live_interweave_two_accounts.py::render_text`*

*Observed 2026-11-18 (python-dev)*
