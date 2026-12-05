---
name: pull-requests
description: "How a change reaches main as a pull request in the fabric's projects: one change has one owner and the roles it needs supply it (commits or a for/ branch, never their own PR), the integrator folds unrebased and opens the one PR, fold then the full suite then one blind review then arm, a PR armed by its work-commit count against the repository's minimum (fabric-pr arm --dry-run) and below it only on the owner's word or its arming authority's, and one open PR per agent and repository with the next piece of work as another commit on it. Load it before you open, supply, fold, add to, arm or disarm a pull request, or state a PR's status."
---

# Pull requests

The team section of your launch prompt holds the short form of these
rules; this is the whole of them. A project's own instruction file may
add to them, never loosen them.

## One change, one PR

**A change whose pieces only make sense together lands as one PR.**
When a partial landing is a defect — a contract status against the wire
served, a migration against its reader — the role that owns the concern
integrates: contributors push branches and open no PR; the integrator
merges them unrebased into one branch, opens the one PR naming whose
range is which, and arms it. One blind review covers the range; a
finding on any hunk, a contributed one too, is the integrator's to fix
and re-review, never sent back (but a hunk a fence keeps from the
integrator, which its supplier fixes). Independent work of
*different owners* stays separate PRs.

## Supplying and folding

**A change has one owner; the roles it needs supply it.** The caller —
the lane holding the consuming code, contract or screen — owns the
branch, the PR and the arming. A supplier delivers one
commit onto the caller's branch, or a contributor branch
`<host>/<supplier>/for/<caller>/<what>` the caller folds unrebased
(once the caller's PR is on main, the supplier's next
`fabric-branches --sweep` deletes it from origin);
where the composition is the caller's file (a template's markers, a
dictionary's keys) it delivers the authored text by locator and the
caller commits it, citing the message. A supplier never opens a PR for
supplied work and dispatches no review of its own part: it hands off
its own checks (the test failing before and passing after, the
mutations, the full suite) under `Supplier-Review:`; a finding on its
hunks from the caller's one review is the caller's to fix (ADR-020 §5
rule 11; the dispatch guard denies a review from a `for/` branch). The caller arms, never with an unanswered
`REQUEST` of its own; person-facing copy is never self-authored (a
caller's draft ships as a marked placeholder). The order is fixed: fold
every supply, then the project's full suite as CI runs it, then one blind review, then
arm — all on that head; a new supply starts again at the fold. The
review is posted as one bare command, `fabric-pr post-review [--repo
<owner/name>] <n> < <report>`, nothing chained before or after: a
wrapped one goes to the auto-mode classifier, which refuses it as
[Self-Approval] for the session, and a hook denies it first.

## Arming

**A code PR is armed by its work-commit count** (review fixes excluded)
against the repository's minimum, which `fabric-pr arm --dry-run` prints —
never a number from memory. Below it, bundle before you ask anyone:
take your next queued jobs in that repository onto the PR as further
work commits, whatever their topic, while the branch is addable (One
open pull request, below), until it reaches the minimum — each
PR costs a full CI run, a review and an arming. A word below the
minimum is for work that cannot wait (a broken `main`, a path the
owner has put first), and its basis says why. At it or above, arm once the review gate is
met (a posted review of the head, no open P1/P2 on it, and nothing
open from an earlier round). That last part is gate 4c: a `Finding:` of
any posted review chain stays open until a later `Judgement:` closes
it, at any P-level, a fresh full review included, and a review it
cannot read refuses; so does a blocked job of yours on the PR's
branch, unless its blockers have all cleared. `--defer
"<head8>:F<n>" "<why>"` lifts one finding and `--defer-job j<n>
"<why>"` one job, each recorded in the arming comment. Below it, or for a
security-boundary change under the boundary minimum, the dry-run names who
may give the word: the owner, whose word ("arm <n>") goes in your basis as
"the owner's word", or the repository's arming authority
(`commits.below_min_authority`, `commits.boundary_authority`), whose
holder sends you a DECISION or REPLY whose metadata, beside `TO:`, carries
`AUTHORIZES: <owner/repo>#<n>@<head>` (arm reads the header, never the
body), whose message id you pass with --authorization, or arms it from a
session bound to that role (`fabric-pr arm <n> --basis "<role>'s word"`,
with `--any-owner` when the PR is another session's, always where
`authority_own_prs` is false). Ask the one it
names, after the review; an authority vouches only for the head it names.
Unless the dry-run says the owner arms it by their own hand. Never without
the gate. Nobody waits idle on a word to arm: where the dry-run names an arming authority, ask it by
`REQUEST`, not the owner, and work on a job in another repository
(`fabric-jobs switch <id>`) until the word arrives: a commit on this PR moves the head the word
names, and `fabric-jobs switch` would put a same-repository job on it. On a PR-mode repository with no required check and no CI at
all (no `.github/workflows` on the base, none added by the PR), a head
with no check arms only on the owner's separate word, "owner's no-CI
word" in the basis: "the owner's word" lifts the count, never the
checks, and neither stands in for the other. No arming authority gives the no-CI word, and a settings or operator
repository names no authority: both stay the owner's (ADR-019 rule 4). Any PR status you state carries its counts ("PR <n> is unarmed:
6 work, 2 fix, minimum 8").

**An arming is withdrawn as it was given: on the PR, with a basis.**
`fabric-pr disarm <n> --basis "<why>"` sets the head's `fabric/armed`
to pending, takes the PR out of the merge queue and off auto-merge, and
posts "Disarming basis: …" naming your role and the head. You may
disarm your own PR; another session's only with `--any-owner` and the
owner's word or the arming authority's, held by your binding — never
on `--any-owner` alone, though arm at the minimum takes that. Never by hand in GitHub: that leaves no record of why.

## One open pull request

**One open pull request per agent and repository**. While one is open there — unarmed, armed or queued —
the next piece of work is another commit on it if the branch is still
addable, and otherwise it waits for the merge: commit locally off
`origin/main`, open when the merge lands. Different concerns are commit boundaries, not PR
boundaries; a thing's documentation lands with it. A branch stops being
addable when the next piece depends on something being *merged*, the
branch is already queued or merged, it touches a slow or flaky surface
that would hold the rest hostage, the urgency differs, or it holds
`commits.advice_over` work commits (the repository's arming policy;
the fleet's 16) — then land, no second PR. The count runs from the
branch's first commit, not from its PR, folded commits included, so a
change whose pieces must land together opens its PR at its first fold,
each fold reviewed as its own range. Past `commits.refuse_over` (the
fleet's 32) a commit that adds work needs the owner's word in it, the
trailer `Owner-Word: <YYYY-MM-DD> "<their words>"`. The `commit-msg`
hook, CI and `fabric-pr gate` refuse one without it, and a review fix
is never refused (agent-fabric ADR-019 §5 rule 4). A fold or an
upstream sync is judged at its merge: the word goes on the merge,
which must be `--no-ff`, and admits every commit it brings. Two exceptions, said in
the new PR: a finding on the queued PR itself (better: `fabric-pr disarm` and fix on
its head), and a user-visible or CI-blocking fix that must land now.
