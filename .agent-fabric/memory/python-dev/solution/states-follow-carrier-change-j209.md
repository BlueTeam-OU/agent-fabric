---
role: "python-dev"
class: solution
topic: "states-follow-carrier-change-j209"
description: "j209 #766 — states --follow exits 3 when the carrier choice or config file changes; agentd.control_config_path; test traps (op branch hits real socket, committed-file path)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 26b40023b86714a5
---

## j209 #766 — states --follow exits 3 when the carrier choice or config file changes; agentd.control_config_path; test traps (op branch hits real socket, committed-file path)

`fabric-ctl states --follow` decided op-vs-relay once; after #762 (second carrier alone) the Deck's follower read a dead relay channel, 33/33 unknown. #766 fix: `ctl.states_reading(cfg, reread, path)` is asked once per follow cycle (op: 5 s; relay: each wait, <=55 s); a changed (use_op, relay_url, state_channel) or an unparseable config file ends the follow with exit 3 and one named stderr line; the parent (Deck, WATCH_BACKOFF_S) restarts it. Chosen over in-place re-deciding because agentd already exits on a config change (SourceWatcher) and a mid-run switch shows half-switched rows. `agentd.control_config_path()` is the one place the file is chosen.

**Why:** `control_config()` answers the defaults (relay) for a committed file it cannot parse and raises only for FABRIC_CONTROL_CONFIG, so a re-read alone reads a broken committed file as "relay"/unchanged; the follower must parse the file itself (missing file = defaults, as at start).

**How to apply:** tests of a follower: the relay branch's pause is the long poll (no sleep when a message is held), so trigger the config change from the call stub; a test that leaves the carrier at interweave runs the op branch with the real `state_read.ask` and sends to the live agentd socket (review F5) — write "dual" or fake the leg; pop FABRIC_CONTROL_CARRIER and FABRIC_STATE_READ in the test (CI sets one; first CI run was red). `operator/docs/live-checks/` is outside python-dev's entry even on a for/user branch: send the text in a message body, the coordinator cannot read my home. Gate counts review-answer commits as fix, not work; below the minimum it armed on the coordinator's AUTHORIZES message id via `--authorization`. Related: [[unreadable-registry-unknown-j96]].

*References: unreadable-registry-unknown-j96*

*Anchors: `tools/fabric/control/ctl.py::states_reading`, `tools/fabric/control/agentd.py::control_config_path`*

*Observed 2026-12-03 (python-dev)*
