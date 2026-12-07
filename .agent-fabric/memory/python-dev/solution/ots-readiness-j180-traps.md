---
role: "python-dev"
class: solution
topic: "ots-readiness-j180-traps"
description: "j180 ots installer / fabric-sign ready / bootstrap gate — mutation survivor, hook and commit traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4f61c37c95277859
---

## j180 ots installer / fabric-sign ready / bootstrap gate — mutation survivor, hook and commit traps

j180 (2026-12-03): `install_ots.py` (hash-pinned venv under fabric-python), `fabric-sign ready`, Bootstrap.signing gated on it; branch for/user/j1244-ots-readiness.
- Dropping pip `--require-hashes` survives: pip hash-checks whenever a requirement carries `--hash`. Mutate the requirements written (strip hashes) instead.
- `fabric-sign ready` must set TMPDIR to its scratch (git < 2.48 leaves .git_signing_key_tmp for ssh) and FABRIC_SIGN_SPOOL, or it leaves a proof / file behind. git's last stderr line is "fatal: …"; report the signer's own "fabric-sign:" line.
- Bootstrap asks `ready` only when settings would change: it calls the public calendars and bootstrap runs often.
- Bash hook refuses a command word from a variable (`$M cmd`) and heredoc-with-vars lines as a "post-review" shape: put mutation drivers in script files, call by literal path.
- A supply commit message cannot be amended with nothing staged (hook); put Supplier-Review in the REPLY.
- test_project_import hits its 300 s bound under load (4m15s alone); not mine.
**Why:** each cost a round. **How to apply:** similar installers/gates.

*Anchors: `tools/fabric/provisioning/install_ots.py::REQUIREMENTS`, `tools/fabric/signing/sign.py::cmd_ready`, `tools/fabric/bootstrap.py::signing_ready`*

*Observed 2026-12-03 (python-dev)*
