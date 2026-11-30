---
role: "language-culture"
class: workflow
topic: "identities-is-a-symlink-to-operator"
description: identities/ is a symlink to operator/identities/; git add needs the real path, or the commit is empty and the hook reads it as changing the whole repository
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 04bcdb1729921fa9
---

## identities/ is a symlink to operator/identities/; git add needs the real path, or the commit is empty and the hook reads it as changing the whole repository

In agent-fabric, `identities` is a symlink to `operator/identities`. `git add identities/...` fails with "beyond a symbolic link" and stages nothing. The pre-commit hook then refuses the empty commit as changing "the whole repository", which looks like an authority problem. Stage the files as `operator/identities/roles/<role>/locale/ge`, and check that the commit landed before you push (j188, 2026-11-26, 63ad4f0e).

*Anchors: `identities`*

*Observed 2026-11-26 (language-culture)*
