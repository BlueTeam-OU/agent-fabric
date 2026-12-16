---
role: "python-dev"
class: solution
topic: "a-loader-of-a-committed-file-treats-a-wrong-shape-as-absent"
description: "A loader of a committed JSON file must treat valid-JSON-not-an-object as absent or unknown, not crash; a drain age bound reads the committed watermark under --all; AUTHORIZES must be a header"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1c6cdd2538d07b4c
---

## A loader of a committed JSON file must treat valid-JSON-not-an-object as absent or unknown, not crash; a drain age bound reads the committed watermark under --all; AUTHORIZES must be a header

- A watermark loader caught OSError/ValueError/TypeError but not AttributeError: a committed report that is valid JSON and not an object crashed the harvest. **Class: a loader of a committed file treats a wrong shape as absent.**
- The age bound (`oldest_drainable_ms`, `drainable`) is measured against the previous watermark also under `--all`; the consumer falls back to claims + held when the key is absent (an older control agent).
- Test mtimes: `os.utime` with a float of ms/1000 truncates (wm+7 read back as wm+6); use whole-second offsets.
- `fabric-pr arm --authorization` reads `AUTHORIZES:` from the message *header* beside TO, never the body: ask for a resend with the full sha as a header. A security-boundary path (even one allowlist key) arms under the minimum only on that word; ask for it in the REPLY that names the PR.
- Copy every dispatch-block line (including `review_id`) into the report file before posting; see [[post-review-bare-and-verbatim]].

*References: post-review-bare-and-verbatim*

*Anchors: `tools/fabric/harvest_memory.py::age_since_ms`, `tools/fabric/drain_due.py::drainable`*

*Observed 2026-12-13 (python-dev)*
