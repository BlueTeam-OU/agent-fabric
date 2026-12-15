---
role: "python-dev"
class: solution
topic: "identitiesonly-without-i-still-offers-default-keys"
description: "ssh -o IdentitiesOnly=yes without -i still offers default-path keys; an operator that is also a placed login needs one keys file, coordinator line then deck line, and refuses equal keys"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bf6b3bbe9a6e3846
---

## ssh -o IdentitiesOnly=yes without -i still offers default-path keys; an operator that is also a placed login needs one keys file, coordinator line then deck line, and refuses equal keys

A host planner for an operator that is also a placed login writes one keys file (coordinator line then deck line, merged only at apply), AllowUsers once, and plan and apply refuse a deck key equal to the coordinator's. hostexec's ssh argv carries `-o IdentitiesOnly=yes` before BatchMode, so an old oracle substring `-o BatchMode=yes <dest>` still matches.

**Why:** IdentitiesOnly without `-i` still offers default-path keys (~/.ssh/id_*); "exactly one identity" needs `-i <key>` and a key source the coordinator has not decided.
**How to apply:** open P3s: apply's same-key check compares the last two tokens (a key comment slips by); the README and a test comment show the old argv; ADR rules say "until #752 lands" (coordinator's). Traps: merging main into the PR branch marked 22 paths "not read" so the re-review did not count (reset and force-push needed the owner's word); the classifier denied the first hostexec edit until a request named it; post-review must be the bare `fabric-pr post-review <n> < file`. See [[post-review-bare-and-verbatim]].

*References: post-review-bare-and-verbatim*

*Anchors: `tools/fabric/provisioning/ssh_host.py::merge_keys`, `tools/fabric/hostexec.py::IdentitiesOnly=yes`*

*Observed 2026-12-13 (python-dev)*
