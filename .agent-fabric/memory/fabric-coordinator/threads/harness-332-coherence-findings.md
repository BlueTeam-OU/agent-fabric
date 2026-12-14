---
role: "fabric-coordinator"
class: threads
topic: "harness-332-coherence-findings"
description: "2026-12-07 owner-asked check: where 2.1.332's tool descriptions and the fabric's injected prompt disagree or leave gaps (commit default, delegation, fork, Artifact/RemoteTrigger/ListAgents, advisor, double CLAUDE.md, MEMORY.md cut); the…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d3dc282475ad2dec
---

## 2026-12-07 owner-asked check: where 2.1.332's tool descriptions and the fabric's injected prompt disagree or leave gaps (commit default, delegation, fork, Artifact/RemoteTrigger/ListAgents, advisor, double CLAUDE.md, MEMORY.md cut); the PR contract

Read in a launched 2.1.332 session (j1268 session, Opus 5.5), the tool descriptions outside
`runtime/claude-code/harness/en.md`; no live-check covers them yet. The owner said "go on" to: one
agent-fabric PR for items 1-7, and a separate job for the guards (Code Mode: [[claude-code-code-mode-2-1-322]]).

1. Bash tool: "Commit or push only when the user asks" vs git.md "Commit after each logical unit".
   git.md arrives as hook context, not CLAUDE.md, so the CLAUDE.md override clause may not cover it.
   Fix: CLAUDE.md (Claude Code section) says the fabric's git.md replaces the harness default.
2. Agent tool: "When in doubt, don't spawn" vs team section "Delegation to subagents is the default".
   Fix: CLAUDE.md + subagent-dispatch skill say the fabric's default wins and why.
3. `subagent_type: "fork"`: dispatch_guard.py line ~370 allows it unconditionally, so no class, no
   model check, no worktree; a fork writes in the session's copy. CLAUDE.md does not mention fork.
   Decide: allow only read-only forks? or deny writing forks? Then guard + skill + test.
4. Unfenced outward tools, no fabric text or guard names them (git grep on main, 2026-12-07):
   `Artifact` (publishes to claude.ai, told to publish "without being asked"), `RemoteTrigger`,
   `ListAgents`/`SendMessage` to other local sessions beside GZCoord. Decide a policy, then
   auto-mode/guard/CLAUDE.md.
5. `advisor` tool: forwards the whole transcript to a model routing did not choose; not blind, not a
   review. Say in CLAUDE.md it never counts as the review gate. Same for the harness `code-review`
   skill / `ReportFindings`.
6. Measured: in an agent-fabric job copy, AGENTS.md + CLAUDE.md load twice (main checkout via
   projects/CLAUDE.md @import, and the worktree's own). Two versions once a branch edits them.
7. Measured: my MEMORY.md 340 lines, harness loaded 200. Switch's memory-write rule grows it.
   Fix on my side (move lines into topic indexes), maybe a lint on index length.
Also: a dated live-check of the 2.1.332 tool descriptions under operator/docs/live-checks/.

**State 2026-12-07 (j1331):** branch develop-qzapp/user/feat/j1331-harness-2-1-332-coherence-pr pushed,
4 work commits: live-check 2026-12-07-claude-code-2-1-332-tool-descriptions.md; ADR-005 rule 12 (fork needs
isolation worktree, guard denies) + ADR-008 §2/rule 8 (RemoteTrigger deny, Artifact ask, fabric text wins);
CLAUDE.md items 1,2,4,5,6; guard+test+skill; user-settings.py+tests. Item 7 done in own memory (MEMORY.md
340→181, overflow moved to topic indexes). SendMessage limit is prose only (no auto-mode entry: it would need
the owner's hand). Fork read-back: isolated fork gets own worktree under main checkout, git fenced.
Next: suite on head, PR, blind review, below minimum 8 → owner's word or bundle queued jobs.

**Merged 2026-12-07:** #816 as 1691ee57f (7 work, 2 fix; 3 review rounds, round 3 clean), armed on the owner's
"arm 816 when green". j1331, j1315, j1316 done on it. Owed: managed reinstall per host (fork rule), fleet
`upgrade fabric` (settings rules, CLAUDE.md) — needs the owner's go. Open, unmeasured: a fork's hook payload
agent_type; a resumed fork's worktree; RemoteTrigger deny / Artifact ask holding on 2.1.332.

*References: claude-code-code-mode-2-1-322*

*Observed 2026-12-07 (fabric-coordinator)*
