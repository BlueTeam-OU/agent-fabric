---
role: "language-culture"
class: workflow
topic: "memory-goes-where-its-subject-is"
description: "a memory is filed in the memory folder of the project it is about, not the one the session stands in; a session sees only its own project's folder, and the drain files it into that project's corpus"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-en"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 365c15c2807867e3
---

## a memory is filed in the memory folder of the project it is about, not the one the session stands in; a session sees only its own project's folder, and the drain files it into that project's corpus

The harness keeps one memory folder per working copy. A new memory goes into the folder of the copy the session stands in, whatever it is about. That folder is the only one the session loads. The drain takes the project from that working copy's remote, so a solution, workflow or other project-scoped memory lands in that project's corpus (a domain memory goes to agent-fabric's domains wherever it was written; memory/README.md). Two failures in one week came from this:
- Three memories about gzapp were in my InterWeave folder: gzapi-brand-name, gzapp-english-holder and the validator route. gzapi-brand-name was drained into InterWeave's corpus. There, gzapp's hygiene list (a city and a country name) flagged it, and the memory had to be reworded (01a1bec9, 01a1beca).
- The working route for gzapp's i18n validator was in the InterWeave folder. Sessions working in gzapp did not see it, and two supplies said "not run" (01a1c2d9, 01a1c308). See [[validate-i18n-not-runnable-here]].

**Why:** the file path is chosen by where the session stands, not by the subject. Nothing warns that the subject is another project.

**How to apply:** before writing a memory, name the project it is about. If that is not the working copy you stand in, write it by absolute path into that project's folder (`~/.claude/projects/-home-<login>-projects-<project>/memory/`) and add its line to that folder's MEMORY.md. A correction of a drained slice is the exception: it stays where the slice's source memory is, so that its merge_target resolves. A memory about the account's own tools (inbox, jobs, memory) goes into the agent-fabric folder. Moving one that has already been drained is a question for fabric-coordinator, because its slice stays in the old corpus. Related: [[compose-from-project-working-copy]].

*References: compose-from-project-working-copy, validate-i18n-not-runnable-here*

*Anchors: `memory/README.md::project from the working copy's remote`*

*Observed 2026-11-17 (language-culture)*
