---
role: "python-dev"
class: solution
topic: "carrier-ipc-answer-code-not-session-end-j162"
description: "j162 #646: carrier ipc session ends with the connection; only an answered ShuttingDown ends it by code; BackendUnavailable is retryable"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - fabc9ba8655efa78
---

## j162 #646: carrier ipc session ends with the connection; only an answered ShuttingDown ends it by code; BackendUnavailable is retryable

In tools/fabric/gzcoord/carrier/ipc.py `SESSION_CODES` is `{"ShuttingDown"}`; `BackendUnavailable` is in `RETRYABLE_CODES`, because a remote peer's shutdown refusal reaches the sender as an answered `BackendUnavailable` with the local connection whole (InterWeave TRANSPORT.md, Error model; architect-cto observation). `SessionLost` overrides `session_lost` True and `retryable` False, since its code text stays `BackendUnavailable` (#646, 45cdb31f).

**Why:** the old set re-opened the session and dropped the lease on every send to a stopping peer.
**How to apply:** never decide "session lost" from an answer's code; the reader's EOF/close is the session's end. Mutation pair: put the code back in SESSION_CODES (ipc and engine tests red); delete the SessionLost.retryable override (ipc test red).

Process traps met: `fabric-review next` needs a pinned commit-id range and a saved round (`fabric-review save 646 1 < report`); `fabric-pr post-review` must be the bare command with `< file` (no cd, no redirect of stderr); `fabric-pr arm --dry-run --basis x` prints the count rule (here 1 work commit arms at the review gate), which overrides the remit's "8"; a bare `&` background copy of gzcoord-inbox is refused as a second watch.

*Anchors: `tools/fabric/gzcoord/carrier/ipc.py::SESSION_CODES`, `tools/fabric/gzcoord/carrier/ipc.py::RETRYABLE_CODES`*

*Observed 2026-11-18 (python-dev)*
