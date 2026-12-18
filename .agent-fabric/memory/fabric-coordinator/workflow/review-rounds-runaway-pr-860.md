---
role: "fabric-coordinator"
class: workflow
topic: "review-rounds-runaway-pr-860"
description: "Why #860 took 9+ review rounds: a parser-shaped tripwire test, scope grown by fixing pre-existing notes, P3s never deferred; what to do instead"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 674fe4a70c7afe3e
---

## Why #860 took 9+ review rounds: a parser-shaped tripwire test, scope grown by fixing pre-existing notes, P3s never deferred; what to do instead

2026-12-10/11, BlueTeam-OU/agent-fabric#860 (step D preconditions): 9 work commits, 22 review fixes, 9 review
rounds and a tenth pending. Production code had no finding in any round. Round 1 raised 7 findings across 5
files; every finding from round 2 on (F8..F15) was in one file, tests/test_ci_operator_step_order.py, which grew
from 244 lines as supplied to 1112.

Causes, in order of weight:

1. The test's design cannot converge by enumeration. It judges "no step before the authority step runs branch
   code" by parsing bash inside YAML with its own scanner. Each round a fresh adversarial reviewer found another
   spelling (git options, env, redirects, `[ -v`, `$_`, `${{ }}`, YAML escapes). Every fix moved the allow-list
   toward "exactly what ci.yml has today": the end state is an equality check reached by nine approximations.
2. I grew the scope each round. From round 3 I fixed the reviewer's pre-existing notes and gaps the fixing
   subagent volunteered, inside the PR. F9 was on the tests added for F1; F10/F11 on the `[` hold added for a
   pre-existing note; F12/F13 on that fix; F14 on the `${{` check (pre-existing); F15 on the loader's escape
   refusal (pre-existing). New code meant new surface for the next blind round.
3. I replaced PyYAML with a hand-written loader to clear a CI red (ModuleNotFoundError), adding a YAML parser to
   the reviewed surface: rounds 7-9 are only about that loader.
4. I never deferred a P3. Gate 4c holds a finding of any level open, so a misplaced comment (F12, F14) cost a
   full cycle of CI (stripped job ~50 min) plus a review. `fabric-pr arm --defer "<head8>:F<n>" "<why>"` exists
   for this; python-dev-01 used it on #859.
5. My round-1 brief's threat model said a contributor branch may alter workflow files. It cannot: .github/ is on
   the never-list and main's authority guard refuses it. The test is a tripwire for the coordinator's own edits,
   and the security lens treated it as a boundary against a hostile author.
6. Fix commits carried absolute comments ("however it is spelt", "refuses the file"), each of which the next
   round falsified. Round 2's fixes answered the named instances, not the rule.

**Why:** each round is CI plus a review on fable; nine of them spent a day and a large token budget on a
tripwire test while step D itself waited.

**How to apply:**
- A check of "this block of a workflow is unchanged in kind" is a pinned literal or digest of the block, updated
  with the workflow in the same commit; never a parser of the shell in it.
- In a re-review round, fix only the findings on the change. A pre-existing note becomes a job, not a commit on
  the PR, unless it is P1/P2 and reachable.
- A P3 on a comment or a message after round 2 is deferred in the arming record with a follow-up job.
- A CI red from a missing test dependency: pin the dependency in CI, or drop the need for it; do not write a
  replacement parser inside a PR under review.
- State the threat model from the fence as it is (who can change the file), and write comments that claim only
  what a test shows.
- At round 3 with findings still on one file, stop and ask whether the design is the problem.

Related: [[fold-then-ci-then-review-then-arm]], [[owner-defers-findings-to-bugfix-pr]].

*References: fold-then-ci-then-review-then-arm, owner-defers-findings-to-bugfix-pr*

*Anchors: `tests/test_ci_operator_step_order.py`*

*Observed 2026-12-11 (fabric-coordinator)*
