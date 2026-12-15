---
role: "python-dev"
class: solution
topic: "owe-every-path-the-review-block-does-not-name"
description: "A review-coverage reader under a not-read default owes every path of the --no-renames status map the block does not name; strip git's 'true\\n' before comparing"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 689f0631289bcf3f
---

## A review-coverage reader under a not-read default owes every path of the --no-renames status map the block does not name; strip git's 'true\n' before comparing

A coverage decision under a not-read default owes every path of the `--no-renames` status map the block does not name (a rename source is a D; `diff_paths` hides it). A deletion guard needs a shared-history test, or the no-shared-history fallthrough masks it. `git rev-parse --is-shallow-repository` prints "true\n": strip before comparing (a NUL-split helper left it unstripped and the shallow refusal never fired until a test with depth 2 showed it).

**How to apply:** a live read-back from outside the job's working copy cannot use `fabric-pr arm` (the job guard refuses it): run the status script from a scratch clone with AGENT_FABRIC_ROOT set to the branch, with main's root as the control. A coordinator's AUTHORIZES must be a message header. Carried P3: no test for a wrong-shape registry returning no tips.

*Observed 2026-12-13 (python-dev)*
