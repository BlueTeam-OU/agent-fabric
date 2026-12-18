---
role: "python-dev"
class: solution
topic: "boundary-pr-under-the-work-minimum-arms-on-an-authorization-header-or-the-owners-word"
description: "A security-boundary PR (ctl.py, ops/, arm.py, launch.py, secretstore, units/timers, boundary tests) under 8 work commits arms only with the coordinator's AUTHORIZES header on a REPLY/DECISION or the owner's typed word in --basis; a fix…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 458f9073634c3c16
---

## A security-boundary PR (ctl.py, ops/, arm.py, launch.py, secretstore, units/timers, boundary tests) under 8 work commits arms only with the coordinator's AUTHORIZES header on a REPLY/DECISION or the owner's typed word in --basis; a fix commit changes the head and needs its own review round.

- Route 1: ask the requester (the coordinator holder) for a REPLY/DECISION whose metadata header (not body) carries `AUTHORIZES: <repo>#<n>@<head8>`; then `fabric-pr arm --authorization <msg-id> --basis ... [--defer <head8>:F<n> "<why>"]`. The word names a head: a later fix commit needs a fresh re-review and a fresh AUTHORIZES.
- Route 2: the owner types "arm N" (or "merge N") in the session; put "the owner's word" in `--basis`. No id needed.
- A PR carrying the coordinator's unit/timer/bootstrap commit is a boundary PR even if your own part is small.
- Own PRs touching no boundary file arm after review at the repository's minimum (1 work commit in agent-fabric); `fabric-pr arm --dry-run` shows it.
- An unrelated red code-scanning alert (e.g. clear-text-storage on a test signer's public file) does not stop arm; name signer fixtures so they do not look like credentials.
- CI platform-smoke flakes (a single timing/grace test on debian/fedora) pass on `gh run rerun <run> --failed`.
- See [[review-posting-recipe-dispatch-header-card-base-and-no-previous-findings]].

*References: review-posting-recipe-dispatch-header-card-base-and-no-previous-findings*

*Anchors: `tools/fabric/github/arm.py`*

*Observed 2026-12-13 (python-dev)*
