---
role: "fabric-coordinator"
class: rationale
topic: "repo-git-md-full-copy-per-repo"
description: "a repository's own git rules go into repos/<repo>.git.md as the WHOLE engine text plus its section (owner 2026-12-12), because that layer replaces the engine text whole"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c479579341a2b765
---

## a repository's own git rules go into repos/<repo>.git.md as the WHOLE engine text plus its section (owner 2026-12-12), because that layer replaces the engine text whole

ADR-019 §5 rule 9 / tools/fabric/git_rules.py: the first layer found wins whole, never merged
(repos/<repo>.git.md, operator/prompt/git.md, identities/prompt/git.md). A repo file with only the
repository's lines would drop the commit loop, the arming numbers and the attribution ban.
The owner chose a full copy per repository (2026-12-12, j83) over an additive-addendum amendment.

**Why:** no change to agent-fabric's code. Wrong earlier note, corrected 2026-12-13: both settings
validators (tools/validate_policies.py) refused any non-.json file in repos/, so a .git.md needs a
validator change first. REQUEST 01a26f5e to develop-qzapp/devex-tooling (settings taxonomy holder)
asks for that plus the three files, built as engine@3f4c2bded + section (sha256 in the message).
After it lands: read back fabric-git-rules in each repo, then ask gzapp (architect-cto), gzapi.legal
(legal-expert-ge), gzapp.decks (brand-comms, "Git discipline" paragraph) and gateway (CLAUDE.md §8,
"until the git rules state them") to drop the duplicated lines.
**How to apply:** every change to identities/prompt/git.md must be re-copied into each repos/*.git.md
(gzapp, gzapi.legal, gzapp.decks as of 12-12). Nothing catches the drift; check
`gh api repos/<org>/agent-fabric-settings/contents/repos` after any engine git.md edit. j83 drafts:
~/.local/state/fabric-coordinator/j83/*.git.md (built from 801ed0fb9). The fleetdeck no-upstream-merge
rule needs no repo file: its remit (.agent-fabric/roles/rust-ui-dev.md "Keeping current") carries it.

*Observed 2026-12-13 (fabric-coordinator)*
