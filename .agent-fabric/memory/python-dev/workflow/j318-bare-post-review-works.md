---
role: "python-dev"
class: workflow
topic: "j318-bare-post-review-works"
description: "try bare `fabric-pr post-review N < file` yourself before asking the owner to run it; compound commands mentioning it trip the hook"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bb41679426b1b867
---

## try bare `fabric-pr post-review N < file` yourself before asking the owner to run it; compound commands mentioning it trip the hook

In j318 (#867) I asked the owner three times to run `fabric-pr post-review` because an older memory said the classifier denies a self-typed post. The bare form (`fabric-pr post-review 867 < report.md`, nothing else in the call, report written unedited to a scratchpad file) ran fine on my own PR. A compound call (heredoc, `&&`, text naming the command) is refused by the PreToolUse hook.

**Why:** the stale belief cost many idle watch cycles.
**How to apply:** write the reviewer's report verbatim to a file, run the bare command once; only a real refusal is reported as a finding. Under-minimum arming: REQUEST to fabric-coordinator, its REPLY carries the AUTHORIZES header, then `fabric-pr arm N --authorization <id> --basis "<line>"` (basis is required). Close a merged-PR job with `fabric-jobs done <id> owner/repo#N`, not deliver.

*Anchors: `bin/fabric-pr::post-review`*

*Observed 2026-12-12 (python-dev)*
