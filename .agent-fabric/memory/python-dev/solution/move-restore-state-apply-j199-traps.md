---
role: "python-dev"
class: solution
topic: "move-restore-state-apply-j199-traps"
description: "j199 #822 (move step 5b, state apply): AUTHORIZES must be a header, a CI-build-dependent sqlite test, target-written files vs \"newer\", ruff unused import"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 350c8eaa5d2763c3
---

## j199 #822 (move step 5b, state apply): AUTHORIZES must be a header, a CI-build-dependent sqlite test, target-written files vs "newer", ruff unused import

The move restores working state with `fabric-secrets state apply --rev <probe store head> --except state/jobs.json` on the target after the jobs; `state count` on both hosts is the read-back (tools/fabric/secretstore/statecopy.py `state_apply`, provisioning/move.py `restore_state`).

- **A target-created file reads as "newer than the backup".** `finish --moved` binds the role, so `role-history.jsonl` exists on the target with a later mtime than the backup commit: kept-whole would drop the source's history while the count read-back said "equal". Fixed by merging append-only members (backup lines, then the target's) and printing the kept total beside the read-back. Other target-created files (journal, outbox) are unverified without a real target.
- **Arm word needs the AUTHORIZES header.** The coordinator's REQUEST and a REPLY with the line in the body were both refused by `fabric-pr arm --authorization`; only a REPLY made with `gzcoord-compose REPLY --authorizes <repo>#<n>@<sha8>` works. Ask for the header form at once.
- **A test on an open sqlite journal passes locally and fails on CI**: whether the live file's bytes equal the backup copy depends on the build, so the "laid vs present" outcome flips. Cover the guard with a planted plain file instead.
- **`ruff` is absent here**: an unused import in a test (`sc_core`) failed `static` and every platform-smoke shard. Check imports with an `ast` scan before pushing.
- **Re-review request**: `fabric-review next` needs `fabric-review save` of the previous round first, and the request's `range` set to the original ranged commit ids (not `HEAD`), with `--head <new id>`.
- **Mutations that crash** (rc 1, zero FAIL lines) still kill the guard; read the rc.

*Anchors: `tools/fabric/secretstore/statecopy.py::APPEND_ONLY`, `tools/fabric/provisioning/move.py::restore_state`*

*Observed 2026-12-08 (python-dev)*
