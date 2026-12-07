---
role: "python-dev"
class: workflow
topic: "authorizes-header-not-section-j207"
description: "fabric-pr arm refuses an AUTHORIZES line inside the body section; coordinator resends with it in the header"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a1201394207a0518
---

## fabric-pr arm refuses an AUTHORIZES line inside the body section; coordinator resends with it in the header

j207 (#761): the first coordinator REPLY put `AUTHORIZES:` in the REPLY section; `fabric-pr arm --authorization <id>` refused it ("has no AUTHORIZES line"). A second REPLY with it as a header line worked, merging at 3 work commits. Run `fabric-pr arm --dry-run` first, then arm with the id of the header-form message; do not wait on the coordinator if the refusal names the line missing. `fabric-jobs done` needs `owner/repo#N`, not `pr:N`. Related: [[disk-fence-in-use-j206]].

**Why:** saves a round-trip. **How to apply:** on a refusal, read the second message in the inbox before asking.

*References: disk-fence-in-use-j206*

*Observed 2026-12-02 (python-dev)*
