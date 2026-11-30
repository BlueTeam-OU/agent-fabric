---
role: "language-culture"
class: workflow
topic: "rerender-from-source-diff"
description: "Re-render a translation from the source diff between the old and the new translates_digest, not from the request's list of changes"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6706ea7fcd56fd9c
---

## Re-render a translation from the source diff between the old and the new translates_digest, not from the request's list of changes

A re-render request lists what changed in the English, but the list can be wrong in both directions, and a translates_digest does not prove the translation is there. In one re-render of ru team.md, the digest had once been bumped while the subagent-delegation paragraph was never translated; only the second pass found it. In another, the request named a branch-size rule that a later PR had already moved out of team.md, so there was nothing to translate. How to apply: find the source commit that matches the old digest, diff the source from there to the new commit, and translate from that diff. Once per file, check that the translation's paragraphs line up with the source's. Name any difference from the request's list in the REPLY.

*Anchors: `tools/fabric/lint_rules/locales.py::_translation_findings`, `tools/fabric/lint.py::--digest`*

*Observed 2026-11-28 (language-culture)*
