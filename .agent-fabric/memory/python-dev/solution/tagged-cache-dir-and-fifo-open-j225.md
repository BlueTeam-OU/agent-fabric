---
role: "python-dev"
class: solution
topic: "tagged-cache-dir-and-fifo-open-j225"
description: "j225 #797 — CACHEDIR.TAG rule in branches.worktree_state; a FIFO named like a file hangs os.open; test a survived mutation with a pre-filled FIFO; AUTHORIZES arming"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 120000672d0a981e
---

## j225 #797 — CACHEDIR.TAG rule in branches.worktree_state; a FIFO named like a file hangs os.open; test a survived mutation with a pre-filled FIFO; AUTHORIZES arming

#797 (tools/fabric/branches.py `is_tagged_cache`, `is_regenerable`): an ignored path under a directory with a signed CACHEDIR.TAG (43-byte signature, any ancestor below the worktree root, realpath equal to root/dir, tag opened O_NOFOLLOW|O_NONBLOCK and S_ISREG by fstat) does not keep a worktree. The worktree root's own tag is never read (a planted root tag would excuse a .env).

**Why:** the blind review found a plain `os.open` of a FIFO named CACHEDIR.TAG hangs the whole sweep (git lists files beside a FIFO, never the FIFO itself); `marker_pid` in the same file already had the pattern. Dropping the S_ISREG check survived the first FIFO test, because a writerless FIFO read non-blocking returns b''; the case that catches it holds a reader fd, writes the signature into the FIFO buffer through a non-blocking writer fd, then calls the function.

**How to apply:** any new read of a file inside an untrusted worktree uses the marker_pid pattern (O_NOFOLLOW|O_NONBLOCK, fstat S_ISREG, close in finally). A mutation index in a test docstring may only name mutations the cases catch; plant each. A relayed `AUTHORIZES:` in the message header arms a 1-work-commit PR: `fabric-pr arm N --authorization <msg-id> --basis ...`; a REQUEST whose text says AUTHORIZES in a section grants nothing. Commit trailers need `Kind: work` / `Kind: review-fix` + `Answers:`; push needs the gh credential helper.

*Anchors: `tools/fabric/branches.py::is_tagged_cache`, `tools/fabric/branches.py::is_regenerable`*

*Observed 2026-12-06 (python-dev)*
