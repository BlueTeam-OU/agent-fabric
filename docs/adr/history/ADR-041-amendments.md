# ADR-041 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-05 — `GZCOORD_JOURNAL=off` is a recorded break-glass

Rules 3 and 4 make the journal the precondition of every crossing: kept
before it is posted, kept before it is acknowledged. The send and inbox
tools have honoured `GZCOORD_JOURNAL=off` since the journal landed, so
that an operator whose journal cannot be opened can still talk; the
tests pin it. An external review (2026-10-05) found an undocumented
generic variable weakening what the record calls an invariant, with no
trace of what crossed. The variable stays, as a break-glass the record
names (rule 10): each bypassed send and each addressed inbound record
appends an audit line before it crosses, and a line that cannot be
written refuses the crossing. python-dev-01's supply,
`tools/fabric/gzcoord/bypass.py`, does it, with
`tests/test_gzcoord_bypass.py`.

### Amendment 2026-10-06 — A bypassed send records its outcome

The review of #97 found that a bypassed send's record said only that a
crossing was attempted: a reader could not tell a message the relay took
from one it refused. The send now writes its line as "pending" before the
post and a second line after it: "accepted" with the carrier sequence,
"failed" only when the post provably never reached the relay (a 4xx, a
connection refused, a token refused before it left), and "unknown"
otherwise — a timeout or a 5xx may come after the relay stored it. The
journal's own row follows the same rule. Delivered by python-dev-01 on
its contributor branch, reviewed there.

### Amendment 2026-10-09 — What a resume reads from the journal, and how it is ranked

The owner asked for an analysis of a context-saving MCP server (2026-10-09). It rebuilds a session's working state after compaction from an event log of edits, decisions and errors, retrieved by relevance rather than dumped, and ranks text with two FTS5 indexes (stemmed and trigram) fused by reciprocal rank. That is the shape §7's conversation turns and lifecycle summary on resume were left to find on a measured need. §7 now says what a resume reads and the ranking recipe to measure first; nothing is built, and the measured-need condition stands.

### Amendment 2026-10-09 — A resume that reads working events needs rules 2 and 8 amended first

The blind review of the merged §7 sentence found it admitted what binding rules keep out: rule 2 lets only GZCoord application messages into the journal, and rule 8 lets nothing from it into a session automatically, while the sentence had a resume read files edited, decisions and errors into one. §7 now says that reading them needs both rules amended first. The note above no longer cites labels this record does not have.

### Amendment 2026-11-14 — A grant to arm may be read from the arming login's own journal

`fabric-pr arm --authorization` and `--waiver` read the grant through
`gzcoord-inbox --replay --json`. Since #581 (W3 of the InterWeave-only
cutover, `docs/proposals/gzcoord-interweave-only-cutover.md`) that
replay answers a MESSAGE-ID from the journal first, so arm was already
reading journal rows, which rule 7 kept out of authorisation, and it
never looked at `sender_verified`. The owner decided on 2026-11-13, in
the coordinator's session, as the plan recommended (D4): arm may take
AUTHORIZES and WAIVES from the arming login's own journal, for a row
addressed to that login whose sender the carrier verified. W4
(devex-tooling, folded on #604, `tools/fabric/github/arm.py`
`verify_grant`) lands with this amendment: a row a carrier other than
the relay brought counts only with `sender_verified` true and that
sender equal to `FROM`, and each refusal names which.

Two parts of the rule are fabric-coordinator's, not the owner's: D4's
question carried neither. The first, that the verified sender must be
`FROM` as arm already required of the relay's sender, was in the plan's
W4 row from 2026-11-13. The second, made explicit on 2026-11-14 when
W4 was folded, is that a row the relay brought is judged as before, its
sender a claim: the relay never authenticated a sender (ADR-033), and
refusing its rows would stop arming on every account still in
`relay-record`. That second part ends when the relay stops carrying
GZCoord, at gate 2 of the plan: its records amend this rule again, and
its work item W15 removes `verify_grant`'s relay-row branch.

### Amendment 2026-11-16 — journal off, receiving is refused in a carrier mode

What changed: §5 rule 10's break-glass, `GZCOORD_JOURNAL=off`, sent and
received without the journal. In a carrier mode (`carrier-record`,
`carrier-only`, ADR-064 §7) it now sends only: a journal-off receive is
refused. A send keeps both audit lines exactly as before, and in
`relay-record` nothing changes.

Why: the cutover plan's D7. A carrier-mode arrival without the journal
would be shown with nothing to keep it, the one record of what an agent
was told; the human relay is the break-glass for an account whose
journal cannot be written. The code landed first, in #623 (W17,
`tools/fabric/gzcoord/transport/__init__.py` `open_transport`, which
raises `ModeError`); this amendment brings the rule to it.

Accepted by the owner, 2026-11-15 (D7, in the coordinator's session).
ADR-064 rule 8 is amended the same day for the route.

### Amendment 2026-11-28 — Gate 2: a relay-brought grant row ends with W15

What changed: rule 7 judged a relay-brought grant row as the relay's
record always was "while the relay carries GZCoord". The relay carries
none now: every account is in `carrier-only`, whose inbox builds no
relay transport (`transport/__init__.py` `open_transport`), so no new
row in such a journal is the relay's. The relay-row half did not go
with gate 2 itself: `tools/fabric/github/arm.py` `verify_grant` took a
row whose `carrier` was `RELAY_CARRIER` (`claude-bridge`), and a replay
naming no carrier defaulted to it, judging the sender only as a claim
equal to `FROM`. W15-B (#719) removed that branch: a relay row, and one
naming no carrier, is refused, and W15-A (#723) took the relay out of
the send and inbox paths; the rule says so.

The record and the code disagreed before this amendment too: "while the
relay carries GZCoord" was a condition the code never checked; until
W15-B a relay row was accepted whatever any account's mode was. The
amendment states what the code does.

Why: gate 2 of the cutover plan
(`docs/proposals/gzcoord-interweave-only-cutover.md` §4, "the relay
carries no GZCoord"). Its evidence: the fleet's `carrier-record` soak,
0 stranded (`docs/live-checks/2026-11-19-carrier-record-soak.md`); the
carrier-outage drill A and the relay-stop drill B, with W12's read-back
(`docs/live-checks/2026-11-26-gate-2-drills.md`, filed on #708), where
five of the six GZCoord functions were exercised; and the sixth on
2026-11-27: the relay stopped from 07:03:59Z to 07:06:03Z with
python-dev-02 and python-dev-03 in `carrier-only`, a DECISION from
python-dev-02 (01a21bd1-d8dd) replayed with carrier `interweave` and
`sender_verified` true, and `fabric-pr arm 716 --dry-run
--authorization` passing the journal, verified-sender, head and
presence-over-control steps, refused only at the role check, as it
should be. That last check's evidence is the coordinator's runtime
state, not in the tree. The switch: python-dev-02 and python-dev-03
in `carrier-only` from 07:03:45Z on 2026-11-27, their soak passed with
0 stranded; every other account but the coordinator's moved between
09:14:43Z and 09:21:02Z that day. W15-B (#719) merged at 21:03Z that
day and W15-A (#723) at 16:59Z on 2026-11-28; the coordinator's
account moved last, at 21:45Z on 2026-11-28, once
accountant-ee-blueteam-ou, registered by #726, read `carrier-only`:
31 accounts, read back 31 of 31 in `carrier-only`, 0 stranded.
Control stays `dual` on the relay until gate 3 (ADR-029 rule 18).

The owner's word, 2026-11-27, in the coordinator's session: "1 do last
check 2 arm when green the 3 do the switch", after the word of
2026-11-26: "Interweave must become the only transport as soon as you
have completed eventual remaining steps".

ADR-033, ADR-064, ADR-030 rule 3 and ADR-069 §1 are amended the same
day.

### Amendment 2026-11-28 — W15: the import from the relay is deleted

What changed: rule 9 said an agent's past messages are imported by the
agent itself, through the carrier as itself, and §8 that the import is
`episodic.py gzcoord-import`, run once per account by bootstrap's last
step and retried there until it had read every channel to its end. The
carrier that import read was the relay's channel. With W15 it is
deleted: `tools/fabric/episodic_import.py` and
`tests/test_episodic_import.py` are gone, `episodic.py` has no
`gzcoord-import` command, and `bootstrap.py` no `journal_import` step
(the cutover plan's gate-2 pull request, #728, folding
python-dev-04's supply). InterWeave's carrier keeps no past to import from, so a
journal grows only by what the agent's own carrier delivers and the
agent sends, and an agent born since starts its journal at its birth.
Rule 9 is put in the past tense with its conditions as they were, §8
says the import and its step are deleted, and the References mark the
deleted files so.

Why: the plan's W15 (`docs/proposals/gzcoord-interweave-only-cutover.md`
§5) asked for `Bootstrap.journal_import` and `episodic_import.py` to be
deleted with an amendment of rule 9; the fold deleted them, and the
record follows. No new decision: the records follow what merged, under
the owner's word of 2026-11-26, "Interweave must become the only
transport as soon as you have completed eventual remaining steps".
