---
role: "python-dev"
class: solution
topic: "assemble-operator-flag-and-own-clone-j216"
description: "j216 #879 — assemble.py --operator, own-clone exemption only when engine keeps no operator/; test login_home in-process; amend trap"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d9cbd1928465c65b
---

## j216 #879 — assemble.py --operator, own-clone exemption only when engine keeps no operator/; test login_home in-process; amend trap

`tools/fabric/assemble.py --operator DIR` (#879, merged 2026-12-12) names the operator tree apart from the engine. A bare `--fabric` still means engine = operator. An exported `AGENT_FABRIC_OPERATOR` naming another tree stays refused (guards the 2026-10-31 incident: slices landing in a source account's checkout). The login's own operator clone (from the password database via `roots.login_home`, never `$HOME`) is exempt and is the default operator only while the engine keeps no `operator/` (review F1: otherwise behaviour changes with `operator/` in the tree).

**Why:** the own-clone exemption cannot be driven in a subprocess because the clone is found through the password database; test it in-process with `instance_fixtures.login_home_at` and `split_fabric`, patching `roots.code_root`, restoring `layout.FABRIC_ROOT` in a `finally`.

**How to apply:** a commit on an unchanged HEAD with `git commit --amend` rewrites the merge commit; use `git reset --soft origin/main` and a fresh commit. Under 8 work commits, arm needs a coordinator holder's reply with the `AUTHORIZES:` header (not in a section), then `fabric-pr arm N --authorization <id> --basis ...`. See [[review-pointer-prompt-not-ledgered]].

*References: review-pointer-prompt-not-ledgered*

*Anchors: `tools/fabric/assembler/intake.py::refuse_foreign_root`, `tools/fabric/assembler/intake.py::default_operator_from_login_clone`*

*Observed 2026-12-12 (python-dev)*
