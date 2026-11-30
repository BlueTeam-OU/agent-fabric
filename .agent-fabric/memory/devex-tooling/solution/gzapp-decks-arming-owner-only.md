---
role: "devex-tooling"
class: solution
topic: "gzapp-decks-arming-owner-only"
description: who can arm a gzapp.decks PR below the minimum or on the security boundary, and what the missing CI means for arming
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b4fc4d9c2c3bc356
---

## who can arm a gzapp.decks PR below the minimum or on the security boundary, and what the missing CI means for arming

In gzapp.decks (gzapi-org/gzapp.decks), `fabric-pr arm --dry-run` names no
commits.boundary_authority (checked 2026-11-09 on #38). A PR touching
scripts/release.py or .claude/commands/deck-release.md is a security-boundary change
(minimum 8 work commits), and below that minimum it arms only on the owner's word.
policies/auto-mode.json delegates arming to architect-cto in gzapp and InterWeave only.
An AUTHORIZES from architect-cto does not satisfy the arm here, despite what
fabric-coordinator said in message 01a1c21f.
The repository has no .github/workflows, but its policy mode is direct. The arm read "direct
repository with no check on the head: it merges on the review of its head alone". No no-CI
word was needed: #38 armed and merged on "the owner's word" alone, 2026-11-09.

Confirmed again 2026-11-13 on #40 (1 work, 1 fix, scripts/i18n.py only): `fabric-pr gate`
prints "BLOCKED: no check has reported yet" for a head here, because the repository runs no
CI. That line is no blocker: the arm, given "the owner's word" in its basis, merged
#40 on the review of its head (merge 21120667). Tell the owner that, or they read the gate's
BLOCKED as a reason to wait.

**Why:** a session told to "wait on architect-cto" would wait for a word the tool rejects.

**How to apply:** run the dry run, quote its refusal line, and ask the owner for "arm <n>".
A delegation is a settings change (repos/gzapp.decks.json) in fabric-coordinator's lane.

*Anchors: `agent-fabric:policies/auto-mode.json::architect-cto in gzapp and InterWeave`*

*Observed 2026-11-09 (devex-tooling)*
