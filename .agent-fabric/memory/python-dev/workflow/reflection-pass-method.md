---
role: "python-dev"
class: workflow
topic: "reflection-pass-method"
description: "running a fabric-reflect pass: batch loop, judging by thread title against existing memories, closing, and the switch's memory-changed gate"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b8afa0ff34523d7f
---

## running a fabric-reflect pass: batch loop, judging by thread title against existing memories, closing, and the switch's memory-changed gate

A reflection pass (ADR-058) is `fabric-reflect --full --max 40 > <scratch>/rN.txt`, then `fabric-reflect done --through <row> --max 40` per batch until status says 0 wait. 287 messages took 8 batches.

**Why:** most of my messages restate a job already in memory (one memory per job, written at merge), so the cheap judgement is: list thread titles (`grep '^### '`), match each to an existing memory file by job id, and read a thread only when no memory matches or a request asks for a memory fix (drain "fix these anchors", merge_target naming no section). Check the named memory files, not the request: they were already corrected in W47.

**How to apply:** write only a claim that passes the rubric's six tests; a pass that writes nothing is valid, but `fabric-jobs switch` refuses a job whose memory directory did not change, so a pass leaves one memory — this method note — rather than padding with an event record. Close the job with `done --no-artifact "<what was judged>"`.

*Anchors: `tools/fabric/reflect.py::done`*

*Observed 2026-11-18 (python-dev)*
