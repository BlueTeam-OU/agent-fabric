---
role: "fabric-coordinator"
class: solution
topic: "fabric-h2-ssh-from-limit"
description: "publickey refused to another host's account although the key is there: its sshd reads a root-owned authorized_keys file with a from= limit, and this host's source address had changed"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8a79feaee913eec4
---

## publickey refused to another host's account although the key is there: its sshd reads a root-owned authorized_keys file with a from= limit, and this host's source address had changed

Since ADR-048's staging, a staged host's sshd reads only the root-owned
`/etc/ssh/authorized_keys/%u`, never `~/.ssh/authorized_keys`, and every line carries a
`from=` limit. On 2026-12-13 this account's key was refused with `Permission denied
(publickey)` because this host began arriving from an address outside the `from=` the
line named. The server logged "correct key but not from a permitted host"; the key had
not been removed.

On the owner's word the host's operator widened the line's `from=` to the network, and
`fabric-host <host> check` worked again. Its job j261 makes this durable (an ADR-048
amendment; `ssh_host.py --from` taking a network). **Until j261 lands, do not re-run
ssh_host.py provision for that host**: it would write a single address back.

**How to apply:** when SSH to another host is refused, ask that host's operator to read
its sshd log before concluding the key is gone. A changed source address looks exactly
like a removed key from this side.

*Anchors: `tools/fabric/provisioning/ssh_host.py::--from`*

*Observed 2026-12-15 (fabric-coordinator)*
