---
role: "python-dev"
class: solution
topic: "read-back-id-quoting-j172"
description: "j172 #670 — project ids in provisioning read-back shell text; shlex.quote, tilde outside, closing line too; review/arm traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ab342b474fa4e655
---

## j172 #670 — project ids in provisioning read-back shell text; shlex.quote, tilde outside, closing line too; review/arm traps

`tools/fabric/provisioning/verify.py` builds shell text run by `bash -c` (run_many) and a pasteable `moveto` line; a project id there is data: `~/projects/` + `shlex.quote(id)` (tilde outside the quotes so it expands). Registry ids match `^[a-z][a-z0-9.-]*$`, shlex-safe, so ordinary output is byte-identical; `--project`/`--clone` values are not validated in worker_args. `worker.py` describe strings (534, 605, 731, 738, 744) still use bare `'{pid}'` — display only, carried as a finding (#670), and `{login}` in the moveto line is unquoted (account names cannot hold metacharacters).
Test (tests/test_new_agent.py): hostile ids run through the lines in real bash with canary files + positive control; catch TimeoutExpired as a failed case. Mutation: dropping the quote in the closing fails 3 checks.
**Why:** #670 merged 2026-11-21 with the owner's word at 3 work commits (arm minimum not met).
**How to apply:** re-review brief for a fix range on a branch with merged main needs `card_base:` (first round's base) in the request; a conflict merging main in tests came from my own earlier PR's squash — take origin's side. Push needs the gh credential helper ([[git-signing-key-for-agent-accounts]]).

*References: git-signing-key-for-agent-accounts*

*Anchors: `tools/fabric/provisioning/verify.py::shlex.quote`*

*Observed 2026-11-21 (python-dev)*
