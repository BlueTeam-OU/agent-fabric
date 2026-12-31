# ADR-010 — Hosts, provisioning, host execution and resources

**Date:** 2026-09-16
**Status:** Accepted
**Ratified:** owner, 2026-09-27, by arming agent-fabric #51 (ratification by merge, the owner's rule of 2026-09-27)
**Decision Makers:** fabric-coordinator (host execution, 2026-09-16; the host lease, 2026-09-19); the owner (the shared Android toolchain deferred, 2026-09-26)
**Scope:** runtime/hosts/registry.json, runtime/hostexec/, bin/fabric-host, runtime/provisioning/ (new-agent.sh and its worker, platform/, persist-accounts.sh, moveto/, github-host-keys), bin/fabric-lease and /run/lock/agent-fabric, the harness unit's OOM policy (runtime/control/agent-fabric-harness.service), the rustup cargo wrapper (tools/fabric/tools_install.py)
**Pillar:** P1
**Class:** engine
**Evidence:** docs/live-checks/2026-09-16-github-host-keys.md, docs/live-checks/2026-09-16-hostexec-local-backend.md, docs/live-checks/2026-09-19-develop-qzapp-crash.md, docs/live-checks/2026-09-25-develop-qzapp-crash.md, docs/live-checks/2026-11-11-fabric-h2-registered.md, docs/live-checks/2026-11-17-build-output-tidy-readback.md, docs/live-checks/2026-12-01-tidy-main-clone-and-scanned-list.md, docs/live-checks/2026-12-03-disk-fence-space-and-disk-low.md, docs/live-checks/2026-12-08-harness-oom-policy.md, docs/live-checks/2026-12-09-rustup-cargo-wrapper.md

## 1. Context and Problem

Until 2026-09-16 the fabric knew many hosts in principle — a binding
records its host, a GZCoord address is `<host>/<login>` — and operated one
in practice. Every tool that acted on an account used the coordinator's own
sudo, `getent`, `/home/*` and filesystem: `enroll.sh` derived the account's
host from the machine running it, `new-agent.sh` created the account beside
itself. Placing an account elsewhere would have meant running each by hand,
and the first would have stamped the wrong host into Doppler. On 2026-09-15
two accounts provisioned by hand came out short (a missing binary, a
root-owned `~/.local/bin`, an untrusted host key, no toolchain, a
`fill-from` that copied the coordinator's admin keys).

On 2026-09-19 `develop-qzapp` died under two backend integration suites
started by two accounts within a minute (~166,000 files written by two
Testcontainers postgres instances, a VM clamped at 18.3 GB). On 2026-09-25
it died again, under one account's full 20-container stack plus a desktop
app build. The fabric governed where an account lives and could read what
it spends, and nothing about what it takes from a host it shares with
fifteen others.

## 2. Decision

**One boundary, two backends.** `runtime/hosts/registry.json` names the
hosts (by short hostname) and each account's **placement**.
`runtime/hostexec/hostexec <host> [--as <login>] -- <cmd>` runs one command
there: directly when `<host>` is the host the process runs on
(`current_host()`), whatever its row's `ssh` says (the **local backend**,
today's sudo access); over `ssh` to the host's operator when it is
another host whose row names a destination; and never when it is another
host whose `ssh` is `null`, which has no route from here and is refused,
not run locally (A 2026-12-05) — the **same worker** (`runtime/hostexec/worker`) either way,
because `getent`, PAM, `/run/user`, rootless containers and the account's
home are host-local. `bin/fabric-host` is the person's interface.

**Provisioning is one idempotent command**, `new-agent.sh <login> <role>
(--claude-account <account> | --no-claude-account) [--host] [--project]…`: the orchestrator keeps what only the coordinator
holds (the registries, its own store as every account's parent, API keys)
(A 2026-09-30); the host half
runs on the target through `hostexec`. Platform differences live in one
file each under `runtime/provisioning/platform/`.

**Resources have three layers, kept apart**: a **host lease** (one `flock`
per named resource in `/run/lock/agent-fabric/`, `bin/fabric-lease`) —
built; an **account quota** (`MemoryMax` on each `user-<uid>.slice`,
§5 rule 15) — built (A 2026-12-08); a **fleet lease** — not built, no
observed need. Each is built when an incident gives it a shape.

## 3. Alternatives Considered

- **Make a remote home look local.** Rejected: the host-local facts above
  cannot be faked; the worker runs on the target.
- **A dedicated test-runner role.** Declined: it changes who
  runs the suite, not how many run at once, and adds a handoff to every run.
- **A fleet-wide lease for host resources.** Rejected: memory, cores and a
  rootless postgres are the host's; two hosts each running the suite is the
  concurrency wanted.
- **A lock around the memory check alone.** Rejected: two jobs both pass
  and both grow after it; only one lease held across the growth prevents it.
- **`ssh-keyscan` for GitHub's host key.** Refused: a scan on the network
  being bootstrapped proves nothing; the published set does.
- **Accounts created in the Qubes TemplateVM, or via bind-dirs.** Rejected:
  the template would carry every uid into every AppVM; a bound
  `/etc/passwd` makes `useradd`'s `rename(2)` fail with EBUSY.

## 4. Rationale

Placement is where an account is, never who it is (ADR-002). Keeping the
host behind one executor means retiring the local backend's direct access
later changes the backend, not the callers, and a new host is a registry
entry, a check and one read-back. A lease at the call site stops the shape
that killed the host without privilege and without anything going stale.

## 5. Binding Rules

1. A tool that touches an account's host does it through `hostexec`
   (`bin/fabric-host` for a person), never its own `sudo -u` or a path
   under `/home`. What stays the coordinator's: its own store and the
   filling of each child's (`fabric-secrets provision`), the API keys
   minted for an account, the registry (A 2026-09-30).
2. The registry records placement and nothing else; its schema refuses a
   role or a name in a host entry. `bin/fabric-status` reports a session on
   a host other than its placement as drift.
3. The host reports itself: `fabric-host <host> check` compares `hostname
   -s` with the registry id and refuses a mismatch before an account is
   placed; provisioning records what the target says (`AGENT_HOST`).
   `AGENT_FABRIC_HOST` is a test override only.
4. A secret travels on stdin through both backends, never in argv.
5. A new host is a registry entry, a `check`, and one live read-back before
   an account is placed there.
6. Every provisioning step is `must`, `probe` or `best_effort`; the command
   is idempotent and completes an account that came out short. It prints
   what only a person can do (the GPG secret key, `.credentials.json`, the
   first workspace-trust dialog). A probe answers what a path is or it
   stops the run: only "no such file" (ENOENT, ENOTDIR) reads as absent,
   and any other error, a non-zero exit or a missing answer is a stop,
   never a "no". Two probes still read every failure as "no", both the
   root `test -S` of the account's user-manager bus in
   `tools/fabric/provisioning/carrier_step.py`: in `start`, before the
   carrier starts, it leaves the account installed and says it is not
   started, which a re-run completes; in `leave_dormant`, for a moved
   account, a failed probe is read as no user manager, and the account
   is left dormant without its units being stopped.
7. GitHub's host keys are installed from the committed published set
   (`runtime/provisioning/github-host-keys` and its fingerprints, checked
   by `tests/static.sh`), never from `ssh-keyscan`; a rotation is a
   reviewed change against docs.github.com.
8. On a Qubes AppVM nothing about accounts is done in the TemplateVM:
   packages there, account records under `/rw/config/agent-fabric/accounts/`
   (`persist-accounts.sh`), everything else under `/home/<login>`. The
   fabric's host contract is the command list in `platform/README.md`,
   installed from `pkg_for` in CI so the map is proven by use.
9. **`heavy` is the host's memory, and every memory-heavy job takes it**
   — a backend suite, a stack bring-up, an app build, a large cargo build,
   in any project, with `--label <job>`; `--need-mem` is checked under the
   lease. A name is a resource, not a job. `full-suite` is the host's
   CPU and timing headroom for a full local test run: `tests/run.py`
   holds it in its own process (the same flock), waiting for it, for a
   run of every section, and a partial run,
   CI and `AGENT_FABRIC_SUITE_LEASE=0` skip it (A 2026-10-19).
   `cpu` is the host's cores, held in N slots (`cpu.1` … `cpu.N`, N per
   host in `policies/host-load.json`, default `max(1, nproc // 4)`), each
   with a thread budget of `nproc // N` handed to its child: shims in
   `/usr/local/bin` take it for cargo's and dotnet's building and testing
   subcommands, `tests/run.py` for any local run after `full-suite`,
   waiting up to 1500 s; `heavy` before `cpu`, a slot's child never waits
   on another, CI and `AGENT_FABRIC_CPU_LEASE=0` skip it (A 2026-10-28).
   The cargo shim also passes the host's `cargo_need_mem_mb`
   (`policies/host-load.json`) as `--need-mem`, so a build does not
   start into a host already short of memory; it keeps `cpu` and takes
   no `heavy` (A 2026-12-08).
   On an account with a rustup pin, tools_install's `~/.local/bin/cargo`
   wrapper, which comes before `/usr/local/bin` on PATH, hands cargo to
   that shim with `AGENT_FABRIC_CPU_TOOLS` set to the account's
   `~/.cargo/bin`, and the shim runs the rustup cargo, not `/usr/bin/cargo`
   (A 2026-12-09). With its payload missing the forwarder's own fallback
   runs the same cargo unleased (A 2026-12-30).
10. `fabric-lease` fails fast by default (exit 75); every refusal ends with
    `fabric-lease: reason=<r>` on stderr, a contract pinned by
    `tests/test_fabric_lease_cli.py`. It needs no privilege; the directory is
    root's, made at every boot by provisioning.
11. The lease directory, the tool and the rule are the fabric's; which
    targets take which lease with what memory floor is the project's, in
    the lane owning its build entrypoints.
12. `moveto` is host tooling under `/usr/local`, not the product;
    `bin/fabric-status` reports its drift from this repository. It goes one
    way: an account with sudo can become a role account; a role account
    can become nothing.
13. **Build output belongs to the job that holds its tree.** Every
    account runs `agent-fabric-tidy.timer` daily, installed by bootstrap.
    It removes `target/` and `node_modules/` from every checkout that no
    active, queued, paused or blocked job holds, under the keep rules of
    `leave_targets`. A main clone (`~/projects/<id>`, its `.git` a
    directory) is the exception: only an active job holds it, whichever
    field names it, or a process of the account standing in it (a
    process table that cannot be read holds it too); a linked worktree
    stays held by any active, queued, paused or blocked job, unless
    only jobs that are not active name it and its checked-out commit is
    on the remote default branch as last fetched: its work has landed,
    and a later job recorded against the copy holds no build there, so
    it is released as a main clone is, a process standing in it still
    keeping it. A head not on that branch, or a branch that cannot be
    read, keeps it held; tidy fetches nothing (A 2026-12-15). Each run
    that reaches the checkouts names every one it looked at, "no build
    output" where there is none, so a run that frees nothing can be
    checked (A 2026-12-01).
    `fabric-jobs switch` cleans the left job's cargo
    `target/` directories (ADR-037 §5 rule 10); its `node_modules/`
    waits for the daily run. The daily run measures a held tree's output
    and never removes it; the idle sweep, ADR-037 §5 rule 10's
    `fabric-jobs tidy --idle` every 15 minutes, removes build output no
    process holds and nothing changed under for 3 hours (15 minutes under
    10% free), whatever job holds its tree (A 2026-12-18). The daily
    run warns at 85% of the filesystem under
    `~/projects`. Output from a job closed after the day's run, if the
    idle sweep has not taken it, waits for the next run, up to a day. The coordinator reads the disk with
    `fabric-ctl all disk` and the machine row of `fabric-ctl all status`
    (A 2026-11-17).
    The daily tidy never removes a build directory in use (A 2026-12-03):
    a process of the account standing anywhere in the checkout that holds
    it (a build at its crate, a subagent in its worktree), or holding a
    file under it open, mapped or running from it (A 2026-12-19), keeps it, and the kept line
    names that process when it was found in the checkout or by an open
    file; a process table whose open files cannot be listed keeps
    everything. `switch` applies the same check to the left job's
    targets, but the session that runs it is leaving the job and stands
    in its worktree, so its own tree does not count as a user (A 2026-12-03):
    `switch` and its parents, up to the top of their pid namespace, never
    keep a target by standing in the checkout or by an open file; the
    harness's other descendants (its MCP servers, the inbox watch, a
    shell) do not keep one by standing in the checkout, and still keep it
    by a file under it open, mapped or running from it (A 2026-12-19), a build the session
    started. A process standing inside the target, a held `.cargo-lock`
    and any process outside the session's tree keep it as before. When
    no session is found above `switch`, or its chain cannot be read, only
    `switch` and its parents are exempt, so any other process of the
    session standing in the checkout keeps the target. A
    full disk is said, not found by a red suite: each account's control
    agent reports the filesystem holding its `$HOME`, low under 10% free
    to an unprivileged writer, and the coordinator's
    `agent-fabric-disk-alarm.timer`, installed by bootstrap, sends one
    message per filesystem and episode of a low disk, naming every low
    account on it (ADR-029 §5 rule 21).
14. **A host that holds more than one agent has exactly one operator,
    an agent of its own named `operator-<host id>`** (A 2026-12-02):
    the login its registry entry names `operator`, holding sudo and the
    fabric checkout, placed there like any agent. It is never another
    agent's second job. A host whose operator is still an older login
    is named in lint's transition list with that login, until the
    commit that makes its own agent the operator removes the entry;
    lint (`tools/fabric/lint.py`) refuses any other multi-agent host
    whose operator is not `operator-<host id>`. Every host's operator
    holds the narrow `host-operator` role, which runs the host and
    changes no role's definition, not a fabric-coordinator holding
    (operator-fabric-h2 stays a fabric-coordinator holder until its own
    job moves it); the
    coordinator signs beside it (ADR-009 rule 10, whose amendment sets
    the order in which develop-qzapp's `user` gives way to
    operator-develop-qzapp) (A 2026-12-20). On a host the coordinator
    is placed on, hostexec runs locally as the caller, so the
    coordinator keeps its own sudo there; the host's work goes to the
    operator by REQUEST (A 2026-12-22).
15. **Each account's memory is bounded by its slice** (A 2026-12-08):
    every `user-<uid>.slice` on a host carries `MemoryMax` from that
    host's `account_memory_max` in `policies/host-load.json`; a host
    without one has no cap. No `MemoryHigh`: with swap full, reclaim
    stalls every process of the account, its session with the build.
    `systemd-oomd` stays off: it kills a whole harness unit. Past the
    cap the kernel kills the largest process of that account, which
    the harness unit survives (`OOMPolicy=continue`). The cap is made
    and made to survive a reboot by `fabric-host <host> persist`
    (`persist_host_settings.py`), and read back as `memory.max` on the
    slices already running, not as the drop-in's presence.

16. **A harness unit outlives a process the OOM killer takes from it**
    (A 2026-12-08): `runtime/control/agent-fabric-harness.service`
    carries `OOMPolicy=continue`, so a killed build fails as a tool
    call and the session stays. The unit carries no `MemoryHigh` or
    `MemoryMax` of its own: reclaim with swap full stalls the session
    with the build, and a per-unit bound does not bound the sum across
    accounts. `systemd-oomd` kills a whole descendant cgroup, which is
    the harness unit, so it is never pointed at the user slices while
    a session runs in one. Where the bound on memory goes instead is
    the account quota of §2.

17. **Provisioning batches its calls only inside the account's own
    shell** (A 2026-12-12): calls are folded into one when they run as
    the account (`sudo -n -u <login> -H env -i …`, one login shell, or
    one `fabric-python -I` probe, each answer tagged and every tag
    checked). This is the worker's own `sudo -u` under rule 1, not a
    tool's. What runs as root (creating the account, its groups, the
    ownership of its home) stays the separate commands it is: no new
    root helper is written to save calls, and nothing is ever batched
    into one root script, which would run the account's network
    fetches and installers as root. A probe that needs no root runs as
    the account. A proposal to cut provisioning's sudo calls further
    answers this rule first.

## 6. Consequences

- A killed holder releases its lease; a harness ending a timed-out call
  with KILL to the wrapper alone would free the lease under a running
  suite — not observed, the shape to settle if it is. A `cpu` slot a
  shim takes is the exception: the tool is exec'd with it and its
  children inherit it, so the slot is freed only by the last of them,
  and `--who` calls a slot whose holder is gone an orphan (§5 rule 9,
  the `cpu` amendment's item 6). `tests/run.py` holds its slot in its
  own process, close-on-exec, as it holds `full-suite`, and shares
  that open shape.
- The lease serialises two accounts and does nothing about one; the quota
  layer is what would.
- Every account on a host must have pulled a new worker before it reaches
  that account (seen live,
  `docs/live-checks/2026-09-16-hostexec-local-backend.md`).

## 7. Future Evolution

- The ssh backend is read back on a real second host, `fabric-h2`
  (A 2026-11-11); a command as a placed account there (`--as`) waits
  for its first account.
- The account quota is built (A 2026-12-08) as `MemoryMax` alone; a
  `CPUWeight` per account waits for an incident that needs it. The later crash
  (`docs/live-checks/2026-09-25-develop-qzapp-crash.md`) leaves two
  shapes to the project: a lighter stack profile, or the stack brought
  up under a lease with a memory floor. Whether it was
  memory is settled only in dom0, not yet read.
- **A shared Android SDK and Gradle cache** for Flutter logins is planned
  and **deferred by the owner** until a second Flutter login
  needs it: the SDK under `/usr/local/share/android-sdk`, a read-only
  shared Gradle dependency cache with a small writable `~/.gradle` per
  login, the SDK licence accepted by the owner, never an agent.

## 8. Decision Status

Accepted and in force: host execution and the host lease.

## References

- `runtime/hosts/registry.json`, `runtime/hostexec/` (`hostexec`, `worker`,
  `tests/test_hostexec_cli.py`), `bin/fabric-host`.
- `runtime/provisioning/README.md`, `runtime/provisioning/platform/README.md`,
  `runtime/provisioning/moveto/README.md`, `new-agent.sh`,
  `persist-accounts.sh`, `github-host-keys`; the worker and its read-backs,
  `tools/fabric/provisioning/worker.py` and `verify.py`.
- `bin/fabric-lease`, `tests/test_fabric_lease_cli.py`.
- The live checks in Evidence. ADR-002 (placement is not identity),
  ADR-009 (account operations through the control plane).

## Amendments

The body above reads current; each change's full note is in [history/ADR-010-amendments.md](history/ADR-010-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-09-30 | Doppler is retired: the coordinator keeps its own store, a parent's | §2, §5 rule 1 |
| 2026-10-19 | full-suite: one full local test run per host | §5 rule 9: a second named resource, the host's CPU and timing headroom, which a full local test run waits for |
| 2026-10-28 | cpu: N heavy builds and suites at a time per host | §5 rules 9-11: N slots with a thread budget each, taken by shims ahead of cargo and dotnet and by tests/run.py |
| 2026-11-11 | The ssh backend read back on fabric-h2, the second host | §7 |
| 2026-11-17 | Build output belongs to the job that holds its tree | §5 rule 13: the daily tidy, switch, and the coordinator's disk reads |
| 2026-12-01 | Only an active job holds a main clone; tidy names every checkout it looked at | §5 rule 13 |
| 2026-12-02 | One operator per multi-agent host, an agent of its own | §5 rule 14 |
| 2026-12-03 | A build directory in use is never tidied; a low disk raises an alarm | §5 rule 13 |
| 2026-12-03 | Switch keeps a target in use; the session running it does not count | §5 rule 13: switch applies tidy's in-use check, exempting its own session's tree as built by #770 and #774 |
| 2026-12-04 | One low-disk message per filesystem and episode | §5 rule 13 (#773, j204) |
| 2026-12-05 | The backend follows the host it runs on; ssh null elsewhere is refused | §2 (#780, j183/j186) |
| 2026-12-08 | A harness unit outlives an OOM-killed process and carries no memory cap of its own | §5 rule 16 (#826, j1360/j1361) |
| 2026-12-08 | The account quota: MemoryMax per account slice, persisted; a memory floor on the cargo shim | §2, §5 rules 9 and 15, §7 (j1362) |
| 2026-12-09 | A rustup account's cargo reaches the cpu shim through a per-login wrapper | §5 rule 9: the October rejection of a per-login shim is narrowed (#834, j1362, j1397) |
| 2026-12-12 | Provisioning's privileged surface: batching only inside the account's own shell; a probe error stops the run | §5 rule 6: what a probe's error means; §5 rule 17 (#663, j168, j73) |
| 2026-12-15 | A landed worktree is held only by an active job | §5 rule 13: a linked worktree whose head is on the remote default branch is released like a main clone (j1469) |
| 2026-12-18 | Held build output is swept when idle | §5 rule 13: a held tree's output is no longer kept for good: the idle sweep (ADR-037 §5 rule 10, A 2026-12-18) removes what no process holds and nothing changed under for 3 h (15 min under 10% free); the daily tidy's rules are unchanged |
| 2026-12-19 | the keep for a mapped file is stated for every run | §5 rule 13: a build directory is kept for a file under it open, mapped or running from it, in plain tidy and `switch` as well as `--idle` (#908, #909 round 1 F5) |
| 2026-12-20 | A host's own operator holds a narrow role | §5 rule 14: the `operator` role, not a coordinator holding; develop-qzapp's sequence is ADR-009 A 2026-12-20 (j1218) |
| 2026-12-22 | The narrow role is host-operator; the coordinator keeps its own sudo on a host it reaches locally | §5 rule 14: the role's slug is `host-operator`, held by every host's operator, operator-fabric-h2 included in a later job; on the coordinator's own host it keeps its sudo and sends host work by REQUEST (j1218) |
| 2026-12-30 | The cpu forwarder's fallback runs the account's cargo | §5 rule 9: A 2026-12-09's last accepted bypass is struck; the fallback honours `AGENT_FABRIC_CPU_TOOLS` (#964, j270, j1716) |
