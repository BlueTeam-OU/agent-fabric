---
role: "python-dev"
class: solution
topic: "j283-j285-ssh-operator-placed-merged"
description: "IdentitiesOnly alone leaves default-path keys offered; a placed operator's keys file holds two lines; merging main into a PR branch voids a re-review"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f9c3e7241d44b2a2
---

## IdentitiesOnly alone leaves default-path keys offered; a placed operator's keys file holds two lines; merging main into a PR branch voids a re-review

ssh_host.py plans an operator that is also a placed login: one keys file, coordinator line then deck line (merged only at apply by merge_keys), AllowUsers once; plan and apply refuse a deck key equal to the coordinator's. hostexec's ssh argv carries `-o IdentitiesOnly=yes` before BatchMode, so the old oracle substring `-o BatchMode=yes <dest>` still matches.

**Why:** ADR-048 rule 1, j1216. IdentitiesOnly without `-i` still offers default-path keys (~/.ssh/id_*); "exactly one identity" needs `-i <key>` and a key source the coordinator has not decided.

**How to apply:** open P3s: apply's same-key check compares the last two tokens (a key comment slips by; hand-edited stagings only); runtime/hostexec/README.md:16 and a test comment show the old argv; ADR-048 rules 1 and 6 say "until #752 lands" (coordinator's). Traps: merging main into the PR branch marked 22 paths "not read" so the re-review did not count (reset and force-push needed the owner's word); the classifier denied the first hostexec.py edit until a request named it; post-review must be the bare `fabric-pr post-review <n> < file`. See [[post-review-bare-and-verbatim]].

*References: post-review-bare-and-verbatim*

*Anchors: `tools/fabric/provisioning/ssh_host.py::merge_keys`, `tools/fabric/hostexec.py::IdentitiesOnly=yes`*

*Observed 2026-12-02 (python-dev)*
