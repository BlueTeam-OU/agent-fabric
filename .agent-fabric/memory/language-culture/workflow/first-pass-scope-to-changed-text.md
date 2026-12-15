---
role: "language-culture"
class: workflow
topic: "first-pass-scope-to-changed-text"
description: "A locale-worker first pass also flags file-wide terms; on a re-render, act only on findings in the changed text"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 23f79ebfb58e4d15
  - 6579a22e628337bb
  - 711f3d36d120c18a
---

## A locale-worker first pass also flags file-wide terms; on a re-render, act only on findings in the changed text

On a translation re-render (j47, locale/ru/team.md for #253, commit 719e16b0) the locale-worker first pass returned ~20 findings; about half concerned file-wide terms or text the source did not change. Five, in the changed text, were taken; the rest were recorded as dismissed in the notes, not deleted. Why: the worker sees only the paragraphs sent and not the file's vocabulary; changing a term in one paragraph breaks consistency, and untouched text is outside a re-render. How to apply: act on findings in the changed text; leave file-wide terms (a separate whole-file job if needed); log dismissed first-pass findings as such. An older error in untouched text found during a re-render is named in the REPLY as out of scope and not fixed in that diff: fabric-coordinator takes it as its own commit on main after the PR merges (decision 01a14c4c, 2026-10-17). A second case (j144, ru harness.md, 2026-12-07): the request said nothing else changes; of 11 first-pass findings two were about older text and were left alone and named in REPLY 01a24ea7 as out of scope.

*References: locale-tags-byte-identical*

*Anchors: `identities/roles/language-culture/locale/ru/worker.md`*

*Observed 2026-10-14 (language-culture)*
