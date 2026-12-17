---
role: "fabric-coordinator"
class: workflow
topic: "stuck-agent-read-its-pane"
description: "An agent 'idle' with a queued job may be stuck on its own session's auto-mode refusal; read its pane with agent-fabric-fleetdeck pane read and answer what it could not send"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 468153fce3368398
  - 9d46cd97416c9641
  - cd915735f3bfeeaf
---

## An agent 'idle' with a queued job may be stuck on its own session's auto-mode refusal; read its pane with agent-fabric-fleetdeck pane read and answer what it could not send

2026-10-14: the owner asked whether python-dev-04 was idling. Its pane (`agent-fabric-fleetdeck
pane list` → its harness pane, then `pane read <id> --source recent --lines 80`) showed it had
written the reply I asked for, but auto mode's safety check refused its `gzcoord-send` because of
earlier conversation content, "for the rest of this conversation"; it stopped and waited for its
human. I answered from what the pane showed (REPLY 01a13920-de38), and its inbox watch woke it.

**Why:** a session refused by its own classifier cannot message, so it looks idle on the board
and nobody hears why.
**How to apply:** for an agent idle on a queued request, read its pane before nudging; answer what
it wrote; tell it to deliver by commits/PR and take `fabric-jobs next` (a fresh session sends
again). The deck view itself is readable the same way (the board pane, `--source visible`); a
non-interactive `fleet-deck snapshot` is rust-ui-dev-02's j13. Related: [[nudge-idle-agent-by-message]].

2026-11-26 (j1116): deaf.py reported p2p-network-dev-01 "idle and deaf"; its pane showed it waiting
on its own kill hook's confirmation prompt (pids in `$D`), not idle. A pending permission prompt is
its human's to answer, so tell the owner. `pane list` is JSON (filter `tokens.account` and
`label == "harness"`); `pane read` prints plain text, not JSON.


2026-11-27 (j1022): deaf.py reported rust-ui-dev-02 "idle and deaf" (watch ended on a delivery, 734 s); its pane showed it mid-turn (agent_status working, sending a REPLY, a code-plan subagent running). A long turn acting on the delivery reads as deaf; check `agent_status` in `pane list` before acting.

2026-12-09 (j1372): a "deaf" job queued a day earlier was stale on arrival: `fabric-ctl <login> deaf` read "no (a watch runs)"
and the pane showed the agent had worked since, then gone idle with jobs queued. Run the deaf op first; an idle agent whose
watch runs is woken by a GZCoord INFO (its doorbell fires within seconds), no pane typing needed.

*References: nudge-idle-agent-by-message*

*Observed 2026-10-14 (fabric-coordinator)*
