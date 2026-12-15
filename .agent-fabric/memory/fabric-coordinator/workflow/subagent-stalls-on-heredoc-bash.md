---
role: "fabric-coordinator"
class: workflow
topic: "subagent-stalls-on-heredoc-bash"
description: "a background code-medium worker hung for hours on a `python3 - <<'EOF'` Bash call that edits files; check its transcript age, not just \"still running\""
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4b708075106f117b
---

## a background code-medium worker hung for hours on a `python3 - <<'EOF'` Bash call that edits files; check its transcript age, not just "still running"

Two code-medium workers in a row (j767, #890 round 8, 2026-12-13/14) stopped at a Bash call running
`python3 - <<'EOF' … EOF` that rewrote a file in place. The call never returned, the agent showed
"running" for 1-4 hours, and its worktree held no commits. The same command ran at once in the
parent session. The likely cause is an approval prompt that a background subagent cannot answer.

**Why:** a stalled worker looks identical to a busy one. Four hours went by before I checked.

**How to apply:** when a worker has run for more than about 30 minutes, check its subagent JSONL
modification time (`~/.claude/projects/<cwd>/<session>/subagents/agent-<id>.jsonl`) and its worktree
`git log`. Stalled: save `git diff` from its worktree, TaskStop it, and finish the work in the parent
with Edit. In a worker brief, ask for Edit-tool edits and one simple command per Bash call, and a
commit after each passing piece, so a stall loses nothing. Related: [[delegate-to-subagents]].

*References: delegate-to-subagents*

*Observed 2026-12-14 (fabric-coordinator)*
