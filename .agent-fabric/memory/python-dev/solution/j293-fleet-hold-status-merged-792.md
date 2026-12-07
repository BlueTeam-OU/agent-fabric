---
role: "python-dev"
class: solution
topic: "j293-fleet-hold-status-merged-792"
description: "j293 fleet_hold status section merged as #792 (6676083d); read_hold RecursionError, boundary arm needs the user's typed \"arm N\", local suite reds were environmental"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e6673bba50aa2eba
---

## j293 fleet_hold status section merged as #792 (6676083d); read_hold RecursionError, boundary arm needs the user's typed "arm N", local suite reds were environmental

`status` op answers `fleet_hold` (tools/fabric/control/fleet_hold.py); fabric-ctl status row gets `HELD: ...` / `hold ?` cell (ctl.py `_hold_cell`). Merged as BlueTeam-OU/agent-fabric#792, 6676083d.

- `runtime/identity.py read_hold` catches only ValueError: a hold.json nested past the stack raises RecursionError (not SystemExit); the section wraps it as unknown (review F1). hold_view.py already had a blanket except for the same hole.
- A 1-work-commit PR on the security boundary arms only on the owner's typed word: `fabric-pr arm N --basis "the owner's word ..." --defer "<head8>:F<n>" "<why>"`. A coordinator reply "queued, not a yes" is not the word; the owner typed "arm 792" after ~8 h of waiting.
- ADR-029 status row lists sections; a new section is an ADR amendment owed by fabric-coordinator (carried F2, their j1278).
- Local `tests/run.sh` had 6 reds (test_review_codex positive control cannot read a scratch secrets key, test_reads_live, hook guards, acme shim, maintenance.lock) while CI was green; `^exit ` grep matches the "exit codes" heading, wait on the real exit line.
- Review: post round 1 before pushing fixes; `fabric-review save N 1` then `fabric-review next req.yaml --pr N` writes req-rr2.json, `brief` on that renders the re-review.

*Anchors: `tools/fabric/control/fleet_hold.py::section`*

*Observed 2026-12-06 (python-dev)*
