---
role: "fabric-coordinator"
class: threads
topic: "j880-probe-login-distinct"
description: "j880 11-29: fabric-h2's throwaway is fabric-probe-h2, not fabric-probe (store_enroll reuses a login's lineage id = re-keys 01a1de24); new_agent on h2 waits on ADR-043 managed settings there"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a8a81da2507a4c17
---

## j880 11-29: fabric-h2's throwaway is fabric-probe-h2, not fabric-probe (store_enroll reuses a login's lineage id = re-keys 01a1de24); new_agent on h2 waits on ADR-043 managed settings there

2026-11-29, j880 (plan step 5 of [[fabric-h2-activation-plan]]).

- **Not `fabric-probe`.** That login exists on develop-qzapp: uid 1032, agent 01a1de24 in lineage.json, role python-dev, and no `placement` row. Because the row is missing, new_agent's second-account check (`tools/fabric/new_agent.py` ~265) cannot fire. `store_enroll.py` step 0 takes the id lineage already records for a login, so enrolling `fabric-probe` on fabric-h2 would re-key 01a1de24's store. The throwaway on fabric-h2 is therefore **`fabric-probe-h2`**, role python-dev, `--no-claude-account --no-signing-key --project agent-fabric`. The dry run was clean. pd-03 (j158/j147/j148) and pd-04 (j127) must be told the new name.
- **Blocker:** `worker.py` (~385) refuses to install claude when /etc/claude-code/managed-settings.json is absent, and that refusal is fatal even with `--no-claude-account`. fabric-h2 had no managed settings. ADR-043 option 1 makes that root install the owner's. I wrote the script for it, which runs it over op's sudo -n at main's sha `ea9eff5dd`, at scratchpad h2-managed.sh.
- **Merges mid-step:** lineage and placement have to reach main before the store's sync works (j1073 lesson). They go on one PR together with the j1072 branch.
- python-dev-03's "!" journal line may no longer exist: `50a144b3c` deleted the import. Verify on main before the live check.
- **Hook false positive (j1150):** the pre-Bash review-post guard matches the bare text "fabric-pr" inside "fabric-probe" when it sits in a double-quoted or unquoted argument, and then refuses the whole call. A single-quoted argument passes. Proven 11-29 with a --subject that contained fabric-probe.

**Progress 11-29 ~11:20Z:** the owner ran the managed install on fabric-h2, so managed settings are in force at ea9eff5dd. new_agent got through 7c. Agent 01a226fd's key and placement are e43c08a47 on the j880 branch. j1072's branch is folded in at 0850a8689, with the ADR-069 conflicts resolved as both sides in date order. Step 9b died on the missing /rw staging, and python-dev-02 is fixing it as its j194 (REQUEST 01a22701). pd-03 and pd-04 were told the name (INFO 01a2270c-3e26, 01a2270c-413e). Next: suite → PR → review → the owner's arm word (under the minimum) → upgrade → wait for j194 → re-run new_agent → countersign the row (#729) → the read-back.

**11-29 ~14:40Z:** #733 merged (7dc8898be) and was distributed to 31 accounts; op on h2 was pulled. The new_agent re-run as the coordinator from the main checkout exited 3 (open). In order:
- 9b said and skipped the missing staging.
- 10 passed: secrets, gh, ssh.
- 7d wrote the row at ~/.local/state/agent-fabric/new-agent/roster-row-fabric-probe-h2.json on fabric-h2. The row has NO `host` field, so roster-admit must add host=fabric-h2, which is #729's code (word sent, AUTHORIZES 01a227b4).
- Launch notes "operator repository blueteam-fabric has no main branch yet" (no session needed for the probe; runbook j1157 must say it).
- The GPG signing key was not imported (no terminal); the probe does not commit.

Next: when #729 merges, distribute, then add "host": "fabric-h2" to the row JSON, then `gzcoord-carrier roster-admit <row> --port <free>` (roster-admit has no --host flag), merge the roster, re-run new_agent (starts the carrier), then the read-back.

**Read-back 11-29 16:18–16:25Z (main c97b801da):**
- DATA PASSES BOTH WAYS. Control check: relay curl from fabric-h2 gives 000, exit 7.
- dq→h2: INFO 01a2281c sent at 16:21:14Z. The probe shows received 1 and receipts_out 1; mine shows receipts_in 1 and nothing outstanding.
- h2→dq: INFO 01a2281d sent at 16:22:24Z as the probe; my inbox delivered it at 16:22:27Z (FROM fabric-h2/fabric-probe-h2).
- Needed by hand: `gzcoord-carrier render-config --write ~/.config/interweave/profiles/gzcoord/config.yaml` plus a restart of interweave-daemon@gzcoord on develop-qzapp, because a running daemon does not pick up a new row until python-dev-01's #727.
- CONTROL FAILS. The probe's agentd drops my PeerId as "the roster does not hold". The cause is control_link.Directory._load building `host or self._host` (the old fallback). REQUEST 01a22821 went to python-dev-03.
- Before the re-render, the control send was refused as peer-untrusted.
- `--as` runs need XDG_RUNTIME_DIR set by hand. The probe's journal is read with `sudo journalctl _UID=<uid>` as op (fabric-h2's clock is UTC+4 local).

**Control passes, 11-29 17:16Z:** after #736 (python-dev-03's j195: the control_link Directory takes row_host) was distributed and the probe was pulled and its agentd restarted by hand, `fabric-ctl fabric-probe-h2 status` answered ok, and the probe's agentd answered identity, deaf, secrets-sync and status via interweave. Records 3fc79e6b8 (data) and 85deec31a (control) are on develop-qzapp/user/feat/j880-two-host-read-back-record, which has no PR yet; j1156 and j1157 (the runbooks) go on it next. Replies went to pd-03 (01a22850-1a1e) and pd-04 (01a22850-1aec). What is left of j880 is the report to the owner.

**#727 live 11-29 18:00Z:** on the second upgrade (the first ran on old agentd code), python-dev-01's config.yaml gained the probe's PeerId and its daemon and client restarted at 18:00:53Z. The table prints reason/note, never upgrade.roster, so a success is invisible there; use --json. python-dev-01 is fixing the table as j279. Point 1 of the owner's six is done.

*References: fabric-h2-activation-plan*

*Observed 2026-11-29 (fabric-coordinator)*
