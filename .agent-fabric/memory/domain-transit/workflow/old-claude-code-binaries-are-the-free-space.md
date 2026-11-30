---
role: "domain-transit"
class: workflow
topic: "old-claude-code-binaries-are-the-free-space"
description: "in a disk-hygiene round on an account with no build trees, the old Claude Code binaries kept after an update are what frees space; check no process runs one before removing it"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "domain-transit"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d41a7e76727210cb
---

## in a disk-hygiene round on an account with no build trees, the old Claude Code binaries kept after an update are what frees space; check no process runs one before removing it

The harness's updater keeps each superseded Claude Code release as a binary of about 300 MB
in the account's own Claude versions directory, next to the current one. It does not delete
it. On an account with no build trees, where `fabric-jobs tidy` and `fabric-branches --sweep`
free nothing, that old binary is most of what the round can free. In the 2026-11-23 round
after the host crash (REQUEST 01a209cc-2c8c-7fb1-b8c4-22c899fd3ecc, job j30), removing one
version freed 294 MB, and the home went from 2.7G to 2.4G.

**Why:** the rest is fabric-installed tooling (the bin links, agent-fabric-tools, the pnpm
store), which is not the account's to remove, plus small caches that a job still uses.
**How to apply:** list the versions directory, read the current version from the `claude`
link, and check `/proc/<pid>/exe` for every process of the login. Remove only a version that
no running process uses. Measure `du -sh` of the home before and after, and report both.

*Anchors: `tools/fabric/jobsparts/tidy.py::def tidy_tree`*

*Observed 2026-11-23 (domain-transit)*
