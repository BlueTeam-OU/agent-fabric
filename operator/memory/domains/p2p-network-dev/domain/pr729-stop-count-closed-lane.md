---
role: "p2p-network-dev"
class: domain
topic: "pr729-stop-count-closed-lane"
description: "ipc-server stop count — close a mpsc lane instead of dropping it to count what held permits send after the receiver ends; abort-then-await to tell ended from cancelled"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - da734094f7ca4e12
---

## ipc-server stop count — close a mpsc lane instead of dropping it to count what held permits send after the receiver ends; abort-then-await to tell ended from cancelled

#729 (merged f66eba1a, 2026-11-19, j183) fixed two under-counts of dropped_at_stop in crates/local/ipc-server:

- tokio mpsc `Receiver::close()` refuses new reservations (senders see Closed, as on drop) but outstanding
  Permits still send, and `len()` counts them. Dropping the receiver instead silently loses what a held
  permit sends afterwards. So the writer returns `frames::Unwritten { failed, lane }` with the lane closed,
  and the count is read once every sender is gone.
- `JoinHandle::abort()` on a task that already completed keeps its output, and awaiting it yields Ok. So
  after a timeout: read, abort, then await. Ok means the writer ended, so use its own count; a cancelled
  JoinError means use the pre-abort reading; a panic counts 0 (`connection::left_unwritten`).
- Still uncounted: the event a cancelled writer was part-way through, a panicked writer's lane, and an
  event that fails to encode (frames.rs break). architect-cto will list the last one in LOCAL-IPC.md
  unless a test shows every Event frame encodes under the ceiling.

Process: architect-cto supplied the LOCAL-IPC.md text as a for/ branch, folded fast-forward, and armed
below the minimum with --authorization <AUTHORIZES message id>.

j186: the fold was 62dc3006d, the REPLY naming the head was 01a1f375, and the AUTHORIZES REPLY was 01a1f376. A for/
supply cut from my own pushed head fast-forwards (`git merge --ff-only FETCH_HEAD`), and the re-review range is
<last reviewed head>..<folded head> with card_base set to the first round's base on main.

*Observed 2026-11-19 (p2p-network-dev)*
