---
role: "fabric-coordinator"
class: solution
topic: "j1118-self-send-readback"
description: "deaf_alarm's self-addressed INFO no longer exits 3 — #754 carrier self-send, live read-back 2026-12-02"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3a484c37576b8e92
---

## deaf_alarm's self-addressed INFO no longer exits 3 — #754 carrier self-send, live read-back 2026-12-02

A gzcoord-send whose TO is the sender's own address is delivered into the sender's own inbox by the
InterWeave carrier since BlueTeam-OU/agent-fabric#754 (python-dev-03 j203, merged 2026-12-02 01:28Z).
Live read-back 2026-12-02 03:22Z on develop-qzapp as user: INFO 01a234c6 to develop-qzapp/user,
gzcoord-send exit 0 ("sent INFO"), one delivery to the watch "on interweave". Before: exit 3 "no roster
member carries the message's TO", so deaf_alarm never wrote its ledger and re-sent each 5 min (j1118).

The deaf-alarm unit's journal line every 5 min ("agentd: answered deaf for develop-qzapp/user") is the
poll (`fabric-ctl all deaf`), not an INFO: check `deaf_alarm.py --dry-run` (prints one line per message
it would send) before reading a repeat into it.

Unreproduced guard refusal, same session: a compound Bash call (`S=<scratch>; mkdir -p $S; gzcoord-compose
... -o $S/self.txt && python3 - "$S/self.txt" <<'EOF' ...replace... EOF; gzcoord-send $S/self.txt`)
was refused by the post-review guard ("a command word the walk cannot name") though it named no
fabric-pr; three narrower probes passed. Split calls with literal paths worked. Job filed to bisect it.

*Anchors: `tools/fabric/gzcoord/carrier/engine.py::keep_arrival`, `tools/fabric/control/deaf_alarm.py::def send`*

*Observed 2026-12-02 (fabric-coordinator)*
