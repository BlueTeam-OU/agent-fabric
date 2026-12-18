---
role: "python-dev"
class: workflow
topic: "job-copy-guard-refuses-commit-with-home-substitution"
description: "The job-copy guard refuses a command that contains $HOME, $PWD or ~/ paths beside git commit or fabric-pr; run tests, rm and lint as separate calls, or use env -i PATH=$PATH."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e97adca64691a734
---

## The job-copy guard refuses a command that contains $HOME, $PWD or ~/ paths beside git commit or fabric-pr; run tests, rm and lint as separate calls, or use env -i PATH=$PATH.

A commit or push command with `$HOME`/`$PWD`-style substitutions, or `cd ~/projects/...` beside `fabric-pr`, is refused. Keep the commit call bare; do tests, lint, rm and `git pull --ff-only` in earlier separate calls. `env -i PATH=$PATH git ...` also works.

*Observed 2026-12-13 (python-dev)*
