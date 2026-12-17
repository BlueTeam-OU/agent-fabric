---
role: "fabric-coordinator"
class: solution
topic: "fabric-ctl-from-h2-own-account-ssh"
description: "why fabric-ctl all upgrade run on fabric-h2 says 'no answer' for operator-fabric-h2, and the manual fallback"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 26b33afe1593ee47
  - d8695279c11c9b22
---

## why fabric-ctl all upgrade run on fabric-h2 says 'no answer' for operator-fabric-h2, and the manual fallback

Seen 2026-12-04 at d8088a803: `fabric-ctl all upgrade fabric` run on fabric-h2 upgrades every other account. For operator-fabric-h2 itself the row reads "no answer", after "Permission denied (publickey)".

Cause: hostexec.load_host picks "local" only when the registry's `ssh` is null. fabric-h2's row has an ssh destination, so the call sshes to itself. ADR-048 accepts this account's key only from the coordinator's address (from="a private-network address").

The fix went to python-dev-04 as REQUEST 01a23fda: when the caller is the host's operator, its own host is local.

Until that merges, upgrade this account by hand:
1. `git -C ~/projects/agent-fabric pull --ff-only`
2. `bash runtime/claude-code/bootstrap.sh`
3. `systemctl --user restart agent-fabric-agentd`

disk_alarm.py --dry-run prints nothing on fabric-h2: its ledger and timer are on the coordinator's account. Same cause blocks `hostexec fabric-h2 --as fabric-probe-h2 -- true` (j24, 2026-12-04): known_hosts already holds the three pinned fabric-h2 keys, so host-key check passes and publickey is what fails. Fixing known_hosts alone never makes it pass.

The converse defect is in the same line (j25, 2026-12-04). A row with `ssh: null` reads as local on every host. So `hostexec develop-qzapp --resolve` from fabric-h2 answers "backend local", and a command run that way runs on fabric-h2 with no error. Both halves were contracted as one rule to python-dev-04 in REQUEST 01a241f4, threaded on 01a23fda: local iff host == identity.current_host(); another host with ssh null is refused. Until it merges, never trust a hostexec to develop-qzapp run from fabric-h2.

Update 2026-12-06 at 6676083da: the j25 half has landed. hostexec from fabric-h2 now refuses develop-qzapp ("no ssh route … ssh null, which is local on 'develop-qzapp' only"). The own-account upgrade runs last and answered "current", through hostexec to bin/fabric-op. So `fabric-ctl all upgrade fabric` from fabric-h2 reaches develop-qzapp only over the InterWeave control leg. At ~04:45Z that leg was silent: user's control agent had not answered since 04:07Z, and all 31 accounts read "no answer" while GZCoord still arrived. Distribution then has to come from develop-qzapp/user (REQUEST 01a249aa, my j55).

Related: [[fabric-h2-setup-lane]], [[fleet-hold-miss-invisible]], [[fabric-h2-suite-under-fabric-python]].

Again 2026-12-12 ~04:40Z (j85): `fabric-ctl all interweave` from fabric-h2 got "no answer" from all 30 develop-qzapp accounts, while both fabric-h2 accounts answered ok and GZCoord still arrived. That is twice now. So a fleet read-back or distribution from fabric-h2 is not to be planned on: ask develop-qzapp/user by REQUEST from the start (j85 sent 01a26887-2812). Why that leg is silent is still undiagnosed.

It worked 2026-12-12 ~15:15Z (j245). `fabric-ctl <login> fabric|session|states|restart` from fabric-h2 got an answer from all three develop-qzapp legal-expert accounts, and auto mode did not refuse the per-login `restart`. So the leg is intermittent, not dead. Before sending a REQUEST, try a read-only `fabric-ctl <login> fabric --timeout 30`. `session` shows the drift (`DRIFT: routing now … (relaunch)`). Relaunching an idle session with `restart` was back in about 40 s, and is read back with `session` (record: docs/live-checks/2026-12-12-legal-expert-fable-high.md).

*References: fabric-h2-setup-lane, fabric-h2-suite-under-fabric-python, fleet-hold-miss-invisible*

*Anchors: `tools/fabric/hostexec.py::def load_host`*

*Observed 2026-12-06 (fabric-coordinator)*
