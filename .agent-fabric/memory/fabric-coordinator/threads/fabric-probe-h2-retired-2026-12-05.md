---
role: "fabric-coordinator"
class: threads
topic: "fabric-probe-h2-retired-2026-12-05"
description: "fabric-probe-h2 stripped 2026-12-05 on the owner's word; rows on #795 (998747e34); shared values not rotated"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 37a06c91e4454131
---

## fabric-probe-h2 stripped 2026-12-05 on the owner's word; rows on #795 (998747e34); shared values not rotated

fabric-probe-h2 (agent 01a226fd) was stripped by operator-fabric-h2 at ~20:55Z 2026-12-05; the owner's
word was given in the operator's own session, not over GZCoord (REPLY 01a24803). Store archived, 0 deploy
keys, last push 20:39Z (read back by gh). Placement + roster row dropped and ADR-069 A 2026-12-05 in
commit 998747e34 on #795 (j1288). fabric-h2 now holds operator-fabric-h2 alone; 32 logins.

Open: the shared SSH key, GH_TOKEN, CLAUDE_BRIDGE_AUTH_TOKEN copies on the probe were removed, not rotated —
rotation is a recommendation to the owner. Live-check record to come on operator's #794 (j1289);
distribution read-back after merge (j1290). Roster rows have no removal verb in admit.py: dropped by
json rewrite with indent=2, same as write_roster.

**Closed 2026-12-06 (j1290):** the fleet was upgraded to main after #795. operator-fabric-h2 ran `ssh_host.py provision` as root (its j58). Its 300 s proof login was mine, at 10:29:01Z. As read back as root: /etc/ssh/authorized_keys holds operator-fabric-h2 alone, and `sshd -T` shows `allowusers operator-fabric-h2` (REPLY 01a24ae6). Still unverified: the deck key entering through enter-ssh in a real session. Port 47132 stays forwarded on the owner's word ([[h2-port-47132-kept-open]]).

*References: h2-port-47132-kept-open*

*Observed 2026-12-05 (fabric-coordinator)*
