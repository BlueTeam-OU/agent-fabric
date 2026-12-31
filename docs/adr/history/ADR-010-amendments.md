# ADR-010 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-30 — Doppler is retired: the coordinator keeps its own store, a parent's

Doppler is removed (ADR-038, agent-fabric #69): what the coordinator keeps is its own store and the provisioning of each child's, not Doppler administration.

### Amendment 2026-10-19 — full-suite: one full local test run per host

§5 rule 9. With the host's load near 90 on 10 cores (2026-10-19), a
full `tests/run.sh` failed timing-sensitive suites that pass alone
(test_launch, test_new_agent, test_section_groups, test_self_kill_guard,
test_roots_readers, test_fabric_lease_cli) for every account that ran
one, so a red full run had stopped meaning a defect. A full local run
now takes `full-suite` and waits for it (`--wait`, against rule 10's
fail-fast default, on purpose: a queued run is the point). The run
holds the lock in its own process, through lease.py's functions, not
under the fabric-lease wrapper: the wrapper runs its command in a
process group of its own, so a KILL to the caller's group would end
the wrapper and free the lease while the suites ran on. CI,
partial runs and the opt-out are untouched.

### Amendment 2026-10-28 — cpu: N heavy builds and suites at a time per host

§5 rules 9-11, §6. Accepted by the owner 2026-10-28, choosing each
recommendation put to them: "N=2, 5 threads each", "Root shims in
/usr/local/bin", "25 minutes". **The owner's ask, 2026-10-26:** the host sat at load
~110 on 10 vCPU; heavy builds and suites (cargo, dotnet test,
tests/run.sh) take a host-wide lease so only N run at once. Measured
2026-10-28 09:48Z on develop-qzapp: load 22 with one full agent-fabric
run (python-dev-03, holding `full-suite`) and 255 `fabric-python`
processes, MemAvailable 18 of 32 GB. `full-suite` already makes full
agent-fabric runs one at a time; nothing bounds a cargo or dotnet build,
a partial run, or the threads one run starts: cargo builds `-j nproc`,
`tests/run_python_suites.py` runs `AGENT_FABRIC_TEST_JOBS`, default
`os.cpu_count()`, so three runs on 10 cores keep about 30 threads
runnable each. A lease that counts runs and leaves each run its whole
machine still multiplies. The design bounds both.

**1. A third named resource, `cpu`, held in N slots.** The slots are
the files `cpu.1` … `cpu.N` in the lease directory, each the same
flock and holder record as any lease. Taking `cpu` tries each slot
without blocking; with all held it polls every 2 s with jitter, so the
order is not first-come (said, not fixed: a queue file is more machinery
than the observed need). `fabric-lease cpu --who` prints every slot.
N per host is `policies/host-load.json` (the registry records placement
and nothing else, rule 2), default `max(1, nproc // 4)`; develop-qzapp:
**N = 2**.

**2. A slot carries a thread budget.** J = `nproc // N` (5 on
develop-qzapp). The holder's child gets `CARGO_BUILD_JOBS` and
`DOTNET_PROCESSOR_COUNT` at J, or at the caller's own value when that
is a number from 1 to J-1 (any other value, higher included, becomes J
without a line); `AGENT_FABRIC_TEST_JOBS=J` when unset (lowered to J
when higher, with a line); `MAKEFLAGS=-jJ` when unset; and
`FABRIC_CPU_SLOT=<k>/<N>`. The variable outranks cargo's own
configuration, so a project's `build.jobs` below J is raised to J. The dotnet variable bounds a build to J
projects at once and sets `Environment.ProcessorCount`, so no `-m:J` is
added; and the switches of item 6 leave no node or compiler server
behind (read back in
`docs/live-checks/2026-10-28-dotnet-cpu-slot.md`).

**3. Which commands.** cargo `build b test t check c clippy run r bench
doc install nextest llvm-cov`; dotnet `build test publish run pack`;
`tests/run.py`, full and partial. Everything else passes straight
through (cargo fmt, metadata, tree, --version; dotnet new, add,
restore, --info). Flutter keeps its own lease; `heavy` stays the host's
memory and a memory-heavy job takes both, `heavy` first.

**4. How: shims ahead of the tool, not a wrapper the agent types.**
`/usr/local/bin/cargo` and `/usr/local/bin/dotnet`, installed as root
by provisioning (as `fabric-python` is), take the slot and run
`/usr/bin/<tool>` by absolute path. `/usr/local/bin` precedes `/usr/bin`
on every login's PATH, so the shim covers launched sessions, their
subagents, a plain `claude` and a person's shell alike, with nothing for
a project to wire. `tests/run.py` takes the slot in its own process, as
it holds `full-suite` (amendment 2026-10-19), after `full-suite` — one
fixed order, so two runs never hold one each and wait on the other.
Rejected: a wrapper the agent types (`fabric-lease heavy -- cargo …`,
rule 11's call sites): gzapp's Makefile takes `heavy` for its own
targets, no cargo project (InterWeave, agent-fabric-gateway, herdr)
takes anything, and a `dotnet test` typed past the Makefile is unleased; a
per-login `~/.local/bin` shim, an install per account that rustup's
`~/.cargo/bin` can precede; the account quota (`CPUWeight`), which
shares the cores fairly and leaves every thread runnable — still the
next layer, for the run nobody wraps.

**5. Nesting, CI and opting out.** A shim that finds `FABRIC_CPU_SLOT`
set runs the tool directly: a cargo test that runs cargo, or a suite
that builds, never waits on its own slot. `CI` set passes through.
`AGENT_FABRIC_CPU_LEASE=0` passes through with one line on stderr.
`/usr/bin/cargo` named by path bypasses the shim: accepted, said here.

**6. Holding.** The shim takes the slot and then `exec`s the tool with
the slot's descriptor inherited, so the tool keeps the recorded pid and
the kernel frees the slot only when the last process holding the
descriptor exits. A KILL to the tool alone therefore cannot free the
slot while its children still burn the cores, the shape §6 leaves open
for every other lease, which closes its descriptor because a leftover
process must not keep the host's *memory*; for cores the opposite is
wanted. What would outlive a build and keep the slot is switched off in
the tool's environment: `MSBUILDDISABLENODEREUSE=1`,
`DOTNET_CLI_USE_MSBUILD_SERVER=0` and `UseSharedCompilation=false`
(MSBuild nodes, the MSBuild server, the Roslyn compiler server). Should
something still inherit it, `fabric-lease cpu --who` names a slot whose
recorded pid is gone `(orphan: a child still runs)`, so a stuck slot is
seen rather than guessed. Rejected: holding in the shim with the tool as
a child, which a KILL to the shim frees under a running build; and
`fcntl` byte-range locks in one file, which POSIX releases when any
descriptor on the file closes, across this very exec.

**7. Waiting, and what the agent sees.** The shim waits, up to
`AGENT_FABRIC_CPU_WAIT` seconds, default 1500, against rule 10's
fail-fast default as `full-suite` does: a queued build is the point.
On stderr, once at the start of a wait and every 60 s:
`fabric-lease: waiting for cpu (2/2 held: python-dev-03 tests-run 4m, rust-ui-dev-01 cargo test 1m)`;
once on the grant: `fabric-lease: cpu slot 1/2 after 41s, jobs=5`;
on the deadline, exit 75 with `fabric-lease: reason=timeout` and the
holders. A foreground tool call ends at its own timeout first; the team
rule gains one line: a heavy build or suite runs in the background.

**Measured, with a control.** The rollout is read against the morning
it answers, not argued. The workload is fixed: `tests/run.sh python` on
one pinned commit, alone on an idle host (the lower bound), then beside
three contenders (a cargo build of InterWeave, a `dotnet build` of
gzapp, a second run), unleased and then leased. What is read is the
measured run's wall time and pass rate and the time until all four
end, with load and `/proc/pressure/cpu` every 60 s. Leasing should cost
the measured run some queueing and save more in total and in red runs;
a leased case that passes without the planted contention measures
nothing. Kept if, at the 95th percentile, load stays under 2 × nproc,
CPU pressure `some` under 60 %, the control has no load flake, and the
measured run is within 1.5 × its idle time; otherwise N and the thread
budget are tuned in `policies/host-load.json`, not in code. The
read-back goes to `docs/live-checks/` beside the dotnet one (item 2).

**Build split.** The slots in `tools/fabric/lease.py`, the shim and its
provisioning step, and their tests: python-dev, inside its entry.
`tests/run.py`, `policies/host-load.json`, this record, the team line
and the dotnet read-back: fabric-coordinator.

### Amendment 2026-11-11 — The ssh backend read back on fabric-h2, the second host

§7 said the ssh backend of hostexec had never been read back on a real
second host, and that the first such host would get its own live check.
That host is `fabric-h2`, a VM on the Proxmox node s13337 (ADR-064
rule 1, A 2026-11-11). Its registry entry names `op@192.168.200.79`.
`fabric-host fabric-h2 check` answered as `fabric-h2`, and `fabric-host
fabric-h2 run` ran as `op` on the pinned Python, from that host's own
checkout (`docs/live-checks/2026-11-11-fabric-h2-registered.md`). The
control was the same call before the entry existed, which was refused
as an unknown host. `--as <login>` is not read back. No account is
placed there. `op`'s sudo first asked for a password, which the worker's
`sudo -n` cannot give. The owner then installed a NOPASSWD sudoers entry
for `op`, and `sudo -n` succeeded over the backend the same day.

Written by fabric-coordinator as job j706.

### Amendment 2026-11-17 — Build output belongs to the job that holds its tree

Rust `target/` directories filled /home on develop-qzapp twice, on
2026-10-20 and on 2026-11-13 (j841). The pieces that answer this were
built without a rule here. They are:
- the daily `fabric-jobs tidy` timer on every account (1d20e23dd, j439);
- the switch-time clean (ADR-037 §5 rule 10);
- the measurement of held trees and the 85% warning, from python-dev-03
  (cd36f7d1d, j146).

Rule 13 states the division. A tree an open job holds keeps its output.
Every other tree loses it within a day. The coordinator reads the disk
through the control plane, never from a journal.
`docs/live-checks/2026-11-17-build-output-tidy-readback.md` is the
read-back on the three accounts with the largest targets. It found the
timer running and succeeding on each, and about 160G that tomorrow's
run would remove, all from jobs closed after today's run or left in
use. Why `switch` did not clean two of those trees is open, with
python-dev.

Written by fabric-coordinator as job j841.

### Amendment 2026-12-01 — Only an active job holds a main clone; tidy names every checkout it looked at

Two findings from the rust accounts after the 2026-11-17 read-back.
rust-services-dev-01 (REPLY 01a2074a) found that a job with no worktree
of its own names the project's main clone as its working copy, so any
queued read-back job kept that clone's whole build output for as long
as it waited. rust-ui-dev-01 (REPLY 01a207f5) found that a run named
only the checkouts with output, so a run that freed nothing could not
be told from one that looked at nothing.

Rule 13 now says that only an active job holds a main clone, whichever
field of the job names it. A process of the account standing in the
clone still holds it: a build or a shell there is work in progress, and
an idle shell keeping a clone is the safe side. So does a process table
that cannot be read. A linked worktree stays held by any active,
queued, paused or blocked job, as before; a delivered job holds
nothing. Every run that reaches the checkouts names how many it looked
at (its second line, after the job list) and gives each one without
output a line.
python-dev-03 built both as j199 (#744). The read-back is
`docs/live-checks/2026-12-01-tidy-main-clone-and-scanned-list.md`.

Written by fabric-coordinator as job j1063.

### Amendment 2026-12-02 — One operator per multi-agent host, an agent of its own

§5 rule 14. A host that holds more than one agent has exactly one
operator, and it is an agent of its own named `operator-<host id>`.
The registry's single `operator` string already allowed only one; the
new half is that the operator is its own agent, not a login that also
does other work. Lint (`lint_rules/shape.py`, `one_operator_findings`)
refuses a multi-agent host whose operator is not `operator-<host id>`,
except the hosts in its transition list, each with the one login it
keeps until its own agent takes over. An entry for a registered host
that no longer needs it (already compliant, or down to one agent) is
itself a finding, so none outlives its need; adding one is a reviewed
commit to that file.

The two in transition today: develop-qzapp, whose operator is `user`
(also the coordinator; `operator-develop-qzapp` is a later job), and
fabric-h2, whose `op` gives way to `operator-fabric-h2`, placed there
on 2026-12-01 (j1216, ADR-048 A 2026-12-02).

Why: the owner, 2026-12-02, "the rule is one operator for each host
... for every host that allow more than one agent", and asked which
reading, "Exactly one, own agent". The name follows the owner's word
of the same day for fabric-h2's: "operator-" and the full host id.

Written by fabric-coordinator as job j1216.

### Amendment 2026-12-03 — A build directory in use is never tidied; a low disk raises an alarm

§5 rule 13. Two additions to the daily tidy and the disk reads.

A build directory in use is kept. The old rule kept a `target/` only
when a process stood *inside* it, so a build that stands at its crate
and holds its outputs open, or a subagent in its worktree, did not
protect it: rust-ui-dev-02 reported (REPLY 01a237bd) that a bare
`fabric-jobs tidy` listed a running subagent worktree's target for
removal. A process of the account standing anywhere in the checkout
(the nearest directory above the build directory with a `.git`), or
holding a file under it open or running from it, now keeps it, and the
kept line names `process <pid> (<comm>)` when the process was found in
the checkout or by an open file, in the dry run too (a process inside
the target, or a held `.cargo-lock`, keeps the older line). A process
table whose open files cannot be listed keeps everything, as an
unreadable process table already did.

A low disk is said. `/home` on develop-qzapp filled on 2026-10-20 and
2026-11-13 with cargo `target/` directories (rust-ui-dev-01 167G,
rust-ui-dev-02 64G, p2p-network-dev-01 49G on 11-13), and each
time it surfaced as "No space left on device" in some suite. Each
account's control agent now reports the filesystem holding its `$HOME`
(a `space` section of `status`, a `disk_low` flag in its state record):
low under 10% of its blocks free to an unprivileged writer, unknown
(never "not low") when it cannot be asked. On the coordinator,
`agent-fabric-disk-alarm.timer` (every 5 minutes, installed by
bootstrap) reads every account's state record and sends one INFO per
account and episode, which lasts from the first low record to the first
that is not low.

Rejected: a df threshold kept in `runtime/control/config.json`. The
constant lives with the rule in `control/space.py`, and a configurable
threshold is a change for when one host needs another value.

python-dev-03 built both as j206 (agent-fabric #761), and the units'
install as a supply onto fabric-coordinator's branch. Read back on
2026-12-03 (`docs/live-checks/2026-12-03-disk-fence-space-and-disk-low.md`): every account of
both hosts reports its disk, none low. Not measured: a low reading and
the alarm's message, which no host was full enough to give; the in-use
rule on a live build (held by `tests/test_jobs_tidy.py`); and the
timer's installation, which follows this branch's merge and the
coordinator's bootstrap.

Written by fabric-coordinator as job j841.

### Amendment 2026-12-03 — Switch keeps a target in use; the session running it does not count

§5 rule 13. The earlier 2026-12-03 amendment gave the daily tidy its
in-use check and said `switch` did not apply it yet. It does now, built
by python-dev-03 in two steps.

#770 (j210) made `switch` keep a left job's target that a process of the
account stands over anywhere in its checkout, or holds a file under
open, as tidy does, exempting the session running `switch` and its
parents: that session is leaving the job and stands in its worktree
(ADR-022 rule 12), so without the exemption no switch would clear
anything. Measured live afterwards, it still kept every target: the
harness's other children (its MCP servers, the inbox watch, an idle
shell) stand in the worktree too, and `switch` is only one more child
of the harness. A parent that is pid 1 of a pid namespace (bwrap, a
container) also escaped the parent walk.

#774 (j211, j212) closed both. The parent walk goes up to pid 1 of the
namespace. The session is the nearest harness process above `switch`;
it and its descendants are exempt from standing in the checkout only,
and one of them holding a file under the target open, or running from
it, keeps the target, since that is a build the session started. When
no session is found, or the chain breaks, only `switch` and its parents
are exempt, so any other process of the session standing in the
checkout keeps the target: an unknown session exempts nothing more. A
process standing inside the target, a held `.cargo-lock`, and any
process outside the session's tree keep the target as before.

Rejected: exempting every process of the account standing in the
worktree. A build or a subagent the operator started there by hand is
a user of the output, and the session's tree is what `switch` can tell
apart from it.

Evidence: #774's dry run from a session standing in its worktree, where
11 processes of the account stood in it and 10 were in the session's
tree, turned "kept ... process 946100 (bash) stands in the checkout"
into "would remove". Its cases in `tests/test_jobs_switch.py`, with
mutations that fail only the case meant for each. Not measured: a full
`fabric-jobs switch` end to end, and a bwrap or container run (only
`unshare -p`).

Written by fabric-coordinator as job j1241.

### Amendment 2026-12-04 — One low-disk message per filesystem and episode

The disk alarm of A 2026-12-03 sent one INFO per account and episode;
31 accounts share `/home` on a host, and its filling sent 31 INFOs.
python-dev-02's j204 (#773) groups the state records by host and the
new optional `disk_fs` ("major:minor" of `$HOME`'s `st_dev`), a record
without it by its host alone, and sends one message per group and
episode naming every low account. The code merged first; this amendment
brings the rule 13 and ADR-029 §5 rule 21 to it, at python-dev-02's request. Written by
fabric-coordinator as job j18.

### Amendment 2026-12-05 — The backend follows the host it runs on; ssh null elsewhere is refused

§2 read the backend off the registry row alone: `ssh: null` meant local.
A row is the same file on every host, so `hostexec develop-qzapp` from
fabric-h2 ran its command on fabric-h2 (develop-qzapp's row is `null`),
which cost p2p-network-dev-01 a wrong diagnosis (j8, 2026-12-04); and
fabric-h2's operator reaching its own host took the ssh backend, which
the coordinator-pinned key refuses (ADR-048). python-dev-04's j183 and
j186 (agent-fabric #780) choose the backend by where the process runs:
the host it runs on is local whatever its row says, another host goes
over its row's ssh destination, and another host with `ssh: null` is
refused with exit 2, naming it. This amendment brings §2 to that code,
at python-dev-04's request (REPLY 01a242d1, review of #780 F8). Written
by fabric-coordinator on job j39's branch.

### Amendment 2026-12-08 — A harness unit outlives an OOM-killed process and carries no memory cap of its own

At 11:18Z a host-wide OOM on develop-qzapp killed one rustc in
rust-ui-dev-01's harness unit. systemd's default `OOMPolicy=stop` read
the kill as the unit's own end, result `oom-kill`, and the Claude
session went with it. python-dev-01's j1360 (agent-fabric #826) set
`OOMPolicy=continue` in the unit template; a controlled OOM in two
scratch user units on systemd 258 read it back: `stop` ended
failed/oom-kill, `continue` stayed active with the killed child at 137
(`docs/live-checks/2026-12-08-harness-oom-policy.md`). A global OOM in
a real harness unit was not provoked. The same record weighs a cap on
the unit and refuses it: `MemoryHigh` stalls the session with the build
when swap is full, `MemoryMax` per unit does not bound the sum across
accounts that ran the host out, and oomd kills the whole unit. The
bound belongs to the account quota (§2), which j1362 carries. New §5
rule 16 (numbered 15 on its branch; j1362's quota, merged first, holds 15). Written by fabric-coordinator as job j1361.

### Amendment 2026-12-08 — The account quota: MemoryMax per account slice, persisted; a memory floor on the cargo shim

At 11:18Z on 2026-12-08 a host-wide OOM on develop-qzapp (31G RAM, swap
9G: 8G zram and 1G disk, full) killed a rustc in rust-ui-dev-01's
harness unit, which had reached 17.3G, and the session with it (the
unit's `OOMPolicy` was then `stop`; it is `continue` since #826). It was one build
(rust-ui-dev-01, REPLY 01a256fe): Gradle `assembleDebug` with
cargo-ndk, `CARGO_BUILD_JOBS` unset, so 10 jobs. The cpu shims
(A 2026-10-28) were not installed on the host (python-dev-04, REPLY
01a25631), and the per-slice caps the owner applied by hand on
2026-10-04 (MemoryHigh 10G, MemoryMax 12G, oomd on) were lost at the
2026-12-01 reboot: an AppVM keeps only `/rw`
(`docs/live-checks/2026-12-08-harness-oom-policy.md`, j1361).

A floor checked when a build starts would not have stopped a build
that grows after it; a per-account bound would. The owner chose, on
2026-12-08 in the coordinator's session (j1362), among the
recommendations:

- `MemoryMax=12G` on each account slice, **no MemoryHigh**: with swap
  full, throttling stalls the whole account, the session included;
- `systemd-oomd` **off**: its swap rule (90%) fires at once with swap
  full and kills a whole harness unit;
- the cargo shim **keeps `cpu`** and adds a memory floor (`--need-mem`,
  6144 MB: python-dev-04's 3.6G at 5 jobs, a floor of a build that did
  not finish, plus margin); `heavy` would allow one build host-wide.

Rejected: a cap on the harness unit (j1361: it bounds one unit, not the
account, and stalls or kills the session with the build); the
10G/12G pair as it was (the throttle above).

Not measured: the true peak of a large build (python-dev-04's j201
takes it in a quiet window), so 12G may kill a legitimate build; and a
reboot with the cap persisted (read back at the next boot). The values
are in `policies/host-load.json`; the persist step and the shim read
them. Written by fabric-coordinator as job j1362.

### Amendment 2026-12-09 — A rustup account's cargo reaches the cpu shim through a per-login wrapper

§5 rule 9. The cpu amendment (2026-10-28, item 4) rejected "a per-login `~/.local/bin` shim, an install per
account that rustup's `~/.cargo/bin` can precede". It did not weigh one fact: the accounts with a rustup pin
already had a per-login `~/.local/bin/cargo`. tools_install put it there as a link to the rustup proxy, and
`~/.local/bin` precedes `/usr/local/bin` on every login's PATH. When the shims were installed on develop-qzapp
(j1362, after #831), `command -v cargo` found the link on the 7 contributor accounts with the pin, so the root
shim never ran for them; `user` (fabric-coordinator) carries the gateway's pin too, 8 accounts in all, and was
not among that reading. Changing the PATH order would have run `/usr/bin/cargo`, Fedora's 1.100, which has none of the
accounts' rustup toolchains or targets.

BlueTeam-OU/agent-fabric#834 (j1362, built by python-dev-04) made that `~/.local/bin/cargo` a small sh wrapper.
It sets `AGENT_FABRIC_CPU_TOOLS` to the account's `~/.cargo/bin` and execs `/usr/local/bin/cargo`, so the
rustup cargo runs with the slot and the need-mem floor. When `/usr/local/bin/cargo` is missing it runs the proxy
directly: the lease is a load measure, never a reason for a build to fail. rustup and rustc stay links.
BlueTeam-OU/agent-fabric#843 (j1381, python-dev-01) names `AGENT_FABRIC_CPU_TOOLS` as a production interface in
`cpu_shim.py`'s CONTRACT.

This narrows the rejection and does not reverse it:

- The lease is still taken only by the root shim.
- The wrapper takes no slot of its own. It forwards, and it exists only where tools_install already owns a
  per-login cargo.
- The rejection's own reason was not seen. `docs/live-checks/2026-12-09-rustup-cargo-wrapper.md` reads the 8
  pinned accounts, with python-dev-01 as the control: none has `~/.cargo/bin` on a login shell's PATH. On
  rust-ui-dev-01 alone it also read the running harness's PATH (no `~/.cargo/bin`) and `cargo --version` through
  PATH (the rustup 1.98.1, not Fedora's 1.100).

What still bypasses the shim, accepted as `/usr/bin/cargo` named by path is (2026-10-28 item 5):

- `~/.cargo/bin/cargo`, or the toolchain's cargo, named by path;
- a profile that puts `~/.cargo/bin` first (rustup's own installer writes `~/.cargo/env`; tools_install's does not);
- a rustup installed by hand, outside the pin;
- the forwarder present but its payload not (`/usr/local/bin/fabric-python` or the hashed `cpu_shim.py` copy
  missing): the forwarder's own fallback execs `/usr/bin/cargo` and ignores `AGENT_FABRIC_CPU_TOOLS`, so the
  build runs unleased on Fedora's cargo, not the rustup one (`install_cpu_shims.py`).

Written by fabric-coordinator as job j1397.

### Amendment 2026-12-12 — Provisioning's privileged surface: batching only inside the account's own shell; a probe error stops the run

§5 rule 6 and a new rule 17. They record what BlueTeam-OU/agent-fabric#663 (j168, built by python-dev-03,
merged 2026-11-18) decided about provisioning's privileged calls, which until now only the PR and a rationale
slice said.

python-dev-03 measured `new_agent.py` at 50 sudo calls per new account, 18 of them login shells (REPLY
01a1eff2). The owner's REQUEST 01a1eff3, with the correction 01a1eff4, offered four items, and the
decision of 2026-11-18 was:

- **Item 1, built.** Step 4's git reads and writes, and step 10's read-backs, are each one login shell as the
  account, with a tag or a frame per check; a missing, repeated or malformed one stops the step.
- **Item 2, built.** The path probes are one `fabric-python -I` call as the account, not eight `sudo test`
  calls as root. The account owns every path asked about, so the probe needs no root.
- **Item 3, declined.** One root helper for the account setup (`useradd` through `chown`) would widen the root
  surface to save about six execs.
- **Item 4, declined.** One root batch for the whole run would run the account's network fetches and installers
  as root.

In the fixture the run went from 50 sudo calls to 41, and from 18 login shells to 12.

The behaviour change in item 2 was said in the PR and accepted (REQUEST 01a1f04e). `sudo test` had read every
failure as "no", so an unreadable path counted as a missing one. Now only ENOENT and ENOTDIR mean absent, and any
other error stops the run (`PATH_PROBE` in `tools/fabric/provisioning/worker.py`).

Two exceptions were left as they are and declined as jobs:

- The root `test -S` of the user-manager bus in `carrier_step.py` still reads a failure as "no", at two call
  sites, and rule 6 names both rather than hiding them. In `start` its "no" starts nothing and says so, and a
  re-run completes the account. In `leave_dormant`, for a moved account, a failed probe is read as no user
  manager: the account is left dormant and its units are not stopped.
- The test fixture still downgrades `bash -lc` to `-c`, so a real host's profile.d is not exercised by the suite.

The live read-back on a real host is job j982, at j924's first run. It is not done in this amendment.

Written by fabric-coordinator as job j73 (moved from develop-qzapp/user's j981, REQUEST 01a24d81).

### Amendment 2026-12-15 — A landed worktree is held only by an active job

rust-ui-dev-02 (REPLY 01a26deb-d16c-7fd3-955c-a59035efb195) freed 96.2 GiB by hand with
`cargo clean` in the copy of its job j206, whose pull request (InterWeave#894) had merged.
`fabric-jobs tidy --dry-run` had kept that copy whole: a later queued job, j273, was
recorded against it, though j273's work ran on another job's branch and built nothing
there. /home went from 94% to 78% full.

Rule 13 now releases a linked worktree as it releases a main clone, when only jobs that
are not active name it and the commit checked out in it is on the remote default branch
as last fetched (an ancestor of `origin/HEAD`, or of the remote's default branch where
that ref is absent). The work in such a copy has landed, so its build output belongs to
no job: a later job that wants it rebuilds, and a build is cheaper than a full disk.
Uncommitted edits are not build output and are never touched. A process of the account
standing in the copy still keeps it, and the kept line names that process, as for a main
clone. An active job still holds any tree it names, because its session builds there.

What stays held: a head with any commit not on the remote default branch (a branch not
yet merged, or one merged by squash or rebase, which ancestry cannot see: the safe side),
a copy whose remote default branch cannot be read, and any copy git cannot be asked
about. Tidy runs offline on a timer and fetches nothing, so a ref that lags keeps a copy
held until the next fetch, never the other way round. A worktree created for a queued job
and not yet worked on has its head on the default branch and is released; it has no
build output unless someone built there.

Written by fabric-coordinator as job j1469; the build is python-dev's.

### Amendment 2026-12-18 — Held build output is swept when idle

Rule 13 said a held tree's build output is measured and never removed. ADR-037's amendment of the same day adds the idle sweep, `fabric-jobs tidy --idle`, which a 15-minute user timer runs on every account: it reads no job list and removes a `target` or `node_modules` that no process of the account holds and under which nothing changed for 3 hours, or 15 minutes when the filesystem holding `$HOME` has less than 10% free. So a held tree's output is no longer kept for good, and rule 13, where a reader looks for what happens to build output (ADR-037 A 2026-12-03 points here), now says so and points at ADR-037 for the sweep's rules. The daily tidy is unchanged. Found by the review of #906, round 1, F7.

Written by fabric-coordinator as job j1556.

### Amendment 2026-12-19 — the keep for a mapped file is stated for every run

Rule 13 said a target is kept for a file under it open or running from it. Since #908 `live_files` reads `/proc/<pid>/maps`, so a library a process has mapped keeps the target too, in plain tidy and in `switch` as well as `--idle`; ADR-037's amendment of 2026-12-18 records it for `--idle` only. Rule 13 now says "open, mapped or running from it" at both places it lists the files. An earlier commit made the edit under `ADR-Editorial:`; it widens what the rule keeps, so it is recorded here (#909 round 1 F5).

### Amendment 2026-12-20 — A host's own operator holds a narrow role

§5 rule 14. A host's own operator, `operator-<host id>`, holds a narrow
`operator` role: it runs the host (sudo, provisioning, managed
settings, the fabric checkout) and changes no role's definition. It
is not a fabric-coordinator holding. The coordinator signs fleet
actions beside it, from the registry's `coordinator` entry (ADR-009
§5 rule 10, A 2026-12-20). develop-qzapp's `user`, the coordinator,
gives way to operator-develop-qzapp in the four steps that amendment
sets. Lint's transition entry for develop-qzapp goes in the last step,
with the registry change that names the new operator.

Why: the owner, 2026-12-20, asked which role operator-develop-qzapp
holds: "A new narrow role", not fabric-coordinator's third holder as
operator-fabric-h2 is its second. A coordinator holding that also runs
the host would be the "another agent's second job" rule 14 rules out,
seen from the other side.

Not decided here: operator-fabric-h2's role, which stays
fabric-coordinator's second holder until the owner says otherwise.

Written by fabric-coordinator as job j1218.

### Amendment 2026-12-22 — The narrow role is host-operator; the coordinator keeps its own sudo on a host it reaches locally

§5 rule 14. The narrow role the amendment of 2026-12-20 named
`operator` has the slug `host-operator`. `operator` already names the
registry's field, the operator repository and its `operator/` path,
and one word for four things would leave a grep, a lint rule or a
sentence unable to say which one it means. The logins keep the name
`operator-<host id>`.

Every host's operator holds the role. operator-fabric-h2, today
fabric-coordinator's second holder, moves to it in a later job, after
operator-develop-qzapp. fabric-coordinator then has one holder again.

On a host the coordinator is placed on, the coordinator keeps its own
sudo. hostexec runs the worker locally, as the caller, on the host it
runs on (§2, A 2026-12-05), and the coordinator stands on
develop-qzapp. Making
operator-develop-qzapp the operator therefore moves no command to it.
The coordinator's sudo is the Qubes AppVM's default user's, not
something the fabric granted it. The operator holds its own sudo, the
host's `operator_key` and the fabric checkout, and the coordinator
sends it the host's work by REQUEST. Taking the coordinator's sudo
away was rejected for now: every local hostexec run, `new_agent.py`
and `fabric-ctl` included, would then have to reach the operator over
loopback ssh.

Why: the owner, 2026-12-22, asked by the j1218 session. On the
coordinator's sudo: "Keep both". On the slug: "host-operator". On
operator-fabric-h2: "Yes, same role".

Written by fabric-coordinator as job j1218.

### Amendment 2026-12-30 — The cpu forwarder's fallback runs the account's cargo

§5 rule 9. Amendment 2026-12-09 accepted four ways a rustup account's cargo still bypassed the shim. The
last was the forwarder present but its payload not (`/usr/local/bin/fabric-python` or the hashed
`cpu_shim.py` copy missing): the forwarder's fallback exec'd `/usr/bin/cargo` and ignored
`AGENT_FABRIC_CPU_TOOLS`, so the build ran on Fedora's cargo, without the account's rustup toolchains and
targets, not merely unleased.

BlueTeam-OU/agent-fabric#964 (j270, built by python-dev-02 on REQUEST 01a2c7d2, merged 2026-12-30 as
`ee1cbe9fd`) makes the fallback run `${AGENT_FABRIC_CPU_TOOLS:-/usr/bin}/<tool>`, with an empty value read
as unset as `cpu_shim.py` reads it, and its stderr line names the tool it runs
(`install_cpu_shims.py`). `tests/test_cpu_lease.py` pins the three cases: set, the directory's tool runs;
empty or unset, `/usr/bin`'s.

That bullet is struck. The build still runs without a slot when the payload is missing: the lease is a load
measure, never a reason for a build to fail. The other three bypasses of 2026-12-09 stand.

Written by fabric-coordinator as job j1716.
