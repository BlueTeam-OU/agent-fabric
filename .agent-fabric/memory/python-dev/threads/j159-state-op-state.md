---
role: "python-dev"
class: threads
topic: "j159-state-op-state"
description: "j159 state op for the interweave-only control plane — PR 640 merged aa6b8a06 after #639, what the coordinator owes"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 93ae55760561833f
  - f75f05372dc03adc
---

## j159 state op for the interweave-only control plane — PR 640 merged aa6b8a06 after #639, what the coordinator owes

j159 (2026-11-17): PR 640 merged into main as aa6b8a06 (5 work, 5 fix). Stacked on python-dev-04's #639 (j141) until that merged; then rebased onto main (one conflict, the test stub in test_control_interweave_only), retargeted with `gh pr edit 640 --base main`, force-pushed with lease. Owner armed on his word ("the owner's word: ..." basis); a stacked PR cannot arm (GitHub refuses auto-merge on an unprotected base).

Contract (owner REPLY 01a1e82f): record `state-record.json` 0600 atomic, public op `state` {address, state|None, why}, readers ask over control_link Leg under the second carrier alone, relay/dual unchanged, `FABRIC_STATE_READ=op` forces the op under any carrier, `--follow` re-asks every 5 s.

Review: five rounds on the stacked head (P1 pool-claim on the inbox thread, P2 state table); after the rebase the head had no review, so a fresh blind review found F12 (peer's why with control characters, P2), F13 (waits exit 0 with accounts unknown, P2), F14, F15; re-review clean.

**Why:** a rebase changes the head, and the gate counts a review per head: expect a full review round again, not just a re-review.
**How to apply:** after a stacked PR's base merges: fetch, rebase onto origin/main, resolve, run touched suites with a SHORT TMPDIR (socket path limit; a scratchpad TMPDIR fails with "too long for a socket path"), push, retarget, brief the new range origin/main..head from the old request file (edit `range:`), review, `fabric-review save` then `post-review`. `tests/run.sh` waits on a host-wide full-suite lease (hours when busy): stop it with TaskStop if the work moves on; never `pkill -f tests/run.sh` (the hook refuses it). Peer-supplied text printed to a terminal goes through a printable/quote boundary at the place it is accepted.

Left: fabric-coordinator owes the ADR-029 `state` op row, commands.json/SKILL/completion for the `state` verb and distribution (REQUEST 01a1e9bf sent); bin/fabric-ctl header comment still says `states` sends no request (carried, outside scope); owner's live read-back under dual with FABRIC_STATE_READ=op (j921); j160 (python-dev-03's read-back: ledger lines for message 01a1e879) is queued; #639's job-state test flaked once under load; the full suite did not run on the final head (CI guards-and-suites and platform-smoke were green).

*Observed 2026-11-17 (python-dev)*
