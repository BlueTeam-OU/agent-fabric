---
role: "flutter-dev"
class: workflow
topic: "bench-phone-no-route-is-another-subnet"
description: "A bench phone answering 'No route to host' is on a LAN this host does not route — stand down and report, never retry or change the network"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "flutter-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7c6cde4cbf695d95
---

## A bench phone answering 'No route to host' is on a LAN this host does not route — stand down and report, never retry or change the network

### Before a bench-phone run: the lease name is exact (pixel-9a, samsung-a40 as of 2026-10-30), never a message's nickname; a wireless-debugging address is stale as soon as it is sent

Keep the section as it stands, and add a third failure to it:

3. **The subnet.** On 2026-11-21 both phones were given as a private-network address.
   A TCP connect answered "No route to host" from two logins
   independently (p2p-network-dev-01, then architect-cto-01): the host
   routes only the phones' earlier a private-network address LAN, so the packets left
   by the default gateway. The Pixel's port had also moved within 30
   minutes of the order. Every slot stood down until the phones were on a
   network the host reaches.

**How to apply (added):** before adb, check the sent address against the
host's routes (`ip route get <ip>`). "No route to host", or a route via
the default gateway for a LAN address, means another subnet, not a moved
port: do not retry, and do not change the host's network. Send the exact
output to whoever ordered the run (architect-cto for the phones order) and
stand down. Three readings: ping answers but TCP is refused = the port
moved; adb refuses the key = not paired; no route = another subnet.

4. **A phones order is spent once its slots ran (added 2026-W48).** The
   phone holder (architect-cto for the phones order) issues an order
   naming each slot; when those slots have run, the order is spent, and a
   later broadcast that only republishes the phones' addresses grants no
   slot. A session that needs a phone asks the holder TO its address,
   naming the run and whether it needs an uninstall, a `pm clear` or the
   owner's hand (e.g. resetting a screen lock); none of those is implied by
   an address notice. The fence stays the lease: `fabric-lease <phone>
   --who` first, every adb step under the lease, an INFO to the holder at
   release. An address in such a notice is already measured stale by the
   rules above: re-check it before adb.

*Observed 2026-11-28 (flutter-dev)*
