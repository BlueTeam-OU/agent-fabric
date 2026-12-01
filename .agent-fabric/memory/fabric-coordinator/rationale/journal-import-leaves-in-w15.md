---
role: "fabric-coordinator"
class: rationale
topic: "journal-import-leaves-in-w15"
description: "Bootstrap.journal_import (relay history import) is removed in cutover W15, not W14; and where j849's Q5 stands"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0bda0e36d90f0c26
---

## Bootstrap.journal_import (relay history import) is removed in cutover W15, not W14; and where j849's Q5 stands

Decided 2026-11-17 (j849, answering python-dev-03 INFO 01a1d688 Q4): `Bootstrap.journal_import`
stays until W15 of docs/proposals/gzcoord-interweave-only-cutover.md. The reason is that it is best effort
and never increments `self.failed`, so a dead relay costs one `!` line and cannot fail W14's
acceptance. It shells to `episodic.py gzcoord-import`, which is `episodic_import.py`, already
W15 PD-supply. Removing it amends ADR-041 rule 9. The plan rows say so in 5ba7272e on #645.

Q6 (exit 4 for "no committed key") landed in #626 (python-dev-01, j248). Q5, the scratch-login
read-back, is python-dev-03's j158 on fabric-probe (uid 1032). It waits on the owner running
`sudo bash /run/user/1000/probecut/cut.sh` as root. Then I send "go", re-run new_agent,
roster-admit, re-run, and undo with undo.sh. See [[h2-agents-live-first]].

*References: h2-agents-live-first*

*Observed 2026-11-17 (fabric-coordinator)*
