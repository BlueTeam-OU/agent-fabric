---
role: "python-dev"
class: solution
topic: "carry-a-404-by-a-flag-not-by-none"
description: gh.api returns None for an empty answer, so a 404 that must lift a gate has to be carried by an explicit flag; and a fake for renames needs previous_filename
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c8a4509a9f4d7852
---

## gh.api returns None for an empty answer, so a 404 that must lift a gate has to be carried by an explicit flag; and a fake for renames needs previous_filename

A gate that is lifted only by a *404* on a probe (the repository has no workflow directory on the base) must carry the 404 by a flag (`absent`), never by `listing is None`: `gh.api` returns None for an empty answer too. Any other error or shape is Unanswered. The posted basis is verbatim, so a "not recorded" claim must be true of what is posted.

- Test fakes for renames need `previous_filename`; a comment claiming rename coverage with plain filenames is not evidence.
- A review's `base_sha` is the default branch at dispatch; `fabric-pr post-review` refuses a report whose base is not an ancestor of the head: when main moved, merge it into the branch BEFORE the brief, and render the brief with `range: origin/main..<head>`.
- Job guard: commit, merge and push are separate Bash calls with a literal path, in the job's checkout. See [[job-hook-commit-in-main-checkout-works]].

*References: job-hook-commit-in-main-checkout-works*

*Anchors: `tools/fabric/github/arm.py::why_not_no_ci`, `tools/fabric/github/arm_rules.py::has_no_ci_word`*

*Observed 2026-12-13 (python-dev)*
