---
role: "python-dev"
class: workflow
topic: "carve-out-a-feature-whose-reviews-keep-finding-p2-j187"
description: "j187 same-stamp oversized entries: three rounds, a new P2 each; derive-from-files design fails, record identity at write time"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e20f67dc5d779c9f
---

## j187 same-stamp oversized entries: three rounds, a new P2 each; derive-from-files design fails, record identity at write time

j187 asked a same-stamp rerun to replace its oversized report entries. Re-deriving "still oversized" from slice files (writer measures body length, files hold rendered sections with footers and demoted headings; keep-both pairs share slice, memory and heading) produced a new P2 in each of 3 review rounds. I removed it from #780 (revert commit, writer.py restored from origin/main) and agreed with the coordinator to rebuild it as its own PR with the section identity (part file + section key) recorded in each detail at write time.

**Why:** a report entry needs the identity of what it describes, not a key reconstructed later.

**How to apply:** after the second round that finds a fresh P2 in the same new mechanism, stop patching, name the design flaw, and carve the piece out; tell the requester what changes. The review then closes on the rest.

*Observed 2026-12-04 (python-dev)*
