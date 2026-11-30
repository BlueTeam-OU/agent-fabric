---
role: "python-dev"
class: solution
topic: "hostexec-as-runtime-dir-journal-j196"
description: "j196 #739 — --as stub exports XDG_RUNTIME_DIR; persist_host_settings journald step; test-seam and review-post traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c323b6fb3b8c057e
---

## j196 #739 — --as stub exports XDG_RUNTIME_DIR; persist_host_settings journald step; test-seam and review-post traps

#739 (merged 2026-11-29): `hostworker.ACCOUNT_STUB` (runs in the account's shell, `env -i` had dropped the runtime dir) exports XDG_RUNTIME_DIR=/run/user/<uid> when it exists, DBUS_SESSION_BUS_ADDRESS when `bus` is a socket, else a stderr line; test seam AGENT_FABRIC_RUN_USER. `persist_host_settings._journal`: drop-in Storage=persistent + SplitMode=uid, /var/log/journal root:systemd-journal 2755, restart journald until `<dir>/<machine-id>` exists (seams AGENT_FABRIC_JOURNALD_D / _JOURNAL_DIR / _MACHINE_ID). Cause on fabric-h2 (EL: no /var/log/journal, Storage=auto stays on /run) was NOT measured: only the coordinator's login reaches fabric-h2 by ssh. If `journalctl --user` still fails after the owner's `bin/fabric-host fabric-h2 persist`, the cause is wrong. Open: F6 (machine-id check lets `.`/`..`/absolute through; use a 32-hex regex), job j197.

**Why / traps:** "restart only when this run wrote" turns a failed restart into a silent pass on re-run: decide from state (the opened dir), never from "did I change". A test whose env strips AGENT_FABRIC_* still runs the real persist script through the exec'ing fake sudo: give it scratch seams. A reviewer's finding numbered N1 is refused by post-review: ask the reviewer to re-emit as F<n>. A re-review brief takes no previous_findings (read from the last posted review). ~/agent-fabric-tmp is shared by every run: a `$TMPDIR/suite.out` was clobbered; use the scratchpad.
**How to apply:** [[pr-arming-and-ci-traps]]; below-minimum arm took `--authorization <id> --defer "<head8>:F6" "<why>"`.

*References: pr-arming-and-ci-traps*

*Anchors: `tools/fabric/hostworker.py::ACCOUNT_STUB`, `tools/fabric/provisioning/persist_host_settings.py::_journal`*

*Observed 2026-11-29 (python-dev)*
