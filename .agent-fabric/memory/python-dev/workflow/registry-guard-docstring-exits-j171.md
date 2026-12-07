---
role: "python-dev"
class: workflow
topic: "registry-guard-docstring-exits-j171"
description: "j171 #725 (fabric-host persist, no placements): five review rounds for one class; check is a child, not an exec; fresh brief after a main merge; arm via AUTHORIZES"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3cefc8edaad59b90
---

## j171 #725 (fabric-host persist, no placements): five review rounds for one class; check is a child, not an exec; fresh brief after a main merge; arm via AUTHORIZES

j171 (PR 725, merged 2026-11-30): the contract change was one commit; five rounds
came from one class, "what a registry guard does before a subcommand's own usage
checks, and what the docstring says it exits".

- `check` runs hostexec as a child and turns any non-zero into exit 1; `run`,
  `moveto`, `rename`, `drain` exec it, so an unreadable registry is hostexec's exit 2
  there. A docstring that lumps them says exit 2 for `check` and is false. The test
  mocked `check`, so nothing pinned the real status: when a guard is added to N
  subcommands, run the real one with an absent file for each, not a mock.
- Class fix for a shape check: one `load_registry` boundary, called in each branch
  after that branch's own usage checks, with a lenient mode for the subcommands whose
  argv hostexec parses (`--help`, `--bogus`). A positive control (`list` still refuses
  the absent file) keeps the test from passing when the patch stops applying.
- After merging origin/main the range of a re-review holds the whole merge and the
  gate will not count it. What worked: a fresh primary brief from the original request
  yaml with only the head changed (range origin/main..HEAD, three files), posted on
  that head; then `fabric-review next <that yaml> --pr N --head <fix>` for the one-
  commit fix range. Paste the rendered brief verbatim into the dispatch.
- 2 work commits: the owner's word comes as a REPLY carrying
  `AUTHORIZES: <repo>#<pr>@<head8>`; `fabric-pr arm --authorization <id> --basis "the
  owner's word, ..."`. A carried P3 blocks `arm` until fixed or `--defer`; here the
  owner chose to fix it first, which cost one more review but no defer.
  [[arm-at-eight-work-commits-ask-coordinator-first]]

*References: arm-at-eight-work-commits-ask-coordinator-first*

*Anchors: `tools/fabric/fabric_host.py::load_registry`*

*Observed 2026-11-30 (python-dev)*
