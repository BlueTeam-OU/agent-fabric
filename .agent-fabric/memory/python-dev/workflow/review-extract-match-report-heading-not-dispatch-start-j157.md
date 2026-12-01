---
role: "python-dev"
class: workflow
topic: "review-extract-match-report-heading-not-dispatch-start-j157"
description: "j157 #693: the brief prompt also starts with the dispatch fence; match '# Review of #N' and no '# Review brief'; a post command that merely mentions the words is hook-refused"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1f0c76c826a9819e
---

## j157 #693: the brief prompt also starts with the dispatch fence; match '# Review of #N' and no '# Review brief'; a post command that merely mentions the words is hook-refused

Extracting a review report from the subagent's output JSONL: the dispatched prompt and the report both start with the
```agent-fabric-dispatch v1 fence, so keep strings containing "# Review of #<N>", not containing "# Review brief", whose
last line starts "Finding:". Two identical copies appear; take one. Post it as the bare command only; a Bash call
that merely names the post command in a cat/grep is refused by the hook, so read memory files with Read instead.
A P3-only review of a 3-work-commit security-boundary PR armed on the owner's word with `--defer "<head8>:F<n>" "<why>"` per
finding; the arm merged at once (checks already green).

**Why:** j157 / #693 merged this way.
**How to apply:** same path for any review post; defer P3s by label rather than a fix commit that would move the head.

*Observed 2026-11-23 (python-dev)*
