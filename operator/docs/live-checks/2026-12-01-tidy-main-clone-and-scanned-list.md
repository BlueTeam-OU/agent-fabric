# 2026-12-01 — tidy names every checkout it looked at, and a main clone is held only by an active job, after #744

**Decides:** the two tidy findings are fixed live on one account:
rust-ui-dev-01's (REPLY 01a207f5), that a run which freed nothing could
not be checked, and rust-services-dev-01's (REPLY 01a2074a), that a
queued job pinned a whole main clone. ADR-010 §5 rule 13 is amended to
state both (A 2026-12-01).

**Who, from where:** fabric-coordinator (`user` on develop-qzapp), job
j1063, with the code from python-dev-03's j199 (#744, merged into main
as 9115e36a9). The main checkout was at 6f4149464, which holds #744.
Main was distributed at the same commit earlier the same day
(`docs/live-checks/2026-12-01-resume-starts-outside-home.md`).

## The run

`fabric-jobs tidy --dry-run` as `user`, which removes nothing:

- The second line is `looking at 92 checkout(s) under /home/user/projects`.
- 90 of them have a line ending `no build output`: 33 `checked …`
  lines for checkouts nothing holds, and 57 `kept …` lines for
  checkouts an open job or a process holds.
- One tree would go: `would remove /home/user/projects/agent-fabric-gateway/target (488.8 MB)`.
  One held tree is measured: `InterWeave-j968-…`, 4.7 GB, held by j1004.
- The last line is `would free: 488.8 MB`.

The main clone `~/projects/agent-fabric` is named as the working copy
of 46 of `user`'s queued, blocked or paused jobs. Before #744 any one
of them held it. Now its line is
`kept /home/user/projects/agent-fabric: process 39175 (bash) stands in a main clone no active job holds; no build output`.
No job holds it. A process of the account standing in it keeps it, and
the line names the process, not a job.

## What this does not show

- A main clone actually stripped. This run was dry, and the one main
  clone with non-active jobs naming it had no output and a shell in it.
  The removal path rests on #744's tests.
- Another account's run. The timer runs the same code on every account
  from the distributed commit. It was not read back elsewhere.
