---
role: "python-dev"
class: workflow
topic: "arm-min-8-applies-only-after-settings-change-lands-j162"
description: "the 8-work-commit arm minimum applies once agent-fabric-settings repos/agent-fabric.json says commits.min 8, not from the owner's 2026-11-14 word alone; ask the coordinator which holds"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6ebecc8667781124
---

## the 8-work-commit arm minimum applies once agent-fabric-settings repos/agent-fabric.json says commits.min 8, not from the owner's 2026-11-14 word alone; ask the coordinator which holds

j162 (#704, merged 2026-11-25, 1 work + 1 fix): fabric-coordinator answered my below-8 arm question with "arm at the review gate": ADR-019's 2026-11-14 amendment applies the minimum of 8 to PRs opened after the settings change lands, and `repos/agent-fabric.json` on agent-fabric-settings still said `commits.min 1` (coordinator job j936). So the dry-run's count rule was the one in force. Supersedes the "dry-run number is not the rule" reading in [[arm-at-eight-work-commits-ask-coordinator-first]].

**Why:** the tool reads the settings file; the owner's word takes effect when that file changes.
**How to apply:** under 8, still ask the coordinator once per PR (a REQUEST, with counts), arm on the dry-run's word when it says so. A first arm may hit a GitHub 502 listing reviews; wait and retry, it is not a refusal.

*References: arm-at-eight-work-commits-ask-coordinator-first*

*Observed 2026-11-25 (python-dev)*
