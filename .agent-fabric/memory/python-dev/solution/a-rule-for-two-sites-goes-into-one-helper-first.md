---
role: "python-dev"
class: solution
topic: "a-rule-for-two-sites-goes-into-one-helper-first"
description: "A refusal-record rule stated for two sites goes into one helper in the first commit; fixturing the clone path versus the rebuild path of a mirror seed"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4015823fe99e3165
---

## A refusal-record rule stated for two sites goes into one helper in the first commit; fixturing the clone path versus the rebuild path of a mirror seed

A mirror's refusal record is moved beside it, or the "could not be kept at <path>" clause is returned, by one helper used by both seed_child's clone branch and the rebuild. The review caught that fixing only the clone branch left the rebuild's message without the path: **a rule stated for two sites goes into one helper in the first commit.**

Fixture traps (first-contact tests): seed_child takes the clone path only while the child is OFF the fabric's main (point the fabric's `refs/remotes/origin/main` at its root commit, restore after); on main it rebuilds from `--remote`, so the rebuild refusal needs a bare remote holding an unsigned commit (an unsigned commit only in the bundle passes the rebuild and refuses later, leaving the mirror). A non-empty directory at `<id>.refusal.json` makes os.replace fail. Rename a mirror aside, never rmtree, when a later section needs it.

*Anchors: `tools/fabric/secretstore/mirrors.py::_keep_refusal`, `tests/test_first_contact.py::bad_remote`*

*Observed 2026-12-13 (python-dev)*
