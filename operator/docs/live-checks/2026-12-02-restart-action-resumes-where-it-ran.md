# 2026-12-02 — the control plane's `restart` resumes a session in the folder it ran in

**Decides:** a session stopped by the signed `restart` action, then
resumed by its launcher from the restart marker, comes back in the
folder its transcript names, with no workspace-trust prompt. That is
#746's launcher path (`settle_start_folder`, `launch_folder`). On
2026-12-01, 14 sessions came back from a restart at the trust prompt
for their home directories. One of them, web-dev-02, had answered a
control-plane `restart` request, so this is that account's path; what
restarted the other 13 was not traced. The read-back of 2026-12-01
(`2026-12-01-resume-starts-outside-home.md`) went through
`harness-restart`, which resumes through `fabric-resume`. This run
reads back the `restart` action. The launcher's folder choice has not
changed between the two runs' trees (6f4149464 and 0d1a4eae0) beyond
its docstring. #749 changed `fabric-resume`, which this run does not
take, so it is not read back here.

**Who, from where:** fabric-coordinator (`user` on develop-qzapp), on
main 0d1a4eae0. `fabric-ctl all status`, run just before: 32 accounts
answered at 0d1a4eae0. operator-fabric-h2 gave no answer; it is not a
harness account yet and is not covered.

## The run

1. Control, before: `fabric-ctl all state` showed language-culture-en
   `idle` with one session. Its harness pane (`agent-fabric-fleetdeck
   pane read`) showed the session at its prompt, its status line naming
   the folder `interweave-j486-j347-j470-folded-in-other-words`, and no
   job queued.
2. `fabric-ctl language-culture-en restart` at 2026-12-02T03:46:55Z:
   `restarted`.
3. The pane, read at 03:47Z, showed the launcher's lines:

   ```text
   launch: the session was restarted by the control plane; resuming it on the current fabric.
   launch: resuming in /home/language-culture-en/projects/interweave-j486-j347-j470-folded-in-other-words (the folder session 85f42c84-6a99-47d9-aa78-2220a857a30a ran in).
   ```

   The launcher took the folder from the session's transcript, the
   first source in `launch_folder` (`tools/fabric/launcher/session.py`).
4. At 03:47:13Z the pane showed Claude Code's input prompt with auto
   mode on and the same folder in the status line. It showed no trust
   dialog. `fabric-ctl language-culture-en state` read `working` at
   03:47Z and `idle` at 03:50:37Z, so the session reached its turn and
   ended it.

## Not measured

- Where the launcher itself stood. The pane shell belongs to another
  account, and reading `/proc/<pid>/cwd` needs sudo. The `launch:`
  line names the folder the session starts in, whether or not the
  launcher had to move there, so this run does not show a move.
- The fallbacks. When the transcript's folder is gone or not this
  account's, or no transcript names one and the launcher stands in
  `$HOME`, the session starts in the binding's working copy, else
  `~/projects`. With no transcript, from any other folder, it stays
  where it was launched. These rest on `tests/test_launch.py` and
  `tests/test_launch_cli.py` group 6.
- `fabric-resume`'s reading of the transcript, which #749 changed.
- Why 13 of the 14 accounts on 2026-12-01 were restarted. Only
  web-dev-02 answered the 08:33Z restart request in control-arrivals.
