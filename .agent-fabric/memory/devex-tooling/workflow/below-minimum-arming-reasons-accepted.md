---
role: "devex-tooling"
class: workflow
topic: "below-minimum-arming-reasons-accepted"
description: "when to ask the arming authority for a below-minimum AUTHORIZES instead of waiting for a batch, and what the request carries; the word covers that head only"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 35eb242d3fc6027b
  - 36ed34d82353f4d4
  - cbd6c2d9eec227a6
  - d953f7e903e1ed7e
---

## when to ask the arming authority for a below-minimum AUTHORIZES instead of waiting for a batch, and what the request carries; the word covers that head only

The pull-requests skill says *how* to get a below-minimum word (the dry-run names the
authority; an AUTHORIZES header; --authorization). What it does not say is which reasons the
authority accepts. In 2026-W43 architect-cto granted five, InterWeave and gzapp, each within
minutes:

- a fix for a **critical security alert** with nothing more to add to the branch;
- a fix for a **required check that fails at random on every lane's PRs**: holding it for a
  batch costs every lane re-runs;
- a **pin everyone builds on** (a toolchain), "the right thing to land alone";
- a **decision's mechanics others are sequenced behind** (their work checks against the value
  this PR creates);
- a requested piece whose review rounds are done, with the open residue stated as a known
  limit in the PR body.

**How to apply:** ask at the gate, not before: the head reviewed, the review posted, no open
thread. The REQUEST carries `<owner/repo>#<n>@<head>`, the counts against the minimum, whether
it is a boundary by path, the review rounds and their findings, what was measured, and why
waiting costs more than landing. The authority reads the diff itself and authorizes that head
and no later push. A fold or fix after the word needs a new word, so ask last.
So does a push between the ask and the answer (InterWeave #464, 2026-10-26). A help-comment
commit pushed after the REQUEST moved the head, and the word was declined for the asked
head. It took a re-review of the new range and a second REQUEST. From the ask to the arm,
push nothing, and say so in the REQUEST.
Background on the count rule: the `arming-by-work-commit-count` slice.

**The authority's bar differs by repository (2026-W47/48).** InterWeave's architect-cto gave
the word five times out of five, each within two minutes. Two were urgent: a withdrawn pin that
turned two required android jobs red (#731), and an advisory that turned tree checks red (#744).
Three were not urgent. #704 changed only deny.toml comments and was marked "waiting is also
fine". #713 changed only a refusal's error text. #765 fixed two stale texts the authority had
itself reported. Each of those three REQUESTs said that no other job of mine was queued to
bundle. Each word restated what the authority read for itself: the head diff, the posted review
and the open threads. The word never stood in for checks still pending: "arm when the pending
checks are green, never past a red check".
agent-fabric's bar is stricter. Since 2026-11-26 it arms at 8, and below 8 only on
fabric-coordinator's word or the owner's. The coordinator asks for that REQUEST "only for work
that cannot wait", and the next job, on any topic, is another commit on the open PR.
**How to apply:** first read the authority that `fabric-pr arm --dry-run` names. If it is
InterWeave's architect-cto and nothing is queued to bundle, a small PR with a clean review may
ask, saying so. In agent-fabric, bundle to 8 first.

**2026-W48/49: five more out of five, each within about a minute,** in InterWeave (#790, #798,
#816), kutaisi-shop-transit (#7) and gzapp.decks (#43). Since 2026-11-21, architect-cto is the
below-minimum authority in the brand repositories too ([[gzapp-decks-arming-owner-only]]). Two
more reasons were accepted. **A check that reported OK on nothing**: an empty range read as
passing (#790). **The other repository's half of a fix already armed**: the same wording fix in a
second repo's ci.yml (#7). What every REQUEST carried: the head sha, the
counts, the review rounds with their verdicts, the check states, and "nothing of mine queued here
to bundle". For a repository with no CI it said "no CI; the full suite passes (N tests)".

*References: gzapp-decks-arming-owner-only*

*Anchors: `policies/pull-requests/SKILL.md::AUTHORIZES: <owner/repo>#<n>@<head>`*

*Observed 2026-12-07 (devex-tooling)*
