---
role: "python-dev"
class: workflow
topic: "j189-scope-own-re-home-state"
description: "j189 #743 merged 55cb77034: carried scope-own names screen the re-homed claim only (CARRIED_PATTERNS), citations too; review/arm traps"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4cf15f564f260822
  - 8502de0d7fa987d3
---

## j189 #743 merged 55cb77034: carried scope-own names screen the re-homed claim only (CARRIED_PATTERNS), citations too; review/arm traps

#743 merged 2026-11-30 (55cb77034; 5 work, 0 fix). layout.py `carried_from` came from fabric-coordinator (1a299017a); mine: `CARRIED_PATTERNS` + `claim_patterns` (core.py), `load_hygiene` takes the difference by tuple equality, `screen_hygiene` applies them to the claim's text fields and, alone, to its citations. distribute REQUEST sent to develop-qzapp/user; layout.py:308-310 docstring still stale (theirs).

**Why:** round 1 found that folding the carried entries into PROJECT_PATTERNS redacted the control plane's own sections (write_slice substitutes the whole body); round 2 that the References line, rendered from citations after screen_hygiene, then escaped. A fix that moves a pattern set to a narrower site must be checked for every later renderer of the same claim.
**How to apply:** under 8 work commits needs coordinator's `AUTHORIZES: ...#N@head` REPLY, then `fabric-pr arm N --authorization <id> --basis "..."`; a re-review starts only from a POSTED round, so post each report (abridged reports carry a dispatcher note) before briefing the next; the brief refuses `previous_findings` for a PR re-review; a Bash command whose text mentions the post/review words may hit the pr hook, so keep scripts in files. A second `gzcoord-inbox` exits "already running" while the first still lives; its delivery arrives on the first.

*Anchors: `tools/fabric/assembler/core.py::CARRIED_PATTERNS`, `tools/fabric/assembler/intake.py::CARRIED_PATTERNS`*

*Observed 2026-11-30 (python-dev)*
