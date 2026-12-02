# 2026-12-02 — gate 3: the relay-only control ops read back through hostexec

**Decides:** the four RELAY_ONLY_OPS (`interweave`, `-install`, `-start`,
`-stop`) reach an account with no relay through hostexec to bin/fabric-op,
over the local backend (the read on python-dev-02 and -03; install, stop
and start on python-dev-03) and the
SSH one (the two fabric-h2 logins; the read, stop and start, not install). Stop/start over SSH restores a second
host whose only control path is InterWeave. With the operator's agentd and
an account's agentd on `control_carrier: interweave`, the account answered
its asks and the operator's asks; on the account's side the relay's
absence follows from the code under that override, and was not observed
there. This is gate
3's read-back of the relay-only ops; what remains of the gate is the
operator's own decision, which this record does not take.

**Who, from where:** the operator login (`user`, fabric-coordinator) ran
every signed op; python-dev-02 wrote `tests/live_gate3.sh` and
`tests/live_gate3_hostexec_read.py` (commit 4b692c9b4) and this record.
What ran is the shell script at 4b692c9b4; it was ported to Python as
`tests/live_gate3.py` in #759, which removed the shell version.
The fleet's main was cd773ea06. Per command
`FABRIC_CONTROL_CARRIER=interweave`; `runtime/control/config.json` and the
relay were not touched. Targets: python-dev-02 and python-dev-03 only, and
the two fabric-h2 logins for the SSH backend.

## What "SSH backend" meant here

`runtime/hosts/registry.json` places python-dev-02 and python-dev-03 on
develop-qzapp, whose `ssh` is null: hostexec reaches them by its **local**
backend. The REQUEST's SSH path was therefore read as "reached without the
relay through hostexec to bin/fabric-op" for those two, and the SSH backend
itself was read on the fabric-h2 logins, which the registry places behind
`ssh` (below).

## The reads, 2026-12-02 14:04–14:07Z

| op | login | backend | exit | answer |
|---|---|---|---|---|
| `interweave` (normal path) | python-dev-02, python-dev-03 | hostexec to fabric-op (fallback, see below) | 0 | status ok, row `carrier: hostexec`; 0.4.0, pinned, channel ok, both units active, ports covered, mode carrier-only, outbox 0 |
| `interweave`, forced through hostexec | python-dev-02, python-dev-03 | hostexec to fabric-op (develop-qzapp, local) | 0 | the same answer; the answering agentd is a fresh one-shot (uptime 1–2 s), i.e. fabric-op |
| `interweave-mode --mode carrier-only` | python-dev-02, python-dev-03 | the carrier path, answered by each unit's own agentd (uptime 3683 s and 3468 s), not fabric-op | 0 | status `set`, previous `carrier-only`, set_by develop-qzapp/user: a no-op, as asked |
| `interweave`, forced through hostexec | fabric-probe-h2, operator-fabric-h2 | hostexec to fabric-op over **SSH** (registry `ssh` operator-fabric-h2@h2) | 0 | channel ok, mode carrier-only |

No refusal of carrier-only was seen.

### The dual-operator fallback, as measured

On the normal path fabric-ctl printed "InterWeave: the operator's agentd
refused the sends: interweave goes on the relay only" and fell back to
hostexec. The operator's own agentd runs `dual`, whose
`Carrier.refused_ops` is `RELAY_ONLY_OPS`, which holds the carrier read.
So the read's carrier leg was not exercised in this window: it needs the
operator's agentd itself on `interweave` (the j1106 window below). What
the read measured is the hostexec path for an account the send never
reached, which ADR-064 rule 14 prescribes.

## The actions, python-dev-03 only

Run 14:40–14:43Z as the operator from a checkout of origin/main 68f711f87
(#756, hostexec's ssh with `IdentitiesOnly`) with the two scripts of
4b692c9b4 laid over it; the reads above ran on cd773ea06, before #756.
Python-dev-03's session was told first (INFO 01a23716) and the fleet by
broadcast before (01a23717) and after (01a23737). Every action printed
"control_carrier is interweave and <op> cannot ride InterWeave (ADR-064
rule 14): sent through hostexec to bin/fabric-op, one account at a time".
Each fabric-op answer came from a one-shot agentd (uptime 1 s).

| time (Z) | op | login | backend | exit | answer |
|---|---|---|---|---|---|
| 14:40:11 | interweave-install (units up) | python-dev-03 | hostexec local | 0 | `current` |
| 14:40:18 | forced read | python-dev-03 | hostexec local | 0 | both gzcoord units active, carrier-only |
| 14:40:20 | interweave-stop | python-dev-03 | hostexec local | 0 | `stopped`, daemon and client inactive |
| 14:40:22 | forced read | python-dev-03 | hostexec local | 0 | both units inactive, carrier-only |
| 14:40:23 | interweave-start | python-dev-03 | hostexec local | 0 | `started`, both active, check passed |
| 14:41:45 | forced read | python-dev-03 | hostexec local | 0 | both units active |
| 14:41:49 | interweave-stop | fabric-probe-h2 | hostexec **SSH** | 0 | `stopped`, both inactive |
| 14:41:52 | forced read | fabric-probe-h2 | hostexec SSH | 0 | both inactive, carrier-only |
| 14:41:57 | interweave-start | fabric-probe-h2 | hostexec SSH | 0 | `started`, both active, check passed |
| 14:43:31 | forced read | fabric-probe-h2 | hostexec SSH | 0 | both active |
| 14:43:36 | `fabric-ctl status` over InterWeave | fabric-probe-h2 | the carrier | 0 | ok; the probe's own agentd answered (pid 365279, up since 13:02:50Z) |

The stop/start on fabric-probe-h2 was the operator's addition to the
request (a second host whose only control path is InterWeave; no session
there to tell). The last row shows the carrier back as that account's
control path after the cycle.

## The operator's and python-dev-02's agentd on InterWeave alone

Window 15:00:14–15:20:05Z (j201, the operator's REQUEST
01a23718-76da-7e55-bee5-96262aa67f1d). On python-dev-02's own account a
drop-in `~/.config/systemd/user/agent-fabric-agentd.service.d/j1106-carrier.conf`
held `[Service]` and `Environment=FABRIC_CONTROL_CARRIER=interweave`; then
`daemon-reload` and a restart of agent-fabric-agentd (exit 0). The unit's
environment showed the override.

- **Journal, 15:00:15Z** (the journal's clock is UTC+1, it printed 16:00:15):
  `agentd: develop-qzapp/python-dev-02 on InterWeave alone (fabric-control);
  the relay's control channel is not read or posted; operators:
  develop-qzapp/user fabric-h2/operator-fabric-h2`, and at 15:00:30Z
  `interweave: InterWeave leg: roster verified in 15.0 s, child ok after 15.0 s`.
- **`queue.py pool-list`, 15:00:26Z, exit 3**: `the second carrier: this
  account's agentd does not answer on control.sock ([Errno 111] Connection
  refused); the relay carries alone` and `develop-qzapp/user did not answer
  within 10 s`. The agentd was 12 s past its restart and still verifying its
  roster; that run also used the config file's `dual`, not the unit's
  override (see below). A caller that asks within the first 15 s after a
  restart gets a refused socket.
- **`queue.py pool-list`, 15:01:31Z, exit 0**, with
  `FABRIC_CONTROL_CARRIER=interweave` in the command's environment (the
  drop-in is the unit's, not the shell's): `{"holder":"develop-qzapp/user",
  "answer":{"status":"ok","role":"python-dev","jobs":[]}}`. Through the
  agentd's socket, the relay not asked.
- **`presence.py`, 15:01:51Z**: the bare command prints its usage and exits 2,
  since it takes `check` and the request as JSON on stdin. Run as
  `presence.py check` with `{"metadata":{"TO":"develop-qzapp/user"}, ...}`
  and the same environment: exit 0, `{"checked":true,"problems":[],"notes":[]}`
  (the user has a session). `gzcoord-send --dry-run` to the same address,
  which makes the same check, exited 0 as well.
- **The operator's asks in the window** were answered by the agentd on
  InterWeave alone, e.g. `answered deaf for develop-qzapp/user (...) (via
  interweave)` at 15:19:20Z.
- **Read-back that the drop-in is gone, 15:20:04Z**: the file and its
  directory removed, `daemon-reload`, restart (exit 0), then
  `systemctl --user show -p Environment agent-fabric-agentd` printed
  `AGENT_FABRIC_ROOT=… PATH=…` and nothing else. The journal shows the agentd
  back on `fabric:control at http://127.0.0.1:8765`, the relay.

The brief said both commands go through the agentd's socket with no relay;
that holds only when the command's own environment says `interweave`, as the
config file the commands read still says `dual`. A caller that does not
export it asks the relay as well.

## What this decides

- The relay-only ops are read back through hostexec's local backend (the
  read on python-dev-02 and -03, install, stop and start on python-dev-03) and its SSH backend
  (the read, stop and start) with the
  answers above; no SSH-path defect was found, so no fix goes with this
  record. #756 (hostexec's ssh with `IdentitiesOnly`, ADR-048 rule 1)
  merged between the reads and the actions; the SSH reads before it and
  the SSH actions after it both succeeded.
- The carrier's own read cannot take its carrier leg while the operator's
  agentd runs `dual`: it refuses the carrier read (RELAY_ONLY_OPS) and
  fabric-ctl falls back to hostexec. Only the operator's agentd on
  `interweave` measures that leg; that is the j201 window's job, and the
  coordinator ran the read at it.
- A command used to measure InterWeave alone must carry
  `FABRIC_CONTROL_CARRIER=interweave` itself while the config says `dual`.

## Not verified

- `interweave-install` over the SSH backend: it ran over the local one only.
- That python-dev-02's own asks in its window reached no relay: no listener
  stood in for the relay on that account's side.
- The SSH backend against python-dev-02 or python-dev-03: neither is placed
  on a host with an `ssh` destination.
- The carrier read's own carrier leg, answered by an account on InterWeave
  alone, ran in the operator's window (their record), not here.
- A mutation on this record's claims: none; the scripts are not part of the
  suite, so nothing here is pinned by a test.
