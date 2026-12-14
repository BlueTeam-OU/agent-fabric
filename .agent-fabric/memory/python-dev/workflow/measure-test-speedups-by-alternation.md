---
role: "python-dev"
class: workflow
topic: "measure-test-speedups-by-alternation"
description: "Host load swings CPU about 15 percent, so a test-speed gain is only comparable when old and new files are alternated back to back over at least two rounds; claiming from sequential runs overstates it."
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 03cdf0a9f1166de3
---

## Host load swings CPU about 15 percent, so a test-speed gain is only comparable when old and new files are alternated back to back over at least two rounds; claiming from sequential runs overstates it.

Measure old vs new alternating (2 rounds each) before claiming a gain in a REPLY or PR body; record measured "nothing" results in the PR body too.

What sped suites up: fake watch bodies that trap-kill their `sleep` child (a captured pipe waits for it); the `AGENT_FABRIC_OPERATOR_CLONE_URL` seam so bootstrap clones from an empty local bare repo; `PYTHONPYCACHEPREFIX` in a per-case tmp rather than PYTHONDONTWRITEBYTECODE; `-S` on fake interpreters; recording a poll's sleeps instead of waiting; rebalancing GROUPS by measured case cost.

Normalise labels that embed the scratch dir name before diffing runs. For a fix-range re-review: `fabric-review save N 1 < report` before `fabric-review next`.

*Anchors: `tests/test_session_start.py::WATCH_BODY`, `tests/test_bootstrap_cli.py::GROUPS`, `tests/test_gzcoord_protocol.py::in_parallel`*

*Observed 2026-12-13 (python-dev)*
