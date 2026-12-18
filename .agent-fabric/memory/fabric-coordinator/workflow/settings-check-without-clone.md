---
role: "fabric-coordinator"
class: workflow
topic: "settings-check-without-clone"
description: "Verify a managed project's .claude/settings.json against the fabric template without cloning it"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b45c61463a113feb
---

## Verify a managed project's .claude/settings.json against the fabric template without cloning it

`tools/fabric/fabric_settings.py --project DIR --check` reads only `DIR/.claude/settings.json`, but it
refuses a DIR without `.git`. To check a project's default branch with no clone, `git init` an empty
scratch dir, fetch the file with `gh api -H 'Accept: application/vnd.github.raw'
repos/<owner>/<repo>/contents/.claude/settings.json?ref=<branch>`, then run the check. Control: replace
`AGENT_FABRIC_ROOT` in one copy with something else and expect rc=1. Used 2026-12-11 for j165: six
projects clean (gzapp, InterWeave, gzapi.ge, gzapi.brand, blueteam.ee, blueteam.brand).

The 12-07 clones under ~/drain-wc still hold the old `../agent-fabric` hooks (pre-resync snapshots).
With the drain-wc symlink gone, a session started in one of them gets broken hooks: pull the clone
first ([[stale-project-hooks-sibling-path]]).

Jobs added from a cwd behind a symlink record the link path as their working copy: removing
~/drain-wc/2026-12-07/agent-fabric left 12 queued jobs (j163-j197) with no checkout, and switch refused.
Before removing a link, list open jobs whose `working_copy` is under it and repoint them with
`fabric-jobs project <id> <project> --working-copy <target>`.

*References: stale-project-hooks-sibling-path*

*Anchors: `tools/fabric/fabric_settings.py::not an existing git working copy`, `tools/fabric/fabric_settings.py::PROJECT_ROOT_REF`*

*Observed 2026-12-10 (fabric-coordinator)*
