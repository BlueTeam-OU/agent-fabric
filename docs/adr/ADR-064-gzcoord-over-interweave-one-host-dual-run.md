# ADR-064 — GZCoord carried over InterWeave: one host, beside the relay

**Date:** 2026-10-23
**Status:** Accepted
**Ratified:** owner, 2026-10-23, in the session ("adr 064 approved arm 356"), and for the text after review rounds 1 and 2 in the same session ("Yes, arm on clean")
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** the InterWeave carrier of GZCOORD/1 on the host the fleet shares: its roster (`runtime/interweave/roster.json`), each account's InterWeave profile and units, the carrier process, the send and inbox adapters in `tools/fabric/gzcoord/`, and the parity report that decides a switch; ADR-033's relay stays as it is
**Pillar:** P5
**Class:** engine

## 1. Context and Problem

ADR-033 §7 names InterWeave as the transport that comes next and says
nothing in this tree integrates it. The owner asked on 2026-10-22 at what
point the fleet uses InterWeave; architect-cto's request of that day
(01a16532-ba46-7a0f-8fa1-50c850d3f850) proposed this record's scope. Read
against both trees on 2026-10-23:

- **What InterWeave has proved is one host.** Stage 20 (InterWeave plan
  §28, ADR-0055) closed on 2026-10-19 with every case on one host's
  loopback. ADR-0055 decision 5 is the fleet's shape — many profiles under
  many accounts on one host, each on `127.0.0.1` with its own port, every
  other profile's PeerId allowlisted — and says a second host waits on
  InterWeave ADR-0034 §7's release gate and SPIKE-004's deferred limits.
- **What it promises an automated client is little, and written down**
  (ADR-0055 decision 2): `AcceptedV2` is queue admission, not delivery; no
  offline mailbox; duplicate suppression bounded and in memory; a
  broadcast ingress bucket that drops past 32 in a burst or 120 a minute
  per peer with no refusal and no counter, measured; broadcast order not
  preserved; a 48 KiB payload ceiling. Decision 3 lists what a client that
  needs more owes itself; decision 7 says the fleet's mapping, roster,
  journal, receipt and carrier process are this side's record.
- **The deployment exists.** `packaging/linux/DEPLOYING.md` takes one
  account from the four programs to a running `interweave-daemon@<profile>`
  user unit, with a recorded run (2026-10-22). `transportctl identity init`
  mints a key with no daemon (decision 4).
- **The owner's words of 2026-10-19 bind it.** InterWeave is to be the
  fleet's transport, and nothing of GZCoord enters the InterWeave
  repository, which stays general-purpose; GZCoord's records go to a
  repository of their own. Asked about the carrier's
  shape, the owner answered for a dual-write soak and a roster signed by
  the login and the coordinator. architect-cto's answers of that day
  (REPLY 01a15326) stand as transport facts: a receipt is the carrier's
  own, above the socket; the 48 KiB ceiling does not rise, so the
  carrier compresses and then chunks; a PeerId is bound by attestation,
  never derived: who a PeerId is, is the deployment's attested record
  (InterWeave ADR-0055 decision 3, ADR-0012). Two messages in the fabric's
  journal then exceeded 48 KiB, the largest 58 KB.
- **No InterWeave release is tagged.** The notices PR the request named as
  the last piece (InterWeave #381) merged on 2026-10-22; the repository
  carries no tag. Tagging is the owner's.
- **The command-line client is not the carrier.** The request proposed
  `interweave-human send --json` and `listen --json` as the carrier
  process. `apps/human-cli/README.md` rules it out: `listen` holds the
  profile's endpoint lease, and a second client on the profile — a `send`
  while `listen` runs — is refused with exit 4; a `message` that `listen`
  prints stays unread in the human store, whose retention (InterWeave
  ADR-0044) is a person's reading, not an agent's inbox. Its JSON lines
  and exit codes remain the model for what the fabric's carrier prints.

## 2. Decision

The fleet carries GZCOORD/1 over InterWeave on the one host, beside the
relay, one host first:

- **One host is the first milestone, not the limit.** The carrier starts
  with the agents whose accounts are on the host the relay runs on, over
  loopback. A second host is the next milestone: the fleet is to move agents
  to remote hosts, the first likely edge-hosting, and InterWeave is how
  they stay reached. Until a second host opens under §5 rule 1, no profile
  listens beyond `127.0.0.1`.
- **The dual run, ended.** In `relay-record` and `carrier-record` every
  message went by both carriers, and ADR-041's journal collapsed the two
  copies by `MESSAGE-ID`, the carrier being provenance. The record was
  the account's mode's (A 2026-11-18): the relay in `relay-record`,
  InterWeave in `carrier-record`, InterWeave alone in `carrier-only`.
  Every account is in `carrier-only` (A 2026-11-28), and since W15
  (#723) no mode builds a relay transport, so the dual run has ended and
  the relay carries no GZCoord message; ADR-033 rule 7's fallback stands with
  its trigger the sender's own carrier (rule 11).
- **The fabric's own automated client.** One long-lived carrier process
  per agent account, InterWeave ADR-0055 decision 1's shape, holding its
  profile's `gzcoord` endpoint lease over the data socket under the
  client unit template that `BindsTo=` its daemon (decision 6). It carries
  what decision 3 says a client owes itself, and the send and inbox
  adapters reach it rather than the socket.
- **The roster is committed and signed, the keys never are.** Each
  agent's PeerId, endpoint and port are in the fabric's roster, each row
  signed by that login and by the coordinator; each profile's
  `config.yaml` is rendered from it with every other roster PeerId
  allowlisted and nothing else, deny by default.
- **Delivery is the carrier's receipt, not `AcceptedV2`.** The carrier's
  own per-recipient record waits for the receiving carrier, after its
  journal append (or its decision that the message is not addressed
  there), to answer with a receipt of its own media type
  naming the `MESSAGE-ID`; the journal row keeps ADR-041's meaning.
- **The grammar does not move.** The carrier adds no field and needs none
  (ADR-033 rule 1). Once it runs, it is the automated transport ADR-032
  §7 waits for; what it observes may later reopen ADR-032 rule 3, by an
  amendment of that record, never by this one.

## 3. Alternatives Considered

- **`interweave-human` as the carrier** (the request's proposal). Not
  taken: the lease is exclusive, so a listener and a sender cannot both
  run on one profile; and every received message becomes a human store's
  unread row. A wrapper holding one `listen` and sending through it was
  not possible either: before v0.2.0, `listen` took no input. Taken for
  the control plane, which is not this carrier's
  traffic (A 2026-10-28): its records are few, small and live for a
  bounded time, the reply is their receipt, and the duplex, consuming
  `listen` InterWeave released in v0.2.0 removes the lease and store
  objections. GZCoord's volume, receipts and chunking still need this
  carrier.
- **The Claude Code Channel bridge (`claude-channel`).** Not taken: it is
  an MCP server started by one Claude session, so delivery would stop
  whenever no session runs, and the inbox, the job intake (ADR-037) and
  the journal read with no session. It stays what it is, a session's own
  channel; a standalone mode of the bridge is one of ADR-0055's revisit
  conditions, and would reopen this choice.
- **Broadcasts as a GossipSub channel.** Not taken for this phase: the
  ingress bucket drops silently and order is not kept (ADR-0055 decision
  2), and the relay delivers every message to every reader today
  (ADR-033 §6). One direct send per roster member is decision 3's
  fan-out, with refusals the sender sees.
- **`AcceptedV2` as delivery.** Not taken: it is queue admission, and the
  window between it and the receiving carrier's append — a carrier dying
  between drain and append, or closed as wedged — loses a message no one
  is told about. The receipt covers that window by the sender's retry.
- **Messages over 48 KiB left to the relay.** Not taken: the fleet's own
  journal already holds messages past it (58 KB the largest, §1), and a carrier that cannot carry them could never become
  the transport of record.
- **Switch now, relay as fallback only.** Not taken: nothing has measured
  InterWeave carrying the fleet's own traffic, and the relay is the only
  carrier with a record of its past.
- **Wait for a second host.** Not taken: the one host is where every
  agent but the remote ones runs, and what the dual run measures there —
  loss, order, concurrency under real traffic — is the evidence ADR-032 §7
  asks for.

## 4. Rationale

The smallest thing that moves P5 forward is the one InterWeave has already
proved: one host, loopback, deny-by-default trust. Running beside the relay
costs a second post per message and nothing in what a session reads,
because ADR-041 rule 5 already keeps one row per `MESSAGE-ID`; what the
journal collapses, the arrival log keeps (rule 11). It also gains something the relay never had: a
sender InterWeave authenticates by PeerId, which the roster turns into an
address, where the relay's `sender` is a claim (ADR-033 §6).

## 5. Binding Rules

1. The first milestone: the carrier runs on the host the relay runs on,
   between accounts on that host; a profile listens on `127.0.0.1` only,
   on the port the roster fixes for it, one profile per account
   (InterWeave ADR-0055 decision 5). The next milestone is a second host
   (A 2026-10-27): it opens once the host is registered in
   `runtime/hosts/registry.json` and named in the operator's inventory
   (ADR-069 here) (A 2026-11-12), its accounts' roster rows have routable
   addresses, and the operator's record says how InterWeave
   ADR-0034 §7's release gate and SPIKE-004's deferred limits are consumed
   or, on the owner's word, accepted as known limits for that host; this
   rule does not stand in its way. The roster's port range is reserved on the host
   (`net.ipv4.ip_local_reserved_ports`), so no outgoing connection takes
   one of its ports as a source port (A 2026-10-26). Provisioning makes
   the reservation and keeps it across a reboot, from the roster's range:
   `fabric-host <host> persist`, which a start refused for it names; the
   read reports whether it is covered (A 2026-11-01). A second host
   (A 2026-11-11) is one registered in `runtime/hosts/registry.json`. The
   coordinator's host reaches it directly, with no overlay, and dials
   it: the second host cannot dial back. Its profiles listen on the
   wildcard at their roster ports, and its firewall admits the roster's
   range only from the coordinator's host's address as the second host
   sees it. The registry entry says who is admitted (`interweave_admit`,
   required with `interweave_address`), and `fabric-host <host> persist`
   makes the admission in the host's firewall and keeps it across a
   reboot, as it makes the reservation; a host whose firewall it cannot
   set, or that names no admission, is a failure of the step, never a
   host left open (A 2026-11-27). Where that host has no fixed address (A 2026-11-14), the
   operator's record may instead name a public address forwarded to the
   second host on the same ports and admitted from any source, on the
   owner's word (`interweave_admit: "any"`); the registry's `interweave_address` is then that public
   address, admission is the roster's PeerId allowlist alone, and the
   record states the transport's handshake and parser, reachable from
   the internet, as a known limit for that host. InterWeave
   ADR-0055 decision 5b's limits are accepted for it on the owner's
   word; nothing relies on NAT traversal, a relay circuit or discovery,
   and a third host is a further amendment. Its first account is a
   throwaway login for the two-host check, under the limits and waivers
   the operator's record gives for it (ADR-069 here). An agent moves there only on
   the owner's word for that move, asked per move: a word on the control
   parity report is not one (A 2026-12-07). The move
   (`tools/fabric/move_agent.py`) carries its keyring, agent id, store and
   jobs over, not rotated; its transport and `fabric-control` keys are
   minted there (rule 3).
2. The roster (`runtime/interweave/roster.json`) is the only source of a
   login's PeerId, endpoint and port. A row is keyed by agent id
   (ADR-039) and carries its login, PeerId, endpoint and port, and a
   `host` when its agent is on a second host (rule 1); it counts
   only when signed by that login's ADR-038 signing subkey over what
   `transportctl identity show` prints, and countersigned by the
   coordinator's key over the whole row: agent id, login, PeerId,
   endpoint, port and its `host` if it has one. A row that fails either
   signature renders nothing.
   A row with no `host` is on the coordinator's host (A 2026-11-29), the
   registry's one host with no `ssh`, which is why the rows signed
   before `host` existed stay valid unchanged; a row on any other host
   names it, and a row naming the coordinator's host is refused. The same rule
   says which host an agent is on for the static bootstrap, for a
   message's recipients and for its `FROM`. The roster allocates the
   ports, from a range it states. A profile's `config.yaml` is rendered
   from it, never hand-edited: its allowlist is every other valid roster
   PeerId and nothing else, its static bootstrap each peer on its own
   host at loopback and each peer on a second host at that host's
   `interweave_address`, and no entry at all for a peer on the
   coordinator's host when it is rendered on a second host, which
   cannot dial back (rule 1); its connectivity server roles off.
   A profile renders at its start, and a running pair is rendered again
   by the account's next `upgrade fabric` when the checkout's roster
   renders a different file, both units restarted then, under the
   account's install, start and stop lock (ADR-029 rule 18): a daemon
   trusts only the peers its `config.yaml` was rendered from, so a row
   merged since the pair started reaches it then, never by hand. A pair
   not both running is left for its next start (A 2026-12-12).
   The profile of a login that holds fabric-coordinator in
   `policies/authority.json` takes every account's reply to a fleet-wide
   fan-out at once, so its daemon-wide direct bucket
   (`transport.direct.inbound_rate_limit.global_per_minute` and
   `global_burst`) is the sum of its peers' per-peer buckets: 120 a
   minute and a burst of 32 for every other valid row, each held to the
   schema's maximum, 60000 and 2048 (A 2026-12-15). Every other profile
   renders no `direct` block and keeps InterWeave's defaults, and the
   per-peer pair is never rendered: the pinned daemon refuses to start
   on it off its default.
3. A transport key is minted in its own account by `transportctl identity
   init` and never leaves that account; the roster records the PeerId the
   command prints and nothing secret. A re-keyed login's old PeerId is
   removed from the roster and revoked on every profile.
4. The InterWeave programs are installed per account from a tagged
   InterWeave release archive whose version the fabric pins, by the
   archive's own `install.sh`; never from a checkout build. Before it is
   extracted the archive must match the pinned SHA-256 and verify against
   the owner's minisign signature, pinned with the key InterWeave's
   `packaging/release-keys.toml` holds on its main; a release with no
   signature is not installed (A 2026-10-31).
5. The carrier is one long-lived process per account under the client
   unit template, holding the lease of the `gzcoord` endpoint; it never
   opens the admin socket. The send and inbox adapters talk to it, and it
   to the data socket.
6. Each message is one direct send per recipient: a `TO` to that address's
   endpoint, a `TO-ROLE` or broadcast to every other roster member, each
   inbox filtering as it does today. GossipSub carries nothing in this
   phase.
7. The carrier keeps its own delivery record, per recipient, in the
   account's runtime state: the `MESSAGE-ID`, the recipient, one
   transport `message_id` kept across every retry, and whether the
   recipient's receipt has arrived. The receipt is a direct message of
   the carrier's own media type, naming the `MESSAGE-ID`, sent by the
   receiving carrier after its journal append, or after deciding the
   message is not addressed to its agent, since a `TO-ROLE` or a
   broadcast goes to every roster member (A 2026-10-24); it is never a
   GZCoord message. A send is retried until its receipt and is never given up
   without its operator. The journal's row keeps ADR-041's meaning
   unchanged: the carrier's adapter reports its post's outcome to it,
   the row accepted when the carrier accepts the post and a failed row
   naming the carrier that failed, and the send's exit status is the
   carrier's answer alone (A 2026-11-18). Since W15 (#723) no mode posts
   a relay mirror's copy, so no second carrier reports to the row
   (A 2026-11-28). The carrier's own outcome is in its record and the
   arrival log. The receiving carrier
   journals only what ADR-041 rule 2 admits, and a repeat collapses by
   `MESSAGE-ID` (ADR-041 rule 5).
8. A message whose payload exceeds the 48 KiB ceiling is compressed
   first, with zlib under the carrier's own media type (`;ce=deflate`),
   the fabric's standard library having no brotli (ADR-040) and the
   codec being carrier to carrier, never seen by the daemon or a human
   client (A 2026-10-24); and chunked under the carrier's own framing
   only if it still exceeds it, reassembled before the journal append.
   The names, the framing, the receipt and the adapter channel are
   `communication/gzcoord/docs/CARRIER-CONTRACT.md` (A 2026-10-24).
   With the journal off (ADR-041 rule 10) the route is the mode's primary
   with no mirror: the carrier, with its bypass line and the outbox
   keeping the text, in `carrier-record` and `carrier-only`, where a
   journal-off receive is refused (A 2026-11-16) and the human relay is
   the break-glass; the relay alone in `relay-record`, a mode no account's
   file names since every account moved to `carrier-only`, and one no
   send builds since W15 (agent-fabric#723): a journal-off send always
   goes by the carrier (A 2026-11-28).
9. A delivery carries the address the roster maps its PeerId to. A message
   whose `FROM` differs from it is shown with the mismatch, never as from
   its `FROM`. When the relay's copy was shown first, the InterWeave
   copy that reveals the mismatch is shown again, flagged, naming the
   message already shown; since W15 no inbox shows a relay copy, so this
   holds only for one a shown ledger recorded before (A 2026-11-28); a
   PeerId absent from the roster is never admitted, by rule 2.
10. No transport-native value — PeerId, EndpointId, transport
    `message_id`, port — appears as GZCoord metadata (ADR-033 rule 1).
    Where a message needs one, as a reference, it is body text.
11. The transport of record moved account by account under the
    account's mode (§7): the relay in `relay-record`; InterWeave in
    `carrier-record`, the relay its mirror both ways (A 2026-11-18);
    InterWeave alone in `carrier-only`. Since W15 (#723) the modes name
    those stages and pick no transport: `open_transport` builds the
    carrier alone in every mode, so nothing of the send, the inbox, the
    watch or the replay calls the relay, and the backfill is gone. The
    mode file is still written by the signed action `interweave-mode`
    and read, never to choose a transport: by the presence ask, which also posts
    to the relay outside `carrier-only` while control rides the relay, and
    under `control_carrier` InterWeave alone reads no mode (ADR-029 rule 18);
    by the carrier's position report, given in `carrier-only`; and by
    an addressed send, only to decide whether to say
    that the presence child's relay token cannot be used (A 2026-11-28).
    The Stop hook reads no mode and probes neither the relay nor the
    carrier (A 2026-12-19). A REQUEST's job intake runs `fabric-ctl` and is
    control's (ADR-029 rule 18). Every account is in
    `carrier-only` (A 2026-11-28), its word given on the fleet's
    `carrier-record` soak, the carrier-outage drill, and two accounts in
    `carrier-only` through two relay stops, an hour that exercised five
    GZCoord functions and a shorter one that exercised the sixth,
    `fabric-pr arm --authorization`; an account with no mode file reads the default,
    `carrier-only` (W15-A, agent-fabric#723). ADR-033 rule 7's fallback
    stands, its trigger the sender's own carrier. A word is given on a parity report in `docs/live-checks/`,
    computed from an arrival log each inbox keeps beside its journal:
    one line per copy received, (`MESSAGE-ID`, addressee, carrier, time,
    rule 9's verdict), written before the journal collapses the copy.
    The operator gathers those logs and the carrier's delivery records
    from every account with `fabric-ctl all interweave-evidence`
    (ADR-029 §2), metadata only, and `gzcoord-carrier parity --collected`
    computes the report from what it filed. Since W15 the report reads
    one carrier and `gzcoord-carrier parity` has no `--relay-drill`: the
    relay-outage drill and the backfill log's fourth property below
    were judged before W15, and no report judges them now
    (A 2026-11-28).
    The report covers every (`MESSAGE-ID`, addressee) pair over a stated
    window, each pair one carrier missed listed with
    its cause; missed and duplicate counts per carrier; messages
    delivered while their addressee was offline, direct and broadcast
    apart; the messages compressed and the messages chunked. The soak
    includes a rollback drill (the InterWeave carrier switched off
    mid-window, nothing lost), a relay-outage drill (the relay refusing
    every fetch mid-window: a message the carrier alone holds reaches
    its addressee's session, is not shown again when the watch restarts
    or when the relay returns with its own copy, and the relay copy is
    acknowledged), and one `TO-ROLE` recipient among its logins. The
    arrival logs cannot show the relay-outage drill: `interweave-evidence`
    also gathers each account's shown ledger and the acknowledgements its
    watch made (ADR-029 §2), `gzcoord-carrier parity --relay-drill`
    judges the three properties from them, and the drill's evidence is a
    record in `docs/live-checks/` beside the report (A 2026-11-08). An
    acknowledgement there is the account's record of the relay's answer,
    not the relay's own cursor. `interweave-evidence` also gathers each
    account's watch log (`gzcoord-watch.jsonl`: a line when a watch
    starts and one when it ends, with its reason), and `gzcoord-carrier
    parity --relay-drill` prints per account the starts inside the drill
    and whether a watch gave up (exit 5); an account whose log was not
    collected whole reads not collected, never none (A 2026-11-15). A
    fourth property is judged from each
    sender's backfill log (`gzcoord-backfill.jsonl`, written as the relay
    returns, gathered as ADR-029 §2's `backfills`): every message the
    carrier alone held reached the relay's record afterwards, posted or
    found present, or was the relay's from the send: `relay-took-send`,
    derived from the sender's journal (A 2026-11-14). A row over the
    backfill's age bound, or none by the report's `until`, fails it; a
    log not collected whole, or a collection without the derived rows,
    leaves it not judged, never passed (A 2026-11-13). A carrier-outage drill stops one
    account's InterWeave units for a stated window in `carrier-record`;
    `gzcoord-carrier parity --carrier-drill START END LOGIN` judges it
    from the collected evidence: every message addressed to that account
    and made inside the window that a sender's outbox recorded, and that
    no copy reached before the window ended, the carrier delivered once
    after it (the relay mirror's copy beside it was normal before W15; a second copy
    of either carrier fails), and it was shown to the session once. A
    pair the files cannot show is
    unsettled, never passed (A 2026-11-15).
12. This carrier carries GZCoord application messages only. The control
    plane rides the same profile on its own `fabric-control` endpoint,
    through `interweave-human` under the account's agentd (ADR-029 rule
    18), never through this carrier: `fabric-control` is the profile's
    only human endpoint, no person's client uses the profile, and
    `gzcoord` stays automated-only. Built with ADR-029 rule 18's
    carrier, and not before it: the render configures `fabric-control`
    beside `gzcoord`, and a third endpoint, `claude`, which admits only
    the `claude-channel` client kind, for the session's channel
    (ADR-043 rule 1) (A 2026-12-08), pins the profile's default endpoint to `gzcoord`,
    and leaves the profile's channels empty; this carrier refuses a body
    that begins `fabric-control/1 `, so a control record never reaches a
    GZCoord inbox. Until then no sender writes such a body. Rule 14 says
    which path the ops that install, start, stop or check InterWeave take
    in each mode, and the one start an account makes itself.
13. Before the dual run starts, the carrier is validated with at least
    two instances under two accounts on the host, one receiving what the
    other sent (ADR-033 rule 4), and with one account's daemon refused
    the port another's holds: InterWeave ADR-0055 decision 5 rests that
    on the kernel's rule and has not measured it.
14. Installing or updating the InterWeave programs takes the account's
    InterWeave channel down, and a failure there leaves the agent
    unreachable on it without anyone being told (A 2026-10-25). So an
    install or update is a control-plane action (ADR-029), which ADR-029
    rule 18 keeps on the relay where the account's `control_carrier` has
    one, so it reaches the account
    while that channel is down. With `control_carrier` naming InterWeave
    alone there is no relay to keep it on (A 2026-11-18): install, start
    and stop reach the account only through ADR-029 rule 19's
    break-glass path, and the read of its InterWeave state goes over
    InterWeave while the carrier answers, an account that has not
    answered within 30 seconds (or that the send never reached) being
    read again by that path; the row names which path answered. The action restarts the units that were running before it,
    then checks them through the control plane: each of those units
    active; the daemon unit's process running the program now installed
    (not the file it replaced, which a `--version` on disk cannot tell);
    the programs `release.json` `reports` pins printing their pinned
    version; the carrier, which is the fabric's own client and not an
    archive program, answering `status`. It reports done only after that
    check. When both units were running, the manager answered and the
    account's login resolves, a failed check is first answered by
    stopping both units and starting them once more, with the start's
    own wait (A 2026-11-26); a failure of that stop or start, its check
    included, goes on. A failed check puts back the programs the
    account had, restarts them, checks again and reports a failure with
    every result; when the pin refuses the programs put back, the reply
    says the account is not carrying, with the pin's refusal. The signed
    start and the install's stop and start, when the two units are not
    both running (an activating unit counts as running) and the daemon
    unit is not active, wait up to 75 seconds for a port of their own
    held only by sockets in TIME_WAIT to clear, and refuse at once for
    any other holder; the account's self-start does not look at the
    port.
    On a first install no unit was running and there is nothing to put
    back: the check is the pinned programs' version, and the reply says
    that no unit was running. The same check is the control plane's read
    of every account's InterWeave state, run after any restart of those
    units, the roster re-render's (rule 2) included. A re-render puts
    back the `config.yaml` it replaced only when a restart fails, so the
    next upgrade finds the file stale and tries again; a re-render whose
    check fails is reported failed and keeps the new file, since no
    program changed and the old file trusts a roster no longer committed
    (A 2026-12-12). An account the check cannot confirm is reported as off the
    InterWeave channel. Nothing else carries for it meanwhile, in any
    mode since W15, and each sender's carrier retries its deliveries until
    their receipts (rule 7) (A 2026-11-28).
    One case is the account's own (A 2026-11-18): its login may start its
    own carrier and daemon units when both are down, by a local command
    that needs no operator's signature. The command refuses and touches
    nothing unless both units are inactive or failed: a unit that is
    activating, including one in systemd's auto-restart, counts as
    running. It refuses as well unless both units are enabled: a signed
    stop, a drill and a failed signed start all leave them disabled, and a
    crash or an upgrade's restart leaves them enabled, so the account
    restarts only what fell over and never undoes an operator's stop. It
    also refuses when the installed programs are not the ones
    `release.json` pins. It takes the account's one lock for install,
    start and stop (ADR-029 rule 12), so it never runs beside a signed
    action. So it never restarts or stops a running unit, never starts
    one an operator stopped, and never runs the programs the pin has
    moved away from. Nothing else
    of this rule moves to the account: install, update, restart and stop
    stay control-plane actions, and no login touches another account's
    units. Starting units that are both down cannot leave the account
    less reachable than it already is, which is why it needs no
    signature. It also refuses while a mark of an earlier self-start
    stands in the account's state. Under the lock, before it starts
    anything, it writes that mark; it renders no configuration, runs the
    same check as above, and clears the mark only when the check passes.
    A failed or interrupted self-start therefore leaves the mark, and
    only a signed install, start or stop clears it, so the account stays
    off the channel until an operator acts and never starts a broken
    carrier again and again. A failed check stops what the command
    started and changes nothing else about the units: unlike the signed
    start, it leaves each unit enabled or disabled as it was. The agent
    says the failure in its own session, for the operator: since W15 no
    mode has a relay to report it over (A 2026-11-28).
15. A session's `claude` endpoint (rule 12) is rung by the sending
    carrier, never written by the receiving one (A 2026-12-08): InterWeave
    refuses a direct send to the profile's own PeerId (`InvalidArgument`)
    and offers no local delivery between a profile's endpoints, at the pin
    and on its main. When the receipt of a delivery to a direct `TO`
    recipient arrives, the sender sends that recipient's `claude` endpoint
    one direct message, the doorbell: its own media type, a text the
    carrier composes from the MESSAGE-ID, the address the roster maps the
    sender to and the message type, and nothing else of the message; the
    message itself stays in the recipient's journal and inbox, read with
    `gzcoord-inbox`. A doorbell is sent once per delivery, best effort: no
    delivery record, no retry, no receipt, and it never changes a
    delivery's state; a refusal (`RemoteEndpointUnavailable` when no
    session holds the endpoint, though `ipc.py` calls that code
    retryable), an overload or a timeout is counted and dropped, an
    overload pausing sends as any other does, since both share the
    recipient's per-peer bucket. An accepted doorbell is no proof a
    session saw it: one sent before a `claude -p` session's first turn
    was lost (an interactive session unmeasured). `TO-ROLE` and broadcast copies, a
    message to the sender itself and presence ring nothing: only the
    receiving carrier knows whether a copy is kept, and it cannot reach
    its own `claude` endpoint. Every `claude` process of a login starts
    the plugin's bridge, `--channels` or not, and one that wins the lease
    outside a session's channel holds it uselessly: a doorbell is accepted
    and shown to no one, and the session waits until that process ends.
    So a `claude` process the fabric starts for anything but a session
    passes `--strict-mcp-config`, under which no plugin's MCP server
    starts. The inbox watch stays the delivery of
    record; a session acts on a MESSAGE-ID once, whichever told it first.

## 6. Consequences

- Every account runs two more user units, a daemon and a carrier. Every
  recipient answers with a receipt, so a broadcast costs two direct
  messages per roster member. Since W15 a message is posted once, by
  the carrier, in every mode, and the relay is no point of failure for
  it (A 2026-11-28).
- A direct `TO` to a session running its channel costs that session a
  second turn, the doorbell's beside the inbox watch's (rule 15);
  whichever comes second reads the MESSAGE-ID, finds it handled and
  stops. It costs the delivery a third direct message, beside the
  message and its receipt, on the same per-peer bucket as the message.
- The fleet gets its first authenticated sender (rule 9), which the
  relay cannot give (ADR-033 §6, §7).
- The roster becomes provisioning's input: a new login on the host needs
  a key minted in its account, a port, a roster row signed by the login
  and countersigned by the coordinator, and a render of
  every other profile's allowlist; a retired one, its entry removed and
  the renders repeated, or a `transportctl trust revoke` until then.
- No agent runs on another host yet. One will be reached over
  InterWeave alone once rule 1's second-host milestone opens.
- The build rests on a tagged, pinned release, the one
  `runtime/interweave/release.json` names `current` (rule 4); moving it
  is a commit there, which the accounts then install (rule 14).

## 7. Future Evolution

The build order, once accepted: the tagged release; the roster schema and
the per-account provisioning (a fabric-coordinator surface); the carrier
and the two adapters behind a switch that is off by default, dispatched
to the contributor holders `policies/authority.json` names for that code
at the time; rule 13's two-instance check; the dual run; the parity
report; the owner's word. A second host is rule 1's next milestone, opened
by its registration and the operator's inventory, InterWeave's gate consumed
or accepted on the owner's word. The carrier's observations of ordering, loss and concurrency
are ADR-032 §7's evidence.

Past the dual run (A 2026-11-14), on the owner's word and
the plan `docs/proposals/gzcoord-interweave-only-cutover.md`: the data
plane leaves the relay first (the plan's gates 1 and 2), and the relay's
retirement, control included, is a later gate 3. Each account moves
through three modes, `relay-record`, `carrier-record`, then
`carrier-only`, by a signed control action whose state the account keeps,
never a committed file; python-dev-02 and python-dev-03 go first and the
coordinator's account last. The fleet gives up the relay's global seq,
keyword alerts on others' traffic and the whole-channel record. Each
gate's word amends the records the plan's §4 names for it (rules 7, 8,
11 and 14 here, ADR-033 and ADR-041 among them) when it is given, not
before. Gates 1 and 2 are passed (A 2026-11-28): every account is in
`carrier-only`, the coordinator's last. The plan's W15 took the relay
out of the send and inbox paths and made `carrier-only` the default
(W15-A, #723), and the relay row out of `fabric-pr arm` (W15-B, #719),
both merged before the coordinator's account moved; the relay's
retirement is gate 3. The mapping in §5 rules 6 to 10 belongs to
GZCoord's own repository, which the owner asked for (§1;
`docs/split/agent-fabric-coord.md`). Until that repository exists, it
is in this series. When it is created, the mapping moves there with
ADR-032 and ADR-033; the roster, the provisioning and the adapters stay
here.

## 8. Decision Status

Accepted. Its build runs on the InterWeave release
`runtime/interweave/release.json` names `current` (§5 rule 4).

## References

- ADR-029, ADR-032, ADR-033, ADR-037, ADR-038, ADR-039, ADR-041.
- architect-cto's transport facts, REPLY 01a15326 and 01a1536d
  (2026-10-19).
- InterWeave: `architecture/adr/0055-automated-clients-are-first-party-consumers-above-a-general-purpose-transport.md`
  (decisions 1 to 7), ADR-0012, ADR-0034 §7, ADR-0044,
  `architecture/roadmap/SPIKES.md` (SPIKE-004),
  `packaging/linux/DEPLOYING.md`, `apps/human-cli/README.md` (the
  lease and exit 4), `apps/claude-channel/README.md`,
  `tests/automated-client/` (the reference shape), #368, #381.
- `communication/gzcoord/docs/TRANSPORT-ADAPTER-CONTRACT.md`.
- `docs/split/agent-fabric-coord.md`.

## Amendments

The body above reads current; each change's full note is in [history/ADR-064-amendments.md](history/ADR-064-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-10-24 | the carrier's codec is zlib, a receipt also answers a message not addressed here, and the carrier contract is written | §2 (delivery), §5 rules 7 and 8 |
| 2026-10-25 | an InterWeave install or update is a control-plane action, checked after the restart | §5 rule 14; §6, §8 and Scope name v0.1.0 |
| 2026-10-26 | The roster's ports are reserved from the host's ephemeral range | §5 rule 1 |
| 2026-10-26 | The parity evidence is gathered through the control plane | §5 rule 11 |
| 2026-10-27 | One host is the first milestone; a second host is the next | §2 lead and one-host bullet; §5 rule 1; §7 |
| 2026-10-28 | The pin moves to InterWeave v0.2.0; the record names the pin, not a version | §6, §8 |
| 2026-10-28 | The control plane rides the profile's fabric-control endpoint through interweave-human | §3 first alternative; §5 rules 12 and 14; §6 |
| 2026-10-31 | The archive is checked against the owner's minisign signature as well as its digest | §5 rule 4 |
| 2026-11-01 | Provisioning makes the reserved ports and keeps them across a reboot | §5 rule 1 |
| 2026-11-08 | The parity soak includes a relay-outage drill | §5 rule 11 |
| 2026-11-08 | The parity report reads the relay-outage drill | §5 rule 11 (#509) |
| 2026-11-11 | The second host is fabric-h2, reached from develop-qzapp only | §5 rule 1 |
| 2026-11-12 | the second host is any host in the registry, not a named one | §5 rule 1: the named second host, its node, the coordinator's host's address and the waivers read "a second host in `runtime/hosts/registry.json`"; the second-host milestone opens on its registration and the operator's inventory (ADR-069), not by an amendment (§2, §7 follow); the host and waivers are ADR-069 rule 2 |
| 2026-11-13 | The relay-outage drill reads the senders' backfill logs | §5 rule 11: a fourth property (#590) |
| 2026-11-14 | A send the relay took counts as on its record | §5 rule 11: `relay-took-send` read as held; `none` only with the derived rows collected (#592) |
| 2026-11-14 | The cutover past the dual run: data plane first, three modes per account | §7: gates 1 and 2 before the relay's retirement; `relay-record`, `carrier-record`, `carrier-only` by signed action; seq, alerts and whole-channel record given up |
| 2026-11-14 | A second host with no fixed coordinator address is reached at a public forward, any source | §5 rule 1: admission by roster PeerId alone; the exposure a known limit in the operator's record (ADR-069 rule 2) |
| 2026-11-15 | The drills read each account's watch log; a carrier-outage drill is judged | §5 rule 11: restarts and give-ups from `gzcoord-watch.jsonl`; `gzcoord-carrier parity --carrier-drill` (#620) |
| 2026-11-16 | journal off, a carrier mode sends through the carrier and refuses a receive | §5 rule 8: the route is the mode's primary with no mirror; a receive is refused in `carrier-record` and `carrier-only` (D7, #623) |
| 2026-11-18 | The data plane's first gate: the record is the account's mode's | §2 dual run; §5 rule 7: in `carrier-record` the carrier's acceptance sets the row, the exit status the primary's alone; §5 rule 11: InterWeave is the record in `carrier-record` (gate 1, ADR-033) |
| 2026-11-18 | The carrier's own ops when control rides InterWeave alone | rule 14: install, start and stop by the break-glass path; the read over InterWeave, read again by that path after 30 s (#656) |
| 2026-11-18 | An account starts its own carrier | rule 14: its login starts its own carrier and daemon units when both are down but enabled and the pinned programs are installed, unsigned, under the account's install/start/stop lock, and only while no mark of a failed or interrupted self-start stands, with the same check; install, update, restart and stop stay control-plane actions |
| 2026-11-26 | A pair that did not answer is started again before a rollback | rule 14: both running units that fail the check, the login resolved, are stopped and started once before the programs are put back; a rollback onto programs the pin refuses is reported not carrying; the signed start, its pair not both running, waits up to 75 s for TIME_WAIT on its own port, the self-start never (#715) |
| 2026-11-27 | The second host's firewall admission is provisioned | rule 1: the registry's `interweave_admit` (`any`, or the coordinator's address) says who is admitted on the roster's range; `fabric-host <host> persist` makes it and keeps it, and fails rather than leave the host open |
| 2026-11-28 | Gate 2: every account in carrier-only, the dual run ends | §2 dual run; §5 rule 8: `relay-record`'s journal-off route named by no account, the default `carrier-only` (W15, #723); §5 rule 11: InterWeave alone in `carrier-only`, every account's mode; §5 rule 14: an account off the channel is carried by no one, its senders retry; §6 first bullet; §7 |
| 2026-11-28 | W15: one transport, the mode picks none | §2 dual run: past; §5 rule 7: the carrier alone reports to the journal row; rule 9: the re-show after a relay copy holds only for a ledger line from before W15; rule 11: the modes name stages, the mode file's readers, no relay-outage drill judged; rule 14 and §6 first bullet: in every mode (#723) |
| 2026-11-29 | A row without `host` is on the coordinator's host; a second host renders no dial for it | §5 rule 2 |
| 2026-12-07 | An agent moves to a second host on the owner's word for that move, by the move tool, its keyring carried | §5 rule 1: a word per move, not the parity word; `move_agent.py` carries keyring, agent id, store and jobs; transport and `fabric-control` keys minted on the target |
| 2026-12-08 | The profile gains the claude endpoint for a session's channel | §5 rule 12: the render adds a `claude` endpoint (client kind `claude-channel`) for a session's channel; the default endpoint stays `gzcoord`; nothing delivers to it yet |
| 2026-12-08 | The sending carrier rings a session's claude endpoint after its receipt | §5 rule 15: a doorbell per direct `TO` delivery, best effort, after the receipt; `TO-ROLE`, broadcast, self and presence ring nothing; a `claude` process that is no session passes `--strict-mcp-config`; the inbox stays the delivery of record. §6: a channel session's second turn and a third direct message per delivery |
| 2026-12-12 | A roster change reaches a running pair at the next upgrade fabric | §5 rule 2: a running pair re-rendered and restarted by `upgrade fabric` when the roster's render differs, under the install/start/stop lock; a pair not both running renders at its next start (ADR-029 rule 18, #727). Rule 14: the re-render's restart is checked; the old file put back only on a failed restart, a failed check reported and the new file kept |
| 2026-12-15 | A coordinator's profile takes the fleet's fan-in: its daemon-wide direct bucket is the sum of its peers' | §5 rule 2: a fabric-coordinator holder's profile renders `global_per_minute` 120 and `global_burst` 32 per other valid row, held to 60000 and 2048; every other profile and the per-peer pair keep InterWeave's defaults (F4 of InterWeave's 2026-11-17 fleet run) |
| 2026-12-19 | the Stop hook reads no mode file and probes no transport | §5 rule 11: the mode file's readers no longer include the Stop hook, which probed the relay or the carrier by the mode; it probes neither (#909 round 1 F4) |
