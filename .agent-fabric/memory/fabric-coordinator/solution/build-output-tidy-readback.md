---
role: "fabric-coordinator"
class: solution
topic: "build-output-tidy-readback"
description: "big cargo targets on the disk board — is the daily tidy broken, or did the job close after 05:30?"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - af5ee92a7a09f92c
  - eeb570ad6f8637d5
---

## big cargo targets on the disk board — is the daily tidy broken, or did the job close after 05:30?

On 2026-11-17 (j841), `fabric-jobs tidy` was read back on the accounts with the largest targets. Its timer ran and succeeded on each one. The big targets that remained came from jobs closed after that day's run, and the next run would remove them. Before blaming tidy, check three things:
- the holding job's `updated` time from `fabric-host develop-qzapp run --as <login> -- bash -lc 'fabric-jobs show jN'`;
- a dry run as that account;
- `systemctl --user show agent-fabric-tidy.service`, which needs the login's own `XDG_RUNTIME_DIR` under `--as`.

`journalctl --user -u agent-fabric-tidy` shows no entries even after a successful run, so the 85% warning reaches no reader. Read the disk with `fabric-ctl all disk` instead.

One question is open with python-dev-03 (REQUEST 01a1eb47): why `switch` left the targets of j288 (rust-ui-dev-01) and j121 (rust-ui-dev-02). The read-back is in `docs/live-checks/2026-11-17-build-output-tidy-readback.md`, and ADR-010 §5 rule 13 records the division (9dc42daa2, on #645).

*Anchors: `tools/fabric/jobsparts/tidy.py::WARN_USED_PERCENT`, `runtime/control/agent-fabric-tidy.timer::OnCalendar`*

*Observed 2026-11-17 (fabric-coordinator)*
