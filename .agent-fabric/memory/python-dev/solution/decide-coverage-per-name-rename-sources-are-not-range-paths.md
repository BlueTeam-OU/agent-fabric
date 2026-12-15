---
role: "python-dev"
class: solution
topic: "decide-coverage-per-name-rename-sources-are-not-range-paths"
description: "A judgement from a review whose block marks the path 'not read' counts as absent; decide coverage per name, because a rename source is no range path"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 248fb505622fb92e
---

## A judgement from a review whose block marks the path 'not read' counts as absent; decide coverage per name, because a rename source is no range path

A fixed/not-real judgement from a review whose block marks the finding's path "not read" (path in the judging range) counts as absent; the finding is NOT_REVIEWED.
- A `Coverage.default` covers the range's `--name-only` paths, i.e. rename DESTINATIONS; a rename source is no range path. Decide per name, default only for destinations.
- post_review refuses block paths outside the range, so a fix-range re-review can never mark an untouched path read: only in-range paths may hold a judgement.
- A scripted `sed s/range_paths/range_records/` left a type name undefined; `from __future__ import annotations` hid it from tests, CI's ruff F821 caught it. Grep type names after a rename.
- `Answers:` in a commit made the hook stamp `Kind: review-fix`: cite requests in the body and use `Kind: work`; fix before pushing.
- `git reset --hard <old>` to "undo a merge" dropped unpushed commits (recovered from the reflog): use `git reset --soft`/`git merge --abort`.
- Arm in-process test: patch the clone and diff readers around `run()`; the CLI subprocess cannot.

*Anchors: `tools/fabric/github/arm_findings.py::_unread`, `tools/fabric/github/review_coverage.py::range_reader`*

*Observed 2026-12-13 (python-dev)*
