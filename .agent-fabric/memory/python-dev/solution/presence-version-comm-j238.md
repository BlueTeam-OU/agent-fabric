---
role: "python-dev"
class: solution
topic: "presence-version-comm-j238"
description: "presence/status/upgrade session list missed Claude 2.1.322+ sessions because pgrep -x claude matches comm only; PR 825"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c3fe42898d950386
---

## presence/status/upgrade session list missed Claude 2.1.322+ sessions because pgrep -x claude matches comm only; PR 825

`fabric-ctl presence` said "none" for a working session because the three session lists (ops/identity.py presence and session, control/upgrade.py session_pids) ran `pgrep -x claude`, and a harness since 2.1.322 has comm = its version. Fix (#825): `session_proc.PGREP_COMM` pattern `claude|d.d.d`, then session_proc's rule filters candidates (pty host, spare, daemon). Not read from the live account: the miss is by code and session_proc's recorded layout.

**Why:** the frozen Node oracle (tests/fixtures/node-oracle-ctl-upgrade-sessions-queue.json) feeds fake pgrep output with non-claude comms, so upgrade.session_pids filters only version-comm candidates; a comm-wide filter broke it. Tests that fake pgrep must also fake /proc stat for the pids now (ops.session gained `proc`).
**How to apply:** any new "is a session running" check goes through session_proc, never pgrep -x claude alone. `test_run` goes red under a full tests/run.sh load (signal preconditions) and passes alone. Script-style suites (test_control_ops) run as `python3 tests/<file>.py`, not unittest discovery. Hook blocks git rebase once the job left active; review of a delivered PR needs a new job.

*Anchors: `tools/fabric/session_proc.py::PGREP_COMM`*

*Observed 2026-12-08 (python-dev)*
