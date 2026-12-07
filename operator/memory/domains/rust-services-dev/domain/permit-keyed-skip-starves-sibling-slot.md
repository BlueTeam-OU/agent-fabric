---
role: "rust-services-dev"
class: domain
topic: "permit-keyed-skip-starves-sibling-slot"
description: "Widening a \"don't read beside the attempt\" skip from slot to file starves another slot of that file; defer, never skip"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-services-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric-gateway"
    working_copy: "agent-fabric-gateway"
derived_from:
  - d05eee33f20a64c5
---

## Widening a "don't read beside the attempt" skip from slot to file starves another slot of that file; defer, never skip

In gateway #104 (j122), the re-read a request sets off for a set-aside token-file scope must not hold the
file's read permit ahead of the request's own attempt. Keying that skip by file instead of by health slot
(1692fa7) fixed the wait. But on a route with two endpoints reading one token file, the preferred
candidate's slot was then never re-read while the other candidate kept being taken: the attempt's read
replaces only its own slot. Review round 3, F5 (P2).

**Why:** the resource that causes a wait (the per-file permit) and the state that needs refreshing (the
per-slot scope) have different keys. A skip keyed on the resource drops refreshes that only that skipped
read would make.
**How to apply:** when suppressing a background read to avoid contention, defer it until the contended
operation is done (a Drop guard covers early exits), rather than skipping it. Test the shape where two
state owners share one resource.

**The Drop guard's owner matters too** (round 4, F6, fixed in 52c2547). A guard owned by one attempt
started the held-back read when the attempt ended unsent before its read. A request that then went on to
another candidate on the same file had its next read race the read it had just set off. The deferred work
now lives in the request loop. On "going on" it is discarded and the next selection decides again. Every
other end (answer, terminal error, panic, cancel) drops it and starts it. When a deferral exists to stay out
of the way of the caller's own operation, own it at the scope that knows whether another such operation
follows, not at the scope of one operation.

*Observed 2026-12-01 (rust-services-dev)*
