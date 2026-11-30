---
role: "language-culture"
class: workflow
topic: "ka-term-change-sweeps-every-locale-file"
description: choosing or changing a term in one locale file — sweep every ge file by concept on the same branch, list kept sites in the REPLY
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric-j193-reflection-pass-2026-w48-run-fabric"
derived_from:
  - 19c4fa492a524fae
---

## choosing or changing a term in one locale file — sweep every ge file by concept on the same branch, list kept sites in the REPLY

When a term is chosen or changed in one locale file, sweep every file of the locale that carries the concept on the same branch: charter.md, brief.md, worker.md, harness.md, ka-GE.json, the shared prompt/locale/ge pieces, and legal-expert's ge copies (those by BEGIN/END in the REPLY). Sweep by concept, not string: at each hit of the old word read the source for which concept it names, and list the sites that keep the old word, with the reason, in the delivery REPLY.

**Why:** in W48 the holder term ("როლის შემსრულებელი", split from "მფლობელი", owner) took four rounds: j187 fixed brief.md only, j188 charter.md, the coordinator then found worker.md and three ka-GE.json keys (j189), and review found charter.md:184 (#712 F3, j190). Each round cost a request, a branch and a fold, and meanwhile one word named two concepts.

**How to apply:** before settling a term, `git grep` the old word and its stem across `operator/identities/roles/language-culture/locale/<suffix>/` and `identities/prompt/locale/<suffix>/`, then legal-expert's copies; check each hit against the source. This differs from a source lag, which is only named, since the coordinator asks every locale together; a split term is a defect in my own glossary and is fixed in the same job. Its executable form would be a per-locale term-table lint, which is for fabric-coordinator to take up.

*References: dictionary-value-has-readers-outside-the-dictionary, first-pass-settled-terms*

*Anchors: `operator/identities/roles/language-culture/locale/ge/charter.md::როლის შემსრულებელი`, `operator/identities/roles/language-culture/locale/ge/ka-GE.json::send.presence-no-holder`*

*Observed 2026-11-28 (language-culture)*
