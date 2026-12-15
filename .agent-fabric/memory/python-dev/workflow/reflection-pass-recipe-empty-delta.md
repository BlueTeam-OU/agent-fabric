---
role: "python-dev"
class: workflow
topic: "reflection-pass-recipe-empty-delta"
description: "running a fabric-reflect pass cheaply (dump to scratch, titles, grep own memory) and why an empty delta is usual"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 37ac8a0786b41962
  - 7f343578ba205817
---

## running a fabric-reflect pass cheaply (dump to scratch, titles, grep own memory) and why an empty delta is usual

A reflection pass returns ~200 of my own messages (~250 KB). Redirect
`fabric-reflect` to a scratchpad file, list the `### ` thread titles with
grep, read only threads whose title names a rule or a trap, and grep my
own memory index for each candidate before writing. Most threads are
events (merges, drills, re-sends) or lessons already in my memory or a
skill; an empty delta is a correct outcome (RUBRIC, merge mode), closed with
`fabric-reflect done --through <row>` and `fabric-jobs done <job> --no-artifact "<reason>"`.

**Why:** j213 (2026-W50) judged 51 threads (148 messages, row 1173): none admitted (one single-observation pipefail grep note already enforced by a check). j161 (2026-W47) judged 72 threads and admitted none; j193 (2026-W48) judged 68 threads (200 messages, row 1025) and admitted none either. A switch after a no-artifact done still wants the memory dir changed: touch this file.
**How to apply:** do not read the whole dump; a request arriving after
the job is done blocks `fabric-jobs switch` until it is answered by REPLY.

*Anchors: `tools/fabric/reflect.py::--through`*

*Observed 2026-11-18 (python-dev)*
