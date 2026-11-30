---
role: "p2p-network-dev"
class: domain
topic: "domain-batterystats-discharge-counters-do-not-nest"
description: "Android batterystats' total, screen-off and deep-Doze discharge figures do not nest; a device cost comparison quotes all three, never one"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - edc450dbfcf7a335
---

## Android batterystats' total, screen-off and deep-Doze discharge figures do not nest; a device cost comparison quotes all three, never one

On a Pixel 9a (Android 17), `dumpsys batterystats` reported "Device deep doze discharge" larger than "Screen off discharge" in the same window (213 > 200 mAh; again 213 > 168), though deep Doze happens only with the screen off. So the three counters are not subsets of one another.

A held-against-control comparison gave 38 (total), 60 (screen off) or 32 (deep Doze) mAh depending on the counter. The first review of InterWeave #712 (2026-11-18) flagged a headline that quoted one counter.

How to apply:
- Quote all three counters, with what each includes (screen-on time moves the total).
- Give the difference as a range "according to the counter".
- Use kernel wakeups (`+running`, and `dhdpcie_host_wake` for the Pixel's Wi-Fi chip) from the history as the steadier radio figure.
- Treat the per-app "Estimated power use" (0.09 mAh there) as a model, not the cost.

A 5 s `ss -tni` sampler's longest `lastrcv` bounds a receive gap only at that value plus one sample interval.

Related: [[j110-hold-ping-phone-cost]], [[domain-samsung-freecess-freezes-fgs-in-doze]].

*References: domain-samsung-freecess-freezes-fgs-in-doze, j110-hold-ping-phone-cost*

*Observed 2026-11-18 (p2p-network-dev)*
