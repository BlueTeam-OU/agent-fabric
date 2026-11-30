---
role: "python-dev"
class: workflow
topic: "post-review-cut-list-ancestry-j185"
description: "j185 #698 — post-review decides a sha beyond GitHub's 250-commit cut by two compares; arm on a boundary PR, auto-merge refused on a clean PR"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d0bfeb4f99ed16ca
---

## j185 #698 — post-review decides a sha beyond GitHub's 250-commit cut by two compares; arm on a boundary PR, auto-merge refused on a clean PR

#698: `pr_commit_refusal(repo, pr, sha, head, base_branch)` on a cut list asks `compare sha...head` (ahead/identical) and `compare base...sha` (ahead_by > 0), `?per_page=1`; any failure refuses. The CLI suite's fake gh keys the two compares by the sha before/after the dots and must leave `base_refusal`'s `--jq .merge_base_commit.sha` read on the mergebase file (marker.head == the reviewed sha collides otherwise).
**Why:** a one-P3 review round came from a call-site change only unit-tested; a swapped-argument mutation is the oracle.
**How to apply:** post_review.py is a security boundary: 1 work commit arms only with the coordinator's DECISION carrying `AUTHORIZES: repo#n@head` (`--authorization <id>`). When the PR is already CLEAN, `gh pr merge --auto` fails ("clean status") after `fabric/armed` is posted; a plain `gh pr merge N --merge` finishes it. `fabric-review next` needs `fabric-review save N 1 < report` first and prints the brief on stdout. Push needs `git -c credential.helper='!gh auth git-credential'`.

*Anchors: `tools/fabric/github/post_review.py::_beyond_cut_refusal`*

*Observed 2026-11-24 (python-dev)*
