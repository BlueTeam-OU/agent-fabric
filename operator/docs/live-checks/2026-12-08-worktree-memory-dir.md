# A worktree session's memory directory, read on Claude Code 2.1.332

*Build: `2.1.332 (Claude Code)` (`claude --version`); session launched by the fabric in a git worktree of agent-fabric (job j216, 2026-12-08). Claim: this build and date.*

The 2026-11-21 check (build 2.1.322, "Left out") recorded that a worktree session receives its main checkout's memory directory. The 2026-12-07 check (2.1.332) did not restate it, so it was measured here.

## Read-back

- The session's working copy is `~/projects/agent-fabric-j1027-worktree-memory-slug`, a worktree (its `.git` is a file, `gitdir: …/agent-fabric/.git/worktrees/…`).
- The `MEMORY.md` path in the session's prompt and the memory directory it names is `~/.claude/projects/-home-python-dev-02-projects-agent-fabric/memory/` — the main checkout's slug.
- The same session's transcript is under the worktree's own slug, `~/.claude/projects/-home-python-dev-02-projects-agent-fabric-j1027-worktree-memory-slug/<session>.jsonl`, and that directory holds no `memory/`: only the transcript follows the launch directory, the memory follows the main checkout.
- Control: of 76 directories under `~/.claude/projects/` only 2 hold a `memory/`; the worktree slugs listed there (j1027, j1086, …) hold none. A plain checkout's session gets its own slug (the earlier rule, `memory_slug`).

## What the fabric does with it

`layout.main_checkout` resolves a worktree to its main checkout's toplevel by reading `.git` → `commondir` (no `git` subprocess); `layout.default_memory_dir` slugs that. `fabric-status`, the drain's count and the `{memory_dir}` fill all use it.

## Not measured

How the harness resolves it (git call or file read), and the cases the fabric leaves as the directory itself: a submodule, a bare main repository.
