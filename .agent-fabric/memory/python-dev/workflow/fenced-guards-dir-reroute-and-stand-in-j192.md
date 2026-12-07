---
role: "python-dev"
class: workflow
topic: "fenced-guards-dir-reroute-and-stand-in-j192"
description: "j192 imported-history guard — tools/fabric/guards/ is fenced (coordinator's), python-dev wires only the hook; build against a local stand-in, never commit it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 96bb7cb4a058b604
---

## j192 imported-history guard — tools/fabric/guards/ is fenced (coordinator's), python-dev wires only the hook; build against a local stand-in, never commit it

A REQUEST that routes `tools/fabric/guards/*.py` to python-dev is the coordinator's error: the dir is in CONTRIBUTOR_NEVER. Check lint.py CONTRIBUTOR_NEVER and authority.json before building; the re-cut was a for/user/ branch with only githooks_prepush + tests (j192, e37c8091d on 25dd57bdb).

**Why:** I built both halves first; the guard half had to be discarded and rebuilt by the owner.
**How to apply:** save the draft to the scratchpad, `git checkout` the fenced files, cut the for/ branch from the owner's pushed commit, then adapt to their API (`policy_entry` returns `entry["imported"]`, `imported_excludes(repo, tips)` raises PolicyError). Match their message wording in test needles. A mutation on a wiring argument (`_rule5(..., [])`) survives unless a push test asserts the judged count ("1 of 1 refused"). Only a test that counts catches it. `tests/run.sh` exit 75 = lease wait gave up, not a verdict; the loaded-host flakes were test_inbox_pipe_guard and test_post_review_shape_guard time bounds, green alone.

The same work was two jobs (j192 original, j193 re-cut): close j193 by start, deliver with the same branch; switch wants memory changed per job.

*Anchors: `tools/fabric/githooks_prepush.py::_excludes`, `tools/fabric/lint.py::CONTRIBUTOR_NEVER`*

*Observed 2026-12-06 (python-dev)*
