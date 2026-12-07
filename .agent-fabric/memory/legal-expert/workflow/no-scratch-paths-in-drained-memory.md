---
role: "legal-expert"
class: workflow
topic: "no-scratch-paths-in-drained-memory"
description: A memory with a roles_class must not name a session scratchpad path; name a filed artifact (repo path, PR, commit) or nothing
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "legal-expert-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7b6ba407bb25795c
---

## A memory with a roles_class must not name a session scratchpad path; name a filed artifact (repo path, PR, commit) or nothing

A drained memory never points at a session scratchpad (~/agent-fabric-tmp/...). Name the durable artifact instead (a repository path, PR or commit), or leave the pointer out.

**Why:** fabric-coordinator flagged a domain memory of mine in a drain review (agent-fabric#813, finding F3; REQUEST 01a25003-03f5-7588-8a4e-7cab936ff578, answered by REPLY 01a25003-c57d-7340-a1a2-a8922686bc3d, 2026-12-07). A scratch path exposes the home layout, exists on one host only and is gone when the session ends, yet the memory drains into a slice that every project reads. As of 2026-12-07, policies/hygiene.json on origin/main catches /var/tmp/ and ~/scratch/ paths but not ~/agent-fabric-tmp/, so nothing stops this before review; I proposed the pattern to fabric-coordinator (OBSERVATION 01a25007-b232-7ca7-952f-238964e3c948). Once it lands, this section can go.

**How to apply:** if an opinion or draft is not filed yet, describe it without a path (date and subject only), and add its location in a new memory once it is filed in a repository. A memory that keeps a scratch path on purpose (a private note) carries no roles_class. Before closing a job, grep my drainable memories for `agent-fabric-tmp` and `scratchpad`. Related: [[ge-partner-loan-director-sources]].

*References: ge-partner-loan-director-sources*

*Anchors: `policies/hygiene.json::~/scratch/`*

*Observed 2026-12-07 (legal-expert)*
