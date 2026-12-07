---
role: "fabric-coordinator"
class: threads
topic: "probe-retire-waits-live-session"
description: "fabric-probe-h2 retired 2026-12-05 ~20:55Z (j7, j1226): stripped op-style, store archived; control-plane rows are develop-qzapp/user's"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3325088d56925a02
---

## fabric-probe-h2 retired 2026-12-05 ~20:55Z (j7, j1226): stripped op-style, store archived; control-plane rows are develop-qzapp/user's

fabric-probe-h2 on fabric-h2 was stripped on 2026-12-05 at ~20:55Z, the same way op was (uid 1001 kept, password locked, nologin, journal kept). Its store, fabric-agent-01a226fd, is archived and has 0 deploy keys. The owner gave the word in my session after develop-qzapp/user declined to give one: it was ending a live Fleet Deck harness running an ori claude session, idle about 12 h.
The store's backups had pushed over ssh with the fleet's shared user SSH key, not a deploy key. REPLY 01a24803 sent develop-qzapp/user the read-backs and the rows (registry placement, roster row, ADR-069 §1, DIGEST). The PR is theirs.
Slip: removing a host scratch path also deleted root-owned W14 try logs. List a directory and read the listing before you rm it, in separate commands.
Missed (found 12-05 ~21:43Z): /etc/ssh/authorized_keys/<login> (root-owned, so `find -user` cannot see it; it holds the deck key, forced to enter-ssh) and AllowUsers in sshd_config.d/50-agent-fabric.conf (written by ssh_host.py from the placement). The deck tab kept logging in every few seconds, and nologin closed each session. A login's strip also needs a restage with ssh_host.py once the placement is gone. A hand rm under /etc/ssh is refused by the classifier. Raised in OBSERVATION 01a2482b, my j54.
Closed 2026-12-06: ssh_host.py provision (j58) removed both. Read back at 13:21Z: the probe was refused before key lookup ("not listed in AllowUsers"), and the operator control reached key lookup. The record is operator/docs/live-checks/2026-12-06-fabric-h2-sshd-refuses-the-stripped-probe.md, commit 91e412cdc on #794, sent to develop-qzapp/user (REPLY 01a24b88) for ADR-069's history note. The deck's 3864 probe logins had already stopped at 04:02Z, before the provision. sshd's journal is readable only as root: `fabric-host fabric-h2 run --as root -- journalctl -u sshd`. Host time is +04.
See [[fabric-h2-setup-lane]].

*References: fabric-h2-setup-lane*

*Observed 2026-12-06 (fabric-coordinator)*
