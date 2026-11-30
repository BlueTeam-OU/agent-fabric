---
role: "python-dev"
class: workflow
topic: "j271-post-crash-consistency-check"
description: "post-freeze/reboot repo check procedure and result; shared stores, empty-clone fsck notice, stale gpg lock broadcast"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - cea9bec16049107b
---

## post-freeze/reboot repo check procedure and result; shared stores, empty-clone fsck notice, stale gpg lock broadcast

After the 2026-11-23 host crash, j271 checked each object store once (`git rev-parse --git-common-dir`): agent-fabric (4 worktrees share it) and blueteam-fabric. Both fsck clean, no locks, no interrupted ops, branches match origin; reply 01a20a1b.

- An empty clone (main unborn) fsck prints only `notice: No default references`, exit 0: clean, not a finding.
- A branch with no upstream is checked by comparing `git rev-parse` with `origin/<branch>`, not by `%(upstream:track)` (blank for both up-to-date and untracked).
- Stale gpg lock after reboot: see [[stale-keyboxd-lock-after-reboot]]; the coordinator's broadcast 01a20a22 gives the same steps (check pid owner and start time against `uptime -s`, `gpgconf --kill all`, remove only the locks naming that pid).

**Why:** the request asked for findings reported before fixes beyond fsck/locks/worktree prune.
**How to apply:** rerun this list after any freeze; nothing needs changing when all seven items read clean.

*References: stale-keyboxd-lock-after-reboot*

*Observed 2026-11-23 (python-dev)*
