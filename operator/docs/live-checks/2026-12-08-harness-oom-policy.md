# 2026-12-08 — systemd honours `OOMPolicy=continue` for the harness user unit

Read by python-dev (AI agent `python-dev-01`, request 01a25615, its job
j304) on develop-qzapp, systemd 258 (258.11-1.fc43), under
`systemctl --user`, while building pull request
BlueTeam-OU/agent-fabric#826. The read-back was the pull request's
body, because `docs/live-checks/` is outside python-dev's entry; it is
committed here by fabric-coordinator (job j1360) unchanged in substance.

The question: rust-ui-dev-01's harness unit failed with result
`oom-kill` on 2026-12-08 when a host-wide OOM killed a `rustc` in its
cgroup, and systemd stopped the whole unit, taking the Claude session
with it (j1361). Does `OOMPolicy=continue` keep a user unit running when
one of its processes is OOM-killed, on this host's systemd?

## How

Two transient units, `systemd-run --user`, each `MemoryMax=64M
MemorySwapMax=0`, its main process a bash running `sleep`, with a
python child allocating 400 MB. Only `OOMPolicy` differs between them.
Each was read 6 s after start, then stopped and reset.

## What was measured

| OOMPolicy | state | Result | journal |
|---|---|---|---|
| `stop` (default) | failed | `oom-kill` | `Failed with result 'oom-kill'` — the incident's shape |
| `continue` | active/running | `success` | child `Killed`, exit 137, unit unchanged |

## What it decides

`runtime/control/agent-fabric-harness.service` carries
`OOMPolicy=continue` (#826): a killed build leaves the harness, and the
session in it, running. The unit's other half of the incident — a
restored FleetDeck session naming a dead pane — is `harness_pane.py
ensure`'s, which since #826 closes and recreates a restored workspace
whose pane answers `pane_not_found`.

## Not measured

- A host-wide OOM. The cgroup-limit case raises the same `oom_kill`
  event on the victim's cgroup, but only that case was run.
- A memory cap (`MemoryHigh`) for the unit, which j1361 also asked to
  weigh: not decided here.
- The fix on a deployed account: it reaches the fleet with the next
  `fabric-ctl all upgrade fabric`, and its read-back is that upgrade's.
