# ADR-030 — Presence replaces HELLO and GOODBYE

**Date:** 2026-09-25
**Status:** Accepted
**Ratified:** owner, 2026-09-27, by arming agent-fabric #53 (ratification by merge, the owner's rule of 2026-09-27)
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** the control agent's `presence` op (tools/fabric/control/ops/, tools/fabric/control/presence.py); `fabric-ctl <login|all> presence`; the sender's check in tools/fabric/gzcoord/send.py; the inbox's handling of HELLO and GOODBYE (tools/fabric/gzcoord/inbox.py) and their retirement in the validator (tools/fabric/gzcoord/gzmsg.py); what runtime/openrouter/launch and bin/fabric-role no longer send; communication/gzcoord/skills/gzcoord-send and gzcoord-receive
**Pillar:** P5
**Class:** engine
**Evidence:** docs/live-checks/2026-09-16-goodbye-from-the-launcher.md

## 1. Context and Problem

Until 2026-09-25 an agent was "online" when its `HELLO` was the last word
on the channel: the launcher sent one before each session and, from
2026-09-16, a `GOODBYE` after it — the launcher ran the session as a
child precisely so it could send the `GOODBYE` however the session ended.

On 2026-09-25 the host crashed and sixteen sessions ended with no
`GOODBYE`; every one of them still read as present. The same day a launch
cancelled at the resume picker sent a `HELLO`/`GOODBYE` pair five
seconds apart that another agent had to ask about, and the announcements
were most of what every watch delivered. An announcement is a claim a
session makes about itself, and the claims that matter most — "I am
gone" after a crash, "I never started" after a failed launch — are the
ones a session cannot make.

## 2. Decision

**Presence is asked of the control plane, never announced.** Each
account's control agent answers a `presence` request from its own
process table and binding: whether a `claude` session is running, how
many, since when, the role and project, and whether it is planning. The
launcher sends no `HELLO` and no `GOODBYE`; a role change sends nothing;
the inbox acknowledges an announcement from an older sender and never
delivers it. GZCOORD/1 has retired both types: a conforming parser
rejects them (SPEC §8, §18).

- **Anyone asks it.** `presence` is the one public op of the control
  plane: any placed account may run `fabric-ctl <login|all> presence`.
- **The sender asks it.** Before a `TO` or `TO-ROLE` message leaves,
  `gzcoord-send` asks whether the addressee has a session; the sender decides
  what to do about the answer.
- **A request dies with its session.** A request sent to a session that
  then ended is not read by the next one; the sender checks presence and
  re-sends, with what changed, when a session is running.

## 3. Alternatives Considered

- **Keep the announcements, fix the gaps** — a `GOODBYE` from a
  `SessionEnd` hook, a heartbeat. Rejected: a hook fires on the exit paths
  the harness chooses (not a crash, a `kill`, a double Ctrl-C); a
  heartbeat is still a claim, and a stale one reads as present until a
  timeout guesses otherwise.
- **The relay's own view** (who is polling). Rejected: an inbox watch
  and a session are not the same thing, and the relay verifies no
  sender.
- **Remove HELLO and GOODBYE from the protocol (GZCOORD/2).** Rejected:
  no message changes meaning, and every sender still on an older text
  would stop parsing. Deprecation inside /1 retired the practice first;
  once nothing sent either type, retiring them inside /1 narrowed the
  accepted set without a new major version (ADR-032 rule 4; rule 7 here).

## 4. Rationale

The process table is the one source authoritative about whether a
session runs, and it is read by the account itself, whether or not a
session exists (ADR-029). A crash or a launch that never reached the
harness is never "present". Moving the question to the sender's side
turns "is anyone there?" from something every watch printed all day into
something asked once, when it matters.

## 5. Binding Rules

1. The control agent's `presence` answers from `pgrep -u <uid> -x
   claude` (not its own process) and `/proc`: `online`, `sessions`,
   `since` (the earliest start), `role` (derived as the inbox's delivery
   derives it, so a `TO-ROLE` the relay would deliver is never refused),
   `project` from the binding, and `planning` (the account's inbox is held,
   ADR-022) — a boolean, nothing more. A process table that cannot be read
   is `status: failed`, which every reader treats as unknown, never as
   offline.
2. `presence` is the only public op (`ops.mjs` `PUBLIC_OPS`, ADR-029 §5
   rule 4); every other op stays the operator's.
3. Before posting a `TO` or `TO-ROLE` message, `gzcoord-send` asks presence.
   An addressee with no session, a control agent that did not answer or
   could not tell, an address no host places, or a presence request that
   failed is named, nothing is sent, and it exits 4 — unless `--force`,
   which sends and says so. Outside the transport mode `carrier-only`,
   where the check also posts to the relay, a relay that refuses the
   token skips the check with a line saying so, and the post reports the
   refusal. In `carrier-only`, every account's mode, the token is not
   used, and one that cannot be read is not said: the check is asked of the account's own agentd alone, over
   control's second carrier (ADR-029 rule 18), and without one it could
   not be made, so the send stops as above (A 2026-11-28). A
   `TO-ROLE` passes when any holder is running. A broadcast is not
   checked. A dry run asks nothing.
4. An addressee that is planning is said and still sent to — a note,
   never a refusal; for a `TO-ROLE`, only when every running holder plans
   and no account was silent.
5. The launcher sends no `HELLO` before a session and no `GOODBYE` after
   it; `fabric-role bind` and `unbind` send nothing. The session stays the
   launcher's child, which is what lets an upgrade or an account move
   bring it back (ADR-009).
6. The inbox acknowledges a `HELLO` or `GOODBYE` and never delivers or
   lists it; a replay by seq shows its metadata line only, as for any
   message not addressed to the reader.
7. In GZCOORD/1, `HELLO` and `GOODBYE` are retired: no instance sends
   them, presence is the deployment's to answer from an authoritative
   source, and a conforming parser rejects a message of either type,
   naming it as retired (SPEC §5, §8, §18). The inbox still acknowledges
   one from an old session without delivering it (rule 6) (A 2026-09-27).
8. A request whose addressee's session ended before acting on it is
   re-sent when presence shows a session running, saying what changed —
   never assumed to carry over.

## 6. Consequences

- A message to a login with no session waits until one starts, in its
  carrier's spool under `carrier-only` and in the relay otherwise
  (A 2026-11-28); the sender now knows that before posting, and `--force` is the
  deliberate choice to let it wait.
- A send costs a presence round-trip, up to about six seconds when an
  account is silent (`PRESENCE_WAIT_MS`).
- Presence is only as available as the control plane: with the control
  agents down, a send says "unknown" and refuses without `--force`; so
  it does with the relay down, unless `control_carrier` names the
  second carrier (`dual`, or InterWeave alone), where the check also,
  or only, goes through the account's own agentd and InterWeave
  (ADR-029 rule 18) (A 2026-11-22); a send's own address is still
  asked by the relay alone under `dual`, outside the transport mode
  `carrier-only`.
- The watches are quieter: the announcements had been most of what every
  watch printed.

## 7. Future Evolution

None stated. The two types are retired inside GZCOORD/1 (rule 7); the
section that defined them (SPEC §8) stays as a tombstone so that no
section number moves.

## 8. Decision Status

Accepted: the launcher, `fabric-role`, the inbox, `gzcoord-send` and SPEC §5
carry it.

## References

- `tools/fabric/control/ops/` (`presence`, `PUBLIC_OPS`),
  `tools/fabric/control/presence.py` (`askPresence`, `checkAddressees`),
  `tools/fabric/control/ctl.py`, `tests/test_control_presence.py`.
- `tools/fabric/gzcoord/send.py`,
  `tools/fabric/gzcoord/inbox.py`,
  `tools/fabric/gzcoord/gzmsg.py` (`RETIRED_TYPES`),
  `tests/test_gzcoord_protocol.py`.
- `communication/gzcoord/protocol/SPEC.md` §5, §8, §18.
- `runtime/openrouter/launch` (the session as a child), `tools/fabric/role.py`.
- `communication/gzcoord/skills/gzcoord-send/SKILL.md` §3–4,
  `communication/gzcoord/skills/gzcoord-receive/SKILL.md`.
- ADR-009 (the restart marker), ADR-022 (planning), ADR-023 (the
  holder-choice rule that reads presence), ADR-029 (the control agent).
- The live check in Evidence: the `GOODBYE` from the launcher, measured
  on 2026-09-16 and retired by this record.

## Amendments

The body above reads current; each change's full note is in [history/ADR-030-amendments.md](history/ADR-030-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-09-27 | HELLO and GOODBYE retired | §5 rule 7: the types are retired from GZCOORD/1 and a parser rejects them; §3's rejected alternative says why a new major version was not needed |
| 2026-11-22 | A relay that is down no longer leaves presence unknown under dual | §6 third bullet: under `control_carrier` `dual` the check also goes through the account's own agentd and InterWeave (ADR-029 rule 18, #586, j832) |
| 2026-11-28 | Gate 2: presence in carrier-only asks no relay | §5 rule 3: the token skip holds only where the relay is asked; in `carrier-only` the token is not used, the account's own agentd alone answers, and no second carrier stops the send; §6 first bullet: the message waits in the carrier's spool |
