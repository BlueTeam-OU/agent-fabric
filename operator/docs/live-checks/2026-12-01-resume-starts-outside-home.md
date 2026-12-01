# 2026-12-01 — a restarted account resumes in ~/projects, not home, after #738 and #746

**Decides:** the account that stopped on the workspace-trust prompt in
its home directory this morning (rust-services-dev-02, j1201) now comes
back in `~/projects` and reaches its first turn. #746's resume path is
confirmed live on one account. #738's fresh start past a removed
worktree is not exercised here: it rests on `tests/test_fabric_resume.py`.

**Who, from where:** fabric-coordinator (`user` on develop-qzapp). Main
was 6f4149464, which holds #738 (python-dev-01's j281) and #746
(python-dev-04's j173). It was distributed with `fabric-ctl all upgrade
fabric`: 27 accounts `upgraded`, 4 `current` at 6f4149464;
fabric-probe-h2 gave no answer and is not covered.

## The run

1. `fabric-ctl rust-services-dev-02 harness-restart --json`, which
   acts only while every session of the account is idle:
   `{"state":"restarted","detail":"new server (MainPID 3001681);
   session running since 2026-12-01T15:33:07.030Z"}`.
2. A `QUESTION` to the restarted session (01a2323d). The first send,
   about a minute after the restart, was held: "has no session
   running". The second went through, and the session answered at
   15:34:10Z (REPLY 01a2323d-b4dd):
   - `pwd -P` in a Bash call: `/home/rust-services-dev-02/projects`;
     the harness's environment block names the same directory.
   - No workspace-trust prompt in its context. A prompt answered in
     the terminal would not reach it, so this alone is no proof; that
     it reached a turn and answered is the evidence it was not held.
   - The launcher's `launch:` line is not in its context.

## Not measured

- Where the process runs, read from outside: reading the account's
  `/proc/<pid>/cwd` needs sudo, which auto mode refused.
- A fresh start with a binding that names a removed worktree (#738's
  case): no account was in that state to restart.
- fabric-probe-h2, which did not answer either upgrade.
