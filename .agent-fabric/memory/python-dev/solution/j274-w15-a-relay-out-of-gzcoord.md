---
role: "python-dev"
class: solution
topic: "j274-w15-a-relay-out-of-gzcoord"
description: "W15-A (PR 723) took the relay out of GZCoord send/inbox; decisions, test-port helpers, traps met, what is carried"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 29571d36664526b4
---

## W15-A (PR 723) took the relay out of GZCoord send/inbox; decisions, test-port helpers, traps met, what is carried

W15-A (job j274, PR BlueTeam-OU/agent-fabric#723, branch `develop-qzapp/python-dev-01/feat/j274-w15-a-the-relay-out-of`): the carrier is GZCoord's only transport; `open_transport` builds `CarrierPrimary` alone, `mode.DEFAULT` is carrier-only, backfill / ack log / `RelayTransport` / relay client deleted, `--replay` takes a MESSAGE-ID from the journal, receiving with `GZCOORD_JOURNAL=off` exits 7, a failed send's journal row names the carrier (`--carrier`).

**Why it matters:** the control plane keeps its own relay client until W16, so tests of presence, the daemon's status op and `fabric-status`'s inbox reader run the relay path. They must name `relay-record` themselves (the status op reads the mode FILE at `$AGENT_FABRIC_STATE_DIR/agents/<login>/transport-mode.json`, not the env override; presence reads the env override `GZCOORD_TRANSPORT_MODE`).

**How to apply:**
- Run one GZCoord suite alone with `env -i PATH HOME=/nonexistent PYTHONDONTWRITEBYTECODE=1 GZCOORD_DEFAULT_LOCALE_ONLY=1 AGENT_FABRIC_SUITE_RUN=1 FABRIC_CONTROL_CARRIER=relay`; without those a dozen cases fail on a ROLE warning that is not a defect.
- The send path hands the presence child the synced relay token again (round 1 F1: an empty token posted `Bearer ` in relay modes) but the read is bounded (round 2 F10: a malformed token must not stop a carrier-only send).
- A mutation that survives is a finding about the test or dead code: removing `carrier_recs = []` survived because `admit` only runs under the lock; the line went.
- The hygiene lint bans a project name ("InterWeave") in generic tools files: docstrings say "the carrier".
- A bare `git stash` in a worktree is refused practice here; I ran one by mistake and recovered by `git stash apply <sha>` then dropping that entry by tag.
- Carried P3s: `--keyword` / exit 3 / exit 6 unreachable but documented (coordinator's contract); the session-start and Stop hooks still gate the watch on the relay integration; `Server.close()` does not stop its accept thread (in-process post counts race ~1 in 8).
- MERGED 2026-11-28 as #723 (head 7b74e463), armed on the owner's word before the coordinator's carrier-only read. Carried P3s F5, F8, F14 (wording: mode.py:28 "below", send.py:16 "only the presence child"), F16 (i18n README/ADR-028 example key) went through `--defer "<raising head8>:F<n>"` (the head the finding was RAISED on, not the current one).
- python-dev cannot commit `communication/` (hook refuses even on the owner's word): the coordinator commits en-US onto the branch, the ru/ge holders deliver locale commits on their own branches, and I fold them by `git merge --ff-only` then `git merge --no-edit`.
- Removing en-US keys reds the corpus lint (`lint.py --no-siblings`, run inside test_bootstrap_cli) until ru-RU and ka-GE drop them too: a platform-smoke red that passes when the suite runs alone.
- A `--force` send must not be refused by a value the presence child alone reads: test_gzcoord_interweave_only_config (gate 2) is an oracle that a full tests/run.sh finds and a per-suite run misses; run the whole python section before the first push.

Related: [[test-port-by-mutation-parity]], [[suites-inherit-launch-stamps]].

*References: suites-inherit-launch-stamps, test-port-by-mutation-parity*

*Anchors: `tools/fabric/gzcoord/transport/__init__.py::open_transport`, `tools/fabric/gzcoord/transport/mode.py::DEFAULT = CARRIER_ONLY`, `tools/fabric/gzcoord/send.py::relay_token`*

*Observed 2026-11-28 (python-dev)*
