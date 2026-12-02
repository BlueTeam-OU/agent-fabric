# 2026-12-02: gate 3, the state stream's readers and Fleet Deck's dots off the relay

**Why.** Gate 3 of `docs/proposals/gzcoord-interweave-only-cutover.md`
(§4) names InterWeave alone for control only after two read-backs: the
state stream's replacement (Fleet Deck's dots read idle with the relay
down) and the four relay-only ops over `fabric-op`. This is the first
one. It decides whether the readers of the `state` records need the
relay once `runtime/control/config.json` `control_carrier` names
InterWeave alone (job j1106).

**Who, from where.** fabric-coordinator (`user` on develop-qzapp), the
operator, on 2026-12-02 between 13:56 and 14:10Z. Every account and
the checkout were at cd773ea06; Fleet Deck was herdr 7c7160f3
(`fleet-deck/fabric-view`, which reads the fleet through
`tools/fabric/fleet.py` and so through `fabric-ctl all states`).
No account's agentd was touched: every override below was set in the
reading process only, and every account stayed on `dual`.

**The relay, watched.** `CLAUDE_BRIDGE_URL` pointed at a scratch HTTP
listener on 127.0.0.1 that logged every request and answered 503. So
"the relay was not asked" is a count of zero logged requests, not a
run that happened to survive. The listener's first life ended on its
own timeout during the first Fleet Deck runs; those runs are not
counted, and the runs below are the ones made after it was restarted
and probed (one logged request, then the log cleared).

## The runs

| run | override in the reading process | exit | rows | relay requests logged |
|---|---|---|---|---|
| `fabric-ctl all states --json` | none (the relay as today) | 1 | 33 | (real relay) |
| the same | `FABRIC_STATE_READ=op`, relay URL to the listener | 0 | 33 | 0 |
| the same, the control | relay URL to the listener only | 3 | 0 | 1: `GET /api/messages?channel=fabric:state:control` |
| Fleet Deck `snapshot board` | none | 0 | 33 agents | (real relay) |
| the same | `FABRIC_STATE_READ=op`, relay URL to the listener | 0 | 33 agents | 2, both `POST /api/send` |
| the same, the control | relay URL to the listener only | 0 | 33 agents | 4: 1 state read, 3 sends |
| Fleet Deck `snapshot board` | `FABRIC_CONTROL_CARRIER=interweave`, relay URL to the listener | 0 | 33 agents | 0 |
| `fabric-ctl all states --json` | the same | 0 | 33 | 0 |
| `control/queue.py waits` (14:10Z) | the same | 0 | 33 accounts, no waits, none unknown | 0 |
| `control/queue.py pool-list` | the same | 0 | the holder (`user`) answered, status ok | 0 |
| `control/queue.py waits`, the control | relay URL to the listener only | 3 | none | 1 |

The control rows show the measurement was live: without the override
the readers do ask the listener, and fail on its 503 (`fabric-ctl:
the relay refused (HTTP 503)`). Under `FABRIC_STATE_READ=op` alone
the state read leaves the relay, but fabric-ctl's other ops still
post their requests there, as `dual` does: the two sends. With
`FABRIC_CONTROL_CARRIER=interweave` nothing reaches the relay.

## The dots

The relay read and the op read of `fabric-ctl all states` agree on
every develop-qzapp account (31 of 33, compared on each row's
state). The two that differ are the fabric-h2 logins, which cannot
reach the relay: `fabric-probe-h2` and `operator-fabric-h2` are
`unknown` from the relay and `none` and `idle` when asked. The Fleet
Deck board under `FABRIC_CONTROL_CARRIER=interweave` shows the same
dots as under the relay, row by row, except two sessions that
changed between the runs (`user` from blocked on a permission
prompt to working, `rust-ui-dev-02` from idle to working). Its
header's "2 not known" and the footer's "attention not read for 2
agents" are gone: those were the fabric-h2 logins.

## What it decides

The state stream's readers (`fabric-ctl states`, and through it Fleet
Deck's board; the queue's `waits` and the pool's holder, which ask
through `state_read` and the account's own agentd) do not need the
relay under
InterWeave alone, and read more of the fleet than the relay does:
the dots do not go idle. That half of gate 3 is met.

## Not verified here

- An account's own agentd running with `control_carrier` InterWeave
  alone: every account, the operator's included, stayed on `dual`.
  The ask went from the operator's process over each account's
  carrier as `dual` carries it. The override on the operator's agentd
  and two accounts is a separate window.
- `pool-claim` and `job-state` were not run (each changes a job);
  `tests/test_control_interweave_only.py` holds them with the relay
  refusing every connection.
- The relay itself was never stopped; the listener stood in for it
  only in the reading process.
