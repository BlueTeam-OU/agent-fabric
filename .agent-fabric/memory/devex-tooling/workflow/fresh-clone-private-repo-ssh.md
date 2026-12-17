---
role: "devex-tooling"
class: workflow
topic: "fresh-clone-private-repo-ssh"
description: "A fresh check clone of gzapp over https fails (no credential helper); clone the ssh URL an existing worktree's origin names"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3cdc4e5e26590ac9
---

## A fresh check clone of gzapp over https fails (no credential helper); clone the ssh URL an existing worktree's origin names

A `git clone https://github.com/gzapi-org/gzapp` from this login fails with
"could not read Username" (private repo, no https credential). Public
BlueTeam-OU/InterWeave clones over https fine. For a fresh default-branch
check (e.g. `fabric_settings.py --project <clone> --check`, j404 2026-12-10),
take the URL from an existing clone: `git -C <gzapp worktree> remote get-url origin`
(git@github.com:gzapi-org/gzapp.git), `--depth 1` into the scratchpad, remove it after.

*Observed 2026-12-10 (devex-tooling)*
