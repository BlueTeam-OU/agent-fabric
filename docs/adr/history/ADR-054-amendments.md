# ADR-054 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-13 — the review engine starts Codex behind the gateway as a session will

§5 rule 7 gains two sentences. The Codex review engine already reaches
ChatGPT through a gateway of its own (ADR-053 rule 3); the owner asked
that it do so "as if we use it as principal harness" — by the session's
launcher path, so a review is also a running check of the route a Codex
session will take — and that the reviewer's gateway-local key stay
different from the main harness's, because "gateway must know in the
long run who is using it". The owner's words, in the coordinator's
session.

### Amendment 2026-12-20 — the session-start hook reads a link only to a tracked regular file of the tree

§5 rule 11 is new: it records what the hook already did since #706 —
give a working copy's `AGENTS.md` when Claude Code would not load it,
beside the role's remit, and never follow a link out of the tree — and
closes the question #706's round-3 review left open (j1097). A link
that stays inside the tree could still reach a file the repository
never shipped: `.env`, `.git/config`, a key kept beside the checkout.
The committed link is the repository's say-so; the target is the
owner's, and reading it would put it in session context. So a followed
link must reach a file git tracks in that working copy, and a git call
that fails or times out refuses it. A file named directly stays read
tracked or not: a project's `AGENTS.md` written before its first commit
is the owner's own text. The same review found that no case pinned the
regular-file check, which is what keeps an in-tree link to a FIFO from
blocking the hook's open until its timeout; the cases arrive with the
code, supplied by python-dev on a `for/` branch.
