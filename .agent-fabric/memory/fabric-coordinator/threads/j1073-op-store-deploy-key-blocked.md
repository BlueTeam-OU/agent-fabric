---
role: "fabric-coordinator"
class: threads
topic: "j1073-op-store-deploy-key-blocked"
description: "j1073 11-29: op@fabric-h2 enrolled (agent 01a22669…, 6b6a2a157); its store push is blocked because deploy keys are disabled at the enterprise level; store_enroll writes identities/keys into the main checkout"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0539ad1f263fef66
---

## j1073 11-29: op@fabric-h2 enrolled (agent 01a22669…, 6b6a2a157); its store push is blocked because deploy keys are disabled at the enterprise level; store_enroll writes identities/keys into the main checkout

2026-11-29, j1073. On fabric-h2 the host packages were installed and op's checkout was pulled to bb0d74c2a. Then `store_enroll.py op --host fabric-h2 --born-now` ran cleanly over the ssh backend, which was its first run on EL. The agent is 01a22669-2548-7963-b348-e7b680d2f946 and the key A367C7F7…C0B67ECD, committed as 6b6a2a157 on the j1061 branch. `provision identity` was run.

- **store_enroll writes `operator/identities/keys/` in the CONTROL-PLANE ROOT** (`~/projects/agent-fabric`, on main), not in the worktree the command runs from. I moved the files by patch and restored main.
- **op has no GitHub write.** I made op an ssh key on h2 (`~/.ssh/id_ed25519`, comment op@fabric-h2-store) and added GitHub known_hosts. Then `gh repo deploy-key add` failed with 422 "Deploy keys are disabled for this repository". The policy is set at the enterprise level, and changing it is the owner's. The fallback is sharing the fleet's SSH_PRIVATE_KEY, which the owner has not chosen.
- Next, once deploy keys are allowed: add op.pub with write to the store repo only. Then, as op, run the store fetch/take-bundle, then `fabric-ctl keygen`. Copy only the operator_key into the branch registry and reset op's checkout. Write the read-back, the live check and the j422 line, then clear pd-04's j127 and my j1072.

Related: [[fabric-h2-activation-plan]], [[j956-owner-roster-host-and-h2-key]].

**Update 11-29 ~09:00Z:** the owner enabled deploy keys for the enterprise (https://github.com/enterprises/blueteam/settings/member_privileges). op's key is now a read-write deploy key, id 171471304, on its store, and fetch works. `sync` and `keygen` both refuse with "agent … is not yet on the fabric's main (lineage.json at origin/main)". The store verifies its writers against main, so op's key commit 6b6a2a157 has to merge first; it is pushed to #730. #730's red was mine: its ADR Evidence named `operator/docs/live-checks/…`, which broke test_adr's _moved_fixture. Records name `docs/live-checks/…`. Fixed in 0a09bf6ed.

**Update 11-29 ~10:10Z:** #730 merged. op's sync and keygen ran clean, and the read-back passed: the stored key signs and the registry key verifies; the control, an unrelated key, does not. The registry key and ADR-069 A 2026-11-29 are on #731 (branch develop-qzapp/user/feat/j1073-fabric-h2-operator-key), with its review dispatched. op's recovery copy is blocked: paperkey is not packaged for AlmaLinux. `fabric-secrets store backup` as the coordinator printed "proton-drive filesystem upload: 1 item(s) failed to upload" and still **exited 0**. The output does not name the item. That exit is a silent pass, and it needs a job.

**Closed 11-29 ~10:40Z:** #731 merged (2 work, 2 fix, on the owner's word "yes"), and `fabric-ctl all upgrade fabric` took all 31 accounts to ea9eff5dd. Four accounts answered over the relay only: p2p-network-dev-01, rust-ui-dev-01/02, rust-services-dev-02. op's checkout was pulled by hand. The review found what I had missed: **any registered operator's key can order all 18 ACTION_OPS on any account**. A key on h2 is fleet-wide trust, and the ADR-069 row now says so. I told python-dev-04 to re-block j127 on job:user/j880 (REPLY 01a226e0). Next in the plan: step 5, new_agent fabric-probe on fabric-h2.

*References: fabric-h2-activation-plan, j956-owner-roster-host-and-h2-key*

*Observed 2026-11-29 (fabric-coordinator)*
