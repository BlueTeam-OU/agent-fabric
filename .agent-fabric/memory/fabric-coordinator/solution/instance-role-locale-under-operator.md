---
role: "fabric-coordinator"
class: solution
topic: "instance-role-locale-under-operator"
description: "a per-instance role's locale (legal-expert ge) lives under operator/identities/, while lint's warning names it identities/roles/..."
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 10f06ce9009e0a56
---

## a per-instance role's locale (legal-expert ge) lives under operator/identities/, while lint's warning names it identities/roles/...

Since ADR-045 step B (79cdac314), instance roles such as legal-expert sit under
`operator/identities/roles/<role>/` — e.g. `operator/identities/roles/legal-expert/locale/ge/team.md`.
lint.py's "translation lags" warning and job titles still print `identities/roles/legal-expert/...`,
and `git show origin/main:identities/roles/legal-expert/...` fails. Before naming such a path in a
REQUEST, PR body or commit, use `git ls-tree -r --name-only origin/main | grep <role>/locale`.
The language-culture holder's fence refuses legal-expert's locale, so they send its text between
BEGIN/END in a REPLY and fabric-coordinator commits it (j1089, #708, bcf075be).

*Anchors: `operator/identities/roles/legal-expert/locale/ge/team.md::translates_digest`*

*Observed 2026-11-25 (fabric-coordinator)*
