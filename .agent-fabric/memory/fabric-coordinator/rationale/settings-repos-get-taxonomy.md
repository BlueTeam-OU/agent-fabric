---
role: "fabric-coordinator"
class: rationale
topic: "settings-repos-get-taxonomy"
description: "settings repos (BlueTeam-OU, gzapi-org agent-fabric-settings) get a .agent-fabric/taxonomy.json binding devex-tooling — owner word 2026-12-13 (j104)"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8355b5a18e028a38
---

## settings repos (BlueTeam-OU, gzapi-org agent-fabric-settings) get a .agent-fabric/taxonomy.json binding devex-tooling — owner word 2026-12-13 (j104)

Owner 2026-12-13 (j104), asked in session: each agent-fabric-settings repository gets
`.agent-fabric/taxonomy.json` binding devex-tooling (the registry's owner of both), so the drain
writes devex-tooling's slices there, and a fabric-coordinator claim from a settings working copy
is re-homed to agent-fabric by the assembler (`rehome_unbound`, intake.py). The alternatives were
turned down: no corpus with hand re-filing, which recurs every drain, and dropping the claims.

**Why:** with no taxonomy, `bound_role_ids` returns None, so the drain skips the project
(the 12-07 run3b "skip settings-*" lines, lint "no projects/settings-*/taxonomy.json binds").
Done 12-13. The re-homed 4 are on agent-fabric#881. The settings trees are patches plus
~/drain-wc/2026-12-07/j104-SETTINGS-LANDING.md, landed by j257 and j258. The job guard refuses a
commit in another project's working copy, so a drain that writes two repositories is
one job per repository. Do not commit the index-only run's agent-fabric last-drain-report.json:
it replaces the full report with that run's.
**How to apply:** the settings validator only globs orgs/ and repos/, so `.agent-fabric/` does not
trip it. The 12-07 bundles are in ~/.local/state/agent-fabric/agents/operator-fabric-h2/drain/2026-12-07/
{user,devex-tooling}/agent-fabric-settings*.tar.

*Observed 2026-12-13 (fabric-coordinator)*
