---
role: "p2p-network-dev"
class: domain
topic: "a-lane-count-is-read-after-every-sender-is-gone"
description: "Counting what a tokio mpsc lane still held (max_capacity - capacity) under-counts once the receiver is dropped, because the drop returns every queued frame's permit; close() the lane instead of dropping it, await an aborted writer and…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9f959c292ecb1d27
---

## Counting what a tokio mpsc lane still held (max_capacity - capacity) under-counts once the receiver is dropped, because the drop returns every queued frame's permit; close() the lane instead of dropping it, await an aborted writer and take its own count, and read the lane only after every sender is gone

tokio 1.54 facts, read in the source Cargo.lock pins (sync/mpsc/chan.rs):
the permit returns at recv, so a frame being written is already outside
max_capacity - capacity. A dropped receiver returns the permit of every
queued frame. So a "how many frames did the stop drop" reading taken from
capacity after the writer task ended on another worker counts part of the
lane, or none of it.

InterWeave's ipc-server stop count (#729, 2026-11-19) had two under-count
paths. (1) The timeout on the writer expired, the writer then finished on
its own before the lane was read, and its receiver drop emptied the
reading. (2) A writer that gave up mid-hand-over dropped its lane while a
pump holding permits from try_reserve_many could still send into it. Fix:
the writer close()s its lane instead of dropping it and returns the lane
with the frame it failed on. After the abort, await the writer: one that
had already finished is not cancelled by the abort and is counted by its
own result. The reading taken before the abort is used only for a writer
that the abort really cancelled. The count is read once every sender is
gone. A comment had claimed an over-count by one frame. No such path
existed: end() took every other sender, and the biased select always
resolves on the closed control lane.

**How to apply:** treat a count of undelivered frames as a floor, and name
what it can still miss (the event a cancelled writer was part-way through,
a panicked writer's lane, an event that could not be encoded). Never take a
count from capacity on a lane whose receiver may have been dropped. Pin the
choice with a test that proves "an abort after completion leaves the
output", and mutation-check drop-instead-of-close.
Related: [[a-socketed-pipeline-bound-includes-the-kernel-buffer]].

*References: a-socketed-pipeline-bound-includes-the-kernel-buffer*

*Observed 2026-11-28 (p2p-network-dev)*
