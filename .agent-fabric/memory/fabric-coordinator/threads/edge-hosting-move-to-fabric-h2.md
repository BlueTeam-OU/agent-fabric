---
role: "fabric-coordinator"
class: threads
topic: "edge-hosting-move-to-fabric-h2"
description: "owner 2026-11-29: only edge-hosting moves to fabric-h2, renamed edge-hosting-fabric-h2; moving an agent across hosts is not built (key, store, state); design facts and blockers"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - feff8d676d1f4f7d
---

## owner 2026-11-29: only edge-hosting moves to fabric-h2, renamed edge-hosting-fabric-h2; moving an agent across hosts is not built (key, store, state); design facts and blockers

The owner's word, 2026-11-29 ~18:00Z: "on fabric-h2, other than the two already there, move only edge-hosting, better by renaming it edge-hosting-fabric-h2". The two already there are op and fabric-probe-h2. So with three accounts, the VM's size (2 vCPU, 7 GB, 30 GB) is not urgent.

What exists:
- `store_enroll.py --rename <old> <new>`, which changes the lineage login and the repository's description; the id is kept (ADR-039 r6).
- statecopy backup and restore (jobs.json, role-history, gzcoord-sent, reflect-cursor, the carrier's delivered files, reviews/, episodic.db, the Claude memory), which restores into an empty directory only.
- The FleetDeck binary 0.10.0 from develop-qzapp, which runs on fabric-h2's x86-64-v2 CPU (tested 11-29, `--version` rc 0 from op's home). It is not installed there; install_fleetdeck.py is a root job.

What is NOT built:
- Moving an agent's private key across hosts, and re-keying an agent under the same id. secretstore/entries.py init on a new account with an existing id makes a NEW key and a fresh store, then sets the existing remote, which leads to divergent history. The old secrets and the state tar are encrypted to the old key.

Blockers the advisor named:
- Freeze edge-hosting first: push everything, take a fresh state backup, hold it, stop its session and carrier. It had 1 open job and a running session.
- Roster: admit_row refuses a second row for the same agent id, so the old hostless row must be removed or replaced in the same change.
- Sweep other agents' jobs for job:edge-hosting/ blockers.
- Keep the old Linux account stopped, not deleted, until the new one is read back. Deleting it needs the owner's word.
- A record issue: ADR-069's 11-29 note says the fleet SSH key and GH_TOKEN stay off fabric-h2, but fabric-probe-h2's verification lists SSH_PRIVATE_KEY and GH_TOKEN present. Amend the note and tell the owner before a real Claude token lands there.

Related: [[fabric-h2-activation-plan]], [[j880-probe-login-distinct]].

*References: fabric-h2-activation-plan, j880-probe-login-distinct*

*Observed 2026-11-29 (fabric-coordinator)*
