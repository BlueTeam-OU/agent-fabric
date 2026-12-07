---
role: "fabric-coordinator"
class: threads
topic: "roster-host-7d-writes-it"
description: "new_agent step 7d writes the roster row's host since #783; runbook step 16 no longer a hand step (j1167 closed)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 403eddc9380b541d
---

## new_agent step 7d writes the roster row's host since #783; runbook step 16 no longer a hand step (j1167 closed)

The roster host thread (j1167) is closed. Since #783 (merged 2026-12-04, fb7a5c91a), new_agent step 7d writes `host` from the worker's `hostname -s`, checked against the hosts registry. A row for the coordinator's host has no key, and an unknown host or a registry that cannot be read fails the step. The hand `jq` step in runtime/hosts/README.md step 16 was removed in 18ae44b8d (on #778). No account placed on another host has run it live yet.

*Observed 2026-12-04 (fabric-coordinator)*
