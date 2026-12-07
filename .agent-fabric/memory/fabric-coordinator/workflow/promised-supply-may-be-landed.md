---
role: "fabric-coordinator"
class: workflow
topic: "promised-supply-may-be-landed"
description: "before supplying a promised commit onto a peer's PR, check main for its patch-id — it may have landed by another PR"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ef62c1e371940c02
---

## before supplying a promised commit onto a peer's PR, check main for its patch-id — it may have landed by another PR

j1302 (2026-12-06): I had promised python-dev-03 an ADR-022 rule 11 commit onto #797 before arming. A cherry-pick conflicted. The reason was that the amendment had already landed on main with #787 (326c0364e, 9db380b62, 88975497c, patch-id equal to my j1190 commits). So I sent AUTHORIZES for the unchanged head 513893b2 (REPLY 01a24b69).
**Why:** a session writes a promise, and a later session finds the work already landed by some other route. Supplying it again would only add conflicts and a head change, which costs a re-review.
**How to apply:** before folding or cherry-picking promised work, compare `git patch-id --stable` with origin/main's log for those paths (`git log origin/main -- <paths>`) and diff the files against main. See [[ancestor-is-not-landed-check-reverts]] and [[request-job-may-be-done-before-launch]].

*References: ancestor-is-not-landed-check-reverts, request-job-may-be-done-before-launch*

*Anchors: `docs/adr/history/ADR-022-amendments.md::A 2026-12-05`*

*Observed 2026-12-06 (fabric-coordinator)*
