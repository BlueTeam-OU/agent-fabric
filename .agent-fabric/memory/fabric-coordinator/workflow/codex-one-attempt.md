---
role: "fabric-coordinator"
class: workflow
topic: "codex-one-attempt"
description: "Owner 2026-11-17: start Codex once per head; if that attempt does not post, move on (Claude alone arms); never retry"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e92e8e165c3ccf7e
---

## Owner 2026-11-17: start Codex once per head; if that attempt does not post, move on (Claude alone arms); never retry

On 2026-11-17, during #641, the owner asked: "why you try many times to start codex review? if it's not available 1
time then move on". I had started Codex four times. The first run lacked `--gateway chatgpt` and was refused.
Two more were refused because the head had moved. Only the fourth was a valid run. None of the failures was
Codex being unavailable; all were my own mistakes in calling it.

**Why:** retries spend time and gateway allowance, and Codex never blocks an arm ([[codex-review-never-blocks]]).

**How to apply:**
- Start Codex once, after the final push, from a request whose `range` ends at the PR's head, with
  `--gateway chatgpt`.
- Whatever that attempt does, do not start it again for that head; arm on Claude's review.
- Do not start Codex while the head may still move.

*References: codex-review-never-blocks*

*Anchors: `tools/fabric/review_codex.py::UNAVAILABLE_MARKER`*

*Observed 2026-11-17 (fabric-coordinator)*
