---
role: "p2p-network-dev"
class: domain
topic: "domain-a-bound-socket-is-not-a-serving-daemon"
description: "a connect to a daemon's bound Unix socket succeeds from the backlog before anything serves it; readiness is an answered request"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 64dc4e8ff1338fb6
---

## a connect to a daemon's bound Unix socket succeeds from the backlog before anything serves it; readiness is an answered request

A connect to a bound, listening socket succeeds from the kernel's backlog
whether or not the process has started accepting. A readiness wait that
checks only `connect()` therefore says "the socket is bound", never "the
daemon serves".

InterWeave's transport-daemon binds both IPC sockets, then awaits
ComposedRuntime::start (every libp2p listen bound), then spawns the IPC
server (apps/transport-daemon/src/daemon.rs). The e2e helper
`Daemon::serving` waited on connect, so a second daemon dialled the
first before its TCP listener existed and sat out a 30 s peer backoff
(two_hosts red, 2026-12-03, job j151). Fixed in PR #828: wait until the
server ANSWERS a lease-less hello (a response or any `close` counts), on
ONE connection held until the client's own hello bound, with no extra
admin connect, since that held an admin slot a test may measure next.
Test: a stand-in that binds and never serves must keep the wait; the
same backlogged probe answered once must end it; decode the probe's
hello to prove it claims no lease.

**Why:** the funnel had 99 callers; six two-daemon suites shared the race,
and one owner (desktop human_app) had already worked around it with a log
poll for "serving" instead of fixing the helper.
**How to apply:** for any daemon/server readiness wait, wait on the
smallest real request the server answers, not on the socket; check other
copies of the helper (human_app package.rs kept its own).

*Observed 2026-12-03 (p2p-network-dev)*
