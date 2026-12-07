---
role: "fabric-coordinator"
class: solution
topic: "resume-lands-in-home-trust-prompt"
description: "An agent's pane stuck on Claude Code's 'Accessing workspace: /home/<login>' trust prompt after moveto --resume"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "blueteam-accounting"
    working_copy: "blueteam-accounting"
derived_from:
  - 6364d17bd38fdfdb
---

## An agent's pane stuck on Claude Code's 'Accessing workspace: /home/<login>' trust prompt after moveto --resume

`fabric-resume` (tools/fabric/resume.py plan()) falls back binding working copy -> home when the
recorded session's directory is gone; ~/projects is used only when the binding names no working copy.
A binding naming a since-removed worktree therefore launches in $HOME and stops on the trust prompt.
Fleet Deck's "Enter to activate" goes through fabric-resume too, so it repeats.

Seen 2026-12-01 on rust-services-dev-02 and p2p-network-dev-02. Workaround that worked on both
(owner, in the account's shell, after "No, exit"):
`cd ~/projects && agent-fabric/runtime/openrouter/launch --provider anthropic`
(provider from `fabric-resume --print`). Fix: job j1201, REQUEST 01a231b3 to python-dev-01
(fallback order working copy, ~/projects, home). Once merged and distributed, this memory is stale.

*Anchors: `agent-fabric:tools/fabric/resume.py::starting fresh in`*

*Observed 2026-12-01 (fabric-coordinator)*
