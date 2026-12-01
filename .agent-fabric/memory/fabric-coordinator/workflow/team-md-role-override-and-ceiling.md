---
role: "fabric-coordinator"
class: workflow
topic: "team-md-role-override-and-ceiling"
description: "a change to identities/prompt/team.md needs three renderings (ru, ge, legal-expert's own ge) and stays under the 28000-char launch-prompt ceiling, which accountant-ee hits first"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3d10d2dd2a68d82b
---

## a change to identities/prompt/team.md needs three renderings (ru, ge, legal-expert's own ge) and stays under the 28000-char launch-prompt ceiling, which accountant-ee hits first

Changing `identities/prompt/team.md` moves its digest, so every rendering that
translates it lags: the shared `identities/prompt/locale/{ru,ge}/team.md` AND
`identities/roles/legal-expert/locale/ge/team.md`, which `launch_prompt._locale_path`
prefers over the shared ge copy for legal-expert (held by legal-expert-ge, not
language-culture-ge). Lint only warns on a lagging digest, so the override is
easy to miss: #676 round 1 F2 (2026-11-21, j718).

Also: `tests/test_launch_prompt.py` case_every_catalogue_role_renders_under_the_ceiling
fails at 28000 characters; accountant-ee is the longest render, and on 45cd8f4d
it had about 18 characters of headroom. Measure a team.md addition there first.

**How to apply:** for any team.md edit, REQUEST three re-renders (language-culture-ru,
language-culture-ge, legal-expert-ge) in one go, and run test_launch_prompt before
pushing. Related: [[prompt-ceiling-accountant-ee]], [[locale-lint-reads-sentence-verb-as-tool]].

*References: locale-lint-reads-sentence-verb-as-tool, prompt-ceiling-accountant-ee*

*Anchors: `tools/fabric/launch_prompt.py::_locale_path`, `tests/test_launch_prompt.py::case_every_catalogue_role_renders_under_the_ceiling`*

*Observed 2026-11-21 (fabric-coordinator)*
