---
role: "fabric-coordinator"
class: solution
topic: "sweep-keeps-worktrees-for-ruff-cache"
description: "fabric-branches kept 80 of 97 worktrees for 'ignored path(s)' that were all .ruff_cache; fix is a CACHEDIR.TAG-signed dir counting like bytecode"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3a9a29a406015f97
  - 6013ae926231db28
  - f05063a7eb5fb209
---

## fabric-branches kept 80 of 97 worktrees for 'ignored path(s)' that were all .ruff_cache; fix is a CACHEDIR.TAG-signed dir counting like bytecode

Read 2026-12-05 on the control-plane main checkout (main 4d47d01e0, after #787's patch-id rule): 97 linked worktrees, all kept; 80 for "N ignored path(s)", and every non-bytecode ignored file was `.ruff_cache/` (343 in 26 agent worktrees, 2055 in 61 job copies). `is_bytecode` exempts only `__pycache__`/`.pyc`. Decided: an ignored path under a dir whose `CACHEDIR.TAG` starts with the spec signature (`Signature: 8a477f597d28d172789f06886806bc55`) does not count — ruff, cargo target/, pytest. Contracted to python-dev-03 (REQUEST 01a24817); ADR-022 r11 text supplied by me onto their branch.

Also seen: a rebased twin (same change, different context lines) has a different patch-id and stays kept although every touched path is byte-identical on main (the j1190 branch itself). Waiting for a second sighting (rust-ui-dev-02 j222) before a content-equality rule.

Lesson: tally the keep reasons of everything a sweep kept (`grep -E '^  [0-9]'` on the worktrees section, then group the ignored paths by top dir) before deciding which rule is wrong; per-worktree reading hid that one cache was 80% of it. Related: [[sweep-landed-merge-tree-false-negative]].

Landed: #797 (merge 4fed23bdb, 12-06), armed on my AUTHORIZES at 513893b2; no ADR commit went onto it (r11 was already on main via #787). Read-back 2026-12-07 on main 1691ee57f (j1302): test_branches_sweep 57 OK; live fabric-branches listed 33 worktrees and kept 0 for "ignored path(s)". The cpu lease refuses a single test file (exit 2, nothing ran), so I ran it bare.

*References: sweep-landed-merge-tree-false-negative*

*Anchors: `tools/fabric/branches.py::is_bytecode`, `docs/adr/ADR-022-the-session-lifecycle.md::Python bytecode does not count`*

*Observed 2026-12-05 (fabric-coordinator)*
