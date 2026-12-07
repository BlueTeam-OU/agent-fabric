---
role: "python-dev"
class: solution
topic: "hermetic-host-facts-j219"
description: "j219 #785 — tests reading host facts (firewall-cmd in /usr/bin, nproc, prompt names); empty-dir PATH, J floor, review/post/arm traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 88807465ab9473bc
---

## j219 #785 — tests reading host facts (firewall-cmd in /usr/bin, nproc, prompt names); empty-dir PATH, J floor, review/post/arm traps

#785 made three suites host-independent: absent firewall-cmd = an empty directory as PATH (never `/usr/bin:/bin`); test_cpu_lease J = `max(1, nproc // 2)` like `CpuPolicy.jobs`, J>1-only checks are skipped with a printed line (no nproc injection exists; verify with `taskset -c 0,1`); moveto unknown-mode check asserts the tool names, not "fabric-" (a prompt carries the login/host).

**Why:** splitting a check at J=1 lost its `errs == ""` (F2) and left skip/check labels drifting (F1); each split needs the always-true conjuncts kept in the always-run part, plus a planted mutation at 2 cores.

**How to apply:** `fabric-pr post-review` refuses a report whose base is not an ancestor of the head — merge origin/main first, then render the brief. A coverage `default` status must be "read"/"not read" (the reviewer wrote another word; edited to "not read"), and a "not read" default blocks `fabric-review next` (render a full review instead). Any Bash call that mentions both fabric-pr and the word review in a commit message trips the post-review hook: keep them in separate calls. Arm needs `--defer "<head8>:F<n>" why` for each open P3 in the chain, even ones fixed in a later commit.

*Anchors: `tests/test_cpu_lease.py::max(1`, `tests/test_persist_host_settings.py::self.nofw`*

*Observed 2026-12-05 (python-dev)*
