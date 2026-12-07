---
role: "fabric-coordinator"
class: solution
topic: "drain-drop-decision-not-remembered"
description: "a collision the owner dropped at one drain is raised again, same key and evidence hash, at the next: --all re-harvests the older memory and the drop is not carried"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 067be0bb4e8d4ee1
  - ebd59efd73d45fe8
---

## a collision the owner dropped at one drain is raised again, same key and evidence hash, at the next: --all re-harvests the older memory and the drop is not carried

2026-11-29, drain j1059 (kit ~/drain/2026-11-29): the collect pass raised SUPERSEDING? on exactly the five
keys the owner dropped on 2026-11-17 (same @evidence hashes: brand-comms fleet-avatars-kept-current,
language-culture absence-speaks-about-the-record, p2p-network-dev multistream-select-order,
rust-services-dev serde-derive-accepts-arrays, rust-ui-dev vuln-ignore-entries-checked). Each incoming
text is older than the corpus section. #660's superseded_harvests covers a supersede, not a drop.
Applied the 11-17 decision files unchanged (identical keys) and named it in the PR; the defect is a
python-dev contract: a dropped key@evidence recorded in the report must not re-collide.
Related: [[drain-multi-pass-procedure]], [[assembler-superseded-harvests-landed]].

Owner's word 2026-11-29 ~23:00Z, this drain: "go ahead with the drops" — the five re-raised collisions are dropped again.

*References: assembler-superseded-harvests-landed, drain-multi-pass-procedure*

*Observed 2026-11-29 (fabric-coordinator)*
