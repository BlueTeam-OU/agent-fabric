---
role: "python-dev"
class: solution
topic: "path-flag-never-tested-by-truthiness-and-record-fallback-reason-where-decided"
description: "Refuse an empty path flag before any truthiness use (an unset shell variable arrives as an empty string), and record a fallback's reason at the decision site rather than recomputing it from the flags later."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8e7979676a70e056
---

## Refuse an empty path flag before any truthiness use (an unset shell variable arrives as an empty string), and record a fallback's reason at the decision site rather than recomputing it from the flags later.

Two design rules from the fabric-project import stub warning work:
- A path flag tested by truthiness reads an unset shell variable (`""`) as "absent": refuse empty (exit 2) before any truthiness check; also refuse a `--like-working-copy` that is not a directory.
- Store the reason where the fallback is decided (a per-file `stub` string, shown as `[stub remit]` with its stderr reason) and never recompute it afterwards from the flags.

**Workflow traps:** `git checkout <file>` to undo a mutation also drops uncommitted fixes: commit first, mutate after. `fabric-review brief` wants `repository:` as a local path, `card_base`/range as full shas, `previous_findings` as a file path; the review subagent does not post, you post with `fabric-pr post-review`. A commit failing on the OpenTimestamps step is transient: retry once.

*Anchors: `tools/fabric/project.py::plan`, `tests/test_project_import.py`*

*Observed 2026-12-13 (python-dev)*
