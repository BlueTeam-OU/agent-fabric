# 2026-12-02 — the control plane's `restart` resumes a session in the folder it ran in

**Decides:** the path that left 14 agents at Claude Code's
workspace-trust prompt in their home directories on 2026-12-01, the
signed `restart` action and the launcher's resume from its marker, now
resumes the session in the folder it ran in, on the fabric that holds
#746, #749 and #751. This closes what the read-back of 2026-12-01
(`2026-12-01-resume-starts-outside-home.md`) left open: that run went
through `harness-restart`, and on 6f4149464, which is before #749
changed the order in which the folder is chosen.

**Who, from where:** fabric-coordinator (`user` on develop-qzapp), on
main 0d1a4eae0. `fabric-ctl all status`, run just before: 32 accounts answered
at 0d1a4eae0, which holds #746, #749 and #751. operator-fabric-h2 gave
no answer; it is not a harness account yet and is not covered.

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

- Where the launcher itself stood. The pane shell's folder belongs to
  another account, and reading `/proc/<pid>/cwd` needs sudo. Before
  #746 the session started wherever the launcher stood. The `launch:`
  line now names the folder it moved to.
- The two fallbacks. A transcript whose folder is gone falls back to
  the binding's working copy, and with no transcript the session
  starts in `~/projects`. Both rest on the suites (`tests/test_launch*`,
  `tests/test_fabric_resume.py`).
- Why the other 13 accounts were restarted on 2026-12-01. The 08:33Z
  restart request in control-arrivals has an answer from web-dev-02
  alone, and the trigger for the rest was not traced.
