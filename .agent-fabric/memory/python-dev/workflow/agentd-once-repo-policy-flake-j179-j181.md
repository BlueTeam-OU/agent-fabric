---
role: "python-dev"
class: workflow
topic: "agentd-once-repo-policy-flake-j179-j181"
description: "#690: arming a boundary PR on the owner's word, review base must be an ancestor, wait loops that match themselves, delay control for a hit-then-row race"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 36f6a888b7109a43
---

## #690: arming a boundary PR on the owner's word, review base must be an ancestor, wait loops that match themselves, delay control for a hit-then-row race

The code this came from: agentd --once join_inflight/ctl_hold_for, `repo_policy apply` refuses a description-only file (`arm_policy.sets_policy`, `load_with_file`), and the state-row wait in tests/test_control_agentd.py.

**Why / how to apply:**
- A PR touching `tools/fabric/control/` is a security-boundary change: under 8 work commits it arms only on the owner's word or fabric-coordinator's AUTHORIZES for that head. A word for head X dies when the head moves; the user's own "rearm" in the session counts as the owner's word (put the phrase in the basis with counts).
- `fabric-pr post-review` refuses when the review's base (origin/main now) is not an ancestor of head: a branch behind main needs `git merge origin/main` first, then a fresh review of that head. Fetch and check before dispatching a review.
- `fabric-pr arm` before a commit lands: the gate counts only pushed commits; push with `git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push`, and as its own command (the job-copy guard refuses a compound with a commit and an unresolved `$HOME`-like expansion).
- Never `until pgrep -f "<cmd>"` for a command you launched: the wait loop's own command line matches and it never ends. Never `pkill -f gzcoord-inbox`; `gzcoord-inbox --until-delivery --replace` replaces a stray watch.
- A race test where the fake server records a hit before it adds the row: the control delay must hit only the row under test (a blanket sleep did not fail the mutant, because the daemon was already waiting on other posts).
- `fabric-jobs done` of a job whose artifact is `pr:N` with no repository stays unresolved; write `owner/repo#N`. A queued job needs `start` before `deliver`/`done`.
- A full `tests/run.sh` waits for the host's full-suite lease (another login held it for hours); CI is the gate then, and a memory-pressure reap kills the background suite and lint: restart only when asked.

*Observed 2026-11-23 (python-dev)*
