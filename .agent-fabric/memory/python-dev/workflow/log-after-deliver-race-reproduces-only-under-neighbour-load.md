---
role: "python-dev"
class: workflow
topic: "log-after-deliver-race-reproduces-only-under-neighbour-load"
description: "agentd logs 'answered' after deliver(), so a test reading logs the moment a reply arrives races it; use until(), and reproduce such load-only flakes by running the file beside its neighbour suites with separate TMPDIRs."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 55b95bd242b27d38
---

## agentd logs 'answered' after deliver(), so a test reading logs the moment a reply arrives races it; use until(), and reproduce such load-only flakes by running the file beside its neighbour suites with separate TMPDIRs.

Any assertion on a daemon log line made right after the reply must poll (`until()`), since handle() logs after deliver().

Reproduction: it never failed alone (5 clean runs) but failed 2 of 8 with three neighbour suites running at once (as the parallel runner does). Run the file 8 times beside neighbours, separate TMPDIRs, read failures from the file's own output.

Review report posting: save the reviewer's report verbatim (de-indented, plus the brief's dispatch header block); a condensed rewrite via heredoc was refused by the classifier as undermining oversight. Unrelated reds (EPEL download, a protocol case on debian) clear with `gh run rerun <id> --failed`. Brief request needs `mode: review` and `repository`.

*Anchors: `tests/test_control_agentd_dual.py`, `tools/fabric/control/agentd.py::agentd: answered`*

*Observed 2026-12-13 (python-dev)*
