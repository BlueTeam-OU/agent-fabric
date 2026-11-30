---
role: "language-culture"
class: workflow
topic: "supply-ahead-of-source-expected-red"
description: "A dictionary key supplied before its en-US key or the code that prints it shows an expected red; check on the PR head with the fold simulated"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 250582579beeeba4
---

## A dictionary key supplied before its en-US key or the code that prints it shows an expected red; check on the PR head with the fold simulated

A ru-RU key supplied on a for/ branch often lands before its en-US key or the code that prints it. On the supply branch alone, tests/test_gzcoord_i18n.py then shows one expected red ("en-US.json has no key nothing prints"), and lint.py names the key as absent from en-US.json (j891, j977, j261, 2026-11-18 to 19). How to apply: confirm that the same red appears on the base without your commit. Then run the suite on the integrating PR's head with your file and the English line applied, simulating the fold. The REPLY names both counts and the commit that will clear the red.

*Anchors: `tests/test_gzcoord_i18n.py::nothing prints`*

*Observed 2026-11-28 (language-culture)*
