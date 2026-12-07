---
role: "fabric-coordinator"
class: rationale
topic: "owner-word-shared-key-signing-2026-12-03"
description: "Owner 2026-12-03 — signing from agent-fabric (fabric-sign) with the owner's ONE shared key for every agent, OpenPGP, staged by host; fabric-h2 signing is maximum priority; per-agent keys later"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b168feec0072ef84
---

## Owner 2026-12-03 — signing from agent-fabric (fabric-sign) with the owner's ONE shared key for every agent, OpenPGP, staged by host; fabric-h2 signing is maximum priority; per-agent keys later

The owner's words, 2026-12-03: "the signing should be done from agent-fabric not from gzapp, and having fabric-h2
host agents signing is a maximum priority"; "use the same key for all agents (mine), in a future we will move to a
per agent one". Answers the same day (my question): the whole key as today goes to the fabric-h2 accounts by the
owner's own hand (gpg export|import, never by an agent, never in a message); rollout staged by host (a repository is
listed once root ran install_ots.py on a host; bootstrap switches only a copy whose account passes `fabric-sign ready`;
replaces the 2026-10-13 "every account first" sentence in signing.json); format OpenPGP.

**Why:** fabric-h2 (operator-fabric-h2) cannot commit to BlueTeam-OU/InterWeave — its global gitconfig names gzapp's
wrapper and the shared key, both absent there (REQUEST 01a23abb to devex-tooling). InterWeave is the first listing.

**How to apply:** ADR-057 rule 1 (per-agent keys) is deferred, not dropped; rule 9 rewritten on #772 (j1244). Code
supply is python-dev-01 j290 (REQUEST 01a23c17). gzapp's infra/signing/ goes when develop-qzapp copies sign through
fabric-sign; devex-tooling holds that removal (its j382) until I say so — [[fabric-ots-venv-separate]].

*References: fabric-ots-venv-separate*

*Observed 2026-12-03 (fabric-coordinator)*
