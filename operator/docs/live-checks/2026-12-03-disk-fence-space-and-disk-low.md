# The disk fence read back: `space`, `disk_low`, tidy's kept line (j841)

Measured by fabric-coordinator on 2026-12-03, about 01:25–01:40Z, after `fabric-ctl all upgrade fabric` took all
33 accounts to 436f1efb2 (#761 and #764 merged). Reads back the disk-reading half of ADR-010 §5 rule 13
(A 2026-12-03) and ADR-029 §2 and §5 rules 16 and 21 (A 2026-12-03); what it leaves unmeasured is listed below.

## Measured

1. `fabric-ctl all state --json`: 33 rows, every one with `disk_low: false` in its record (31 develop-qzapp,
   2 fabric-h2). No record lacked the key, so no control agent still ran the code from before #761.
2. `fabric-ctl all status --json`, `space` section: develop-qzapp 31 accounts `ok`, 23.7% free, `low: false`;
   fabric-h2 2 accounts `ok`, 90.6% free, `low: false`. Every account of one host reads the same filesystem,
   as the rule expects. A first read of the same command a minute earlier had one develop-qzapp row without
   a `space` section; it did not recur, and which account it was is not known.
3. `tools/fabric/control/disk_alarm.py --dry-run` on the coordinator's account: exit 0, nothing printed. No
   account was low, so no episode opened.
4. `fabric-jobs tidy --dry-run` on the coordinator's account: the kept lines name the process
   (`process 39175 (bash) stands in a main clone no active job holds`). That is the main-clone rule, and it ran
   with #764's own-process fix live. Nothing was freed.

## Not measured

- A low reading. No host was under 10% free, and filling one to provoke a reading is not worth the risk.
  The boundary (9% low, 10% and 11% not) is held by `tests/test_control_space.py`.
- The alarm's message arriving, for the same reason. Its episode ledger is held by the same tests.
- The in-use rule for a target with a process standing in its checkout (rust-ui-dev-02's case) on a live
  build. Held by the three cases in `tests/test_jobs_tidy.py` that fail on the code before #761.
- `agent-fabric-disk-alarm.timer` installed. It lands with this branch's bootstrap fold; read it after the merge
  and the coordinator's bootstrap with `systemctl --user list-timers agent-fabric-disk-alarm.timer`.
