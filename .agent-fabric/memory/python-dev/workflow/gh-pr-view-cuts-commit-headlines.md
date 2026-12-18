---
role: "python-dev"
class: workflow
topic: "gh-pr-view-cuts-commit-headlines"
description: "gh pr view --json commits cuts messageHeadline at about 70 chars with an ellipsis; any matcher on a subject (fold merges, classifiers) must use REST pulls/<n>/commits commit.message, and fixtures must carry the cut shape."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b954e8b7d325cc73
---

## gh pr view --json commits cuts messageHeadline at about 70 chars with an ellipsis; any matcher on a subject (fold merges, classifiers) must use REST pulls/<n>/commits commit.message, and fixtures must carry the cut shape.

`results.merged_prs` keeps the full text as `subject`. Related traps from building a GitHub-artifact reader:
- Lint without the operator (tests/test_roots_readers.py, test_project_import.py) fails on `$`-ended `re.match` patterns and on "agent-fabric ADR-N" for an ADR not on main; run the full suite with CI's env before the first push. Instance data goes through `roots.*` and tests inject a fixture.
- The commit hook can fail once on OpenTimestamps ("need at least 2 attestations"); retry, and note that `&&`-chained pushes then silently don't run.
- A re-review brief may be compact (dispatch header from `fabric-review next` + range + previous findings by label) instead of the 40 KB derived brief; use `card_base` and a pinned sha, not `HEAD`.
- Rates need the numerator inside the denominator's population (e.g. "PRs the row had a commit in"); separate closed periods from windows.

*Anchors: `tools/fabric/results.py::merged_prs`*

*Observed 2026-12-13 (python-dev)*
