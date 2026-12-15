---
role: "python-dev"
class: solution
topic: "j240-gpg-program-optional-override-merged"
description: j240 — GIT_GPG_PROGRAM is an optional store override; sync writes it only if executable here, unsets a stale global, removes the entry; PR 882 merged
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9d5945a69998a542
---

## j240 — GIT_GPG_PROGRAM is an optional store override; sync writes it only if executable here, unsets a stale global, removes the entry; PR 882 merged

PR 882 merged (db701cecb, 1 work 2 fix, armed on the coordinator's AUTHORIZES word via `fabric-pr arm --authorization <id>`). GIT_GPG_PROGRAM left store_provision.SHARED_NAMES and secrets_sync REQUIRED_NAMES; sync pops a non-executable stored value before values_digest, unsets a global gpg.program equal to it, removes the store entry (rm_entry), names it in `skipped`.

**Why:** a parent-shared develop-qzapp wrapper path broke every commit on fabric-h2. Bootstrap sets gpg.program only `--local` in signing.json repositories, never globally, so a skip alone left the broken global value (review P2).

**How to apply:** provision cannot remove a child's entry (no API), cleanup is the child's own sync. A re-review dispatch must carry the rendered brief text in the prompt, not a pointer to a file, or post-review finds no ledger row.

*Anchors: `tools/fabric/secrets_sync.py::gpg_program_here`, `tools/fabric/secrets_sync.py::REQUIRED_NAMES`*

*Observed 2026-12-13 (python-dev)*
