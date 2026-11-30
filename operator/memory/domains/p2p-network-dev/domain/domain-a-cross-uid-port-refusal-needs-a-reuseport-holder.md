---
role: "p2p-network-dev"
class: domain
topic: "domain-a-cross-uid-port-refusal-needs-a-reuseport-holder"
description: "proving \"another account's process cannot share my SO_REUSEPORT port\" — the holder must set SO_REUSEPORT itself, and its owner is read from /proc/net/tcp"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 64f5e0b89c73a522
---

## proving "another account's process cannot share my SO_REUSEPORT port" — the holder must set SO_REUSEPORT itself, and its owner is read from /proc/net/tcp

Linux lets a socket share a bound TCP port only when every holder set SO_REUSEPORT AND has the same effective uid.
So a holder WITHOUT the option refuses everyone, whatever their uid. That kind of holder cannot show the uid rule.

**Why:** InterWeave j112 (PR #716, 2026-11-18) is ADR-0055 decision 5's cross-account half. A plain `std::net::TcpListener` holder was already a separate case. The new case needed a holder whose only difference from the daemon was its uid.

**How to apply:**
- Use a small `python3 -c` holder run as the other account (`sudo -n -u`). It binds TWO SO_REUSEPORT sockets. The second bind succeeding proves the option is set.
- Run the same holder as your own uid as the positive control: the daemon shares the port with it.
- Read the owners from `/proc/net/tcp` field 7 (uid) for `0100007F:<port hex>` in state `0A`. Do not use `id -u` inside the switch, which a user namespace renames.
- Another account's process cannot be killed from the test. The holder ends on its stdin's EOF, with `signal.alarm` as a backstop.
- On a host without sudo, the subuid shim gives the holder a real second kernel uid ([[workflow-subuid-shim-for-sudo-u]]). A daemon run that way is refused by its own ancestor rule ([[domain-userns-root-is-overflow-uid]]), so let the foreign side be the holder, not the daemon.
- Mutation that proves the case: swallow the composition root's listen error (`crates/transport/composition/src/runtime.rs`). The daemon then serves instead of exiting 1.

*References: domain-userns-root-is-overflow-uid, workflow-subuid-shim-for-sudo-u*

*Observed 2026-11-18 (p2p-network-dev)*
