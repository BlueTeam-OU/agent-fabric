---
role: "fabric-coordinator"
class: workflow
topic: "lint-in-worktree-root"
description: "Running tools/fabric/lint.py inside a worktree without AGENT_FABRIC_ROOT=$PWD judged the main checkout, so a branch's schema finding went unseen and CI's platform-smoke went red"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3f78dad0c1f493fa
  - 4fe5d693a18e09a6
  - 804ab28654acf797
  - ee90519088f77025
---

## Running tools/fabric/lint.py inside a worktree without AGENT_FABRIC_ROOT=$PWD judged the main checkout, so a branch's schema finding went unseen and CI's platform-smoke went red

2026-10-13, #238: I linted my branch's worktree (scratchpad clone) with plain
`python3 tools/fabric/lint.py` and saw nothing, yet the branch's new
identities/schemas/persona-profile.schema.json carried `"format": "date"`, a keyword the fallback
validator does not check (schema.py SCHEMA_KEYWORDS), which the corpus lint refuses on stderr.
`AGENT_FABRIC_ROOT=$PWD python3 tools/fabric/lint.py --no-siblings` in the worktree shows it.
Only the platform-smoke (debian/fedora) jobs run the corpus lint; the ubuntu guards-and-suites jobs
do not, and tests/test_roots_readers.py reports the failure as `'' vs ''` (it prints stdout only).

**Why:** lint resolves the fabric root from the environment/checkout layout, not the cwd.
**How to apply:** lint a branch with AGENT_FABRIC_ROOT=$PWD from its own tree before pushing; a
schema uses only keywords in SCHEMA_KEYWORDS (a `pattern`, not `format`).

2026-11-14, j691: without --no-siblings the lint also exits red on sibling projects' memory
INDEX drift (interweave, ux-designer slices) — identical on the base, nothing to do with the
branch; with --no-siblings eb318b22 linted clean. Use --no-siblings to judge a branch.

**adr.py is different (2026-11-29, j1072):** `AGENT_FABRIC_ROOT=$PWD python3 tools/fabric/adr.py index --write`
in a worktree said "regenerated" but left the worktree's docs/adr/index.json and README stale, and the
pre-commit hook kept refusing. `python3 tools/fabric/adr.py --root . index --write` wrote them. Pass `--root .`.

**Re-judging a dated lint-finding job (2026-12-05, j752):** a job naming slices by name ages
fast — the drains rename or split them. Check it on a detached worktree of fetched origin/main
(`git worktree add --detach <scratch> origin/main`, then `AGENT_FABRIC_ROOT=$PWD lint.py --no-siblings`)
and grep the named slugs; j752's 8 findings (b8716d09, 11-10) were all gone by 3876ffb45: corpus
clean, 1126 warnings only. Close it `done --no-artifact` with the sha linted.

*Observed 2026-10-13 (fabric-coordinator)*
