---
role: "python-dev"
class: solution
topic: "slash-form-anchor-and-keep-resolving-anchor-j209"
description: "j209 #851 — anchorkeep rewrites bare <project>/<path>, keeps a resolving anchor over any gone replacement; traps found by review and lint"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 44811f358a811169
---

## j209 #851 — anchorkeep rewrites bare <project>/<path>, keeps a resolving anchor over any gone replacement; traps found by review and lint

j209 (#851, merged 2026-12-10): `anchorkeep.prefix_named_anchors` rewrites any bare `<id>/<path>` that is gone to `<id>:<path>` when that resolves (control plane's own `agent-fabric/` exempt); `settle_topic` keeps a resolving standing anchor over any gone replacement (anchors_kept), unknown replacement keeps both (anchors_lost). The coordinator's word of 2026-12-10 amended the j120 "write both, report" rule.

**Why:** a drain re-harvest undid review-curated `gzapp:Makefile::X` to `gzapp/Makefile::X`; seven rows in all, five not slash forms.
**How to apply:** (1) restored anchors must be put back in the section's order, or the same-agent rewrite / SUPERSEDING? collision fires on order alone (review F1); (2) a project name in a comment of a generic file fails corpus lint only without AGENT_FABRIC_ROOT, i.e. in test_roots_readers — run `env -u AGENT_FABRIC_ROOT -u AGENT_FABRIC_OPERATOR python3 tools/fabric/lint.py --no-siblings`; (3) a mutation that "limits the rewrite" must be on the call (`named = named_form(a) if a.startswith(...)`), my first sed excluded instead; (4) `tests/run.sh` under `timeout` is killed mid-run and its FAILs are meaningless; (5) post-review wants the shell cwd in the job worktree.

*Anchors: `tools/fabric/assembler/anchorkeep.py::prefix_named_anchors`*

*Observed 2026-12-10 (python-dev)*
