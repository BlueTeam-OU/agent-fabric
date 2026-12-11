# Why memories landed under a worktree's own slug, read on Claude Code 2.1.322 and 2.1.332

*Builds: `2.1.322` and `2.1.332 (Claude Code)`, from the `version` field of each transcript; read from the transcripts of `operator-fabric-h2` on fabric-h2 (job j184, 2026-12-11). Claim: these builds and these sessions.*

Job j184 assumed that Claude Code gives a session in a `fabric-jobs switch` worktree under `~/drain-wc/…` a memory directory named after the worktree. The 2026-12-08 check found the opposite for a worktree under `~/projects/`. This check settles which is true.

## Read-back

- Under `~/.claude/projects/`, 11 worktree slugs hold a `memory/` directory: j3, j5, j20, j43 and j44 under `projects/` (2026-12-04/05, 2.1.322), and j128, j129, j132, j133, j136 and j138 under `drain-wc/2026-12-07/` (2026-12-07 to 12-10, 2.1.332). Between them they held 13 memory files.
- Every one of those sessions' harness `# Memory` section names the **main checkout's** directory. For example, j136 was told `-home-…-drain-wc-2026-12-07-gzapp/memory/`. No session was told a worktree slug.
- **What first put the worktree path in front of each session:**
  - **j3, j5, j20 and j128:** a `fabric-status` tool result, whose `memory` line named the worktree slug. That was `layout.default_memory_dir` before 61ff12b64 (2026-12-08), which slugged the worktree itself.
  - **j129 and j136:** the session's own `Write` call.
  - **j138:** the session's own `cat`.
  - In j129, j136 and j138 the path was derived from the session's cwd or scratchpad slug, after 61ff12b64 had reached this host.
- **Control:** `fabric-status` run today in `drain-wc/2026-12-07/interweave-j138-…` prints the main checkout's dir (`-drain-wc-2026-12-07-interweave/memory`). The worktree's `.git` → `commondir` layout under `drain-wc` matches the one under `projects/`.

## What it decides

- **The harness does not split memory between a worktree and its main checkout.** The 2026-12-08 rule stands, and `layout.main_checkout` stays.
- **A file written under a worktree's slug is a session's mistake.** The drain does not read it, and when this was measured the `fabric-jobs switch` memory check did not either, so `--no-memory` lifted the switch refusal while the file sat there. Fixed by #864 (1025b4a, python-dev-01, REQUEST 01a26231): switch now refuses, naming the stray files and where they belong, and `--no-memory` does not lift it. The fix is that refusal, not a second directory for the drain to read.
- **The 13 stranded files were dealt with by hand on 2026-12-11.** Nine moved to their main checkout's directory, with their index lines. Four stayed where they were:
  - one duplicated a memory already in the main directory;
  - one concerned the probe login retired on 12-05;
  - one was a 2026-12-04 drift thread, since closed;
  - one described this defect and is superseded.

## Not measured

How the harness resolves the main checkout. A worktree whose main checkout is bare, or a submodule.
