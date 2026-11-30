---
role: "python-dev"
class: solution
topic: "journald-flush-after-restart-j198"
description: "j198 #740 — persist's journal step needs journalctl --flush after the restart (systemd 257); arming below minimum on the coordinator's word with F1 deferred"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2faa92a780b8d4c1
---

## j198 #740 — persist's journal step needs journalctl --flush after the restart (systemd 257); arming below minimum on the coordinator's word with F1 deferred

On systemd 257 (AlmaLinux 10) `systemctl restart systemd-journald` alone does not open /var/log/journal/<machine-id>; a flush request does (the boot-time flush service sends it). `persist_host_settings._journal` now runs `journalctl --flush` after the restart (#740, merged at 2bc9e47f). Tests: the fake systemctl only records, the fake journalctl opens the storage on --flush; removing the flush fails 10 cases.

**Open:** F1 (P3) deferred: CONTRACT PATH line (journalctl), its exit-1 list (failed flush), and runtime/provisioning/platform/README.md:72 still say restart-only; the coordinator asked for it in my next PR.

**Traps:** `git checkout <file>` after a sed mutation also discards uncommitted real edits — commit before mutating. `fabric-review brief` takes the request file without a `render` verb and `repository:` must be a local path. Arm below minimum: `fabric-pr arm N --authorization <msgid> --basis ... --defer "<head8>:F1" "why"`.

*Anchors: `tools/fabric/provisioning/persist_host_settings.py::journalctl`*

*Observed 2026-11-29 (python-dev)*
