---
role: "fabric-coordinator"
class: rationale
topic: "arming-authorities-owner-2026-11-21"
description: "Owner 2026-11-21 (j722): architect-cto arms project repos under min/boundary, fabric-coordinator radicle-spike, settings repos stay owner's, no-CI word stays the owner's"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e905148ea594de12
---

## Owner 2026-11-21 (j722): architect-cto arms project repos under min/boundary, fabric-coordinator radicle-spike, settings repos stay owner's, no-CI word stays the owner's

The owner, 2026-11-21, answering j722's sweep (every repos/<repo>.json in both agent-fabric-settings repos):
- gzapp.decks, gzapi.ge, gzapi.brand, blueteam.ee, blueteam.brand, kutaisi-shop-transit:
  `below_min_authority` and `boundary_authority` architect-cto, `authority_own_prs` false (as gzapp). These
  repos had neither, so an under-8 or boundary PR waited on the owner. architect-cto is in none of their taxonomies.
  The arm checks the role against the catalogue, not the taxonomy.
- radicle-spike: fabric-coordinator for both.
- Both agent-fabric-settings repos: stay owner-only. A settings PR loosens the fence the agents are armed under.
- The no-CI word stays the owner's, not delegable. arm reads it only in PR mode with no CI (arm.py "no-CI word").
  A direct repo with no check merges on the review alone. Only the empty blueteam-fabric would use the word today.
  A repo with no CI gets direct mode or CI in its policy.

**Why:** the 11-09 rule [[never-wait-on-owner-to-arm]] had no authority to ask in these repos.
**How to apply:** settings commits are devex-tooling's (REQUEST). In this repo, `policies/auto-mode.json` lines 17/19
list the authority repos by name, and that edit is mine with the owner's approval
([[auto-mode-refuses-own-policy-edit]]). Record it in ADR-019 and the pull-requests skill too.
Note: the job-copy guard refuses `fabric-pr arm --dry-run --repo <other>` too, so read-back from that repo's job.

**Progress 11-21:** 1437d0039 (ADR-019 A 2026-11-21 + skill) is pushed on the j722 branch, and no PR is open yet.
devex-tooling has the REQUEST, 01a1fd3e. My own auto-mode.json edit was refused (Undermining Oversight).
Owner script: scratchpad j722-auto-mode.py. Commit its result, then open the PR.
**Owner's word, 2026-11-21:** "arm settings #11 and #13". Relayed to devex-tooling with AUTHORIZES, by DECISION 01a1fda6 (gzapi-org#11@33e02a68)
and DECISION 01a1fda7 (BlueTeam-OU#13@6a8039e1). They arm from their session, then read back the dry-run.

*References: auto-mode-refuses-own-policy-edit, never-wait-on-owner-to-arm*

*Observed 2026-11-21 (fabric-coordinator)*
