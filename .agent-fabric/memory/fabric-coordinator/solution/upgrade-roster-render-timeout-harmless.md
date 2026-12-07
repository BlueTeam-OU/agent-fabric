---
role: "fabric-coordinator"
class: solution
topic: "upgrade-roster-render-timeout-harmless"
description: "fabric-ctl all upgrade fabric exits 1 with 'roster: failed (gzcoord-carrier render-config did not finish within 30 s)' under load: the account still moved and its agentd still restarted"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 66885880315cb8f7
---

## fabric-ctl all upgrade fabric exits 1 with 'roster: failed (gzcoord-carrier render-config did not finish within 30 s)' under load: the account still moved and its agentd still restarted

2026-12-03 (distributing #771, e65ca0d44): 30/33 upgraded, 3 rows `failed` with
"roster: failed (gzcoord-carrier render-config did not finish within 30 s; both units
still run on the previous config.yaml)" at load ~58. tools/fabric/control/upgrade.py:849-859:
the roster re-render runs after the move and its failure only appends to `reason`;
`restart_daemon` is `moved or unit_deferred`, so agentd restarts on the new code anyway.
A single-account retry runs the roster step again; a bare `current` (no `roster` key) means it read `unchanged` or `not-running`, not that it skipped.

**Why:** the exit 1 reads as a failed distribution when only config.yaml was not re-rendered.
**How to apply:** `git diff --stat <from> <to>` — if no roster/carrier-config input changed,
the failure is harmless; if the roster changed, run `fabric-ctl <login> interweave-start`
on each failed account singly (it renders config.yaml). Related: [[interweave-install-under-load]].

2026-12-06 (j1300, architect-cto-01 after the #792 distribution): a rerun answering bare `current` did NOT skip the
roster step. `upgrade_fabric` runs `rerender_roster` moved or not (test `test_a_current_checkout_runs_the_step_too`);
no `roster` key means the step read `unchanged` (config.yaml equals the render) or `not-running`. I misread it as
skipped and queued a job. The 12:26Z upgrade row (2a38b0be1 → 380fb74ef) also carried no "roster re-rendered", and
the probe-row drop 998747e34 predates 6676083da: the config was current all along, not repaired later. Read-back that settles it: `fabric-ctl <login> interweave-start` answers "already running"
with no re-render when the file is current, and `fabric-ctl <login> interweave` shows units both / channel ok.

*References: interweave-install-under-load*

*Anchors: `tools/fabric/control/upgrade.py::rerender_roster`, `tools/fabric/control/upgrade.py::restart_daemon`*

*Observed 2026-12-03 (fabric-coordinator)*
