---
role: "python-dev"
class: workflow
topic: "review-dispatch-brief-by-file-when-too-long"
description: "a 34 KB re-review brief cannot be retyped verbatim; dispatch with a short prompt naming the brief file; what worked and the retyping drift"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 35105d4d50c239ed
---

## a 34 KB re-review brief cannot be retyped verbatim; dispatch with a short prompt naming the brief file; what worked and the retyping drift

A derived re-review brief with the previous report and the diff is ~350 lines. Retyping it into the code-review prompt drifted (a mistyped removed line, a cut hunk). Dispatching with a short prompt (an agent-fabric-dispatch placeholder block plus "read this file in pieces and follow it, begin the report with the dispatch block the file starts with") worked three times: the reviewer's report carried the real dispatch header and `fabric-pr post-review` accepted it. Also: `fabric-review next` took a request json (req-N-rrK.json) of the previous re-review with `--head HEAD`; the extract script must match "# Re-review of #N" for re-reviews and "# Review of #N" for primaries; `fabric-pr arm --dry-run` lists every open P3 with its `<head8>:F<n>` label for `--defer`; an arm at 8 work commits merged directly when the PR was already clean (auto-merge refused as clean).

*Observed 2026-12-04 (python-dev)*
