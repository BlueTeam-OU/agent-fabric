# ADR-032 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-27 — HELLO and GOODBYE retired

The owner, to the fabric-coordinator session: "i think it's time to
remove hello and goodbye from gzcoord protocol".

What changed: SPEC §5 says `HELLO` and `GOODBYE` are retired; §8 keeps
its number as the record of why; §10 and §11 drop them; §14's adapter
associates the `FROM` of any observed message with native identity; §18
adds the parser rule that rejects a message of either type, naming it as
retired. MESSAGE-FORMAT, SEMANTICS and CONFORMANCE, the validator, the
inbox, the examples and the tests change in the same pull request (rule
8).

Under which rule: rule 4, a narrowing of the core accepted set within
GZCOORD/1. Every message a sender of this text emits was already valid
under every earlier GZCOORD/1 text; a reader of an earlier text still
accepts it. No grammar changes (rule 3).

The evidence of rule 6: presence replaced the announcements (ADR-030),
the launcher stopped sending them, and the only generator
(`gzmsg.mjs hello`) had no caller outside its own tests; the inbox had
already stopped delivering either type. An old session that still sends
one is acknowledged without delivery.

### Amendment 2026-09-28 — The retirement's loose ends

What the retirement of `HELLO` and `GOODBYE` left behind (review of
agent-fabric #55, carried to the next pull request on the owner's rule
that a P3 may wait).

SPEC.md's header read `Status: Draft`; §6 of this record said it would
change with the first amendment, and the first amendment did not change
it. It now reads `Status: Normative` and names this record. §1 no
longer lists "self-description and discovery" among what the protocol
standardizes, and §4 no longer says instances "announce" a role. §9
defined `CAPABILITIES` for a message type that no longer exists; it and
`SPECIALTIES` are optional metadata any message may carry, which the
validator already knew as common keys and a parser preserves (§6). The
gzcoord README and the runtime README say the same.

Under which rule: rule 4 — nothing a sender emits becomes invalid; the
two fields were already preserved as unknown metadata by every reader.

### Amendment 2026-10-04 — WAIVES, the boundary waiver

What changed: SPEC §7.5 defines `WAIVES: <owner>/<repository>#<pull
request>@<head commit>`, an optional common field a holder of a
project's waiver role writes on a `DECISION` or `REPLY` addressed to
the session that will arm. Only the metadata line counts; the same
text in a section is a quotation. MESSAGE-FORMAT gains "Waiving a
boundary gate", with a full example the inline-example test validates.
The validator accepts and preserves the line as before (§6); the
value's shape is the arming tool's to refuse. Under rule 8 its list of
the common fields §7 names gains `WAIVES`, so a misspelt `WAIVE:` is
pointed at it (review of #92).

Under which rule: rule 3. A new optional common field is not a grammar
change; a reader of an earlier GZCOORD/1 text preserves the line and
accepts every message it accepted before. Nothing narrows and no
reader disagrees with another, so neither rule 4 nor rule 5 applies.

The evidence of rule 6: the arming tool's waiver (agent-fabric's
`tools/fabric/github/arm.py`, python-dev-01's branch) was built to read
the line from the metadata block and to refuse it in a body, so that a
decline quoting a waiver waives nothing. devex-tooling asked for the
convention to be written down, to save a refused round trip per
waiver, and then found that the coordinator had described it to them
as a body convention: two descriptions of one message that would have
refused every real waiver. The text settles it once, where both
readers look.

### Amendment 2026-10-15 — InterWeave's examples under its organisation

InterWeave moved from gzapi-org to BlueTeam-OU, and MESSAGE-FORMAT's
worked waiver example still named it under the old organisation, in
REPOSITORY and in WAIVES (found in #218's review). An example a reader
copies should name a repository that exists: both lines now say
BlueTeam-OU/InterWeave. Rule 1 still named the Node reference validator
and its test, gone since the Wave 7 port while the record's Scope and
References already named their Python successors (review of #268); it
names tools/fabric/gzcoord/gzmsg.py and tests/test_gzcoord_protocol.py.
No field, grammar rule or meaning changes; a reader accepts and rejects
exactly what it did before.

### Amendment 2026-10-15 — MESSAGE-FORMAT's citations follow the rules and commands

MESSAGE-FORMAT cited `identities/prompt/team.md` for the supply rule and
the one-PR rule, which moved to `policies/pull-requests/SKILL.md`, and
named `pr-gate.sh --in-flight` and `trial-merge.sh`, which are now
`fabric-pr gate --in-flight` and `fabric-pr trial-merge` (found in #271's
review). Each citation now names where the rule and the command are. No
field, grammar rule or meaning changes; a reader accepts and rejects
exactly what it did before.

### Amendment 2026-10-22 — SUPPLIER-REVIEW carries the supplier's own checks

MESSAGE-FORMAT described the `SUPPLIER-REVIEW` section as "the review the
Supplier-Review: trailer names", which suppliers read as a review-class
review of their own slice. ADR-020's amendment of the same day (§5 rule
11) gives the review of supplied work to the caller, once, on the folded
head. The section keeps its name and its place and now says what it
carries: the checks the supplier ran. It is a convention section, not a
field: no grammar rule changes, and a reader accepts and rejects exactly
what it did before.

### Amendment 2026-11-09 — A watch read at its end says nothing of a drop it rides out

SEMANTICS "When the relay is down" said the watch says once when the
relay drops and once when it returns. That was written for a watch read
as it runs (`gzcoord-inbox --follow`, under a Monitor). The watch a
session arms is `--until-delivery`, a background command whose output
reaches the session once, at exit; a line it printed mid-run would reach
no one, and waking the session for a drop the relay recovers from is
noise. Its contract (inbox.py) says it prints no relay-down or back
lines, and it ends with the reason when the relay stays unreachable past
its bound (exit 5). W2-B0's characterisation (#523, finding 1, j215)
found the two texts disagreeing; the code is right and the prose moves.
The section now states the rule for each kind of watch and leaves the
bound and the lines to the implementation. No field, grammar rule or
meaning of a message changes; a reader accepts and rejects exactly what
it did before.

### Amendment 2026-11-15 — An ask another agent must act on goes as a REQUEST

MESSAGE-FORMAT's "Working on a request together" gains one paragraph:
whatever another agent must act on goes as a `REQUEST` `TO` the login
that acts, with `IN-REPLY-TO` when it answers a thread, and a receiver
who gets an ask in another type queues it itself (`fabric-jobs add
--request`). The reason is the fleet's own tooling: the inbox queues
only a `REQUEST` as a job (ADR-037 §5 rule 11), and only a `REQUEST` or
`QUESTION` with `REPLY-EXPECTED: yes` holds `fabric-jobs switch`; an ask
in an `INFO`, `OBSERVATION` or `REPLY` vanishes with the session that
read it. Evidence (rule 6), four instances from three independent senders on 2026-11-14
and 15: python-dev-02's j152 `REPLY` carrying the ask for #620's record
text, unacted for five hours until architect-cto chased it on the
owner's behalf; python-dev-02's "#614 merged, distribution is yours" and
python-dev-03's "#615 merged, needs distribution", each an ask in a
`REPLY` or `INFO`; python-dev-04's "supply ready to fold" `INFO`. The
owner approved the convention in session on 2026-11-15. It is a
convention (rule 3): a hand-off that answers the recipient's own
`REQUEST` stays the supplier's `REPLY`; no field, grammar rule or meaning
of a message changes, and a reader accepts and rejects exactly what it did before.

### Amendment 2026-12-04 — A host-addressed scope declined

The owner's idea of 2026-12-04: a message addressed to a host, for a
notice about a resource every account on it shares (a disk, the
machine). Weighed and declined; the four files do not change.

The evidence offered was 31 `INFO`s of 2026-12-03 16:45:58Z to
16:46:34Z (`01a23ccc-*`), one per account, each saying that the
filesystem holding that account's home was under 10 % free. All 31 went
`TO` one address, the coordinator's, and all described the one `/home`
on one host. The flood was the sender's: `disk_alarm.py` keyed its
episode ledger and its message by account, never by filesystem. No
recipient was missed and no addressing could have reduced the count; a
host scope would have delivered the same 31 messages to every session
on the host. The fix is in the sender — one message per host filesystem
naming its accounts — contracted to python-dev (REQUEST `01a23d99`).

Why not a field, under this record's rules:

- **As a fourth addressing field** (`TO-HOST: <host>`), it breaks SPEC
  §7.1's exactly-one rule outward: a message carrying only `TO-HOST` is
  one every earlier GZCOORD/1 reader rejects for having no addressee,
  so the core accepted set widens, which rule 4 forbids within
  GZCOORD/1.
- **As a qualifier beside `BROADCAST: true`**, an old reader preserves
  the unknown field and reads the message as everyone's, a new reader
  as one host's: they disagree about who reads the body (SPEC §15) of a
  message both accept, which rule 5 makes `GZCOORD/2`.
- **What a host notice asks is an assignment** — free space, tidy your
  targets — and an assignment goes `TO` one instance (SPEC §13); a host
  scope reopens the one-job-many-takers failure §13 closed.
- **Rule 6 is not met**: one occurrence, and a sender's defect rather
  than an interoperability failure between peers.

What would reopen it: a second, independent need for a host scope that
per-instance `TO` messages, or one `TO` to whoever acts for the host,
cannot serve — and then the shape that survives rules 4 and 5 is the
one to weigh, `GZCOORD/2` included. No field, grammar rule or meaning
of a message changes; a reader accepts and rejects exactly what it did
before.

### Amendment 2026-12-09 — A verdict on a request

SEMANTICS gains a section, "A verdict on a request": a recipient that
means a plain yes or no to a whole `REQUEST` may say so by starting the
`REPLY` section with `ACCEPTED` or `DECLINED`, then the job the request
became, and after `DECLINED` the reason. A reader that acts on the word
takes it only from a `REPLY` answering the request whose sender is the
addressee as its transport verified it (SPEC §14), and reads the first
verdict only.

The reason is the transactional job handover the owner asked for on
2026-12-09 (agent-fabric ADR-037, A 2026-12-09): a handed-over job
leaves the giver's list only when the taker accepts, and the giver's
`fabric-jobs` has to tell acceptance from receipt without guessing at
prose. Evidence (rule 6), from the journal of fabric-coordinator's
login: acceptances from three independent python-dev logins in five
shapes — "j165 taken", "undertaken as job j166", "undertaken as j168,
in a fresh session", "disk fence: undertaken as j206", "j206 taken:
project id rename" — none of which a reader can tell from a partial
acceptance or a "not mine" without reading it as a person would; the
giver's only tool, `block --on-request`, clears on any answer at all.
The smallest change is a word at a fixed place, not a field: a new
`VERDICT:` metadata key would be an optional field rule 3 permits, but
the verdict belongs to the body a `REPLY` already has, and the reader
that needs it is one tool.

It is a convention (rule 3): no field, grammar rule or meaning of a
message changes, a `REPLY` without either word is as valid as before,
and a reader accepts and rejects exactly what it did before; rule 4's
narrowing is not engaged. No example file or validator change follows
(rule 8): the validator does not read the `REPLY` section's words.
`fabric-jobs accept` and `decline` (#845, python-dev-04's j206) write
the words, so a taker need not remember the shape.

### Amendment 2026-12-31 — A cut delivery's notice names the whole message

What changed: SEMANTICS §A cut delivery is partial gave, as its example
of the means a transport appends, the reference implementation's
`--replay <seq>` line. Since agent-fabric #859 (22b567bdb) no printed
text names a relay seq: the watch's cut notice names
`fabric-history --thread <MESSAGE-ID> --full`
(`communication/gzcoord/i18n/en-US.json`, `cap.carrier-notice`), which
prints the whole message, and the gzcoord-receive skill already says so.
The parenthesis now names that command. Reported by python-dev-01
(REPLY 01a260b4).

It is a clarification of prose (rule 3): the parenthesis describes the
implementation and binds no reader; the rule beside it — a cut delivery
is partial and is read whole before an answer to `ACCEPTANCE`, `BY`,
`FOLD-BY`, `DELIVER-TO` or a sha range — is unchanged. No field, grammar
rule or message meaning changes, and no example or validator change
follows (rule 8).
