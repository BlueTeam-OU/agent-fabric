---
role: "fabric-coordinator"
class: workflow
topic: "git-add-symlink-stages-nothing"
description: "since the operator split, policies/<file> and projects/<file> are symlinks into operator/; git add on the link path stages nothing when the target changed"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 75ce08f84ebf7d7e
---

## since the operator split, policies/<file> and projects/<file> are symlinks into operator/; git add on the link path stages nothing when the target changed

In agent-fabric since ADR-045's operator split, many engine paths are symlinks into `operator/`, among them `policies/auto-mode.json` → `../operator/policies/auto-mode.json` and `projects/registry.json`. An edit through the link changes the target. `git add policies/auto-mode.json` then stages only the unchanged link and reports no error.

On 2026-12-09 (j167) the gzapi.legal import commit 99691eb0d left out its auto-mode change. `fabric-jobs switch` caught it as an uncommitted `M operator/policies/auto-mode.json`, and it was fixed in b54e18a0d.

**How to apply:** stage by the `operator/...` path that `git status` prints, or use `git add -A <dir>`. Before pushing, read `git show --stat HEAD` against the files you meant to change.

*Anchors: `blueteam-fabric:policies/auto-mode.json::Repository visibility`*

*Observed 2026-12-09 (fabric-coordinator)*
