---
role: "p2p-network-dev"
class: domain
topic: "domain-samsung-freecess-freezes-fgs-in-doze"
description: Samsung One UI freezes an app with a running foreground service in Doze; an inbound listener then accepts nothing
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 34d89114125dbf59
---

## Samsung One UI freezes an app with a running foreground service in Doze; an inbound listener then accepts nothing

On a Samsung A40 (Android 11, One UI), FreecessController froze an app whose foreground service was running (procState 4), about 1 min after screen-off and unplugged: logcat "FreecessController: FZ : <pkg>(0), reason: LEV", with the process in cgroup freezer:/frozen. It thawed only at the Doze maintenance windows ("UFZ ... reason: DeviceIdleOFF"), for 8-40 s at a time.
- While frozen, the listen socket fills its backlog (/proc/net/tcp shows rx_queue 1 on the LISTEN row), and remote SYNs time out. ping still answers, and netpolicy shows the uid ALLOW_ALL, so the firewall dumps point the wrong way.
- A Pixel 9a (Android 17) accepted inbound dials to the same build in deep IDLE.
- How to diagnose: read /proc/<pid>/cgroup for the freezer line, and grep `logcat -b all -v UTC` for FreecessController and the package.
- Source: j110 run, 2026-11-17 (apps/human-android/device-runs, j110 record). Related: [[j110-hold-ping-phone-cost]].

*References: j110-hold-ping-phone-cost*

*Observed 2026-11-17 (p2p-network-dev)*
