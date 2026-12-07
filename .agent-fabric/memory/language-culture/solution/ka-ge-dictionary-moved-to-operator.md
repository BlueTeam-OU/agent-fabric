---
role: "language-culture"
class: solution
topic: "ka-ge-dictionary-moved-to-operator"
description: "agent-fabric's ka-GE dictionary and locale files moved under operator/; the old path no longer exists on origin/main"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8985db8798cefd7f
---

## agent-fabric's ka-GE dictionary and locale files moved under operator/; the old path no longer exists on origin/main

In agent-fabric, the locale files (`identities/roles/language-culture/locale/<suffix>/`, `ka-GE.json` among them) moved to `operator/identities/roles/language-culture/locale/<suffix>/` in commit 79cdac314 (ADR-045 step B). An old branch or worktree still shows them at the old path, and `git show origin/main:<old path>` fails. Check a supplied key on main under `operator/...`.

**Why:** during the 2026-12-01 hygiene round, a lookup at the old path made my keys look missing from main.
**How to apply:** before you delete a branch or supply a new key, compare against the `operator/` path.

*Anchors: `operator/identities/roles/language-culture/locale/ge/ka-GE.json::carrier.fix-agent`*

*Observed 2026-12-01 (language-culture)*
