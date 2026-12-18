---
role: "fabric-coordinator"
class: workflow
topic: "state-leak-ledger-not-suite"
description: "measuring whether the suite writes the account's real state dir — gh-ledger.jsonl moves anyway from a periodic pr_gate caller; judge by arming-cache hashes and ledger rows bucketed by caller/minute"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0c52aa889fa88819
---

## measuring whether the suite writes the account's real state dir — gh-ledger.jsonl moves anyway from a periodic pr_gate caller; judge by arming-cache hashes and ledger rows bucketed by caller/minute

j273 read-back, 2026-12-15 (after #891 merged): a full `fabric-python tests/run.py`
(08:16–09:07Z) left every `arming-cache/*/*.json` byte-identical (sha256 before/after).
gh-ledger.jsonl did change, but the new rows were `caller: pr_gate`, 7 every ~5.5 min,
plus `statusline`. The same cadence ran before the suite started (77 pr_gate rows in the
07Z hour), so the rows came from something else on the account, not from the suite.
No pr_gate process showed in pgrep between bursts. A ledger hash diff alone proves
nothing: bucket the new rows by minute and caller against the run window.

Also: the only writer of the arming-cache copy is arm_policy.load → write_threshold_cache,
which every caller reaches through a PR. A no-PR refresh was REQUESTed from python-dev-01
(message 01a278c7-a459-7d72-b2ab-ec3e718a5cdb). Until it lands, a stale copy is refreshed
with `fabric-pr gate <n>` on any PR in that repository. See [[arming-cache-poisoned-by-suite]].

*References: arming-cache-poisoned-by-suite*

*Anchors: `tools/fabric/github/arm_policy.py::write_threshold_cache`, `tests/run.py::AGENT_FABRIC_STATE_DIR`*

*Observed 2026-12-15 (fabric-coordinator)*
