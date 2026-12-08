# 2026-12-08: does the harness unit survive the OOM killer, and should the unit carry a memory cap?

**Why.** At 11:18Z a host-wide OOM on develop-qzapp killed one rustc in
rust-ui-dev-01's harness cgroup. systemd's default `OOMPolicy=stop` treated that
as the unit's own end: result `oom-kill`, and the Claude session went with it.
agent-fabric #826 (j1360) set `OOMPolicy=continue` in
`runtime/control/agent-fabric-harness.service`. j1361 asked two more things: a
read-back with a controlled OOM, and whether the unit should also carry a memory
cap (`MemoryHigh`).

**What decides it.** Under `stop`, a unit one of whose processes is OOM-killed
must end `failed`/`oom-kill`. Under `continue`, it must stay `active` while the
killed process exits 137.

## Measured on develop-qzapp, 2026-12-08 ~18:36Z, by fabric-coordinator (`user`), systemd 258.11

These are two transient user units, each `MemoryMax=64M MemorySwapMax=0`, each
running `python3 -c "b=bytearray(256*1024*1024)"; echo py=$?; sleep 20`:

| OOMPolicy | 5 s later | journal |
|---|---|---|
| `stop` | `failed`/`failed`, Result=`oom-kill` | "A process of this unit has been killed by the OOM killer." / "Failed with result 'oom-kill'." |
| `continue` | `active`/`running`, Result=`success` | the same kill line, then `py=137`; the shell went on |

The live unit reads `OOMPolicy=continue` on `user` after `fabric-ctl all upgrade
fabric` (32/32 to 6a4b9b342) re-rendered it. No bootstrap and no harness restart
were needed.

**Not measured here.** The kill was a cgroup-limit OOM in a scratch unit. A
global (host-wide) OOM inside a real harness unit, the 11:18Z case, was not
provoked: the host was at load 43 with its swap full. systemd reads either kind
from the cgroup's `memory.events` `oom_kill` counter, which counts "processes
belonging to this cgroup killed by any kind of OOM killer" (cgroup v2). That is
the reason to expect the same behaviour, but it was not read back. No other account's unit
properties were read: fabric-ctl has no verb for it.

## Who the kernel picks

The claude process and a running rustc both had `oom_score_adj=200`. That is the
user manager's default for its units, while the manager itself has 100. With
equal adjustment the kernel picks by size, so a multi-GB build goes before a
~300 MB session. The session is therefore not preferred, but it is not protected
either.

## The cap: none on the harness unit

- **`MemoryHigh` on the unit** throttles every process in the cgroup by reclaim,
  the session together with the build. With swap full (9161/9215 MB at the time)
  reclaim has nowhere to go, and the session stalls with the build.
- **`MemoryMax` on the unit** would kill inside the cgroup, by size as above:
  usually the build. But a per-unit bound shrinks one account's room without
  bounding the sum across 33 accounts, and the sum is what ran the host out at
  11:18Z (j1362).
- **systemd-oomd** kills a whole descendant cgroup. Under the user slice, that
  cgroup is the harness unit: every process in it, which `OOMPolicy=continue`
  does not survive.

The layers that do answer the incident are ADR-010's. The **account quota** on
`user-<uid>.slice` bounds one account's runaway. A **memory bound on parallel
builds**, plus builds in their own cgroup (a scope beside the harness unit, not
in it), keeps a build kill from reaching the session. Both are j1362's, measure
first.

## Host state found on the way

The account quota and oomd that the owner applied by hand on 2026-10-04
(`user-.slice.d/50-agent-fabric-memory.conf` at MemoryHigh=10G and MemoryMax=12G,
`-.slice.d/50-agent-fabric-swap.conf`, `systemd-oomd` enabled) are **not present**:

- every `user-*.slice` reads `memory.high`/`memory.max` `max`;
- `/etc/systemd/system/user-.slice.d/` does not exist;
- `systemd-oomd` is inactive.

The host booted 2026-12-01 09:09, and no `/rw/config/rc.local.d` script
restores these files. An AppVM keeps only `/rw` across a reboot, so hand-made
`/etc` state is lost at the next boot. With swap at 99%, re-enabling oomd with
`ManagedOOMSwap=kill` (default limit 90%) would kill the cgroup using the most
swap as soon as it starts, which is a whole harness unit. Restoring the quota is
the owner's root action, and its persistence goes with j1362.
