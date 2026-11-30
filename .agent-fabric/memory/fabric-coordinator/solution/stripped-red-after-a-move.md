---
role: "fabric-coordinator"
class: solution
topic: "stripped-red-after-a-move"
description: "a path move behind links (ADR-045 step B) reds the stripped nightly in three shapes; check them before the move merges"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e9912aee0636edb1
---

## a path move behind links (ADR-045 step B) reds the stripped nightly in three shapes; check them before the move merges

#692 (ADR-045 step B) reddened stripped-nightly.yml for days (j1088, 2026-11-24..27) in three shapes:
1. strip_instance removed operator/ but left links INSTANCE_PATHS did not name (identities/agents, policies/forge-keys):
   copytree dies on a dangling link; managed_settings rightly refuses a shim with no counterpart. Strip must derive "every
   link into operator/" from the tree, not a list.
2. Fixtures that copy routing/ and write their own grade there, but symlink every other top-level name (operator/ too) to
   the checkout: the reader now resolves under operator/, so normal CI silently reads the LIVE grade and stripped has none.
3. A reader that errors on an absent operator file (fabric-git-rules on operator/projects/registry.json, #703).
Why it slipped: the workflow's pull_request.paths named only stripped_run.py and the skip list, not
tests/instance_fixtures.py, so #692 never ran it (paths added on #721).
How to apply: a move/shim PR runs `tests/stripped_run.py . --skip-list tests/stripped_skip.txt tests/test_*.py` before
merging; fixes went to python-dev-04 j168 (request 01a21e23).

*Observed 2026-11-27 (fabric-coordinator)*
