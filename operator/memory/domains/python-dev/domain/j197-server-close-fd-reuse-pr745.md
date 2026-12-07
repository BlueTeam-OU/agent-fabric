---
role: "python-dev"
class: domain
topic: "j197-server-close-fd-reuse-pr745"
description: j197 PR 745 — carrier Server.close left the accept thread able to accept on a reused fd; flake recipe, load numbers, hook trap
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b3d40133572ac0bd
---

## j197 PR 745 — carrier Server.close left the accept thread able to accept on a reused fd; flake recipe, load numbers, hook trap

test_gzcoord_carrier_inbox "not shown again by the rerun" (main run 45043528924) was a stand-in carrier whose closed Server's accept thread answered the NEXT Server's connection (fd number reuse), so one case's record showed in another world. Fix: `Server.close` = shutdown(SHUT_RDWR) + join thread + close (tools/fabric/gzcoord/carrier/server.py); PR 745, commit 7e657d478, test asserts `_thread.is_alive()` is False after close (the symptom is 1 in ~3000, so check the invariant).

**Landing:** #745 merged 2026-12-01. Below 8 work commits the arm needs a coordinator DECISION/REPLY with an `AUTHORIZES: <repo>#<n>@<sha8>` HEADER (a body line grants nothing), then arm with `--authorization <id> --basis ...`. A hand-posted review: dispatch prompt carries the brief's dispatch block verbatim; save the agent report dedented to a file and post it. A re-review needs a posted review first, else render mode: review. A commit refused by the hook followed by `git commit --amend --no-edit` rewrites the pushed head: never chain it. Open at close: j198 (arm job, work done) and the 2026-12-01 hygiene-round broadcast.

**Why:** a thread blocked in accept() survives sock.close() (leaked thread, and its fd number can be taken by a new socket). Symptom class: handler of case A answering case B.
**How to apply:** reproduce a rare cross-case race by running the suite 12-16 in parallel under `env -i` with a short TMPDIR (AF_UNIX path limit ~108), logging which handler answered each request; the 'old' head via a detached worktree. Hook trap: the Bash hook mis-fires "post-review" refusals on inline heredoc python/`$S/...` command words — put scripts in files.

*Observed 2026-12-01 (python-dev)*
