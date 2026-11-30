---
role: "python-dev"
class: solution
topic: "j162-carrier-strings-keys-delivered"
description: "j162/j891 carrier lines moved to en-US keys, commit 00338ac9 on the for/user branch; i18n suite scan list and lint traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ec003b2ef78b400d
---

## j162/j891 carrier lines moved to en-US keys, commit 00338ac9 on the for/user branch; i18n suite scan list and lint traps

j162 (j891): the carrier's watch, transport and send lines print through the eleven en-US keys; commit 00338ac9 on `develop-qzapp/python-dev-02/for/user/j891-carrier-strings`, based on the user's `2fefeaf3`. REPLY sent (seq 1226420).

- `tests/test_gzcoord_i18n.py` `_sources()` is an explicit file list: a key printed from a new module (here `transport/carrier.py`) reads as dead until the module is added there.
- Branch lint is red only for unfinished locale files (ru-RU, ka-GE missing the 11 keys) and a generic-file project name in the gzcoord-send SKILL.md: neither is in the python-dev entry.
- Suites under `tests/test_gzcoord_*.py` are standalone scripts (no pytest); run each with `env -i PATH HOME TMPDIR python3 <file>`.

**Why:** the next carrier-string or key change meets the same scan list. **How to apply:** add the module to `_sources()` in the same commit.

*Anchors: `tests/test_gzcoord_i18n.py::_sources`, `tools/fabric/gzcoord/transport/carrier.py::transport.carrier-absent`*

*Observed 2026-11-18 (python-dev)*
