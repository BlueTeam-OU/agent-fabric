---
role: "python-dev"
class: solution
topic: "a-tool-absent-test-puts-a-failing-tool-ahead-on-path"
description: "A 'tool absent' test puts a failing stub (exit 127) ahead of PATH and asserts which(tool) is the stub AND which(git) is found; never drop PATH dirs that hold the tool"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 65f24b5a5a5965a2
---

## A 'tool absent' test puts a failing stub (exit 127) ahead of PATH and asserts which(tool) is the stub AND which(git) is found; never drop PATH dirs that hold the tool

Adding an account tool (a musl tarball row: url + sha256 + member) taught:
- Test PATH for "tool absent": put a failing stub (exit 127) ahead of the rest, never drop PATH dirs that hold one (a distro copy shares /usr/bin with git: crash); assert which(tool) is the blocker AND which(git) is found.
- Any test naming AGENT_FABRIC_ROOT must call `own_instance_tree()` before definitions; platform-smoke went red on it, not locally.
- `fabric-tools --install X` reads the registry of AGENT_FABRIC_ROOT: export it to the branch to try a new row; `--install` takes no `--project`; a fake HOME has no working copy -> "skipped".
- Below-minimum arm: the coordinator's REPLY with the AUTHORIZES header per head; a new commit needs a new word.
- A reviewer's report text can be pulled from the subagent's `.output` JSONL (SubagentHandback tool_use input) and posted with the bare `fabric-pr post-review N < file`.

*Observed 2026-12-13 (python-dev)*
