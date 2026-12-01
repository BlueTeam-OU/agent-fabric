---
role: "fabric-coordinator"
class: threads
topic: "fabric-h2-activation-plan"
description: "owner 2026-11-28: no relay cut; fabric-probe on fabric-h2 is W14's check and the two-host check in one run; order and what pd-03/pd-04 need"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6ff4889db195a199
---

## owner 2026-11-28: no relay cut; fabric-probe on fabric-h2 is W14's check and the two-host check in one run; order and what pd-03/pd-04 need

The owner agreed on 2026-11-28 ("agree, re-point them to fabric-h2"): the nft relay cut for fabric-probe (pd-03 j158, waiting on the owner's root run) is dropped. fabric-h2 cannot reach the relay: as op, `curl 127.0.0.1:8765` gives 000, exit 7. So fabric-probe provisioned there meets W14's condition by construction, and the same login is the two-host check (my j880, pd-04 j127).

**Order:**
1. #721 merges: interweave_admit, plus pd-04's persist firewall step from j169.
2. **Done 2026-11-28 (j1127, d9ffb20ae, live check operator/docs/live-checks/2026-11-28-…):** 47100-47199/tcp admitted live and permanent in zone public; outside probe ok. Persist itself refused "no placements" (fixed by pd-04 j171); I ran persist_host_settings.py via `fabric-host fabric-h2 run -- sudo -n …`. op's checkout on h2 is not upgraded by `fabric-ctl all upgrade` (nothing placed): pull it by hand before any h2 step. Live checks live under operator/docs/live-checks (docs/live-checks is a symlink, git add refuses it).
3. j860: the SPIKE-004 public-listener limits to the owner.
4. j1073: op bootstrapped as fabric-h2's operator, with its own store and key.
5. new_agent fabric-probe on fabric-h2, carrier key minted there.
6. j1072: the signed roster row with host=fabric-h2.
7. Re-run, then "go" to pd-03 and pd-04 with the output path.

**pd-03 (REPLY 01a220b9):** j158, j147 and j148 are re-pointed. The output must open with the curl control (as fabric-probe on fabric-h2). It then needs:
- the 7c/7d/7e output;
- the journal import's one "!" line;
- fabric-status reading its inbox from the carrier;
- one send each way.
If fabric-probe has no Claude session, I run the sends as the operator and say so.

**pd-04 (REPLY 01a220b9-5ed3):** j127 is re-blocked on job:user/j1073; the clear is my word. No extra static-bootstrap entry: render_config takes fabric-h2's interweave_address (read from code, not run). Only develop-qzapp dials; the return rides the same connection, and that is the run's first measurement.

Related: [[h2-owner-answers-2026-11-11]], [[d9-public-port-fabric-h2]], [[edge-hosting-h2-waits-on-control-plane]].

**2026-11-29 ~02:30Z, j1072 started:** j860's branch (ADR-069 A 2026-11-28, d9ffb20ae live check) had no PR. It is now folded into develop-qzapp/user/feat/j1072-fabric-h2-first-roster-row-h2 (b10fceb3f). On top of it is ADR-064 A 2026-11-29 (e10249c3c): rule 2 now names `host`, a hostless row is on the coordinator's host (the registry's one entry with `ssh` null), a row naming that host is refused, and a second host renders no bootstrap dial for it. Branch pushed, no PR (2 work). The code went as REQUEST 01a224cb to python-dev-03 (row_host for dial/recipients/FROM, check_own_host, roster-admit with host); its own PR. j1072 is blocked on that request and on j1073; the signed row comes after fabric-probe exists on fabric-h2. Steps 3 and 6's record now ride this branch.

**2026-11-29 10:29Z, architect-cto-01 REPLY 01a226d9 (InterWeave#792, merged):** the owner said yes to both. p2p-network-dev builds ADR-0035's declared-address path. SPIKE-004's public-VM row then runs on fabric-h2, with the server roles on (relay role included), as a second throwaway account, after my two-host check. fabric-h2 as the fleet's standing relay still needs a later word. p2p-network-dev-01 will ask me for the account, the port and the placement once its build is on main. This also answers my REQUEST 01a224d0-cb83. j1073 is done apart from #731's merge; step 5 (new_agent fabric-probe on fabric-h2) is next.

**2026-11-29 ~13:20Z, the owner:** the sequence ends with **full documentation for provisioning a new host**, written from what fabric-h2 actually took. That is job j1156, after j880's read-back and report. The order after #733 merges: distribute and pull op; give #729's word (j1155); re-run new_agent for fabric-probe-h2; countersign its host row (j1072); the two-host read-back and its live check; the go to pd-03 and pd-04 and the report to the owner; then the j1156 runbook. Keep collecting each step's command and evidence as it happens, so the runbook is written from records, not memory.
Also the owner, same minute: **the new-agent documentation fixed for any host**, j1157. It lands with j1156 as one change: runtime/provisioning/README.md and new_agent --help, corrected by what fabric-h2 showed (managed settings first, the 9b skip, a reused login re-keys, the open exit 3 until keys and placement merge, op pulled by hand, the host field on the row).

2026-11-29 evening: #741 merged (j880, j1156, j1157) — two-host read-back records, runbooks
runtime/hosts/README.md (new host) and runtime/provisioning/README.md "On another host" (new agent).
#739/#740 live on fabric-h2: run --as sets XDG; persist writes journald drop-in and flushes (re-run quiet,
exit 0). Left before agents live there: ADR-048 off-Qubes ssh staging (python-dev-02, REQUEST 01a2285d,
j1154) then the owner's deck install; the owner's A/B on edge-hosting; the owner's call on shared
credentials in fabric-probe-h2's store (ADR-069 A 2026-11-29); paperkey j1166; roster host j1167.

*References: d9-public-port-fabric-h2, edge-hosting-h2-waits-on-control-plane, h2-owner-answers-2026-11-11*

*Observed 2026-11-28 (fabric-coordinator)*
