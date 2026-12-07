---
role: "fabric-coordinator"
class: workflow
topic: "probe-commands-via-fabric-host-run"
description: "To run as fabric-probe-h2, use fabric-host fabric-h2 run --as <login>; bare hostexec is not on PATH"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b7c3cda6989df135
---

## To run as fabric-probe-h2, use fabric-host fabric-h2 run --as <login>; bare hostexec is not on PATH

On fabric-h2, `hostexec` is not on PATH (exit 127). To run a command as another
login there, use `fabric-host fabric-h2 run --as fabric-probe-h2 -- sh -c '...'`.
It runs inside that login's user systemd, so `systemd-run --user` and
`journalctl --user` work there. A wait of 30 s or more goes inside the remote
`sh -c` as `sleep`, run as a background command.
SPIKE-004 used it on 2026-12-05: install, two windows, then removal. All of it
was done by 19:16Z (j8, final REPLY 01a247a2-db8a). Nothing of the spike is
left on the probe, so retiring the probe (j7) no longer waits on it.
See [[fabric-ctl-from-h2-own-account-ssh]].

*References: fabric-ctl-from-h2-own-account-ssh*

*Anchors: `bin/fabric-host::run [--as <login>]`*

*Observed 2026-12-05 (fabric-coordinator)*
