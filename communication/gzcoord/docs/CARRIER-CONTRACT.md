# The InterWeave carrier: wire framing, receipt and adapter channel

Decisions: agent-fabric ADR-064 (rules 5-10), ADR-033, ADR-041.
This is the contract the carrier (`tools/fabric/gzcoord/carrier/`) and the
two adapters (`send.py`, `inbox.py`) are built against. It adds nothing to
the GZCOORD/1 grammar (ADR-033 rule 1); everything below is carrier to
carrier (on the coordinator's host or, by a roster row's `host`, another), or
adapter to carrier on one host.

The rule for a row without `host` (§1, §4, §5, §7) is ADR-064 rule 2 as
amended on 2026-11-29: such a row is on the coordinator's host, the hosts
registry's one host with no `ssh` (`roster.coordinator_host`, landed with
BlueTeam-OU/agent-fabric#729). A roster in which no row names a host reads
no registry and names no coordinator; a hostless row is then on the reading
carrier's own host, which is the same answer while every row is on one host.

## 1. Names

| what | value |
|---|---|
| profile name (every account) | `gzcoord` |
| endpoint id leased by the carrier | `gzcoord` |
| client kind presented in the IPC `hello` | `automated-client` |
| roster port range | 47100-47199: a row without `host` listens on loopback, a row with one on the wildcard address. A peer is dialled at loopback exactly when its row host (§4: its `host`, else the coordinator's host) is the dialling agent's own host, the host part of its identity address; otherwise at its host's address, except that a profile rendered on another host gives a peer on the coordinator's host no static-bootstrap entry, only its allowlist place: only the coordinator's host dials, and the return rides the connection it opened (ADR-064 rule 1, A 2026-11-29). The same rule is to decide recipients (§4), senders (§5) and the dial, in `roster.row_host` |
| message media type | `application/vnd.agentfabric.gzcoord.v1` |
| compressed message | same, plus `;ce=deflate` (zlib; the only codec) |
| chunk media type | `application/vnd.agentfabric.gzcoord-chunk.v1` |
| receipt media type | `application/vnd.agentfabric.gzcoord-receipt.v1` |
| doorbell media type, to a session's `claude` endpoint (§4a) | `application/vnd.agentfabric.gzcoord-doorbell.v1` |

## 2. Payload framing (one direct send = one InterWeave payload)

The payload ceiling is 49152 bytes (InterWeave ADR-0026) and does not rise.

- **plain**: UTF-8 text of the whole GZCoord message, when it fits.
- **compressed**: past the ceiling, zlib (level 9) of the UTF-8 text under
  `;ce=deflate`, when that fits. Decompression is bounded (4 MiB).
- **chunked**: when the compressed form still exceeds the ceiling, N chunks
  (2 <= N <= 16), each its own direct send with its own transport
  `message_id`. A chunk payload is one ASCII JSON header line, `\n`, then a
  slice of the compressed bytes. Header keys, exactly:
  `{"id": <MESSAGE-ID>, "i": <0-based index>, "of": N, "ce": "deflate",
  "sha256": <hex sha256 of the whole compressed body>}`. The header line is
  at most 512 bytes. The receiver holds partial messages in memory (at most
  16 in flight, at most 4 per source PeerId so one roster member cannot hold
  the whole budget, keyed by source PeerId and MESSAGE-ID), reassembles in any
  order, refuses a digest mismatch, and appends to the journal only the
  reassembled message. A restart loses partials; the sender's retry resends
  every chunk.
- A message needing more than 16 chunks (or past 4 MiB) is refused by the
  sender, never truncated.

## 3. Receipt

After the receiving carrier has finished with a message, it sends the sender
one direct message: media type `...gzcoord-receipt.v1`, payload the
MESSAGE-ID as UTF-8 text, to the sender's `gzcoord` endpoint. "Finished"
means: appended to the journal when ADR-041 rule 2 admits it; filtered out
(not addressed to this agent: a `TO-ROLE` it does not hold, a broadcast
filtered as today) otherwise, because the sender sends to every roster
member for `TO-ROLE` and broadcast and would retry for ever to a member
that filters. A message already finished (a retry) is answered with the
receipt again, without a second journal append. A receipt is never a
GZCoord message and never enters a journal or an inbox.

The sender's delivery is done on the receipt of the member it was sent to,
identified by the receipt's authenticated source PeerId mapped through the
roster; a receipt naming a MESSAGE-ID the carrier did not send to that
member is ignored.

## 4. Sender behaviour (ADR-064 rules 6, 7)

- Recipients: `TO <host>/<login>` is the valid roster member, other than
  this agent, with that login whose host is the address's host: the row's
  `host`, or the coordinator's host for a row that names none: the hosts
  registry's one entry with no `ssh`, the same entry on every host that
  reads the registry. A row on any other host names it, and a row naming
  the coordinator's host is refused (ADR-064 rule 2, A 2026-11-29). The
  same login on another host is not carried.
  `TO-ROLE` and `BROADCAST` are every other valid roster member. An
  address with no valid row is not carried (relay alone).
- A send to this agent itself: a direct `TO` naming the sender's own
  address, without `BROADCAST: true`, while the carrier holds a verified
  row for this agent, is not put on the wire. The roster never lists an
  agent as its own recipient, because a peer does not dial itself. The
  carrier keeps the message as an arrival, exactly as it keeps one from a
  peer (§5; its verdict is `mismatch` when `FROM` is not this agent), and
  answers `carried: 1, queued: 1, posted: 0`. A journal that cannot keep
  it is a refusal before any record (`ok:false`, `queued: 0`), so the
  message stays unsent and is never counted as carried. A retired message
  type takes the ordinary path (#754).
- One delivery per (MESSAGE-ID, recipient), its transport `message_id`s
  minted once and kept across retries and restarts in
  `<state>/agents/<login>/interweave/deliveries.jsonl`.
- The sender's record of a delivery keeps `enc`, how the payload went:
  `plain`, `compressed` or `chunked` (§2). It is written on the `queued`
  event, kept across retries and restarts, and kept when the delivery moves
  to `delivered.jsonl` (done or abandoned). A record written without it
  reads as `plain`. It is the parity report's evidence for what each
  encoding cost; it is not on the wire and not in `status`.
- Retry: 1 s doubling to 5 min, no count limit, until the receipt. A daemon
  refusal that a retry cannot mend (`UnauthorizedPeer`, `InvalidArgument`,
  `PayloadTooLarge`) is recorded on the delivery as blocked and the
  delivery stays outstanding, visible in `status` (section 6).
- Pacing: fan-out is sent one recipient at a time, in roster order. An
  `Overloaded` refusal is retried; the receiving ingress bucket (32 burst,
  then 2 a second per peer) is InterWeave's.

## 4a. Doorbell (ADR-064 rule 15)

A session holds its profile's `claude` endpoint through the InterWeave
Claude Code plugin (roster `CLAUDE_ENDPOINT`). The receiving carrier cannot
write to it: InterWeave refuses a direct send naming the profile's own
PeerId (`InvalidArgument`). So the sender rings it.

- When the receipt of a delivery (§3) arrives and the message was a direct
  `TO` (no `BROADCAST: true`), not a retired type and not a send to this
  agent itself, the sender sends that recipient's PeerId, endpoint
  `claude`, one direct message: media type `...gzcoord-doorbell.v1`,
  payload UTF-8 text that the carrier composes. It is built from the
  MESSAGE-ID, the address the roster maps the sender's own row to, the
  message type, and the drain command that reads that MESSAGE-ID without
  consuming it. Nothing else of the message goes in.
- `TO-ROLE` and broadcast copies ring nothing: a receipt also answers a
  copy the recipient filtered (§3), so the sender cannot tell who kept it.
- Once per delivery, best effort. No delivery record, no retry, no receipt.
  A doorbell never changes a delivery's state. A refusal is counted in
  `status` and dropped, whether `RemoteEndpointUnavailable` (no session
  holds the endpoint; the code `ipc.py` otherwise retries), an overload or
  a timeout. An overload pauses sends as a delivery's does, since both draw
  on the recipient's per-peer bucket. A restart loses the doorbells still
  waiting; it never repeats one: the receipt is on disk before the ring is queued.
- An accepted doorbell is not a shown message: one sent before a `claude -p`
  session's first turn was lost, an interactive session unmeasured (`docs/live-checks/2026-12-08-claude-endpoint-doorbell.md`).
  The journal and the inbox stay the delivery of record, and a session
  acts on a MESSAGE-ID once, whichever told it first.
- A doorbell that reaches a carrier's `gzcoord` endpoint is unreadable: no
  receipt, no journal entry.
- A session in plan mode turns a doorbell away itself, at its
  `UserPromptSubmit` hook (agent-fabric ADR-022 rule 5, A 2026-12-31); the
  sender rings as above and cannot tell. The message waits in the journal
  for the inbox watch, which delivers it when the hold ends.

## 5. Receiver behaviour (ADR-064 rules 9, 10, 11)

A delivery event carries the source PeerId. The carrier maps it through the
valid roster to `<row host>/<login>`, the row host being its `host` or, for
a row that names none, the coordinator's host (§4); a PeerId absent from
the roster is dropped and counted, never admitted. For an
admitted-by-roster message:

1. parse the header; verdict = `ok` if `FROM` equals the mapped address,
   else `mismatch`;
2. if addressed to this agent (the inbox's `for_me`), append one line to
   the arrival log, `<state>/agents/<login>/
   gzcoord-arrivals.jsonl`: `{"mid", "addressee", "carrier":
   "interweave", "t", "verdict"}` (the relay path writes the same line with
   `"carrier": "relay"` and `"verdict": "unauthenticated"`, journal on or
   off, for a copy addressed here only). A copy this agent filters out (a
   `TO-ROLE` it does not hold, a broadcast it does not take) is logged by
   neither path, so the parity report counts no miss for a member that was
   never an addressee; it is still receipted (§3). ADR-064 rule 11's "one
   line per copy received" is read so: a copy received for this agent. The arrival log is the
   parity report's evidence (rule 11) and
   decides nothing about showing (§6, the shown ledger). It has two
   writers, the carrier and the relay inbox path: each line is one
   `write()` on a descriptor opened `O_APPEND`, under an exclusive `flock`
   on the log;
3. if addressed to this agent (the inbox's `for_me`), append to the journal
   with carrier `interweave` (`episodic.inbound`); on failure send no
   receipt: the sender retries;
4. send the receipt (section 3).

A `mismatch` message is journaled and shown with the mismatch, never as from
its `FROM` (rule 9). No PeerId, EndpointId, transport `message_id` or port
is ever written into a message, a journal row's metadata or the arrival
log (rule 10).

## 6. Adapter channel

A Unix stream socket at `$XDG_RUNTIME_DIR/agent-fabric/gzcoord-carrier.sock`
(directory 0700, socket 0600, the account's own; the carrier unlinks a stale
one at start). One JSON object per line in, one per line out, then the
connection closes. Lines are UTF-8 JSON written without ASCII escapes, and
a request line is at most 9 MiB. The send adapter encodes the request first
and refuses it, naming the encoded size, when the message is over 4 MiB
(§2) or the encoded line over 9 MiB (a C0 control character escapes to six
bytes); it reports that as `failed`, never sending a line the carrier would
refuse.

- `{"op":"send","message_id":<id>,"text":<message>}` ->
  `{"ok":true,"carried":<n recipients>,"queued":<n durably recorded>,
  "posted":<n the daemon accepted so far>}` or `{"ok":false,"error":<why>}`.
  A send to this agent itself (§4) answers `carried: 1, queued: 1,
  posted: 0`: the arrival is durable in the journal and its spool, and
  the daemon was never asked. If the journal cannot keep it, the answer
  is `ok:false` with `queued: 0`.
  The call returns once the delivery records are fsync'd (within 10 s), not
  on receipt. `ok:true` means every recipient's record is durable
  (`queued == carried`); a call that durably recorded only some of them
  answers `ok:false` with the `queued` count, and the carrier keeps the
  records it wrote. A send refused before any record is written (a message it cannot parse or frame, a MESSAGE-ID that is
  not the message's own, a send to this agent itself its journal cannot
  keep) answers
  `{"ok":false,"error":<why>,"carried":0,"queued":0}`. An `ok:false`
  means "nothing recorded" only when it carries `queued` and it is
  explicitly 0; an `ok:false` without a `queued` count (a request the
  channel refused as `bad request`, a handler that raised partway) is
  "outcome unknown", since recipients may already be recorded, and the
  sender never reads it as proof the message went unsent. The send adapter reports `accepted` to the journal on
  `ok:true` with `carried > 0`, `failed` when the carrier is unreachable or
  answers `ok:false` (naming the queued count, if any), and nothing when
  `carried == 0` (no recipient: the relay's outcome is the row's). No reply
  line, one that does not parse, or an `ok:true` with `queued != carried` is
  `failed` too: every call ends in exactly one of the three. Provenance is set by
  `episodic.out_final` for the first carrier to accept and left by a later
  accept (rule 7). That `carried == 0` is nothing holds for a mirror only:
  as the transport of record (carrier-record, carrier-only) the adapter
  answers `not-carried`, which is not accepted, and the sender exits
  not-sent. `accepted` is `ok:true` with `carried > 0` and
  `queued == carried`.
- `{"op":"unseen"}` -> `{"ok":true,"records":[{"content","ts","seq":null,
  "message_id","verdict","sender"}]}`: InterWeave arrivals journaled, in arrival
  order, each listed again on every call until the shown ledger below holds
  its final line (`"via": "interweave"`, or, for an `ok` copy, any final
  line for its MESSAGE-ID). The carrier reads the ledger, under a shared `flock` (`LOCK_SH`) so it
  never reads a line half written, and never
  writes it, so an inbox that dies after `unseen` loses nothing: the next
  call lists the record again, and the ledger keeps a re-listed record
  from being shown twice. Whether one is shown is not the carrier's to
  decide: the inbox passes each through the ledger, exactly as it does a
  relay record. `sender` is the address the valid roster maps the sending
  PeerId to (`<host>/<login>`, §5), which is what the inbox shows as the
  message's sender (rule 9); it is never the message's `FROM`, which a
  `mismatch` verdict says differs from it. A record the carrier cannot
  attribute is not listed (§5 drops a PeerId absent from the roster).
- `{"op":"wait","seconds":<n>}` -> `{"ok":true,"records":[...]}`: the
  records `unseen` lists, held up to `<n>` seconds (clamped to 55) until one
  is listed. An arrival wakes it; it also looks again every second, since
  the ledger settling a record is written by the inbox and wakes nobody. A
  `seconds` that is not a number is `{"ok":false,"error":"bad request:
  ..."}`. It is the watch's clock when the carrier is the transport of
  record (carrier-record, carrier-only).
- `{"op":"status"}` -> counts per recipient: outstanding, blocked (with
  code), posted-awaiting-receipt, oldest age.
- `{"op":"abandon","message_id":<id>,"recipient":<login>,"by":<operator>}`
  -> `{"ok":true,"abandoned":true|false}`: the operator's way to end a
  delivery (a re-keyed or removed roster member, rule 3). It is the only
  way a delivery ends without its receipt; the event (who, when, MESSAGE-ID,
  recipient) is appended to the delivery record, and the delivery is moved
  to `delivered.jsonl` marked `abandoned`. The CLI is
  `gzcoord-carrier abandon <message-id> <recipient>`.

Every connection is checked with `SO_PEERCRED` before a byte is read: the
peer's uid must equal the carrier's, else the connection is closed unread
(the directory and socket modes are the default, not the check).

**The shown ledger decides what a session sees, and needs no carrier.**
`<state>/agents/<login>/gzcoord-shown.jsonl` is the inbox's own file,
written by both inbox paths and by nothing else. Before showing a message,
an inbox path takes an exclusive `flock` on the ledger and looks its
MESSAGE-ID up:
- absent: it appends `{"mid", "via": "relay" | "interweave", "t",
  "pending": true}`, shows the message, then appends the final line (the
  same without `pending`), each in one `write()`, then releases the lock;
- pending only (an inbox path died between the two appends): the message
  may or may not have reached the session, so it is shown once more,
  flagged "may repeat: an earlier showing was interrupted", and its final
  line appended;
- present: it does not show it, with one exception (rule 9): a copy whose
  verdict is `mismatch`, when the copy already shown was the relay's and
  no flagged line exists for it, is shown again, flagged and naming the
  message shown first, by the same two writes: `{"mid", "via":
  "interweave", "t", "flagged": true, "pending": true}`, the flagged
  showing, then the final line (the same without `pending`). A flagged
  pending-only line is shown once more, flagged "may repeat", and its
  final line appended; a flagged copy with its final line is never shown
  again.
With the carrier as the transport of record, a message both carriers
brought is decided from the carrier's copy first, so it is shown from the
carrier, its sender verified; the relay's copy is marked quiet and
acknowledged.
This holds whichever carrier arrives first, with the carrier running,
stopped or crashed, and with the journal on or off. No order loses a
message, and none shows one twice unannounced: the only second showings
are rule 9's flagged mismatch copy and the flagged repeat after an
interrupted showing, the one window no record-and-show order can close
(recording first would lose a message instead). "Shows" inside the lock is
writing the message to the session's output and nothing that waits on the
session, so the lock is held for that write and no longer.

Neither the ledger nor the arrival log is rotated during the dual run: a
line dropped while a copy of its MESSAGE-ID can still arrive would show
that copy again. How long a copy can still arrive is what the parity
report measures (ADR-064 rule 11), and rotation is set from it then.

**The relay path fails open.** When the carrier is unreachable (not
started, crashed, journal off) the relay inbox does not wait for it: it
shows through the shown ledger, which it reaches on its own. That holds
while the carrier is a mirror; so do the adapter's stderr lines saying
"the relay carries on". As the transport of record the adapter prints
nothing and raises: a send it did not accept or a wait it did not answer
is the caller's exit status, never a quiet "nothing arrived".

The inbox adapters feed `unseen` records into the same page flow as relay
records (classification, journal, acknowledgement, rendering), so a
delivery from either carrier takes the same path and the same exit codes.
The ledger's pending line comes before the relay acknowledgement: a relay
record is acknowledged only once the ledger holds a line for it, so an
inbox that dies between the two loses nothing; the relay redelivers and
the ledger decides.
With `GZCOORD_JOURNAL=off` the adapters do not call the carrier in
`relay-record`; in a carrier mode a send goes to it, with its bypass
line, and a receive is refused; `run` refuses to start (ADR-064 rule 8).

## 7. The carrier process

One per account, under `interweave-client@gzcoord` (InterWeave's client unit
template, `BindsTo=` its daemon): opens the data socket
`$XDG_RUNTIME_DIR/interweave/gzcoord.sock`, claims endpoint `gzcoord` as
kind `automated-client`, negotiates keepalive, never opens the admin
socket, reconnects with 1 s doubling to 30 s (a fresh lease and hello each
time), and drains its event queue as part of holding the lease. It reads the
roster from the account's checkout at the fabric's origin/main and
re-reads it when its file changes. A roster that fails to verify leaves
the carrier running with no recipient, never with the last good one.

An account on the coordinator's host has a row with no `host`; an account on
any other host names its identity address's host (ADR-064 rule 2, A
2026-11-29). A row naming another
host than its identity address's is refused with both hosts named (exit 2), by `run`
before the carrier starts and by `render-config`: the engine would address
messages from one host while the config dials as if from the other. A
roster re-read after start whose own row disagrees is a roster that fails
to verify: the carrier keeps running and carries nothing.

The carrier never carries `fabric:control` (ADR-029): the control plane
stays on the relay (ADR-064 rule 12).
