---
role: "python-dev"
class: workflow
topic: "a-liveness-check-asks-the-remote-never-tracking-refs-and-a-re-review-brief-is-dispatched-by-file"
description: "A check that a commit is on a live remote branch asks ls-remote, never tracking refs, because a fetch without --prune keeps the ref of a deleted branch"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 3c1fdc2f9f65781e
---

## A check that a commit is on a live remote branch asks ls-remote, never tracking refs, because a fetch without --prune keeps the ref of a deleted branch

Deliver accepts a sha a live origin branch holds; one only main holds counts as done, not delivered. Sha problems join a refusal only when no other evidence exists, so an open PR beside a bad sha stays accepted.

**Why:** tracking refs outlive deleted branches.
**How to apply:** a re-review brief embeds the whole previous report; dispatch the review class with the verbatim dispatch header plus 'read this brief file'. Save the previous round before next; keep the reviewer's text exact in the posted file. Commits answering review carry Answers: F<n>, others Kind: work. An open P3 from an earlier chain needs --defer with the head the finding was raised on. A supplied ADR commit can miss the merge: a clause left open needs its own branch.

*Observed 2026-12-13 (python-dev)*
