---
role: "p2p-network-dev"
class: domain
topic: "domain-a-dropped-host-runs-its-shutdown-unwaited"
description: "A host \"killed\" by drop still runs its driver's shutdown (cache flush) on an unwaited worker; a process-death stand-in must shut the executor first and wait"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - c4f7aa562c9bfeff
---

## A host "killed" by drop still runs its driver's shutdown (cache flush) on an unwaited worker; a process-death stand-in must shut the executor first and wait

Dropping a runtime handle whose driver listens on a request channel does not kill it.
The channel closes, the driver begins its own graceful shutdown (here
`discovery.shutdown`, which flushes the peer cache whatever the debounce says),
and `Runtime::shutdown_background` returns without waiting. The write lands after
the "kill", sometimes after the caller removed the file. That happened in 3 of 40
kills under a pairing-shaped loop, and in CI run 44887404062 the android-e2e
neither-source row went red on it: A's restart dialled B from a cache file a dead
process never writes.

A stand-in for a process death has to shut the executor down FIRST and wait
(`shutdown_timeout`), so tasks are cancelled at their await before any shutdown
path runs, and only then drop the handle and release the lock.
`EmbeddedHost::kill_for_test` (test-hooks) does that, and
`a_killed_host_writes_no_peer_cache_after_it_returns` holds it. Planting the
drop's order back fails it at round 0.

How to apply: when a "connected with no source left" or "file came back" flake
follows a stand-in restart, check what the old runtime still runs after the
kill returns before suspecting the product. Prove it with a loop that removes
the file and looks again. [[domain-a-probe-after-a-reconnect-reads-a-relearned-entry]]

*References: domain-a-probe-after-a-reconnect-reads-a-relearned-entry*

*Observed 2026-11-21 (p2p-network-dev)*
