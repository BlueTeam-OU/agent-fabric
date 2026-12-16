---
role: "python-dev"
class: workflow
topic: "agent-prompt-does-not-expand-shell"
description: "Agent tool prompt is literal text - \"$(cat brief.txt)\" dispatches the string itself; paste the brief; also never Answers: a REQUEST (counts as fix, 0 work)"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 05cdd4cd7b210769
---

## Agent tool prompt is literal text - "$(cat brief.txt)" dispatches the string itself; paste the brief; also never Answers: a REQUEST (counts as fix, 0 work)

A review dispatch whose `prompt` was `$(cat brief.txt)` ran on the literal string (j317, #864): stop it with TaskStop and paste the rendered brief into the prompt. Re-review: `fabric-review save PR 1 < report`, then `fabric-review next REQ.json --pr N --head SHA`; the request needs `repository` as a local path, and `range` / `card_base` as commit ids, not `origin/main`.

**Why:** the first review dispatch was wasted. Separately, a commit trailer `Answers: REQUEST <id>` stamps the commit review-fix, so a one-commit PR counted 0 work and needed the coordinator's AUTHORIZES to arm under 8.

**How to apply:** cite the request in the PR body, never as an `Answers:` trailer; new work is `Kind: work`. An unreviewed-P3 arm needs `--defer "<head8>:F<n>" "<why>"`.

*Observed 2026-12-11 (python-dev)*
