---
role: "python-dev"
class: solution
topic: "fence-untrusted-text-with-an-unguessable-terminator-not-a-denylist"
description: "Fence untrusted text with a random terminator (secrets.token_hex drawn after reading the body, redrawn if the body holds it, named in the prompt) instead of escaping spellings; invisible and look-alike characters make a deny-list…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 417c9ed509518ec3
---

## Fence untrusted text with a random terminator (secrets.token_hex drawn after reading the body, redrawn if the body holds it, named in the prompt) instead of escaping spellings; invisible and look-alike characters make a deny-list unenumerable.

`session.job_context` ends the request block at `</request-K>`, K = `secrets.token_hex(8)` drawn after the body is read, redrawn if the body contains it, and named in the prompt; the body stays verbatim (plain `</request` is still escaped by `REQUEST_CLOSE`). A first attempt (NFKC + drop Cf, then escape) was a deny-list: the reviewer listed U+034F, Hangul fillers, U+2800, Cyrillic look-alikes and U+2215 that still passed, and the fold rewrote the body (x² became x2).

**Rules:** fence with an unguessable terminator rather than escaping spellings; a test oracle must not reuse the production transform; similarly, a ReDoS fix to a link regex must include nested link text among positive controls (a narrowing stopped at an inner "[" and was a P1).

**Process:** `session.py` is a security-boundary file: under 8 work commits `fabric-pr arm` needs the owner's word in the basis. The review brief refuses a requirement that "names what was fixed" (state what must be true); a test named in a requirement is a behaviour, not a mutation. To reproduce a load flake in a launch test, inject a sitecustomize that sleeps before every interpreter start via PYTHONPATH in scratch.

*Anchors: `tools/fabric/launcher/session.py::REQUEST_CLOSE`, `tests/test_launch_job_context.py::fenced`*

*Observed 2026-12-13 (python-dev)*
