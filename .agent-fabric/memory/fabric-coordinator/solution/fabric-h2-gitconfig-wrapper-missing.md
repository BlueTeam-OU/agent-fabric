---
role: "fabric-coordinator"
class: solution
topic: "fabric-h2-gitconfig-wrapper-missing"
description: "on fabric-h2, a commit to a repository not listed in policies/signing.json failed \"cannot exec /usr/local/bin/ots-git-gpg-wrapper.sh\"; the global gpg.program comes from the store's GIT_GPG_PROGRAM"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 786f6fe9e4759457
---

## on fabric-h2, a commit to a repository not listed in policies/signing.json failed "cannot exec /usr/local/bin/ots-git-gpg-wrapper.sh"; the global gpg.program comes from the store's GIT_GPG_PROGRAM

The global gpg.program in operator-fabric-h2's ~/.gitconfig is written by `fabric-secrets sync` from the store name
GIT_GPG_PROGRAM (secretstore/reserved.py GIT_NAMES). The parent shares that name to every child
(store_provision.py SHARED_NAMES), and its value was develop-qzapp's wrapper /usr/local/bin/ots-git-gpg-wrapper.sh,
which fabric-h2 does not have. Every repo not listed in policies/signing.json therefore failed to sign.
A `git config --global` edit alone would be undone by the next sync. The source is the store value.

Decided and done 2026-12-04 (j16): `fabric-secrets store set --managed GIT_GPG_PROGRAM` = ~/.local/bin/fabric-sign,
then synced. A dangling `commit-tree -S` signed through the global value verifies G 6E760A4C55CBA02F. I did not
install the wrapper: fabric-h2 has the fabric's ots client and fabric-sign ready passes.
Risk: a parent re-share of SHARED_NAMES puts the wrapper path back. OBSERVATION 01a23f99 to develop-qzapp/user asks
them to decide whether the name stays shared. If unlisted repos stop signing again, check the store value first.
See [[fabric-h2-setup-lane]].

*References: fabric-h2-setup-lane*

*Anchors: `policies/signing.json::BlueTeam-OU/InterWeave`, `tools/fabric/store_provision.py::SHARED_NAMES`*

*Observed 2026-12-04 (fabric-coordinator)*
