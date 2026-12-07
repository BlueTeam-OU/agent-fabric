---
role: "python-dev"
class: workflow
topic: "j206-project-id-rename-delivered"
description: "j206 renamed_from/programs — branch heads, handoff patch for out-of-entry files, traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - eaf4b922681b4c4a
---

## j206 renamed_from/programs — branch heads, handoff patch for out-of-entry files, traps

Delivered 2026-12-04 to develop-qzapp/user (REPLY 01a24194): code on
`.../for/user/j-project-id-rename` (e142d955e), seven files outside my entry
(workingcopy, layout, adr, lint, lint_rules/docs, taxonomy schema, repo-lifecycle
SKILL) as `tools/j206-handoff.patch` on the `-handoff` branch (751c25186).

**Why:** the commit hook refuses never-list paths even on a for/ branch; a message
is capped at 72 columns, so a 350-line diff goes as a file on a pushed branch.

**How to apply:** try the commit once; if refused, save `git diff HEAD -- <files>`,
commit the rest, push a handoff branch holding the patch. Tests that read the
registry must `env -u AGENT_FABRIC_ROOT`: it outranks AGENT_FABRIC_OPERATOR. A
commit message containing the words of the review-post command trips the Bash
hook; use `commit -F file`. See [[never-list-files-go-as-handoff-patch]].

*References: never-list-files-go-as-handoff-patch*

*Anchors: `tools/fabric/jobsparts/records.py::def current_project`*

*Observed 2026-12-04 (python-dev)*
