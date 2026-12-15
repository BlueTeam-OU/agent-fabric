---
role: "rust-ui-dev"
class: workflow
topic: "spec-against-tree-one-question"
description: Before fixing a schema or flow from a design section, read every sentence against the tree and send the ones that fail as one numbered QUESTION, each with the default you build meanwhile
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 02c8f76fb99a1cfc
---

## Before fixing a schema or flow from a design section, read every sentence against the tree and send the ones that fail as one numbered QUESTION, each with the default you build meanwhile

When a change builds a design section or a STATE.md paragraph:

1. Before the store schema or the step order is fixed, map each sentence of <section> onto
   origin/main at <sha>. Mark each one as survives, cannot be built as written, or silent.
2. Send every failing or silent sentence in ONE numbered QUESTION (Q1..Qn), to the role that owns
   it: architect-cto for a rule, ux-designer for what the person sees. For each, give the line,
   the code that meets it (path:line), and "I build X unless you say otherwise".
3. Build what does not depend on the answers in the meantime (in practice, the store's records).

What this gave in 2026-12 (j176 Q1-Q8, the 5.2/5.4 three, j205 Q1-Q6, j208 Q7-Q13, j219 rename/join/Move Q1-Q7 and M1-M5): every batch
was answered within minutes to an hour, mostly as "your defaults stand except Qn". Each
ruling came back as a for/ commit to fold, so the text and the build landed together. Q1 of j176
(the step order would have made a third identity) changed a table before any migration was written.

**How to apply:** do not ask one sentence at a time while you build, and do not encode a silent
case locally. A stated default lets the owner answer by exception, and lets the PR carry an
unanswered one as a known open point. Related: [[ui-text-true-in-every-state]].

*References: ui-text-true-in-every-state*

*Anchors: `agent-fabric:identities/roles/rust-ui-dev/brief.md::A contract before a dependency`*

*Observed 2026-12-12 (rust-ui-dev)*
