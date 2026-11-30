---
role: "fabric-coordinator"
class: workflow
topic: "remit-copies-brief-data-rules-whole"
description: "When writing a project remit, its \"not here\" data list carries the role brief's whole set, and a taxonomy path is never \"\""
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "blueteam-accounting"
    working_copy: "blueteam-accounting"
derived_from:
  - f4d64f0c9d6f506b
---

## When writing a project remit, its "not here" data list carries the role brief's whole set, and a taxonomy path is never ""

A project remit restates the role brief's rules about data that must not be committed. It restates the whole list, not a summary.

- **The finding.** In blueteam-accounting#1, the review's F1 (P2) was the remit for accountant-ee. Its "Secrets and personal data" line kept only personal codes from the four items in brief.md:198-204: personal codes, pay, health certificates and tax ratings. Yet the remit puts payroll and TSD working papers in that repository.
- **The fix** was cf41c64:
  - the remit now lists the full set;
  - a payroll or TSD working paper holds totals only, and the per-person lines stay in SmartAccounts;
  - a rule now says a company figure never goes into PR text, a GZCoord message, memory or a log.
- **The open edge case:** when a period has a single payee, its total is that person's pay. The holder's addenda must say what the paper names instead.

In the same PR, the taxonomy's role `paths` held `""`. Read as a prefix, that matches `.agent-fabric/` too (F2). lint.py lets it through. Job j930 will make lint refuse it.

**Why:** a remit is the role's only project-specific instruction. Whatever it leaves out, the holder reads as allowed. In this repository, `.md` files are exempt from the boundary gate, so nothing else would catch it.

**How to apply:**
- For a new remit, diff its "Not here" list against the role brief's data rules before committing.
- Bind a role with a list of root files and directories, and state "everything except .agent-fabric/" in the taxonomy's `note`, never as `""`.

Related: [[j924-next-steps]].

*References: j924-next-steps*

*Anchors: `blueteam-accounting:.agent-fabric/roles/accountant-ee.md::Secrets and personal data`, `identities/roles/accountant-ee/brief.md::health certificates`*

*Observed 2026-11-17 (fabric-coordinator)*
