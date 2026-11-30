---
role: "python-dev"
class: solution
topic: "stripped-copy-fixes-and-arm-owner-word-phrase-j168"
description: "j168 #719 — stripped-copy shim links, own operator half in fixtures, absent-vs-null registry, and the arm basis phrase"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6a5982ca895b2cab
---

## j168 #719 — stripped-copy shim links, own operator half in fixtures, absent-vs-null registry, and the arm basis phrase

j168 (#719): a stripped copy leaves ADR-045 shim links dangling; strip_instance now walks the tree and removes every link whose realpath is under operator/ (not a hand list, not the link's own text: chains dangle too). A fixture that copies routing/ must also build its own `<fixture>/operator/routing` and not link the checkout's operator/.
- Absence of a file is decided by `os.path.lexists`, never by a parsed `None`: JSON `null` parses to None and must stay an error.
- A stripped run in the session environment shows false reds (AF_UNIX path too long under a long TMPDIR; test_launch crash case; a load-flaky agentd_dual); rerun with `env -i` and a short TMPDIR before believing them, and check origin/main.
- A security-boundary PR under 8 work commits arms only with `--basis` containing the exact phrase "owner's word" (not "owner word"), plus `--defer "<head8>:F<n>" why` for a carried P3.
- The fabric-pr post-review call must be the bare command with `< file`; extract the subagent report in a separate call.
**Why:** each cost a refused command or a rerun. **How to apply:** next stripped-copy or arm-on-owner-word job.

*Anchors: `tests/instance_fixtures.py::strip_instance`, `tools/fabric/git_rules.py::_render`, `tests/test_tests_read_fixtures.py::STRIPPED_RED`*

*Observed 2026-11-27 (python-dev)*
