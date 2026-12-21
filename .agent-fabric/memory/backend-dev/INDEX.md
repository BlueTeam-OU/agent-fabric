---
role: "backend-dev"
class: index
description: "What backend-dev knows and where it lives."
tier: 1
distilled_at: "2026-12-14"
---

# backend-dev — knowledge index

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

- [`../blueteam-fabric/identities/roles/backend-dev/charter.md`](../blueteam-fabric/identities/roles/backend-dev/charter.md) — The backend that owns meaning: endpoints, services, data access, and the interpretation the clients are not allowed to do.

## brief

- [`../blueteam-fabric/identities/roles/backend-dev/brief.md`](../blueteam-fabric/identities/roles/backend-dev/brief.md) — How backend-dev works day to day, in any project: what the job is, the kind of thing it knows, the lines with the other roles, what it reads first.

## domain

- [`../blueteam-fabric/memory/domains/backend-dev/domain/a-write-states-its-intent.md`](../blueteam-fabric/memory/domains/backend-dev/domain/a-write-states-its-intent.md) — When the meaning of a write depends on current state (first decision vs correction, create vs replace), the request must say which it means; inferring intent from state turns a stale page into a silent overwrite of someone else's write.
- [`../blueteam-fabric/memory/domains/backend-dev/domain/actions-rerun-keeps-old-workflow.md`](../blueteam-fabric/memory/domains/backend-dev/domain/actions-rerun-keeps-old-workflow.md) — A PR check fails on CI configuration that main has since fixed — a re-run will not pick up the fix; update the branch from main
- [`../blueteam-fabric/memory/domains/backend-dev/domain/advisory-lock-and-concurrency-control.md`](../blueteam-fabric/memory/domains/backend-dev/domain/advisory-lock-and-concurrency-control.md) — SET LOCAL lock_timeout has no retroactive effect on a pg_advisory_xact_lock call issued before it, and this backend never uses SERIALIZABLE
- [`../blueteam-fabric/memory/domains/backend-dev/domain/aspnet-bare-client-fault-statuses.md`](../blueteam-fabric/memory/domains/backend-dev/domain/aspnet-bare-client-fault-statuses.md) — Shaping every client-fault status as problem+json in ASP.NET Core minimal APIs — where 415/413/408/400 are actually produced and why no throw arm sees most of them
- [`../blueteam-fabric/memory/domains/backend-dev/domain/cancellation-filter-lets-late-failure-escape.md`](../blueteam-fabric/memory/domains/backend-dev/domain/cancellation-filter-lets-late-failure-escape.md) — A retry loop's `catch when (!ct.IsCancellationRequested)` lets a transport failure that lands after cancellation escape as that failure, not as cancellation
- [`../blueteam-fabric/memory/domains/backend-dev/domain/commit-graph-only-fsck-after-crash.md`](../blueteam-fabric/memory/domains/backend-dev/domain/commit-graph-only-fsck-after-crash.md) — after a host crash git fsck prints only "for commit-graph" lines — a stale commit-graph file, not lost objects; verify with the graph off, then rewrite it
- [`../blueteam-fabric/memory/domains/backend-dev/domain/config-key-colon-is-a-section.md`](../blueteam-fabric/memory/domains/backend-dev/domain/config-key-colon-is-a-section.md) — A dictionary-bound config key cannot hold ':' (a host:port) — it becomes a child section and the entry silently vanishes
- [`../blueteam-fabric/memory/domains/backend-dev/domain/constraint-test-asserts-constraint-name.md`](../blueteam-fabric/memory/domains/backend-dev/domain/constraint-test-asserts-constraint-name.md) — Writing or editing a test that expects a Postgres constraint violation — assert the constraint's name, not only the SQLSTATE, and make the bad row violate only that one constraint
- [`../blueteam-fabric/memory/domains/backend-dev/domain/derived-data-stamp-covers-the-code.md`](../blueteam-fabric/memory/domains/backend-dev/domain/derived-data-stamp-covers-the-code.md) — Data computed at import and read later (folded names, normalised keys, precomputed spans) — stamp it with the version of EVERY input that decides it, code included, and make the reader refuse a mismatch observably
- [`../blueteam-fabric/memory/domains/backend-dev/domain/dotnet-test-gotchas.md`](../blueteam-fabric/memory/domains/backend-dev/domain/dotnet-test-gotchas.md) — Two nullable-reference-type gotchas in test doubles/assertions against framework interfaces
- [`../blueteam-fabric/memory/domains/backend-dev/domain/dst-local-time-conversion.md`](../blueteam-fabric/memory/domains/backend-dev/domain/dst-local-time-conversion.md) — UTC-to-local conversion for a downstream local-time-string API is only ambiguous on fall-back, and the downstream tie-break can silently schedule earlier than intended
- [`../blueteam-fabric/memory/domains/backend-dev/domain/for-update-wait-rereads-only-locked-rows.md`](../blueteam-fabric/memory/domains/backend-dev/domain/for-update-wait-rereads-only-locked-rows.md) — Under READ COMMITTED a SELECT … FOR UPDATE OF t that waited re-reads only t's row; joined rows stay as the pre-wait snapshot — lock alone, then read in a new statement
- [`../blueteam-fabric/memory/domains/backend-dev/domain/gate-order-tests-need-the-later-gate-failing.md`](../blueteam-fabric/memory/domains/backend-dev/domain/gate-order-tests-need-the-later-gate-failing.md) — a test that a gate refuses "first" must leave the LATER gate failing too; satisfying the later gate to test "records nothing" silently drops the order check
- [`../blueteam-fabric/memory/domains/backend-dev/domain/gc-cannot-see-ancestor-cgroup-limit.md`](../blueteam-fabric/memory/domains/backend-dev/domain/gc-cannot-see-ancestor-cgroup-limit.md) — The .NET GC sizes itself from its own cgroup's memory.max only; a limit on an ANCESTOR (the 12 GiB user slice) is invisible, so a test process grows to the host's RAM and is OOM-killed by the kernel instead of collecting
- [`../blueteam-fabric/memory/domains/backend-dev/domain/hosted-service-dispose-before-stop.md`](../blueteam-fabric/memory/domains/backend-dev/domain/hosted-service-dispose-before-stop.md) — A hosted service with a retry loop must survive Dispose before or during StopAsync, and a store error during the stop
- [`../blueteam-fabric/memory/domains/backend-dev/domain/importer-counts-what-it-tolerates.md`](../blueteam-fabric/memory/domains/backend-dev/domain/importer-counts-what-it-tolerates.md) — An importer reading a producer's file (export, feed) — store your own reading of derived values, count every disagreement/clamp/skip in the report with a warning, refuse the file only for what the producer cannot have written
- [`../blueteam-fabric/memory/domains/backend-dev/domain/insert-guard-does-not-bound-commit.md`](../blueteam-fabric/memory/domains/backend-dev/domain/insert-guard-does-not-bound-commit.md) — A reader that serves closed time windows needs the writer bounded from stamp to COMMIT on the reader's clock; a WHERE clock_timestamp() guard only bounds statement start
- [`../blueteam-fabric/memory/domains/backend-dev/domain/jwtbearer-valid-issuer-is-widened-by-the-document.md`](../blueteam-fabric/memory/domains/backend-dev/domain/jwtbearer-valid-issuer-is-widened-by-the-document.md) — Pinning a JWT issuer in JwtBearer — ValidIssuer alone does not pin it; the fetched discovery document's issuer is also accepted
- [`../blueteam-fabric/memory/domains/backend-dev/domain/k-suppression-holds-across-responses.md`](../blueteam-fabric/memory/domains/backend-dev/domain/k-suppression-holds-across-responses.md) — Designing an aggregate read with small-cell (k) suppression — the property must hold across every response a caller can combine, not per response; serve fixed disjoint closed tiles, stable against writers and sweeps
- [`../blueteam-fabric/memory/domains/backend-dev/domain/keycloak-admin-api-convergence-traps.md`](../blueteam-fabric/memory/domains/backend-dev/domain/keycloak-admin-api-convergence-traps.md) — Converging a Keycloak realm over the admin REST API (read-compare-write) — what import and REST store differently, so a second run is not a no-op
- [`../blueteam-fabric/memory/domains/backend-dev/domain/keycloak-step-up-traps.md`](../blueteam-fabric/memory/domains/backend-dev/domain/keycloak-step-up-traps.md) — Keycloak step-up (LoA 2) traps that pass silently: a skipped credential step grants the level, custom client scopes drop acr/auth_time, a required action blocks password grants
- [`../blueteam-fabric/memory/domains/backend-dev/domain/media-urls-meet-the-browser-element.md`](../blueteam-fabric/memory/domains/backend-dev/domain/media-urls-meet-the-browser-element.md) — Before shaping a media read, check how the client's element will load the URL: an <img>/<video> src sends no Authorization header, so a 302 from a bearer-only route never reaches it; and an HLS manifest plays natively only in Safari.
- [`../blueteam-fabric/memory/domains/backend-dev/domain/middleware-error-ordering.md`](../blueteam-fabric/memory/domains/backend-dev/domain/middleware-error-ordering.md) — Guard middleware that throws must be registered after the problem-details middleware — correction qualifying the gzapp ADR citations
- [`../blueteam-fabric/memory/domains/backend-dev/domain/name-the-failing-half-not-a-quantifier.md`](../blueteam-fabric/memory/domains/backend-dev/domain/name-the-failing-half-not-a-quantifier.md) — Writing or reviewing prose, a log line or an error message about a guard over two or more conditions — name which condition failed; a quantified sentence ("both", "and", "no X and Y") inverts under negation
- [`../blueteam-fabric/memory/domains/backend-dev/domain/npgsql-command-timeout-ends-lock-waits.md`](../blueteam-fabric/memory/domains/backend-dev/domain/npgsql-command-timeout-ends-lock-waits.md) — Setting or documenting a statement bound next to a lock bound (Npgsql Command Timeout, lock_timeout) — the client-side timeout cancels a lock wait too, so the wait ends at the lower of the two with a different error; the factory bakes 30…
- [`../blueteam-fabric/memory/domains/backend-dev/domain/npgsql-pooling.md`](../blueteam-fabric/memory/domains/backend-dev/domain/npgsql-pooling.md) — NpgsqlDataSource, not raw NpgsqlConnection, is what OTel query-span instrumentation hooks — correction qualifying the gzapp ADR citation
- [`../blueteam-fabric/memory/domains/backend-dev/domain/offset-less-instants-take-the-process-zone.md`](../blueteam-fabric/memory/domains/backend-dev/domain/offset-less-instants-take-the-process-zone.md) — Parsing a date-time at any boundary in .NET (request body, engine response, feed) — a string without an offset is read in the process's local zone, UTC in a container; require the offset or read the exact scalar
- [`../blueteam-fabric/memory/domains/backend-dev/domain/one-read-test-needs-a-moving-clock.md`](../blueteam-fabric/memory/domains/backend-dev/domain/one-read-test-needs-a-moving-clock.md) — How to write a test that pins "one clock read per operation" so it can actually fail
- [`../blueteam-fabric/memory/domains/backend-dev/domain/otel-instrumentation.md`](../blueteam-fabric/memory/domains/backend-dev/domain/otel-instrumentation.md) — OTel's default histogram bucket ladder is millisecond-shaped and lies about seconds-valued metrics
- [`../blueteam-fabric/memory/domains/backend-dev/domain/pipefail-grep-q-pipe-false-miss.md`](../blueteam-fabric/memory/domains/backend-dev/domain/pipefail-grep-q-pipe-false-miss.md) — Shell script with set -o pipefail: `cmd | grep -q PAT` reports a match as a miss once cmd still has output to write — capture, then match
- [`../blueteam-fabric/memory/domains/backend-dev/domain/tile-proxy-performance.md`](../blueteam-fabric/memory/domains/backend-dev/domain/tile-proxy-performance.md) — Zero-copy PipeWriter streaming beats buffered ReadAsByteArrayAsync for a proxy path — correction qualifying the gzapp ADR citations
- [`../blueteam-fabric/memory/domains/backend-dev/domain/uuidv7-same-millisecond-order-is-random.md`](../blueteam-fabric/memory/domains/backend-dev/domain/uuidv7-same-millisecond-order-is-random.md) — Guid.CreateVersion7 has no counter inside a millisecond, so two ids minted in one ms sort by random bits; a test that ORDER BYs minted ids and asserts positions is a coin flip
- [`../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md`](../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md) — The attribution key is written by runtime/claude-code/user-settings.py, run from tools/fabric/bootstrap.py (shared)

## workflow

- [`.agent-fabric/memory/backend-dev/workflow/account-wide-job-closes-in-place.md`](.agent-fabric/memory/backend-dev/workflow/account-wide-job-closes-in-place.md) — How to close a job that needs no commits (a disk cleanup, a sweep, an fsck round): reply first, switch to activate it, done, then remove the empty worktree switch cut
- [`.agent-fabric/memory/backend-dev/workflow/fabric-jobs-mark-active-before-the-work.md`](.agent-fabric/memory/backend-dev/workflow/fabric-jobs-mark-active-before-the-work.md) — Doing a short job (a memory fix, a reply) before running fabric-jobs to make it active — switch then refuses to leave it, because it dates "memory changed" from the last active stamp
- [`.agent-fabric/memory/backend-dev/workflow/fabric-review-rereview-card-base.md`](.agent-fabric/memory/backend-dev/workflow/fabric-review-rereview-card-base.md) — Writing a fabric-review brief request — a PR's re-review gives pr + range from the last posted review's head, and NO previous_findings or card_base (both read from that review); card_base only for a PR-less ranged request whose base is…
- [`.agent-fabric/memory/backend-dev/workflow/pgrep-wait-loop-self-match.md`](.agent-fabric/memory/backend-dev/workflow/pgrep-wait-loop-self-match.md) — A background "wait until no dotnet build runs" loop using pgrep -f deadlocks on its own command line
- [`.agent-fabric/memory/backend-dev/workflow/podman-prune-all-takes-pulled-images.md`](.agent-fabric/memory/backend-dev/workflow/podman-prune-all-takes-pulled-images.md) — Freeing disk from container images — remove your own built images by name; `podman image prune -a` also deletes every pulled base image
- [`.agent-fabric/memory/backend-dev/workflow/post-crash-commit-graph-rebuild.md`](.agent-fabric/memory/backend-dev/workflow/post-crash-commit-graph-rebuild.md) — After a host freeze/reboot, fsck "for commit-graph" errors with clean objects — rebuild the graph, it is not corruption
- [`.agent-fabric/memory/backend-dev/workflow/stale-origin-head-inflates-sweep.md`](.agent-fabric/memory/backend-dev/workflow/stale-origin-head-inflates-sweep.md) — fabric-branches reports a clean main hundreds of commits off the default branch: the clone's origin/HEAD is stale; also --all runs only with --sweep and from inside a working copy

## threads

- [`.agent-fabric/memory/backend-dev/threads.md`](.agent-fabric/memory/backend-dev/threads.md) — blueteam-fabric has no main on origin; its default branch is a for/ branch, so branch sweeps there measure against that branch

## recall

- [`../blueteam-fabric/identities/roles/backend-dev/recall.md`](../blueteam-fabric/identities/roles/backend-dev/recall.md) — Where backend-dev's knowledge lives — charter, remit, distilled slices, this agent's memory — and how to trace a claim to its sources.
