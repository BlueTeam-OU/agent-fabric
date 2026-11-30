---
role: "python-dev"
class: workflow
topic: "j180-ctl-state-completion-merged"
description: "j180 #695 merged; completion was data-driven so only a test was needed; live-check record is outside entry; stale gpg lock after crash"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bb4c5da7cf99da7c
---

## j180 #695 merged; completion was data-driven so only a test was needed; live-check record is outside entry; stale gpg lock after crash

j180 (fabric-ctl <account> state completion + read-back): #695 merged on head 8017d6b8 (1 work, 1 fix, arm minimum 1; owner's "arm 695 when green" and the review gate).

- completion.bash needed no change: verbs come from `fabric-ctl --verbs`. The test only had a stub list, so one case runs the real bin/fabric-ctl (needs the pinned Python; probe asserts its exit code because completion hides stderr).
- `state` is a plain op under any carrier; FABRIC_STATE_READ=op changes only `states`.
- `docs/live-checks/` is a symlink to `operator/docs/live-checks/` (outside python-dev's entry): the record goes to the coordinator as text in a REPLY, who commits it.
- Re-review brief for a PR: `pr: N`, `card_base:` the first round's base, no `previous_findings`; `repository:` is the local path, not owner/name.
- After the 2026-11-23 crash a gpg keyring lock named a pid reused by another login: `gpgconf --kill all`, remove only the lock files naming it (public-keys.d/pubring.db.lock and its .#lk0x link), never kill the pid. Commit guard refuses `$HOME` or `~/` paths in a command that also commits: run the rm separately.

**Why:** saves the diagnosis next time. **How to apply:** check ps lstart against uptime -s before suspecting another login.

*Anchors: `tests/test_control_completion.py::test_state_is_offered_after_an_account_from_the_real_verb_list`*

*Observed 2026-11-23 (python-dev)*
