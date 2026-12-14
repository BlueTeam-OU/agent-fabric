---
role: "fabric-coordinator"
class: solution
topic: "fabric-h2-ssh-from-limit"
description: "publickey refused to operator-fabric-h2 although the key is there: sshd reads /etc/ssh/authorized_keys/%u with a from= limit, and develop-qzapp's source IP changed"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a8c7911a51ea8aa6
---

## publickey refused to operator-fabric-h2 although the key is there: sshd reads /etc/ssh/authorized_keys/%u with a from= limit, and develop-qzapp's source IP changed

Since ADR-048's staging (2026-12-07), fabric-h2's sshd reads only `/etc/ssh/authorized_keys/%u`, never
`~/.ssh/authorized_keys`. Each line carries `from=`. On 2026-12-13 this account's `id_ed25519` was refused
with `Permission denied (publickey)` because develop-qzapp started arriving from a private-network address, not a private-network address.
The server logged "correct key but not from a permitted host". The key had not been removed.

On the owner's word, operator-fabric-h2 hand-edited the line to `from="a private-network address/24",restrict` (backup in
/root on h2), and `fabric-host fabric-h2 check` and `run -- sudo -n true` worked again. Its job j261 makes
this durable: an ADR-048 amendment, and `ssh_host.py --from` taking a network. **Until j261 lands, do not
re-run ssh_host.py provision for fabric-h2**: it would write a single address back.

**How to apply:** when SSH to another host is refused, ask that host's operator to read its sshd log
before concluding the key is gone. A changed source address looks exactly like a removed key from this side.

*Anchors: `tools/fabric/provisioning/ssh_host.py::--from`*

*Observed 2026-12-13 (fabric-coordinator)*
