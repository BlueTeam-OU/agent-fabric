---
role: "python-dev"
class: workflow
topic: "j323-state-root-pin-merged-891"
description: "j323 #891 merged — runner pins XDG_STATE_HOME + AGENT_FABRIC_STATE_DIR; what the pin broke, why my \"only one failure\" was wrong, brief-paste slips"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2ca5eb5d1a2c37e0
---

## j323 #891 merged — runner pins XDG_STATE_HOME + AGENT_FABRIC_STATE_DIR; what the pin broke, why my "only one failure" was wrong, brief-paste slips

j323 (#891, merged 2026-12-13): tests/run.py pins XDG_STATE_HOME=<scratch>/state-root and AGENT_FABRIC_STATE_DIR=<scratch>/state-root/agent-fabric (state_root() takes the second as given and appends agent-fabric to the first: two different roots if both are set to one value, review F2). run.py is outside python-dev's entry: the coordinator applied my diff as a commit on my branch (REQUEST, then it answers with the commit id).

**Why:** a suite that strips AGENT_FABRIC_* and keeps XDG_STATE_HOME/HOME wrote the account's arming-cache and gh-ledger. Pinning the root exposes every suite that assumed HOME/.local/state or read os.environ for a fixture laid out under HOME (test_new_agent_cli, test_control_ops_machine — CI shard 3 caught the second).

**How to apply:**
- Reading a full-suite log: grep `^FAILED (`, `^FAIL:`, `^ERROR:` and `^  FAIL ` — unittest suites print `FAIL:` with no two-space indent. I reported "only the bash-guard case fails" three times while test_control_ops_machine failed; the runner's "N suite(s) FAILED" count did not show both. Check every `== tests/` block.
- test_review_bash_guard_cli's CPU-budget case fails alone on main on a loaded host (rust builds hold the cpu slots): not a regression of mine.
- A test watching "the account's root" must not watch the runner's pinned root (shared with concurrent suites): exclude an XDG root under TMPDIR, look for rows only this script writes (the ledger writes digit runs as N: `statuses/abcdefNabcdefNabcdefN`), and give the positive control the same needle.
- Pasting a 20-30 KB rendered review brief into the dispatch prompt: I slipped on context lines of the embedded diff twice; the reviewer reads the head, so no effect, but say so. Keep the rendered file and offer to redispatch.
- Arm below 8: the coordinator's DECISION carries AUTHORIZES: owner/repo#N@<head>; `fabric-pr arm N --basis ... --authorization <message id>` merged it at once.
- Shell cwd drifts to the scratch dir between calls and the job hook then refuses git in the worktree: a lone `cd <worktree>` call first.

*Anchors: `tests/run.py::state_root_for`, `tests/test_arm_cli.py::real_state_roots`*

*Observed 2026-12-13 (python-dev)*
