---
role: "fabric-coordinator"
class: workflow
topic: "deck-ssh-probe-needs-deck-agent"
description: "probing a deck ssh link by hand: fabric_deck has a passphrase, so set SSH_AUTH_SOCK to the deck's agent or PK_OK is followed by a false 'Permission denied (publickey)'"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - abbf6c3b26507513
---

## probing a deck ssh link by hand: fabric_deck has a passphrase, so set SSH_AUTH_SOCK to the deck's agent or PK_OK is followed by a false 'Permission denied (publickey)'

2026-12-14, after develop-qzapp switched gateway: I probed fabric-h2 with `ssh -i ~/.ssh/fabric_deck -o BatchMode=yes …`
from my session, got "Server accepts key" then "Permission denied (publickey)", and sent operator-fabric-h2 and the owner
hunting for a PAM/sshd change on fabric-h2. The real cause: my Bash has no SSH_AUTH_SOCK, and the deck key needs a
passphrase. The deck's ssh processes use `~/.config/agent-fabric-fleetdeck/herdr.sock.agent` ->
`/run/user/1000/fabric-deck/agent.sock`; with `SSH_AUTH_SOCK=/run/user/1000/fabric-deck/agent.sock` the same probe
authenticated (enter-ssh then exits 2 on a non-verb like `true`, which is success for the probe).

What the panes actually met: links frozen on the dead path (no ServerAliveInterval, j1495), then after the reconnect
burst sshd's PerSourcePenalties ("Not allowed at this time" at banner) for ~10 min, which lifts on its own.

**How to apply:** before calling a deck ssh failure server-side, run the probe with the deck's agent socket and check
`ssh-add -l` on it. Related: [[ssh-pane-link-via-state-record]], [[type-into-ssh-pane]].

*References: ssh-pane-link-via-state-record, type-into-ssh-pane*

*Anchors: `runtime/provisioning/moveto/moveto.py::UserKnownHostsFile`*

*Observed 2026-12-14 (fabric-coordinator)*
