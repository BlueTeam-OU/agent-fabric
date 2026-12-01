---
role: "p2p-network-dev"
class: domain
topic: "domain-slint-1-18-1-drops-shift-in-key-events"
description: Driving a Slint 1.18.1 Android text field with adb keys lowercases capitals, so a PeerId typed into the Add field is refused
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 07de86cfaf844037
---

## Driving a Slint 1.18.1 Android text field with adb keys lowercases capitals, so a PeerId typed into the Add field is refused

Slint 1.18.1's Android key events lose Shift: text injected with adb into a Slint field arrives
lowercased, and `:`/`_` can be lost too. A typed multiaddr carrying a PeerId (base58, case-
sensitive) is then refused by the Add page. The README at 3f2bc455e records it. Measured on the A40
on 2026-11-09 (j103, step 5 first run), and diagnosed by rust-ui-dev-01 (REPLY 01a1bfaa).

Consequence: a device row that adds a peer through the screens uses Scan (camera, phones facing)
until the Slint bump. architect-cto ruled the field route's limit to be plan §20's carry, not a
finding (REPLY 01a1bfb4). The screen driver's `typable` check refuses capitals, `:` and `_` up front
(rust-ui-dev-01's 5dcc4c7ea).

*Observed 2026-11-20 (p2p-network-dev)*
