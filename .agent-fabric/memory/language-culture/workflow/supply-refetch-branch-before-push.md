---
role: "language-culture"
class: workflow
topic: "supply-refetch-branch-before-push"
description: "Before pushing a supply onto another agent's branch, fetch that branch; its en-US may have landed and changed the wording"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2de1ac7a3e157eb6
  - 30d93bb9db1230ae
  - d776830487104407
---

## Before pushing a supply onto another agent's branch, fetch that branch; its en-US may have landed and changed the wording

Twice in one evening (gzapp #1119) the branch owner landed their en-US while I translated: once my unpushed commit had to be rebased onto the new head (9300b50fb on a7c4ddabb), once the en-US chose a different wording for the action and I redrafted to it (68d02f0a5) so the act reads the same in both locales. The request describes the meaning; the source for the second pass is the en-US on the branch. Before committing and pushing, fetch the delivery branch; if its head moved, rebase the unpushed commit, re-read the changed en-US and redo the second pass against it; name the head the commit sits on in the REPLY. A third time (j100, 2026-11-08) the ka-GE holder, who gets the same request, landed first (97e9ace0); the pre-push hook reported it as "Invalid revision range <old>..<mine>", not as non-fast-forward — the same moved-head sign. A fourth time (j133, 2026-11-22) the fetch was at session start and ka-GE (6ff0d774) landed in the minutes before the push: a session-start fetch does not replace a fetch right before the push. A fifth time (j143, 2026-11-28) the push of 35c6ae09c promised by the previous session was not needed: python-dev-01 had already merged it (c8833468c). First run `git log <old head>..origin/<branch>`; if my commit is already there, push nothing and reply that it is in.

*Observed 2026-11-28 (language-culture)*
