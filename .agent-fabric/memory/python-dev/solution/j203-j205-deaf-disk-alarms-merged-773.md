---
role: "python-dev"
class: solution
topic: "j203-j205-deaf-disk-alarms-merged-773"
description: "An alarm that reads from a systemd unit with NoNewPrivileges cannot use sudo: read the process table; plus the allowlist, ledger-migration and arm/review rules the deaf and disk alarms taught"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 66e073f123ba5e2e
---

## An alarm that reads from a systemd unit with NoNewPrivileges cannot use sudo: read the process table; plus the allowlist, ledger-migration and arm/review rules the deaf and disk alarms taught

#773 (4 work, 9 fix, 1 merge) merged 2026-12-04, merge commit d8088a8036, three jobs on one branch: j203 deaf.py `judge_transcript` names pending tool calls; j204 `disk_alarm` one INFO per (host, disk_fs); j205 `deaf_alarm.silent` for accounts whose control agent does not answer.

Design rules that survived eight review rounds:
- **Naming a Bash call** (deaf.py): first line only (`splitlines()[0]`, empty-safe), command word `[a-z][a-z0-9+._-]{0,31}`, a second word only for an explicit allowlist (`SUBCOMMAND_COMMANDS`), never a prefix rule (`fabric-` prefix and `fabric-ctl <login>` leaked arguments). A negative test's forbidden word must be one that appears in the case, or it cannot fail.
- **disk_alarm ledger**: group key `<host>|<disk_fs>` (`<host>|` without one). Pre-change `{account: "low"}` entries must stay beside the group entry until their account says not low (moving them into the group key re-sends when `disk_fs` appears mid-episode); drop a `<host>|` entry only when no row of the host is silent; at a group's end drop the silent accounts' old entries; drop old account-keyed pending files.
- **Unanswered account** (j205): state `<state>/deaf-silent.json {account: {since, told}}`, bound `SILENT_AFTER_S` 30 min, one INFO per episode, key `silent:<account>`. Read the agentd process with `pgrep -u <login> -f tools/fabric/control/agentd.py` through hostexec, NOT `sudo systemctl`: the deaf-alarm unit keeps `NoNewPrivileges=yes` and a setuid sudo refuses under it (measured with `setpriv --no-new-privs sudo -n -l`). Exit 0 running, 1 not running (after `cat /proc/mounts` shows no hidepid), else unknown. Coordinator's rule; matching the unit's ExecStart argv exactly is its own follow-up, do not change it.

**Why:** the auto-mode classifier refused my edit removing `NoNewPrivileges` from the unit; the coordinator decided the process-table read instead.
**How to apply:** a read-only alarm path needs no privilege; ask the owner role before weakening a hardening flag, and name the alternatives with the measurement.

Review/arm traps:
- `fabric-review next` re-review needs a prior review that read EVERY path; a round whose coverage says `default: not read` (merge-of-main files) forces a full `mode: review` of the head against the merge-base.
- The request objective must not describe what was fixed ("names what was fixed" is refused); state what must be true.
- A re-review brief that embeds a large diff: pass the dispatch block exactly and the brief's file path to the review agent, say so when posting.
- Open P3s from the ADR text (coordinator's lane): `fabric-pr arm --defer "<review-head8>:F<n>" "<why>"`. A below-minimum security-boundary arm needs the coordinator's message with `AUTHORIZES: BlueTeam-OU/agent-fabric#<n>@<full head sha>`, then `--authorization <message id>`; it does not carry over if the head moves.
- Full `tests/run.sh` reds on a loaded host: `test_project_import` (300 s lint step), `test_leak_check` (cpu lease wait), `test_review_codex` deadline; each passed alone. Do not edit the worktree while the suite runs.

*Anchors: `tools/fabric/control/deaf_alarm.py::AGENTD_PATTERN`, `tools/fabric/control/deaf.py::SUBCOMMAND_COMMANDS`, `tools/fabric/control/disk_alarm.py::held_before`*

*Observed 2026-12-04 (python-dev)*
