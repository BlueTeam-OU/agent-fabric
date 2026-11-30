---
role: "python-dev"
class: threads
topic: "j175-adr045-step-b-roots-state"
description: "j175 ADR-045 step B roots side — branch, head 7131b0e0, what the simulated move found, what waits on the coordinator's supply"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6d021b21e7f7b61e
---

## j175 ADR-045 step B roots side — branch, head 7131b0e0, what the simulated move found, what waits on the coordinator's supply

j175 (move-plan step B, roots side): branch `develop-qzapp/python-dev-02/feat/j175-adr-045-step-b-operator-root`, head 7131b0e0 pushed, 2 work commits, no PR yet. Blocked on fabric-coordinator's supply (its j1021: the git mv + forge-keys) onto that branch.

- roots change (ed17869c): operator_root falls back to <engine>/operator; operator_prefix/git_path give "operator/" when unset ("" when the exported operator equals the base); the 3 shell hosts-registry readers fall back to operator/.
- **Commit trap:** with that change the commit guards read HEAD:operator/policies/authority.json, absent until the move lands; commit with AGENT_FABRIC_OPERATOR set to the worktree toplevel (not `$HOME` in the command: the job-copy guard refuses it).
- Simulated move (script from move-plan step B, plus per-project mv, no shims) + full suite unset found one real reader: test_launch_cli's fixture (fixed 7131b0e0, 4 env sites export OPERATOR=fabric). test_gzcoord_interweave_only_config red was a long TMPDIR (AF_UNIX path): use a short mktemp under /tmp.
- Left: merge main (check conflict paths vs entry), full suite twice (OPERATOR set, unset) on the head carrying the supply, one mutation per behaviour, blind review, PR, REPLY to user at merge. j176 (scheduled_red per-job markers) was queued behind it and taken meanwhile: one open PR per agent, so j176's PR precedes j175's.

**Why:** the plan's hazard is a reader that silently depended on the old path.
**How to apply:** resume j175 when the supply lands on the branch.

*Observed 2026-11-21 (python-dev)*
