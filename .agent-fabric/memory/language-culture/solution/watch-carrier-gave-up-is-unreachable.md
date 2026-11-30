---
role: "language-culture"
class: solution
topic: "watch-carrier-gave-up-is-unreachable"
description: "en-US watch.carrier-gave-up's \"when the carrier is back\" describes no live path — the coordinator kept it; do not raise it again"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric-j193-reflection-pass-2026-w48-run-fabric"
derived_from:
  - 3d29f3fd12c6be8e
---

## en-US watch.carrier-gave-up's "when the carrier is back" describes no live path — the coordinator kept it; do not raise it again

en-US watch.carrier-gave-up ("run it again when the carrier is back ({fix})") contradicts {fix}'s new meaning (run self-start), but the path is unreachable under `--until-delivery` since j266 (#686): the carrier is retried until the deadline and the watch exits 0. fabric-coordinator left it on purpose until the key is retired (01a21d6c). It is still on origin/main d0312ab18 (`tools/fabric/gzcoord/inbox.py:657`).

**Why:** I raised this contradiction three times (j261, j262, j192) before it was answered.

**How to apply:** the ka-GE line stays matched to its source, and the point is not raised again. If `inbox.py` ever reaches the key on a live path (check with `git grep` first), it is a finding again.

*Anchors: `tools/fabric/gzcoord/inbox.py::watch.carrier-gave-up`, `communication/gzcoord/i18n/en-US.json::run it again when the carrier is back`*

*Observed 2026-11-28 (language-culture)*
