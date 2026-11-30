---
role: "language-culture"
class: workflow
topic: "legal-expert-team-is-a-variant"
description: "legal-expert's ge team.md is a variant of the shared one; a re-render patches the same paragraph in both"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 9c4512d6418fcb74
---

## legal-expert's ge team.md is a variant of the shared one; a re-render patches the same paragraph in both

legal-expert's ge team.md translates the same source as the shared prompt/locale/ge/team.md and differs only by the legal word choices: "მიგნება" for finding, "ეკუთვნის" instead of "owner". A re-render therefore patches the same paragraph in both by script and writes the same digest. Only the shared file is committed on my branch. legal-expert's file goes in the REPLY between BEGIN/END, and then the working copy is restored. j185, PR #707, 2026-11-26. If the new paragraph says "owner" or "finding", use the legal variants in legal-expert's copy.

*References: ka-owner-words-in-legal-text, locale-digest-is-body-only*

*Anchors: `identities/roles/legal-expert/locale/ge/team.md::translates: identities/prompt/team.md`*

*Observed 2026-11-25 (language-culture)*
