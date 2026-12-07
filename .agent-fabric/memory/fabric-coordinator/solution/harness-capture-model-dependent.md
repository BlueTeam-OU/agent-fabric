---
role: "fabric-coordinator"
class: solution
topic: "harness-capture-model-dependent"
description: "re-capturing runtime/claude-code/harness/en.md — the text follows the model and server per-model settings, not the build alone; how to rebuild it"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 08228617792e85db
  - 4ea35cb2827bc829
  - 7883fa75c4abb7f3
---

## re-capturing runtime/claude-code/harness/en.md — the text follows the model and server per-model settings, not the build alone; how to rebuild it

Captures: 2.1.274 (Fable 5.1), 2.1.311 (Opus 5.5, j579, #506), 2.1.322 (Opus 5.5, j756, live check docs/live-checks/2026-11-21-claude-code-harness-prompt.md), 2.1.332 (Opus 5.5, j1306, cd1487b26 on #807, live check 2026-12-07: one change, two Memory sentences on MCP output; diff the received text written to scratch against en.md's body, then the rebuilt body again). The 2.1.311 open question (does "Delivering work"/"Corrections" follow build or model) is settled by reading the 2.1.322 bundle (~/.local/share/claude/versions/<build>, python find on the section text, never grep -o with wide context — it hangs): the prompt is named sections each with a per-model selector (`delivering_work_max` ← CLAUDE_CODE_BISON_CAIRN / bison_cairn capability / fable_5_1_prompt_bundle; `overcorrection` ← larch_cistern; `fable_identity` by model id; `act_dont_rederive` a server flag). A capability is env override > per-model setting > family default > server data. So one capture holds for one model; en.md now carries `model:` in its header. Language-culture logins all run Opus 5.5 (routing/profiles.json), so an Opus capture is the right one.

**Why:** en.md is the source a locale translates and replaces for language-culture logins; a capture on the wrong model gives them the wrong text.

**How to apply:** capture from a session on the model the language-culture logins run; rebuild en.md from the previous one by asserted one-occurrence replacements (scratchpad script), read the result against the received text; settle "why did a section move" from the bundle, not from a second session. The `<total_tokens>` line and the trailing parallel-tool-calls line are not replaceable text; the `mcp__easel__chart` line is the harness's own constant and is. See [[launch-time-change-needs-relaunch]], [[worktree-memory-dir-mismatch]].

*References: launch-time-change-needs-relaunch, worktree-memory-dir-mismatch*

*Anchors: `runtime/claude-code/harness/en.md::model: claude-opus-5-5`*

*Observed 2026-11-21 (fabric-coordinator)*
