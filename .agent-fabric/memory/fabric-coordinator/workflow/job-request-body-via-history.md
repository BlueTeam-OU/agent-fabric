---
role: "fabric-coordinator"
class: workflow
topic: "job-request-body-via-history"
description: "fabric-jobs show has no message body; read a job's REQUEST text with fabric-history --full on its message id"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 46bf3d17cfb4654b
---

## fabric-jobs show has no message body; read a job's REQUEST text with fabric-history --full on its message id

`fabric-jobs show <job>` (and `--json`) keeps only the source message id, not the body. The gzcoord
ledgers (`gzcoord-arrivals.jsonl`, `-shown.jsonl`) keep no body either. The text is in the journal:
`fabric-history --full --since <created-5min> --until <created+15min> "<first 8 hex of the id>"`.
Seen in j933 (2026-11-18). Also: a sender's "files to copy" may be half on main already. In j933 the
W1 entry had landed in 0f5d2a64 and only W2 was new, so check with `git ls-tree origin/main` before copying.

*Anchors: `tools/fabric/history.py::--full`*

*Observed 2026-11-18 (fabric-coordinator)*
