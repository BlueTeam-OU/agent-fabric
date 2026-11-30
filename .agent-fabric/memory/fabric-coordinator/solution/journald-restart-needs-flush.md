---
role: "fabric-coordinator"
class: solution
topic: "journald-restart-needs-flush"
description: "EL/systemd 257 — Storage=persistent + restart leaves journald on /run until journalctl --flush; accounts get no own journal"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a9bdba5b9a6e888e
---

## EL/systemd 257 — Storage=persistent + restart leaves journald on /run until journalctl --flush; accounts get no own journal

On fabric-h2 (AlmaLinux 10, systemd 257) `fabric-host fabric-h2 persist` after #739 wrote the journald drop-in
(Storage=persistent, SplitMode=uid) and made /var/log/journal, but restarting journald kept it on the
runtime journal (/run/log/journal) and the step reported "did not open /var/log/journal/<machine-id>".
`sudo journalctl --flush` opened it; then an account (fabric-probe-h2, uid 1001) read its own
`journalctl --user`. At boot systemd-journal-flush.service sends the flush; a restart does not.
Fix requested from python-dev-03 (REQUEST 01a22916, 2026-11-29). Record:
operator/docs/live-checks/2026-11-29-fabric-h2-account-journal.md. See [[fabric-h2-activation-plan]].

*References: fabric-h2-activation-plan*

*Anchors: `tools/fabric/provisioning/persist_host_settings.py::SplitMode`*

*Observed 2026-11-29 (fabric-coordinator)*
