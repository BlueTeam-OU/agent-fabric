---
role: "brand-comms"
class: workflow
topic: "memory-filed-under-the-project-it-describes"
description: "Before saving a memory with a roles_class — file it in the memory directory of the project it is about, not the one the session stands in; each directory drains to its own project's corpus"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "brand-comms-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - cb5e3a7462947da3
---

## Before saving a memory with a roles_class — file it in the memory directory of the project it is about, not the one the session stands in; each directory drains to its own project's corpus

The harness saves a memory in the memory directory of the working copy the
session stands in. The drain then takes that directory into *that* project's
corpus. A memory about another project, written from here, therefore lands in
a corpus whose sessions never need it, and the sessions that do need it never
load it.

**Why:** a drain review found brand-comms memories filed under the wrong
project twice. First, three deck rulings were in the website repo's corpus and
a website rule was in the decks corpus. Then eight more deck memories were
found in the website repo, written before the decks repo existed. Each move
also broke `[[links]]`, because a link resolves only inside one project's
corpus.

**How to apply:**
- Before saving a memory, name the project the memory describes: the
  repository whose tree it is checked against. Write the file in that
  project's memory directory, and add its index line to that directory's
  MEMORY.md.
- Only a role-wide rule stays where other memories link it. Moving it would
  leave their links dangling.
- When moving a memory, remove its links to memories that stay behind, and
  remove their links to it. Then check that every `[[link]]` left in each
  directory points to a memory with a roles_class in the same directory.
- This happens most when a job was filed under the sender's project; see
  [[request-job-project-is-the-senders]].

*References: request-job-project-is-the-senders*

*Anchors: `memory/README.md::Project knowledge lives in the project's repository`*

*Observed 2026-11-19 (brand-comms)*
