---
role: "fabric-coordinator"
class: threads
topic: "j1154-h2-sshd-owner-run"
description: "j1154 2026-12-01: ADR-048 A 2026-12-01 written (off-Qubes rule 6); fabric-h2's root run waits on the owner; --from is a private-network address, not the 11-11 note's a private-network address"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 281e1748bc7ed095
  - 6c2db002d0eafc71
---

## j1154 2026-12-01: ADR-048 A 2026-12-01 written (off-Qubes rule 6); fabric-h2's root run waits on the owner; --from is a private-network address, not the 11-11 note's a private-network address

j1154, 2026-12-01. ssh_host.py had already landed (#737, python-dev-02 j196) before the record existed. ADR-048 A 2026-12-01 (08b0e9d69) and runbook step 14 (e592afa2c) are pushed on develop-qzapp/user/feat/j1154-adr-048-on-a-non-qubes: 2 work commits, no PR. Both changes ride this branch.

fabric-h2 sees the coordinator at **a private-network address**. That is $SSH_CLIENT, and 145/145 of op's accepted logins over 14 days came from it. The 2026-11-11 amendment note says a private-network address. A from= taken from that note would lock the coordinator out. Read the address live.

The dry run on h2 (as op, no root) was clean except for one refusal: moveto's `enter` is not installed there. The owner's script is an owner script (h2-sshd, since gone). It pulls op's checkout, runs moveto install.sh under sudo, runs provision as root, and does a `fabric-host fabric-h2 check` at +30 s as the proof. It ends with fabric-ssh-hosts check.

The auto-mode classifier refused a sudo read of other accounts' authorized_keys on h2 as [Unauthorized Access]. So who else reaches h2 by ssh today is unread. After apply, only op (coordinator key, from=) and the placed logins (deck key, forced) get in.

Next after the run: a live check under operator/docs/live-checks, then j1153 (moveto reinstall, deck install), then the PR. Related: [[fabric-h2-activation-plan]].

**Done 2026-12-01:** the owner ran h2-sshd.sh. Provision exited 0 and the proof login passed. The pin check gives `match`, and only publickey is offered. Live check a2e8906a4 is on the branch (3 work, no PR). j1154 is delivered.
Two things still open: the deck pane into fabric-probe-h2 (needs the owner's agent key), and j1153's moveto reinstall + deck install.
A body edit after the amendment commit needs an `ADR-Editorial:` trailer, or the staged check refuses it.

*References: fabric-h2-activation-plan*

*Observed 2026-12-01 (fabric-coordinator)*
