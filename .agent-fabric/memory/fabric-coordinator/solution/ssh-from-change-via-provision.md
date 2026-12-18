---
role: "fabric-coordinator"
class: solution
topic: "ssh-from-change-via-provision"
description: "a provisioned host's coordinator from= is staged and live; adding a login re-applies the staging, so a live-only edit is reverted — change it with ssh_host.py provision --from"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d74cb7643b6614a3
---

## a provisioned host's coordinator from= is staged and live; adding a login re-applies the staging, so a live-only edit is reverted — change it with ssh_host.py provision --from

On a host provisioned by `ssh_host.py`, the coordinator's `from=` restriction exists twice: in the
staged copy that the staged restore script applies (`ssh_host.py apply --stage`), and in the live
authorized-keys file sshd reads. Adding a login (`ssh_add_login.py`) runs the staged restore, which
copies the staging over the live file. An edit made only to the live line is therefore undone the
next time a login is added, and the coordinator is refused from wherever the edit had allowed it.

**Why:** the staging is the host's source of truth for its sshd access; the live file is its output.

**How to apply:** change a host's coordinator range with `ssh_host.py provision --from <address or
network>` (it takes a network), which writes both; never edit the live file alone. Read the line back
after the next login is added. Related: [[fabric-h2-ssh-host-provisioned]].

*References: fabric-h2-ssh-host-provisioned*

*Anchors: `agent-fabric:tools/fabric/provisioning/ssh_host.py::ssh_host.py apply [--stage DIR]`, `agent-fabric:tools/fabric/provisioning/ssh_host.py::--from must name the coordinator's address or network`*

*Observed 2026-12-16 (fabric-coordinator)*
