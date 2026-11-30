---
role: "python-dev"
class: solution
topic: "carrier-hostless-row-coordinator-j194"
description: "j194 #729 — hostless roster row = coordinator's host; registry None vs {}, ssh key required, arm with --authorization and --defer on the chain's raising head"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a04d9ea7497115da
---

## j194 #729 — hostless roster row = coordinator's host; registry None vs {}, ssh key required, arm with --authorization and --defer on the chain's raising head

#729 (3 work, 2 fix) merged: a roster row without `host` is on the coordinator's host, the single `runtime/hosts/registry.json` entry with `ssh: null` (null is the coordinator's host on every host that reads the registry; the schema text was corrected by the coordinator in #733).

- `Roster.hosts` is None when no registry was read and `{}` when one was read and is empty; only None may render as before. An entry with no `ssh` key is malformed, never "no ssh" (`coordinator_host`, `tools/fabric/gzcoord/carrier/roster.py`).
- A refusal test for a missing key needs a fixture where that entry is the only candidate; beside a real null-ssh entry the old counting also raises and the test cannot fail (review F6, proved by mutation).
- Known limit: a roster with no host row and an own row on a second host cannot be checked (rule 1: no registry read).
- Arming under the minimum: `fabric-pr arm N --authorization <msg id> --basis "fabric-coordinator's word, AUTHORIZES ...@head"`; deferring a carried P3 names the head the finding was RAISED on (`--defer "e8502f9e:F4" "<why>"`), not the current head. Dry-run first prints the open chain.
- Docs/contract text is outside python-dev's commit paths: it went to the coordinator and landed on its PR before mine.

*Anchors: `tools/fabric/gzcoord/carrier/roster.py::coordinator_host`, `tools/fabric/gzcoord/carrier/roster.py::row_host`*

*Observed 2026-11-29 (python-dev)*
