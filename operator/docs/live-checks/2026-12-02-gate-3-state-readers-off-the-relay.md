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
In the first window no account's agentd was touched: every override
was set in the reading process only, and every account stayed on
`dual`. The second window, below, put three daemons on InterWeave
alone.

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

## Then: the operator's agentd on InterWeave alone (15:00-15:20Z)

The runs above left every agentd on `dual`. In a second window the
operator's own unit took `FABRIC_CONTROL_CARRIER=interweave` through a
systemd drop-in (`agent-fabric-agentd.service.d/j1106-carrier.conf`),
restarted at 15:00:15Z and said so in its journal: "agentd:
develop-qzapp/user on InterWeave alone (fabric-control); the relay's
control channel is not read or posted". python-dev-02 (j201) and
python-dev-03 (j205) did the same on their own units in the same
window. python-dev-02 reported (REPLY 01a23770): the drop-in from
15:00:14Z, the same journal line, then "InterWeave leg: roster verified
in 15.0 s, child ok after 15.0 s" at 15:00:30Z; `pool-list` at
15:00:26Z, exit 3, the socket refused, 12 s after the restart with the
roster still verifying (that command ran under the config file's `dual`,
not the unit's override, and said "the relay carries alone"); `pool-list` at 15:01:31Z, exit 0, answered by
the holder; `presence.py check` for `develop-qzapp/user`, exit 0,
`checked: true`; the operator's asks answered "via interweave"; the
drop-in gone at 15:20:04Z and the environment read back without it.
python-dev-03 reported (REPLY
01a23757): the drop-in from 15:00:27Z, its journal saying "on
InterWeave alone (fabric-control); the relay's control channel is
not read or posted"; `control/queue.py pool-list` at 15:00:43Z, exit
0, answered by the holder (`user`) with status ok; `control/presence.py
check` for `develop-qzapp/user` at 15:01:05Z, exit 0, `checked: true`
with no problems, its relay token empty, so the answer came without
the relay's credential; the drop-in removed at 15:20:16Z and the
unit's environment read back without the override at 15:20:23Z. The checkout was 2c564e45c (main
68f711f87 merged). The reading process kept the override and the
relay URL on the logging listener.

| run, 15:01:30-15:02Z | exit | rows | relay requests logged |
|---|---|---|---|
| `fabric-ctl all ping --json` | 0 | 33, all ok | 0 |
| `fabric-ctl all status --json` | 0 | 33, all ok | 0 |
| `fabric-ctl all states --json` | 0 | 33 | 0 |
| `fabric-ctl all jobs --json` | 0 | 33, all ok | 0 |
| `fabric-ctl python-dev-02 interweave` | 0 | carrier `interweave` | 0 |
| `fabric-ctl python-dev-03 interweave` | 0 | carrier `interweave` | 0 |
| `fabric-ctl python-dev-04 interweave` (still `dual`) | 0 | carrier `hostexec`, after "did not answer by InterWeave within 30 s" | 0 |
| Fleet Deck `snapshot board` | 0 | 33 agents, none unknown | 0 |

The operator's `control-arrivals.jsonl` for the window holds every
reply fabric-ctl took, each by InterWeave with verdict `ok`: 33 each
of ping, status, jobs, gateway and identity, and the 2 carrier reads.
None came by the relay.

The carrier read (`interweave`) rides InterWeave only when both ends'
daemons have the relay off: a `dual` daemon refuses it as a relay-only
op, and fabric-ctl then asks that account through hostexec to
`fabric-op` (ADR-064 rule 14) after its 30 s wait. When the committed
value changes, every account moves with one `upgrade fabric` and its
agentd's restart, so that wait belongs to the rollout window, not to
the steady state.

**Found: an agentd's socket refuses for about 15 s after it starts.**
Its InterWeave leg verifies the roster first (15.0 s on python-dev-02),
and an ask through the socket in that time (presence, `pool-list`,
`pool-claim`, `job-state`) is refused: exit 3. Under `dual` such an ask
had the relay beside it; under InterWeave alone it has nothing until
the leg is up, so every agentd restart (each `upgrade fabric`) opens a
15 s gap for its own account's asks. Not a reason to hold the switch:
the refusal was seen under `dual`, which exited 3 with the relay beside
it; what an ask under InterWeave alone does in the gap (its exit and its
words) was not run, nor whether each caller retries. Whether the
socket should accept and hold the ask until the leg is ready is
python-dev's to decide (an OBSERVATION from fabric-coordinator).

## Not verified here

- Every account's agentd on InterWeave alone at once: three were
  (the operator, python-dev-02 and python-dev-03), the rest stayed
  on `dual` and answered the operator's carrier-alone requests over
  InterWeave as `dual` does.
- `pool-claim` and `job-state` were not run (each changes a job);
  `tests/test_control_interweave_only.py` holds them with the relay
  refusing every connection.
- The relay itself was never stopped; the listener stood in for it
  only in the reading process.
