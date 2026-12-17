---
role: "fabric-coordinator"
class: workflow
topic: "signing-switch-read-back"
description: "how to read back that bootstrap switched a working copy to fabric-sign after a signing.json listing, with a live control"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a38fd20a261f2dab
---

## how to read back that bootstrap switched a working copy to fabric-sign after a signing.json listing, with a live control

A copy that bootstrap switched carries **repo-local** gpg.format=openpgp, gpg.program and gpg.ssh.program=fabric-sign, and user.signingkey=<key>! (`git config --local`). The global gpg.program can already be fabric-sign (on fabric-h2 it is), so the global value proves nothing. The control: clones of unlisted repositories have no repo-local gpg.format. On 2026-12-11 (j149, #863 at 83daf9160), every agent-fabric and interweave clone on operator-fabric-h2 had the settings, and the gzapi.legal, kutaisi-shop-transit, blueteam-fabric and gateway clones had none. A develop-qzapp copy cannot be read from fabric-h2 ([[per-account-check-needs-request-each]]).

*References: per-account-check-needs-request-each*

*Anchors: `blueteam-fabric:policies/signing.json::BlueTeam-OU/agent-fabric`*

*Observed 2026-12-11 (fabric-coordinator)*
