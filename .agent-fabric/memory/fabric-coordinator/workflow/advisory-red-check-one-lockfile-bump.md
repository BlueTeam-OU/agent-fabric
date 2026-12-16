---
role: "fabric-coordinator"
class: workflow
topic: "advisory-red-check-one-lockfile-bump"
description: "A new dependency advisory turns a required supply-chain check red on every PR of a repo; one holder bumps the lockfile alone and its arm is authorized below the boundary minimum"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - eba20ef5844e1b65
---

## A new dependency advisory turns a required supply-chain check red on every PR of a repo; one holder bumps the lockfile alone and its arm is authorized below the boundary minimum

When an advisory published after main's last green run (cargo-deny / RustSec,
the same in any lockfile ecosystem) reds a required check, every open and
future PR of that repository is blocked by something none of them changed.

**Why:** 2026-12-07, one serde_json advisory pair reddened FleetDeck's
"supply chain" and InterWeave's "tree checks" the same day. In each repo one
holder took the bump; the lockfile is a security-boundary path (minimum 8),
and bundling seven more commits onto the bump would have held the whole repo
and made the security diff harder to read.

**How to apply:**
- Name one lockfile holder (the path's taxonomy role, fewest open jobs) to bump
  the advised crate alone (`cargo update -p <crate>`), and broadcast that no one
  else bumps or touches the lockfile / deny config for it.
- As boundary authority, give the AUTHORIZES at its 1 work commit after checking
  the remote diff is that crate's version and checksum only and the review gate
  is on the head; head-scoped as always.
- Tell the other PR authors: after it merges, fold main and push — a re-run of
  the red job reuses the old merge commit and stays red; the push disarms an
  armed PR, so re-arm.

*Anchors: `policies/pull-requests/SKILL.md::boundary_authority`*

*Observed 2026-12-12 (fabric-coordinator)*
