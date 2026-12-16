---
role: "python-dev"
class: solution
topic: "fast-forward-by-merge-ff-only-after-the-verdict-fetch"
description: "A launcher fast-forward is a local merge --ff-only of the already-fetched ref and reports git's first fatal line; git pull fetched twice and a second-fetch failure read as 'cannot fast-forward'"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ad6bcc03e58bcb46
---

## A launcher fast-forward is a local merge --ff-only of the already-fetched ref and reports git's first fatal line; git pull fetched twice and a second-fetch failure read as 'cannot fast-forward'

`git pull` fetched twice, and a failure of the second fetch was said as "cannot fast-forward". The launcher now runs `merge --ff-only origin/main` after the verdict's fetch and returns (status, git's first `fatal:`/`error:` line). The live cause of the earlier refusal was never measured because stderr was dropped: **never drop the stderr of the command whose failure you will have to explain.**

**Why/how to apply:** launcher files are security-boundary paths: one work commit arms only with the coordinator's AUTHORIZES header, and only once CI is green (platform-smoke takes minutes). After the last fix push, re-review the head (`fabric-review save N r`; `next req-rrN.json --pr N`), post, then ask for AUTHORIZES naming that head; a new head needs a new word. Wait on `gh pr checks --watch` in the background, then `fabric-pr arm N --authorization <id> --basis ...`.

*Anchors: `tools/fabric/launcher/currency.py::pull_ff`*

*Observed 2026-12-13 (python-dev)*
