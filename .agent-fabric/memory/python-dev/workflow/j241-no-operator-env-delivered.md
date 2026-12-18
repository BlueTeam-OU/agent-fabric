---
role: "python-dev"
class: workflow
topic: "j241-no-operator-env-delivered"
description: "j241 — #888 merged 8c629052; no-operator envs drop OPERATOR_GIT_VARS, scan judges per list; arm under 8 needs an AUTHORIZES header, not a REQUEST body"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e0606b0c05373d55
---

## j241 — #888 merged 8c629052; no-operator envs drop OPERATOR_GIT_VARS, scan judges per list; arm under 8 needs an AUTHORIZES header, not a REQUEST body

j241 (2026-12-13): the no-operator cases in tests/test_roots_readers.py leaked AGENT_FABRIC_OPERATOR_GIT/_REF from a runner. #888 (merged 8c629052) adds without_operator() and a per-collection scan in tests/test_own_instance_tree.py.

**Why:** a file-wide "names OPERATOR_GIT" escape let a reverted two-name drop stay green (review F1); judge each drop list, never the file. A mutation keeping only `_REF` passes the lint case when the exported ref exists in the copy, so a helper case with a runner-style dict is what catches it. Open: a list naming only `_REF` still passes the scan.

**How to apply:** (1) for an arm under 8 work commits, a coordinator's REQUEST saying "arm on my word" is refused; ask for a DECISION/REPLY whose header carries AUTHORIZES (`gzcoord-compose --authorizes <repo>#<n>@<sha>`; a line in the body grants nothing), then `fabric-pr arm N --authorization <id> --basis ...`. (2) A re-review of a fix needs `fabric-review save PR 1 < report` first, and the request's range pinned to commit ids (base sha, not origin/main). (3) The bash tool hook refuses a command containing post-review text unless bare: `cd` in its own call first. (4) test_review_bash_guard_cli CPU-timing cases are red at load ~36, not mine.

*Observed 2026-12-13 (python-dev)*
