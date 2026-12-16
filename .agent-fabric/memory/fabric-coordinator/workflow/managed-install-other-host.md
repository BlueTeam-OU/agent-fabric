---
role: "fabric-coordinator"
class: workflow
topic: "managed-install-other-host"
description: "a managed-settings install script written for one host does not serve another; on fabric-h2 the owner runs the sudo line in an operator-fabric-h2 shell, and edge-hosting's status line reads the install back"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0f8abdeef47ca454
---

## a managed-settings install script written for one host does not serve another; on fabric-h2 the owner runs the sudo line in an operator-fabric-h2 shell, and edge-hosting's status line reads the install back

ADR-045 step E (j767, 2026-12-14): my `/run/user/1000/stepe/managed-install.sh` named my own clone on develop-qzapp; handed to operator-fabric-h2 it could not run (other host, unreadable path). What worked: the owner ran `sudo ~operator-fabric-h2/projects/agent-fabric/bin/fabric-managed install --sha <40-hex> --operator-sha <40-hex>` directly in a shell logged in as operator-fabric-h2 (it has sudo there; install takes full shas only). Hand the owner that line with the host's own clone path, not a script from my runtime dir.

Read-back without SSH (auto mode refuses SSH reads of fabric-h2): `fabric-ctl <login> status`, managed column. It compares the snapshot with that login's own clone head, so a login whose clone moved past the pinned sha reads DRIFTED by the paths changed since; a login still on the pinned sha (edge-hosting at 22003e65a) reads "in force" and is the proof. See [[adr-043-managed-settings-option-1]].

*References: adr-043-managed-settings-option-1*

*Anchors: `tools/fabric/managed_settings.py::is not a 40-hex commit id`*

*Observed 2026-12-14 (fabric-coordinator)*
