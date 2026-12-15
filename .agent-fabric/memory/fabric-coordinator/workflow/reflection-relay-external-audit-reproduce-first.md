---
role: "fabric-coordinator"
class: workflow
topic: "reflection-relay-external-audit-reproduce-first"
description: "Relaying an external audit's findings to holders: check the cited code is byte-identical on current main, say the claims are the audit's, and ask for reproduction before any fix, with evidence back for any that does not reproduce"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f5b4749f78bb7208
---

## Relaying an external audit's findings to holders: check the cited code is byte-identical on current main, say the claims are the audit's, and ask for reproduction before any fix, with evidence back for any that does not reproduce

The owner handed me a 15-finding external audit of an older main. I split it by authority entry into four REQUESTs, each built the same way:
- I had checked that the cited code was byte-identical on today's main.
- The claims were marked as the audit's, not mine.
- Each finding was to be reproduced before it was fixed, and a finding that did not reproduce came back with evidence instead of a fix.
- The acceptance asked for a failing-first test and the mutations.

All four holders confirmed every finding on main before changing anything. One, the Codex sandbox, was shown with a planted canary. Four PRs merged the same day. No round was spent on a claim that did not hold.

**Why:** an audit's line numbers and premises refer to the tree it read. Relaying a claim as my own would pass along a premise I never checked ([[request-verify-premise-before-sending]]). Asking for reproduction makes the holder the verifier, and the failing-first test becomes the proof.

**How to apply:** for any third-party finding list (an audit, a scanner, a review from outside the fleet), first confirm the cited code still exists as cited on origin/main. Then send one REQUEST per holder's entry, worded "the claims are X's, not mine; reproduce each before you fix it; if one does not reproduce, reply with your evidence". Findings that fall in the never-list stay with me, as a job of my own.

*References: request-verify-premise-before-sending*

*Anchors: `AGENTS.md::verified against the tree before anything is done`*

*Observed 2026-12-09 (fabric-coordinator)*
