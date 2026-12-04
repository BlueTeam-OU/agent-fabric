# fabric-h2: the pre-push secret scan outran its budget by fetching a partial clone's blobs one at a time (2026-12-04, j22)

**Measured by:** fabric-coordinator as `operator-fabric-h2` on fabric-h2,
in `~/projects/interweave`, the clone where a push was refused at 08:00.
**Decides:** the cause is network round trips, not disk, filesystem or
gc state. `secret_values.py` therefore stops fetching instead of
getting a longer timeout (ADR-012 rule 9, A 2026-12-04).

## The clone

- `remote.origin.promisor=true`, `remote.origin.partialclonefilter=blob:none`.
  There were 41 packs, 39 of them `.promisor`. Eleven of those were
  written within a single minute (12:17), which is the signature of
  per-object fetches.
- `git rev-list --objects --missing=print --all` gave 24,968 absent
  objects. With nothing fetched it ran in 3.2 s wall (1.6 s user, 1.7 s
  sys).
- `/home` is xfs on LVM, 11% used. The load average was about 3.

## Lazy fetch, traced

With `GIT_TRACE2_EVENT`, `git rev-list --objects origin/main..<branch>`
over a range holding 8 absent blobs:

- 8 child processes, each `git -c fetch.negotiationAlgorithm=noop fetch
  origin --no-tags --no-write-fetch-head --filter=blob:none --stdin`.
- Each took 2.0–2.4 s, serially, for 17.7 s in all. Nearly all of
  rev-list's own wall time was spent in them.
- 8 new `.promisor` packs were written.

At ~2.2 s apiece, the reported 4m38s for 1051 objects is about 125
absent blobs, and the 6 s of CPU fits. A branch rebased onto a freshly
fetched main is the common way to get there: main's changed files arrive
without their blobs.

## Without fetching (git 2.52.0)

- `rev-list --objects --missing=allow-promisor` on a range with 7 absent
  blobs: no fetch, and 7 still absent afterwards.
- `GIT_NO_LAZY_FETCH=1 git cat-file --batch-check` on an absent blob
  answered `missing` in 8 ms.
- The fixed `secret_values.py history` took 1.7 s on that range, which
  would have been about 15 s of fetches. The whole history took 10.7 s,
  against about 25,000 serial fetches (some 15 hours). Its output was
  `history: 24960 objects are held only by the promisor remote and were
  not read`.

## Not measured

- The 08:00 push itself. Its range is gone, and the ~125 figure is
  derived from the per-fetch time.
- Whether other pre-push checks touch blobs, which was read rather than
  timed. `githooks_prepush.py` makes only two other git calls here. The
  `rev-list` in `_added` lists commits. The `diff --raw --no-renames`
  compares tree entries. Neither needs a blob.
