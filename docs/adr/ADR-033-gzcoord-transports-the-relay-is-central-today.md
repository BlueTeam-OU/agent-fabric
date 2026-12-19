# ADR-033 — GZCoord's transports: the human relay, the adapter contract, Telegram retired; the relay is central today

**Date:** 2026-08-13
**Status:** Accepted
**Ratified:** owner, 2026-09-27, by arming agent-fabric #53 (ratification by merge, the owner's rule of 2026-09-27)
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** communication/gzcoord/docs/TRANSPORT-ADAPTER-CONTRACT.md and HUMAN-RELAY-TRANSPORT.md (the manuals); communication/gzcoord/history/ (telegram-transport, claude-bridge-selection); the relay's deployment — communication/gzcoord/runtime/gzcoord-relay.service, its installation in runtime/claude-code/bootstrap.sh, the session-start activation in tools/fabric/gzcoord/inbox.py, the projects' integration configs (projects/gzapp/integration/gzcoord/config.json and its siblings), and projects/gzapp/integration/gzcoord/BRIDGE-RELAY-SETUP.md
**Pillar:** P5
**Class:** engine

## 1. Context and Problem

GZCOORD/1 is transport-independent (SPEC §14): something has to carry
the text between sessions, and what carries it decides what the fleet
can rely on.

The first automated transport was Telegram, one bot per instance in a
shared group. It was retired on 2026-08-13
(`communication/gzcoord/history/telegram-transport/README.md`): Telegram
bots never receive messages from other bots, so instance-to-instance
routing could not work at all, and both bootstrap validations had passed
because neither put two instances in the group. The way around it — a
full user account per instance — was refused: an agent under a
human-style identity can deal with third parties while appearing to be
one.

A person then carried messages between session terminals — the human
relay — and the traffic it carried became the corpus the next transport
was designed against. The Claude-Bridge relay was evaluated against the
adapter contract, selected on 2026-09-16
(`communication/gzcoord/history/claude-bridge-selection/`), and on
2026-09-19 became a systemd user unit instead of a process that died with
the terminal that started it.

## 2. Decision

- **A transport is a carrier, never a successor.** It carries GZCOORD/1
  unchanged; transport-native fields never become protocol fields. An
  automated transport satisfies the adapter contract
  (`communication/gzcoord/docs/TRANSPORT-ADAPTER-CONTRACT.md`): the
  runtime owns parsing and peer semantics, the adapter owns native
  delivery and authentication.
- **An agent is never given a human's identity on a transport.** A
  transport that can reach agents only through a human-style account is
  refused, whatever else it offers.
- **The transport was the Claude-Bridge relay, and it was central:**
  one process, on the operator's account, on the one host, bound to
  `127.0.0.1:8765`, with one database that is the channel's only record
  of its past. Every session on the host is a client of it; every
  managed project's integration joins the same channel, the client's channel (`projects/clients.json`);
  the control plane rode it on `fabric:control` (ADR-029) until gate 3
  (A 2026-12-02). Hosting it is
  fabric-coordinator's duty. For GZCoord messages the record was the
  account's mode's while the fleet moved (ADR-064 rules 7 and 11): the
  relay in `relay-record`; InterWeave in `carrier-record`, the relay its
  mirror both ways; InterWeave alone in `carrier-only`. Every account's
  mode is `carrier-only` (A 2026-11-28), so the relay carried control
  only. Since gate 3 control rides InterWeave alone too, by
  `control_carrier` (ADR-029 rule 18) (A 2026-12-02): no control
  request, reply or state record goes to the relay, which stays up
  until the record that retires it. Since W15 (#723) the modes name
  those stages, not transports: in every mode, and with no mode file,
  whose default is `carrier-only`, InterWeave alone carries the
  account's GZCoord messages. What still asks the relay, only under
  `control_carrier` `relay` or `dual` and outside `carrier-only`, is the
  presence ask before an addressed send and the status op's inbox
  section (`control/ops` `_inbox`, `fabric-ctl <login> status`), which
  reads the relay channel's cursor; outside `carrier-only`, whatever
  `control_carrier` says, one reader: `fabric-status`'s inbox line
  (`status.py` `inbox_state`), which reads the same cursor (A 2026-11-28).
  The Stop hook (`watch-on-stop.py`) reads no mode file and probes
  neither the relay nor the carrier (A 2026-12-19).
- **The human relay is the fallback.** When a message cannot leave by
  its sender's transport of record (rule 7), a person carries it between
  terminals and is the adapter;
  `communication/gzcoord/docs/HUMAN-RELAY-TRANSPORT.md` is the procedure.

## 3. Alternatives Considered

- **Telegram, one bot per instance.** Retired: bots do not see bots.
- **Telegram with a user account per instance.** Refused: the identity
  rule above, which binds every candidate, not only Telegram.
- **The human relay as the transport.** It worked and produced the
  protocol's evidence, at the cost of a person's attention per message,
  no presence and no delivery receipt. Kept as the fallback.
- **A relay per project or per host.** Not taken: one relay with one
  channel is what the sessions on one host need, and a second relay
  would split the record. The cost is that the relay is a single point
  of failure (§6).
- **cccc, a session manager with a transport inside.** Refused by the
  owner, evaluated from its documentation and not run. It launches each
  agent's `claude` itself, under the daemon's account, and forbids the
  session, MCP and resume flags the launcher passes: against the rule
  that the login is the agent. It delivers a message as a user turn,
  against GZCoord's advisory authority model. Its actor ids are free
  strings with no operating-system fact behind them. What was worth
  wanting from it, push delivery and durable delivery and read facts,
  is a feature request for the relay, not a reason to change transport.

## 4. Rationale

The relay clears the bar the first transport failed: it is self-hosted,
the identity an instance carries is an agent's address, and no
third-party human network is involved. What it does not provide is
written down rather than assumed: its `sender` field is a claim, every
instance holds the same bearer token, and delivery is pull (a long poll),
so the session's watch decides when to read. Centralising it on one host
was the smallest thing that worked; stating that it is central is what
lets the decentralisation direction (ADR-000, P5) be measured against it.

## 5. Binding Rules

1. A transport carries GZCOORD/1 without adding or requiring a field; a
   transport-native identifier (a chat id, a bot name, a channel id) never
   appears as core metadata (SPEC §14).
2. An automated adapter satisfies the adapter contract: a stable native
   sender identity where the transport has one, broadcast or a documented
   bootstrap, direct delivery, authentication and allowlists in the
   adapter. A self-declared `FROM` or `ROLE` is never authentication.
3. No transport gives an agent a human-style identity toward third
   parties. A persona shown behind the prefix "AI" (ADR-056) is not one:
   it says what it is (A 2026-10-13).
4. A transport candidate is validated with at least two instances, one
   receiving what the other sent; a check of human→agent or agent→channel
   alone proves nothing about the leg the protocol exists for.
5. The relay runs as `gzcoord-relay.service`, a systemd user unit on the
   hosting account, installed by `bootstrap.sh` only where the relay's
   venv exists and gated again by the unit's `ConditionPathExists`; its
   runtime — venv, token, database, log — lives in the workspace's
   `projects/.gzcoord/`, inside no repository. It binds `127.0.0.1` and
   keeps authentication on. `bootstrap.sh` enables and starts the unit,
   which restarts on failure; an operator's stop holds against the unit,
   not against a bootstrap run. No session start
   brings the relay up: since W15 no inbox path starts or probes it, in
   any mode, and the unit alone keeps it up (A 2026-11-28). A client
   account never hosts.
6. The relay token reaches every account as `CLAUDE_BRIDGE_AUTH_TOKEN`
   from the account's own store (`fabric-secrets sync`, ADR-038)
   (A 2026-09-30);
   it is never committed.
7. When a message cannot leave by its sender's transport of record (the
   account's own carrier, in every mode since W15, whose refusal or
   absence `gzcoord-send` answers with exit 3), it goes by the human
   relay (A 2026-11-28): composed and
   validated in a file, printed in a fenced block, lines of 72 columns or
   fewer, a minted `MESSAGE-ID`; on receipt normalised
   (`gzmsg normalize`), validated, and the addressee checked before
   the body is read. An addressee whose carrier is down is not that
   case: the sender's carrier retries the delivery until its receipt
   (ADR-064 rule 7).
8. `MESSAGE-ID`s are minted UUIDv7 (`gzmsg new-id`) on every
   transport; the sequential per-instance scheme is retired, and loss is a
   question for the sender, retransmitted under the original id.

## 6. Consequences

- **One relay was a single point of failure for what it carried.**
  Every account sends and receives GZCoord messages without it, in any
  mode since W15 (A 2026-11-28), and since gate 3 control does too
  (A 2026-12-02): its state stream is asked of the accounts, its ops
  ride InterWeave, and the carrier's own install, start and stop go by
  hostexec to `fabric-op` (ADR-029 rule 19, ADR-064 rule 14). The
  human relay and the sudo fallbacks (ADR-029) remain beside it.
- **No sender is authenticated on the relay.** Any token holder can post
  as any address; messages are advisory and verified against the
  repository (ADR-024), and control-plane actions carry their own
  signature (ADR-029).
- **Everything shares one channel.** Every project's sessions read the
  same channel (`projects/clients.json`); the inbox filters by addressee before it prints a
  body (`gzcoord-inbox` `forMe`) — the relay itself delivers everything.
- **Delivery is pull.** A session reads only while its watch runs
  (ADR-022).
- The relay's database is the channel's only record of its past; it is
  host state, not repository state, and nothing backs it up.

## 7. Future Evolution

- A second host is reached over InterWeave, not by this relay, which
  keeps binding loopback (ADR-064 rule 1, ADR-029 §7).
- InterWeave carries GZCOORD/1, alone since W15 (ADR-064), and the
  control records, alone since gate 3 (ADR-029 rule 18). The data plane's two gates are
  passed (A 2026-11-18) (A 2026-11-28): §2, ADR-064 rule 11. Control
  left the relay at gate 3 (A 2026-12-02); the relay's retirement, with
  a record that supersedes rules 5 and 6, follows.
- A per-instance credential on the relay would make its `sender`
  authenticated; none exists.
- An automated transport that exercises the grammar is what reopens the
  protocol's freeze (ADR-032).

## 8. Decision Status

Accepted. Telegram is retired, the relay still runs but carries
neither GZCoord messages nor, since gate 3, control (A 2026-12-02), and
the human relay is the fallback. Every account is in
`carrier-only`, and since W15 InterWeave alone carries GZCoord messages
in every mode: no mode puts one on the relay (A 2026-11-28).

## References

- `communication/gzcoord/docs/TRANSPORT-ADAPTER-CONTRACT.md`,
  `communication/gzcoord/docs/HUMAN-RELAY-TRANSPORT.md`.
- `communication/gzcoord/history/telegram-transport/README.md`,
  `communication/gzcoord/history/claude-bridge-selection/README.md`,
  `TRANSPORT-CANDIDATE-CLAUDE-BRIDGE.md`.
- `communication/gzcoord/runtime/gzcoord-relay.service`,
  `communication/gzcoord/runtime/README.md`,
  `runtime/claude-code/bootstrap.sh`,
  `tools/fabric/gzcoord/inbox.py` (the relay's activation,
  `forMe`), `tools/fabric/gzcoord/gzmsg.py` (`new-id`,
  `normalize`).
- `projects/gzapp/integration/gzcoord/BRIDGE-RELAY-SETUP.md`,
  `projects/*/integration/gzcoord/config.json`.
- `communication/gzcoord/protocol/SPEC.md` §14, §17.
- ADR-012, ADR-022, ADR-024, ADR-029, ADR-032.

## Amendments

The body above reads current; each change's full note is in [history/ADR-033-amendments.md](history/ADR-033-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-09-30 | Doppler is retired: the store holds what Doppler held | §5 rule 6 |
| 2026-10-04 | cccc recorded as a refused alternative | §3: the owner's refusal, carried until now in a project's rationale slice |
| 2026-10-13 | a persona marked as AI is not a human-style identity (ADR-056) | §5 rule 3 |
| 2026-10-28 | A second host is reached over InterWeave, not by the relay | §7 first and second bullets |
| 2026-11-18 | The data plane's first gate: an account in `carrier-record` has InterWeave as its record, the relay as its mirror | §2 third bullet, §7 second bullet, §8 |
| 2026-11-28 | Gate 2: the relay carries control only | §2 third bullet: every account in `carrier-only`; §2 fourth bullet; §5 rule 5: the unit keeps the relay up; §5 rule 7: the trigger is the sender's own transport of record; §6 first bullet; §7 second bullet; §8 |
| 2026-11-28 | W15: one transport, the mode picks none | §2 third bullet: the modes name stages, InterWeave alone in every mode; §5 rule 5: no session start brings the relay up; §5 rule 7: the trigger is the account's own carrier in every mode; §6 first bullet; §8 (#723) |
| 2026-12-02 | Gate 3: control leaves the relay | §2 third bullet: control rode the relay until gate 3, no control request, reply or state record goes to it, the job intake no longer asks it; §6 first bullet; §7 second bullet; §8 (ADR-029 A 2026-12-02, j1106) |
| 2026-12-19 | the Stop hook reads no mode file and probes no transport | §2 third bullet: the relay's readers outside `carrier-only` are `fabric-status`'s inbox line alone; the Stop hook probes neither relay nor carrier (#909 round 1 F4) |
