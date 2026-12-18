---
role: "flutter-dev"
class: index
description: "What flutter-dev knows and where it lives."
tier: 1
distilled_at: "2026-12-14"
---

# flutter-dev — knowledge index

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

- [`../blueteam-fabric/identities/roles/flutter-dev/charter.md`](../blueteam-fabric/identities/roles/flutter-dev/charter.md) — The mobile clients and the shared package they depend on: screens, state, platform integration, client tests.

## brief

- [`../blueteam-fabric/identities/roles/flutter-dev/brief.md`](../blueteam-fabric/identities/roles/flutter-dev/brief.md) — How flutter-dev works day to day, in any project: the mobile clients, their shared package and what they need to run; interpretation stays off the client.

## domain

- [`../blueteam-fabric/memory/domains/flutter-dev/domain/a-green-check-is-evidence-only-once-seen-red.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/a-green-check-is-evidence-only-once-seen-red.md) — A test or guard that passes proves nothing until it has been watched FAIL on the defect it guards — three times a green run was blind to the very change it was meant to catch.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/contract-closure-unevaluatedproperties.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/contract-closure-unevaluatedproperties.md) — To tell whether a gzapp contract closes an object, check unevaluatedProperties — additionalProperties alone is wrong wherever the schema uses $ref.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/dart-gotchas.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/dart-gotchas.md) — Dart null-aware map-entry operator binds to the value, not the key
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/dart-io-post-follows-only-303.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/dart-io-post-follows-only-303.md) — A real-socket test that a POST "never follows the redirect" can only fail for 303 under dart:io; 301/302/307/308 POSTs are not followed even with followRedirects on
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/dio-json-transform-eats-5xx-status.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/dio-json-transform-eats-5xx-status.md) — dio decodes a JSON-labelled body BEFORE checking the status — an undecodable 5xx becomes a status-less unknown; fetch as plain text where the status matters
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/display-only-control-is-not-a-button.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/display-only-control-is-not-a-button.md) — A control that only shows something (a compass, a status) must not be exposed to the screen reader as a button, and its tooltip must not merely repeat its label.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/fcm17-token-vs-fid.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/fcm17-token-vs-fid.md) — firebase_messaging 17 deprecates getToken() for register()/onRegistered, which hand out the installation id (FID), not a registration token
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/flutter-attach-baseline.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/flutter-attach-baseline.md) — flutter attach takes the CURRENT source as what the device runs: edits made before attaching never hot-reload; attach first, then edit
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/flutter-no-guarded-zone-two-handlers.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/flutter-no-guarded-zone-two-handlers.md) — A Flutter app's error sink is FlutterError.onError plus PlatformDispatcher.instance.onError — wrapping bootstrap in runZonedGuarded switches the second one off.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/i18n-slot-holds-a-bare-value.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/i18n-slot-holds-a-bare-value.md) — A copy placeholder carries one bare value whose grammar the formatter fixes — a day or other qualifier gets its own key chosen by a local-date comparison, and the date skeleton is the locale holder's call because intl's forms carry case…
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/import-skip-guard-checks-outputs.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/import-skip-guard-checks-outputs.md) — A "skip if already built/imported" guard or a "current?" check must test what the step produces against its inputs, never a marker, the file's existence or its own hash — an older run leaves the same marker.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/killed-flutter-test-leaves-children.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/killed-flutter-test-leaves-children.md) — A flutter test run killed by the harness (timeout, OOM) leaves its dartvm and frontend_server children alive for hours, and they are what starve the next run.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/locked-phone-ble-scan.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/locked-phone-ble-scan.md) — A locked Android phone hears the beacon only with a FILTERED scan, renewed, and a beacon advertising fast enough — measured 2026-09-28 on the bench phone
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/measurement-can-be-the-signature.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/measurement-can-be-the-signature.md) — Before a number exonerates or explains, ask what mechanism produces it — a too-perfect value can be the defect's signature, and a correlated attribute can pose as the cause.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/next-calendar-day-not-24h.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/next-calendar-day-not-24h.md) — "Tomorrow at the same wall clock" is DateTime(y, m, d + 1, h, min), never add(Duration(days: 1)) — and a test of it can only fail when run in a DST-observing zone.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/notification-title-carries-the-action.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/notification-title-carries-the-action.md) — A notification whose variant asks the reader to act needs its own title, not only its own body — a lock screen or collapsed shade may show the title alone
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/pump-event-queue-does-not-wait-for-io.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/pump-event-queue-does-not-wait-for-io.md) — A Dart test that pumps the event queue to "let the code reach" a stream listen races real file I/O; synchronise on the controller's onListen instead
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/pushed-route-first-frame-is-offstage.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/pushed-route-first-frame-is-offstage.md) — A route pushed by go_router builds its first frame OFFSTAGE (hero controller); find.byType skips it — a "stale first frame" test needs skipOffstage false
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/regex-source-scan-gotchas.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/regex-source-scan-gotchas.md) — A quote-exclusion character class breaks on delimiter-swapped literals; use a tempered token, require unicode:true for \p{L}, and scan whole files for multi-line matches
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/riverpod-testing.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/riverpod-testing.md) — Riverpod 3.x FamilyNotifier test migration breaks silently, not loudly
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/riverpod3-ref-in-dispose-throws.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/riverpod3-ref-in-dispose-throws.md) — Riverpod 3 ConsumerState — any ref.read/watch in State.dispose throws a StateError in release too, silently skipping the rest of dispose
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/rule-over-data-count-whole-population.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/rule-over-data-count-whole-population.md) — Before a predicate or exclusion rule over real data ships, count it over the whole dataset and read every exception — a sample lies, and an "exception" may be a convention.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/supplied-copy-is-byte-exact.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/supplied-copy-is-byte-exact.md) — Locale copy can carry bytes an eye cannot check — a Cyrillic С that looks like Latin C, a no-break space before a unit or after № — so commit supplied strings by paste and verify the code points with a script.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/translated-text-wraps-never-ellipsises.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/translated-text-wraps-never-ellipsises.md) — A localised label or step line wraps, never truncates with an ellipsis — the cut lands on the meaningful tail (the street name, the word itself), and ru/ka run longer than the English the layout was judged on.
- [`../blueteam-fabric/memory/domains/flutter-dev/domain/unawaited-teardown-reset-before-await.md`](../blueteam-fabric/memory/domains/flutter-dev/domain/unawaited-teardown-reset-before-await.md) — a stop()/teardown on a long-lived (non-autoDispose) notifier that callers fire unawaited must reset its state before its first await
- [`../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md`](../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md) — The attribution key is written by runtime/claude-code/user-settings.py, run from tools/fabric/bootstrap.py (shared)

## solution

- [`.agent-fabric/memory/flutter-dev/solution/flutter-test-reads-repo-data-ci-filter.md`](.agent-fabric/memory/flutter-dev/solution/flutter-test-reads-repo-data-ci-filter.md) — A gzapp Flutter test that reads repo data outside its package (contract fixtures, product/i18n, tileserver styles) must be watched by that app's filter in ci.yml AND flutter-coverage.yml, or a data-only PR skips it
- [`.agent-fabric/memory/flutter-dev/solution/gpg-keyboxd-stale-lock.md`](.agent-fabric/memory/flutter-dev/solution/gpg-keyboxd-stale-lock.md) — gpg hangs with "database_open ... waiting for lock (held by <pid>)" and the pid is dead — clearing a stale keyboxd lock in your own ~/.gnupg

## workflow

- [`.agent-fabric/memory/flutter-dev/workflow/a-memory-lives-with-the-project-it-describes.md`](.agent-fabric/memory/flutter-dev/workflow/a-memory-lives-with-the-project-it-describes.md) — Write a memory into the memory directory of the project it is about, not the session's starting one — the drain stamps that directory's project as its origin and checks its anchors there
- [`.agent-fabric/memory/flutter-dev/workflow/assets-for-another-agent-go-on-a-for-branch.md`](.agent-fabric/memory/flutter-dev/workflow/assets-for-another-agent-go-on-a-for-branch.md) — Delivering files (captures, images) to another agent: a commit on a <host>/<login>/for/<caller>/<what> branch in the caller's repository, never an artifact page — a private page does not reach another account
- [`.agent-fabric/memory/flutter-dev/workflow/bench-phone-no-route-is-another-subnet.md`](.agent-fabric/memory/flutter-dev/workflow/bench-phone-no-route-is-another-subnet.md) — A bench phone answering 'No route to host' is on a LAN this host does not route — stand down and report, never retry or change the network
- [`.agent-fabric/memory/flutter-dev/workflow/blocked-job-notes-outlive-the-session.md`](.agent-fabric/memory/flutter-dev/workflow/blocked-job-notes-outlive-the-session.md) — Before a job blocks across sessions, put its working notes in the job itself or a pushed branch — fabric-branches --sweep deletes an ended session's scratchpad whole
- [`.agent-fabric/memory/flutter-dev/workflow/gone-upstream-check-remote-head-first.md`](.agent-fabric/memory/flutter-dev/workflow/gone-upstream-check-remote-head-first.md) — In a post-crash check, "main...origin/main [gone]" or an unborn main can just mean the remote has no main; read ls-remote --symref before calling it damage
- [`.agent-fabric/memory/flutter-dev/workflow/jobs-chore-without-artifact.md`](.agent-fabric/memory/flutter-dev/workflow/jobs-chore-without-artifact.md) — recording a chore that lands nothing (e.g. a REPLY-EXPECTED: no broadcast's disk cleanup) in fabric-jobs — drop it with the reason, never mark it done
- [`.agent-fabric/memory/flutter-dev/workflow/merge-target-replaces-it-never-deletes.md`](.agent-fabric/memory/flutter-dev/workflow/merge-target-replaces-it-never-deletes.md) — A memory with merge_target and no body does not retire a slice section — the drain only replaces a section with the correcting text, and an unmatched target is filed as an empty topic of its own
- [`.agent-fabric/memory/flutter-dev/workflow/passenger-apk-local-build.md`](.agent-fabric/memory/flutter-dev/workflow/passenger-apk-local-build.md) — How to build gzapp's passenger release APK on develop-qzapp despite the read-only, incomplete /opt/android-sdk; never run flutter test during the build
- [`.agent-fabric/memory/flutter-dev/workflow/red-check-fixed-on-main-needs-push.md`](.agent-fabric/memory/flutter-dev/workflow/red-check-fixed-on-main-needs-push.md) — A PR check red for a cause already fixed on main does not go green on a re-run; fold origin/main (--no-ff) and push, then re-arm
- [`.agent-fabric/memory/flutter-dev/workflow/red-check-outside-the-range-is-rerun.md`](.agent-fabric/memory/flutter-dev/workflow/red-check-outside-the-range-is-rerun.md) — A PR's gate is red on a test the range does not touch, byte-identical to main and green there — re-run the failed job, never push a fix onto the PR; a head-scoped arm word survives a re-run, not a push
- [`.agent-fabric/memory/flutter-dev/workflow/resend-a-request-a-session-drained.md`](.agent-fabric/memory/flutter-dev/workflow/resend-a-request-a-session-drained.md) — A REQUEST whose recipient's session drained it and ended without replying is invisible to their next cursor — re-send it as the same ask naming the original MESSAGE-ID; after repeated silence send one consolidated list asking for the work…
- [`.agent-fabric/memory/flutter-dev/workflow/review-pinned-range.md`](.agent-fabric/memory/flutter-dev/workflow/review-pinned-range.md) — A review that should count on a PR must be of a pushed range (pinned); a diff-file review cannot be posted, and Codex needs card_base when the range starts on a branch merge
- [`.agent-fabric/memory/flutter-dev/workflow/same-role-sibling-routing.md`](.agent-fabric/memory/flutter-dev/workflow/same-role-sibling-routing.md) — When a role has two holders, a request or "they wait on you" may concern the sibling's work; establish whose it is on origin before building or answering
- [`.agent-fabric/memory/flutter-dev/workflow/settle-meaning-before-copy-request-strengthened.md`](.agent-fabric/memory/flutter-dev/workflow/settle-meaning-before-copy-request-strengthened.md) — Before a copy REQUEST goes to three locale holders, settle meaning, trigger timing, what may be read alone, and the delivery shape — the wake keys repeated the call-sign rounds, and the stop-call count keys repeated it again
- [`.agent-fabric/memory/flutter-dev/workflow/sweep-keeps-every-flutter-worktree.md`](.agent-fabric/memory/flutter-dev/workflow/sweep-keeps-every-flutter-worktree.md) — fabric-branches --sweep never removes a Flutter worktree, since a pub get leaves ignored generated files in every app; read them and remove the worktree by hand

## threads

- [`.agent-fabric/memory/flutter-dev/threads.md`](.agent-fabric/memory/flutter-dev/threads.md) — gzapp passenger boarding_evidence_reporter_test "the timer ticks at the given interval" is a real-clock test that fails under full-suite load

## recall

- [`../blueteam-fabric/identities/roles/flutter-dev/recall.md`](../blueteam-fabric/identities/roles/flutter-dev/recall.md) — Where flutter-dev's knowledge lives — charter, remit, distilled slices, this agent's memory — and how to trace a claim to its sources.
