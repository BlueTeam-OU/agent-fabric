---
role: "python-dev"
class: solution
topic: "read-only-alarm-reads-process-table-not-sudo-under-nonewprivileges"
description: An alarm running from a systemd unit with NoNewPrivileges cannot use sudo; read the process table (pgrep via hostexec) instead of weakening the hardening flag, and ask the owning role before touching one.
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0c96c660e4937265
---

## An alarm running from a systemd unit with NoNewPrivileges cannot use sudo; read the process table (pgrep via hostexec) instead of weakening the hardening flag, and ask the owning role before touching one.

The deaf-alarm unit keeps `NoNewPrivileges=yes`, so a setuid `sudo systemctl` refuses under it (measured with `setpriv --no-new-privs sudo -n -l`). To tell whether an account's control agent runs, use `pgrep -u <login> -f tools/fabric/control/agentd.py` through hostexec: exit 0 running, 1 not running (after `cat /proc/mounts` shows no hidepid), else unknown. A read-only alarm needs no privilege.

**Rule:** never remove a hardening flag to make a read work (the auto-mode classifier refuses it); name the alternatives with the measurement and let the owning role decide.

**Alarm state shapes:** an unanswered-account record is `<state>/deaf-silent.json {account: {since, told}}`, bound `SILENT_AFTER_S` (30 min), one INFO per episode, key `silent:<account>`. The disk alarm's ledger key is `<host>|<disk_fs>`: old account-keyed `"low"` entries must stay beside the group entry until their account says not low (moving them re-sends when `disk_fs` appears mid-episode); drop a `<host>|` entry only when no row of the host is silent; drop old account-keyed pending files.

**Test/arm traps on a loaded host:** full `tests/run.sh` reds (`test_project_import` 300 s lint, `test_leak_check` cpu lease wait, `test_review_codex` deadline) pass alone; do not edit the worktree while the suite runs. A re-review via `fabric-review next` needs a prior review that read EVERY path; a round with `default: not read` (merge-of-main files) forces a full review against the merge-base. Open ADR-text P3s go through `fabric-pr arm --defer "<review-head8>:F<n>" "<why>"`.

*Anchors: `tools/fabric/control/deaf_alarm.py::AGENTD_PATTERN`, `tools/fabric/control/disk_alarm.py::held_before`*

*Observed 2026-12-13 (python-dev)*
