---
role: "python-dev"
class: solution
topic: "link-report-traps-generic-files-name-no-project-and-regex-mutations-need-differing-inputs"
description: "Memory-assembler link reporting: the harvest counts every [[x]] link including in code spans, generic files must not name a project (clone lint) or join operator paths by hand, and a regex-narrowing mutation test needs an input where old…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f892b608f621ea9c
---

## Memory-assembler link reporting: the harvest counts every [[x]] link including in code spans, generic files must not name a project (clone lint) or join operator paths by hand, and a regex-narrowing mutation test needs an input where old and new regex differ.

- `harvest_memory.WIKILINK_RE` cites every `[[x]]` of a body, code or not, so a code-span link still lands in References; the unresolved-links report must mirror that.
- A project name in a docstring of a generic file passes lint in the checkout but fails `test_roots_readers` (lint in a clone) and imported-tree lint cases. Join instance paths with `roots.memory_dir`, never `os.path.join(root, "memory")` (`test_roots_seam`).
- Mutation test for a regex: pick input where old and new differ (a lone backtick needs a later backtick span in the same paragraph) or the old regex passes too.
- `tests/run.sh` waits on a host-wide full-suite lease; CI's guards-and-suites runs it too.

*Anchors: `tools/fabric/assembler/links.py::unresolved_links`, `tools/fabric/assembler/links.py::without_code`*

*Observed 2026-12-13 (python-dev)*
