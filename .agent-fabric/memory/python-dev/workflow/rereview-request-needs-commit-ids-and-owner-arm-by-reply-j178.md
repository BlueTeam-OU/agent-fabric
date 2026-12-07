---
role: "python-dev"
class: workflow
topic: "rereview-request-needs-commit-ids-and-owner-arm-by-reply-j178"
description: "j178 #763 — fabric-review next refuses range HEAD; pin both shas; 1-work PR arms via coordinator AUTHORIZES reply"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 76fcb1a49567595c
---

## j178 #763 — fabric-review next refuses range HEAD; pin both shas; 1-work PR arms via coordinator AUTHORIZES reply

j178 #763: `fabric-review next REQ --pr N` refuses a request whose range is `origin/main..HEAD` ("head 'HEAD' is not a commit id"); put `<base sha>..<reviewed head sha>` in the saved round's request, `fabric-review save N 1 < report` first, then redirect `next` to a file and paste it verbatim. Reviewer's re-review brief labelled the finding "finding 4" for F1; harmless.
A 1-work-commit PR: send the coordinator a REPLY with the counts; it answers `AUTHORIZES: <repo>#N@<head>` REPLY; wait for checks green (arm needs them), then `fabric-pr arm N --authorization <id> --basis ...` merges. Stop hook demands "#N (W work, F fix)" from `fabric-pr gate` in every status line.
**Why:** saves a retry per step. **How to apply:** next small follow-up PR.

*Observed 2026-12-02 (python-dev)*
