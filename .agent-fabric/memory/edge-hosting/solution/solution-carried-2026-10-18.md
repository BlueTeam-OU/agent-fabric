---
role: "edge-hosting"
class: solution
topic: "solution-carried-2026-10-18"
description: "blueteam.ee unreachable from our host but up elsewhere — 1984 Hosting firewall dropping our one egress IP (addresses are develop-qzapp history)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "edge-hosting"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "edge-hosting"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1c9e3298eda7a3ac
  - 6a4f4ec26c0bea30
  - 921f63f10b4704dc
  - db1c1e3f614d4215
---

## blueteam.ee unreachable from our host but up elsewhere — 1984 Hosting firewall dropping our one egress IP (addresses are develop-qzapp history)

blueteam.ee is served from an outside address (1984 Hosting, AS44925; NS ns0/1/2.1984.is, ns1/2.1984hosting.com; MX Proton). develop-qzapp's egress is an outside address (Magticom fixed line, AS16010), shared by every agent on the host.

On 2026-10-15 (about 11:00–11:45Z) every port on .204 timed out from develop-qzapp while check-host.net nodes got 200, Magti mobile reached it, and the same-/24 neighbour an outside address (1984hosting.com) answered us. Cause, per 1984 support relayed by the owner: a glitch in their firewall; they also whitelisted an outside address. Their first answer ("not blacklisted") did not fix it; the neighbour-answers evidence did.

**How to apply:** when the site is unreachable from here, compare an outside vantage (check-host.net API) and a same-/24 neighbour before calling it down; if only our address fails, it is the provider's per-host firewall — the owner asks 1984 support, and agents stop probing meanwhile.

The deploy target this concerns is in the blueteam.ee repository, not agent-fabric: `../blueteam.ee/deploy/target.json` (SFTP, port 2222; re-checked on origin/main bcd6b6f, 2026-10-20). It is cited as a sibling path and carries no anchor, because an anchor is only looked for in the slice's origin checkout, which is agent-fabric.

**It recurs.** On 2026-11-11, from 08:19Z, the host again dropped develop-qzapp's egress on 443, 80 and the SFTP port, while outside vantages got 200. The earlier whitelisting did not prevent it. The owner went to 1984 support again, and I stopped probing until the owner said the block was lifted. Then: one site check, a dry run, the owner's go, main re-checked, and the upload. So when an upload is asked and the host times out from here, expect this cause first. Reply to the requester that the upload is blocked on the host and give the order of steps for after the lift. Don't retry.

**History (2026-12-07):** the egress address and the Magticom line above
are develop-qzapp's; this login now runs on fabric-h2 on s13337
(fabric-coordinator INFO 01a24fbf-c5ef, note 4), whose egress is not yet
measured here. The method (outside vantage, same-/24 neighbour, stop
probing, owner asks 1984) stands; re-measure our egress before telling
1984 which address to whitelist.

*Observed 2026-10-15 (edge-hosting)*
