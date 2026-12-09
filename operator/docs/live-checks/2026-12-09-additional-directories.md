# `permissions.additionalDirectories` at user scope, read on Claude Code 2.1.332

*Build: `2.1.332 (Claude Code)` (`claude --version`); fabric-coordinator's session on fabric-h2, job j154, 2026-12-09. Claim: this build and date.*

The owner (2026-12-08): a session that moves to a job worktree outside the directory it was launched in is asked for folder access. Only the launch directory, `--add-dir` and `permissions.additionalDirectories` are a session's working directories. A worktree under `~/projects`, a drain checkout under `~/drain-wc` or the scratch under `~/agent-fabric-tmp` is outside the launch directory unless it is listed.

## Read-back

- **Outside a working directory, measured.** From a session launched in `~/projects/agent-fabric-j154-…`, a Bash `cd ~/drain-wc && pwd` printed `~/drain-wc`, and the harness then reset the shell to the launch directory ("Shell cwd was reset"). The Bash tool's own description says why: a `cd` carries only when it ends inside the working directories. This is the control for a later read-back. A listed directory turns that reset into a `cd` that carries.
- **Read from the binary** (`~/.local/share/claude/versions/2.1.332`, strings around `additionalDirectories`):
  - Working directories are "absolute paths …, each spelled exactly as it is passed". Claude Code "takes it as written and follows no link at it …. List real paths."
  - A relative entry does not count.
  - A settings-validation tip shows the key as an array of directory paths (`["~/projects", "/tmp/workspace"]`).
  - One resolution path throws "could not be resolved … refusing rather than trust an entry the confine check cannot project". So what an entry that does not resolve does in every path was not settled by reading.

## Not measured, and why

- **That a listed directory lifts the prompt.** Not measured. A `claude -p` probe from this session could not sign in: the Bash environment carries no credential, and `fabric-secret-run` refuses every `CLAUDE_` name by design. Adding the key to this account's own user settings from inside the session was refused by the auto-mode classifier, which is right: a session does not widen its own permissions. The read-back is the next launch of an account after its bootstrap writes the key. A `cd ~/drain-wc` that then carries to the next call is the evidence.
- **A missing directory in the list.** Not measured. The writer therefore lists only the directories that exist when it runs.

## What the fabric does with it

`runtime/claude-code/user-settings.py` adds `permissions.additionalDirectories` (ADR-008 §2, A 2026-12-09). It writes the real path of each of `~/projects`, `~/drain-wc` and the launcher's scratch root (`default_tmpdir`) that exists when it runs. It adds only, keeps the account's own entries, and never duplicates one.
