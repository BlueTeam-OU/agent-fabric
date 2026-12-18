---
role: "domain-transit"
class: index
description: "What domain-transit knows and where it lives."
tier: 1
distilled_at: "2026-12-14"
---

# domain-transit — knowledge index

A session is given the charter and brief (in the launch prompt),
and the project's remit with a pointer to this index (from the
session-start hook) — nothing below. Open a slice when its cue
matches what you are doing; a `workflow` slice says how a kind of
work is done here, so read the matching ones before that work.
Paths are relative to this working copy; `../agent-fabric/` is the
control plane checked out beside it, and `../blueteam-fabric/` the
operator's repository beside that, which holds the roles, the
domain and shared memory and the other instance data.

## charter

- [`../blueteam-fabric/identities/roles/domain-transit/charter.md`](../blueteam-fabric/identities/roles/domain-transit/charter.md) — The transport domain: how the network is modelled, planned and drawn.

## brief

- [`../blueteam-fabric/identities/roles/domain-transit/brief.md`](../blueteam-fabric/identities/roles/domain-transit/brief.md) — How domain-transit works day to day, in any project: the transport network as data — every term defined, every result traceable to its source, checked against the real map before any textbook answer.

## domain

- [`../blueteam-fabric/memory/domains/domain-transit/domain/a-planar-corridor-cannot-see-a-bridge.md`](../blueteam-fabric/memory/domains/domain-transit/domain/a-planar-corridor-cannot-see-a-bridge.md) — Projecting a no-stop restriction by a 2D corridor restricts lines passing over/under the structure; broad scope with no contact is not a failure
- [`../blueteam-fabric/memory/domains/domain-transit/domain/a-route-number-is-not-a-service.md`](../blueteam-fabric/memory/domains/domain-transit/domain/a-route-number-is-not-a-service.md) — in a scraped route catalogue a number shared by a minibus and a trolleybus is two different services, and no trolleybus route has a published schedule at all
- [`../blueteam-fabric/memory/domains/domain-transit/domain/country-graph-fits-in-the-otp-cap.md`](../blueteam-fabric/memory/domains/domain-transit/domain/country-graph-fits-in-the-otp-cap.md) — measured OTP 2.10 memory for a [redacted]-wide graph vs the [redacted] city graph — the country graph fits the 2 GB container cap
- [`../blueteam-fabric/memory/domains/domain-transit/domain/domain-carried-2026-08-10.md`](../blueteam-fabric/memory/domains/domain-transit/domain/domain-carried-2026-08-10.md) — Overpass API vs. Geofabrik extracts: different freshness and metadata tradeoffs
- [`../blueteam-fabric/memory/domains/domain-transit/domain/georgian-osm-ways-carry-name-en.md`](../blueteam-fabric/memory/domains/domain-transit/domain/georgian-osm-ways-carry-name-en.md) — street-name locale variants in [redacted]'s OSM — name:en ~93% / name:ru ~84% of named [redacted] ways, mapper-authored
- [`../blueteam-fabric/memory/domains/domain-transit/domain/independent-tracers-share-no-cut.md`](../blueteam-fabric/memory/domains/domain-transit/domain/independent-tracers-share-no-cut.md) — A cross-check tracer that copies the first tracer's largest-component cut agrees by construction near road islands
- [`../blueteam-fabric/memory/domains/domain-transit/domain/monotonicity-by-moving-floor-cascades.md`](../blueteam-fabric/memory/domains/domain-transit/domain/monotonicity-by-moving-floor-cascades.md) — enforce ordering along a line with an anchor from the construction, never by carrying the previous result forward as the next search's floor
- [`../blueteam-fabric/memory/domains/domain-transit/domain/nominatim-settlement-is-rank-address-16.md`](../blueteam-fabric/memory/domains/domain-transit/domain/nominatim-settlement-is-rank-address-16.md) — in a Nominatim gazetteer the settlement ancestor is rank_address 16, never admin_level, and isaddress must order rather than filter
- [`../blueteam-fabric/memory/domains/domain-transit/domain/otp-pickup-type-3-is-boardable.md`](../blueteam-fabric/memory/domains/domain-transit/domain/otp-pickup-type-3-is-boardable.md) — OTP 2.10 non-flex boards a pickup_type 3 stop exactly as 0; type 1 removes it and silently walks the rider to a neighbour
- [`../blueteam-fabric/memory/domains/domain-transit/domain/otp-street-name-language-follows-the-request.md`](../blueteam-fabric/memory/domains/domain-transit/domain/otp-street-name-language-follows-the-request.md) — OTP 2.10 walk-step streetName language — planConnection without locale gives OSM `name`, legacy `plan` gives name:en, a locale picks name:<lang>; underpass is a bogus name
- [`../blueteam-fabric/memory/domains/domain-transit/domain/stop-names-carry-their-own-quote-marks.md`](../blueteam-fabric/memory/domains/domain-transit/domain/stop-names-carry-their-own-quote-marks.md) — an OSM stop name can carry its own quotation marks in any convention, so a locale key that quotes {place} nests them; answer such a question by codepoint in the source cache and in both feed builds
- [`../blueteam-fabric/memory/domains/domain-transit/domain/the-timetable-does-not-bound-operations.md`](../blueteam-fabric/memory/domains/domain-transit/domain/the-timetable-does-not-bound-operations.md) — the schedule answers what the service PLANS, never what a vehicle or a shift actually does — those are bounded by driver behaviour, not by a published window
- [`../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md`](../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md) — The attribution key is written by runtime/claude-code/user-settings.py, run from tools/fabric/bootstrap.py (shared)

## workflow

- [`.agent-fabric/memory/domain-transit/workflow/arm-owner-word-ignores-authorization.md`](.agent-fabric/memory/domain-transit/workflow/arm-owner-word-ignores-authorization.md) — arming below the minimum on a coordinator DECISION carrying the owner's word — --basis is what counts; --authorization is not read
- [`.agent-fabric/memory/domain-transit/workflow/ask-arming-authority-never-wait-on-owner.md`](.agent-fabric/memory/domain-transit/workflow/ask-arming-authority-never-wait-on-owner.md) — a PR that needs a word to arm — REQUEST the arming authority by GZCoord and take the next job; never stop asking the owner
- [`.agent-fabric/memory/domain-transit/workflow/ci-fix-on-main-reaches-a-pr-only-by-fold.md`](.agent-fabric/memory/domain-transit/workflow/ci-fix-on-main-reaches-a-pr-only-by-fold.md) — A PR that is red from a test or runner breakage already fixed on main stays red until origin/main is folded in; a re-run does not help, and the fold disarms
- [`.agent-fabric/memory/domain-transit/workflow/clean-fsck-does-not-mean-a-checkout.md`](.agent-fabric/memory/domain-transit/workflow/clean-fsck-does-not-mean-a-checkout.md) — a clone whose remote has no main stays on an unborn HEAD with an empty tree, yet fsck and git status read clean; a consistency check must also show that HEAD resolves
- [`.agent-fabric/memory/domain-transit/workflow/fabric-tools-run-from-checkout.md`](.agent-fabric/memory/domain-transit/workflow/fabric-tools-run-from-checkout.md) — before running a fabric tool a request names "on main", fast-forward the agent-fabric checkout — the fabric-* commands on PATH run whatever it holds
- [`.agent-fabric/memory/domain-transit/workflow/inbox-watch-only-as-tracked-task.md`](.agent-fabric/memory/domain-transit/workflow/inbox-watch-only-as-tracked-task.md) — Start gzcoord-inbox --until-delivery only as a harness background task, never with & / disown inside a compound command
- [`.agent-fabric/memory/domain-transit/workflow/job-intake-homes-project-requests-in-agent-fabric.md`](.agent-fabric/memory/domain-transit/workflow/job-intake-homes-project-requests-in-agent-fabric.md) — a REQUEST sent with PROJECT agent-fabric becomes a job homed in agent-fabric even when the work is in another repo; the commit guard then blocks it
- [`.agent-fabric/memory/domain-transit/workflow/memory-is-filed-by-session-directory.md`](.agent-fabric/memory/domain-transit/workflow/memory-is-filed-by-session-directory.md) — a memory lands in the corpus of the repository the session stood in, not the one it is about; write a fact about another repo from that repo's session, and no home-directory paths
- [`.agent-fabric/memory/domain-transit/workflow/old-claude-code-binaries-are-the-free-space.md`](.agent-fabric/memory/domain-transit/workflow/old-claude-code-binaries-are-the-free-space.md) — in a disk-hygiene round on an account with no build trees, the old Claude Code binaries kept after an update are what frees space; check no process runs one before removing it
- [`.agent-fabric/memory/domain-transit/workflow/reflection-check-corpus-before-admitting.md`](.agent-fabric/memory/domain-transit/workflow/reflection-check-corpus-before-admitting.md) — In a fabric-reflect pass, grep origin/main's .agent-fabric/memory across every role before writing a lesson; broadcasts are often already slices
- [`.agent-fabric/memory/domain-transit/workflow/stale-origin-head-skews-branch-counts.md`](.agent-fabric/memory/domain-transit/workflow/stale-origin-head-skews-branch-counts.md) — fabric-branches counts against a local origin/HEAD that can be stale (pointing at a for/ branch), so main shows hundreds of commits 'off'; check ls-remote --symref before believing a big count

## recall

- [`../blueteam-fabric/identities/roles/domain-transit/recall.md`](../blueteam-fabric/identities/roles/domain-transit/recall.md) — Where domain-transit's knowledge lives — charter, remit, distilled slices, this agent's memory — and how to trace a claim to its sources.
