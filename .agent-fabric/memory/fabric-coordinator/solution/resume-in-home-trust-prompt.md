---
role: "fabric-coordinator"
class: solution
topic: "resume-in-home-trust-prompt"
description: "A control-plane resume starts Claude Code in the launcher's own cwd; from a login shell that is $HOME and the session waits on the folder-trust prompt (14 agents, 2026-12-01). Fixed by #746/#749/#751; ADR-009 rule 4 A 2026-12-02; restart…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3ce737a5aa6ddb40
---

## A control-plane resume starts Claude Code in the launcher's own cwd; from a login shell that is $HOME and the session waits on the folder-trust prompt (14 agents, 2026-12-01). Fixed by #746/#749/#751; ADR-009 rule 4 A 2026-12-02; restart action read back 12-02

2026-12-01: 14 of 31 harness panes sat on Claude Code's "Is this a project you created or one you trust?"
for /home/<login>, after "launch: the session was restarted by the control plane; resuming it on the
current fabric." The owner answered them by hand and said: "this should not happen again".

**Cause, as read:**
- `launch.py restart()` re-execs `--resume <id>` and `--continue` in `logical_cwd()`, the folder the
  launcher itself stands in.
- Only the `fresh:<job>` branch chdirs, to the job's worktree or working copy.
- A launcher run from a login shell (`sudo -i`) therefore resumes in $HOME.

**What I didn't find:** the 08:33Z restart request in control-arrivals has an answer from web-dev-02
alone, so the trigger for the other 13 was not traced.

**Fix:** python-dev-04's #746 and #749 and python-dev-01's #751, all merged 2026-12-01. `launch_folder`
(tools/fabric/launcher/session.py) tries the transcript's latest cwd, then the binding's working_copy, then
~/projects, and nothing starts in $HOME. The rule is ADR-009 §5 rule 4 (A 2026-12-02, j1194). Read back on
2026-12-02 with the signed `restart` action, on main 0d1a4eae0 (language-culture-en resumed in its worktree):
operator/docs/live-checks/2026-12-02-restart-action-resumes-where-it-ran.md. Still not traced: why 13 other
accounts restarted at 08:33Z on 12-01.

**How to apply:** after a restart, read the pane with `agent-fabric-fleetdeck pane read <id> --source recent`
right away: the `launch: resuming in <folder> (<why>)` line is there only until Claude Code redraws the
screen. A trust prompt on any pane now is a regression, so check its `launch:` line first. Related: [[cloudflare-403-is-not-sign-in]].

*References: cloudflare-403-is-not-sign-in*

*Anchors: `tools/fabric/launch.py::def restart`, `tools/fabric/launcher/base.py::def logical_cwd`*

*Observed 2026-12-01 (fabric-coordinator)*
