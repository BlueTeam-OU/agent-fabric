---
role: "db-admin"
class: index
description: "What db-admin knows and where it lives."
tier: 1
distilled_at: "2026-12-14"
---

# db-admin — knowledge index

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

- [`../blueteam-fabric/identities/roles/db-admin/charter.md`](../blueteam-fabric/identities/roles/db-admin/charter.md) — The database as a system: schema, its changes, its performance, and how it behaves in containers on developer machines.

## brief

- [`../blueteam-fabric/identities/roles/db-admin/brief.md`](../blueteam-fabric/identities/roles/db-admin/brief.md) — How db-admin works day to day, in any project: the database as a system — migrations, the constraints that make a rule true, the index for a named query — settled by a probe, not an argument.

## domain

- [`../blueteam-fabric/memory/domains/db-admin/domain/a-backfill-into-a-waiting-state-retires-rows-past-the-event.md`](../blueteam-fabric/memory/domains/db-admin/domain/a-backfill-into-a-waiting-state-retires-rows-past-the-event.md) — Before a migration backfills rows into a waiting state whose only exit is a future writer event (await boarding, await approval), retire the rows that already passed that event; derive the list from every later state, not the spec's
- [`../blueteam-fabric/memory/domains/db-admin/domain/a-day-interval-is-not-24-hours.md`](../blueteam-fabric/memory/domains/db-admin/domain/a-day-interval-is-not-24-hours.md) — Before adding an hour-bound CHECK over timestamptz stamps, grep writers for 'N days' intervals — they are calendar arithmetic in the session TimeZone.
- [`../blueteam-fabric/memory/domains/db-admin/domain/a-value-set-assertion-needs-word-bounds.md`](../blueteam-fabric/memory/domains/db-admin/domain/a-value-set-assertion-needs-word-bounds.md) — Assert.Contains is a substring test, so a closed-set assertion can be satisfied by another member of the set; and \b is wrong for snake_case values.
- [`../blueteam-fabric/memory/domains/db-admin/domain/a-wrong-reason-in-a-comment-is-an-untested-axis.md`](../blueteam-fabric/memory/domains/db-admin/domain/a-wrong-reason-in-a-comment-is-an-untested-axis.md) — When a comment misstates WHY a check works, the clause it wrongly credits is usually the one nothing tests — treat it as a missing test, not a documentation defect.
- [`../blueteam-fabric/memory/domains/db-admin/domain/an-empty-set-assertion-is-the-weakest-test.md`](../blueteam-fabric/memory/domains/db-admin/domain/an-empty-set-assertion-is-the-weakest-test.md) — Assert.Empty on a query passes for ANY predicate matching nothing — including a malformed one; to test a predicate, give it something it must match and something it must not.
- [`../blueteam-fabric/memory/domains/db-admin/domain/an-fk-check-needs-a-full-index-on-the-referrer.md`](../blueteam-fabric/memory/domains/db-admin/domain/an-fk-check-needs-a-full-index-on-the-referrer.md) — A partial index on the referencing column (open rows only, live statuses only) leaves every parent DELETE's FK trigger a seq scan of the child — measured 47 s and 370 s for one sweep; size the referrer index for the delete, not the hot read
- [`../blueteam-fabric/memory/domains/db-admin/domain/an-implied-check-is-never-reported.md`](../blueteam-fabric/memory/domains/db-admin/domain/an-implied-check-is-never-reported.md) — A CHECK implied by others (x > 0 when 0 < y < x exists) can never be the constraint a refusal names — drop it, or its test asserts the wrong name.
- [`../blueteam-fabric/memory/domains/db-admin/domain/btrim-is-not-dotnet-trim.md`](../blueteam-fabric/memory/domains/db-admin/domain/btrim-is-not-dotnet-trim.md) — A blank or leading-digit test written in SQL and again in .NET disagrees on whitespace: btrim's default strips U+0020 only, Trim()/IsNullOrWhiteSpace strip 25 code points, [[:space:]] depends on the ctype.
- [`../blueteam-fabric/memory/domains/db-admin/domain/check-constraints-fire-in-name-order.md`](../blueteam-fabric/memory/domains/db-admin/domain/check-constraints-fire-in-name-order.md) — A test asserting WHICH CHECK refused a row must make the row violate only that one — Postgres evaluates a row's CHECKs alphabetically by name and reports the first.
- [`../blueteam-fabric/memory/domains/db-admin/domain/join-to-a-mostly-ended-parent-hashes-it-all.md`](../blueteam-fabric/memory/domains/db-admin/domain/join-to-a-mostly-ended-parent-hashes-it-all.md) — "Open children whose parent has ended" as a plain join makes the planner hash every ended parent; no index fixes it, the query shape does
- [`../blueteam-fabric/memory/domains/db-admin/domain/keycloak-db-migration.md`](../blueteam-fabric/memory/domains/db-admin/domain/keycloak-db-migration.md) — Keycloak self-migrates its backing database across intermediate minor versions on restart, unlike Postgres across majors
- [`../blueteam-fabric/memory/domains/db-admin/domain/latest-by-uuidv7-pk-walks-every-newer-row.md`](../blueteam-fabric/memory/domains/db-admin/domain/latest-by-uuidv7-pk-walks-every-newer-row.md) — WHERE key = @k ORDER BY <uuidv7 pk> DESC LIMIT 1 looks cheap in a probe and costs the whole table for an idle key; and an index on a column the hot UPDATE rewrites kills HOT
- [`../blueteam-fabric/memory/domains/db-admin/domain/lax-jsonpath-unwraps-arrays-in-a-check.md`](../blueteam-fabric/memory/domains/db-admin/domain/lax-jsonpath-unwraps-arrays-in-a-check.md) — A jsonb "every value is a string" CHECK in lax jsonpath admits {"k": ["x"]}; use strict with silent => true
- [`../blueteam-fabric/memory/domains/db-admin/domain/log-statement-on-a-role-and-its-escape-routes.md`](../blueteam-fabric/memory/domains/db-admin/domain/log-statement-on-a-role-and-its-escape-routes.md) — What a role with ALTER ROLE SET log_statement='all' can and cannot do to unset it on PG18, and what it must lack (gzapp_operating, j60)
- [`../blueteam-fabric/memory/domains/db-admin/domain/nullability-encodes-a-state-machine.md`](../blueteam-fabric/memory/domains/db-admin/domain/nullability-encodes-a-state-machine.md) — A nullable timestamp copied from a sibling table carries that table's state machine; if the copy's status CHECK has no state where the column is absent, the nullability is a bug.
- [`../blueteam-fabric/memory/domains/db-admin/domain/pg-regex-s-admits-nbsp.md`](../blueteam-fabric/memory/domains/db-admin/domain/pg-regex-s-admits-nbsp.md) — Postgres 18's regex \S admits U+00A0 and follows the DB ctype; spell an ASCII range for a "no whitespace" CHECK
- [`../blueteam-fabric/memory/domains/db-admin/domain/pg18-not-null-is-a-pg-constraint-row.md`](../blueteam-fabric/memory/domains/db-admin/domain/pg18-not-null-is-a-pg-constraint-row.md) — Counting or listing a table's constraints from pg_constraint on Postgres 18 — NOT NULL is a row there too (contype 'n'), and LIKE's '_' is a wildcard; filter by contype and assert the exact set
- [`../blueteam-fabric/memory/domains/db-admin/domain/postgres-advisory-lock-respects-lock-timeout.md`](../blueteam-fabric/memory/domains/db-admin/domain/postgres-advisory-lock-respects-lock-timeout.md) — pg_advisory_xact_lock honors session lock_timeout and cancels with a normal error
- [`../blueteam-fabric/memory/domains/db-admin/domain/postgres-check-constraint-null-vacuous-pass.md`](../blueteam-fabric/memory/domains/db-admin/domain/postgres-check-constraint-null-vacuous-pass.md) — A Postgres CHECK constraint built from OR/equality over a nullable column passes vacuously when that column is NULL
- [`../blueteam-fabric/memory/domains/db-admin/domain/postgres-major-upgrade.md`](../blueteam-fabric/memory/domains/db-admin/domain/postgres-major-upgrade.md) — Postgres major-version bumps are pgdata-incompatible, and PG18+ additionally moved the data-directory mount point
- [`../blueteam-fabric/memory/domains/db-admin/domain/postgres-numrange-exclude-needs-numeric-cast.md`](../blueteam-fabric/memory/domains/db-admin/domain/postgres-numrange-exclude-needs-numeric-cast.md) — EXCLUDE USING gist with numrange() over double-precision columns fails unless both bounds are cast to numeric
- [`../blueteam-fabric/memory/domains/db-admin/domain/postgres18-skip-scan-changes-index-necessity.md`](../blueteam-fabric/memory/domains/db-admin/domain/postgres18-skip-scan-changes-index-necessity.md) — PostgreSQL 18 skip-scans a non-leading index column, so a predicate that needs an index on 16 may already be served on 18
- [`../blueteam-fabric/memory/domains/db-admin/domain/trailing-btree-keys-filter-without-heap.md`](../blueteam-fabric/memory/domains/db-admin/domain/trailing-btree-keys-filter-without-heap.md) — For an ORDER BY x LIMIT n poll with extra filters, put the filtered columns AFTER x in the btree — they are checked on the index entry, so skipped rows cost no heap visit (PG18).
- [`../blueteam-fabric/memory/domains/db-admin/domain/uuidv7-minted-together-has-no-order.md`](../blueteam-fabric/memory/domains/db-admin/domain/uuidv7-minted-together-has-no-order.md) — Before a test sorts rows by ids it minted with Guid.CreateVersion7 — two minted in one millisecond order by random bits (.NET has no monotonic counter); key the comparison by id instead
- [`../blueteam-fabric/memory/domains/db-admin/domain/widening-a-closed-set-reds-only-the-new-value.md`](../blueteam-fabric/memory/domains/db-admin/domain/widening-a-closed-set-reds-only-the-new-value.md) — When a migration widens a CHECK's value set under the same constraint name, only the new value's accept test fails on revert — the catalogue and refusal tests stay green.
- [`../blueteam-fabric/memory/domains/db-admin/domain/widening-a-pairing-check-needs-the-old-rows-moved.md`](../blueteam-fabric/memory/domains/db-admin/domain/widening-a-pairing-check-needs-the-old-rows-moved.md) — Before re-adding an "all set or all NULL" CHECK with a new column, or a CHECK binding a state the old writer still writes — the old rows fail it; move them first with a TRUE value, and a control run on main tells whose reds remain
- [`../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md`](../blueteam-fabric/memory/shared/domain-claude-code-attribution-reminder.md) — The attribution key is written by runtime/claude-code/user-settings.py, run from tools/fabric/bootstrap.py (shared)

## workflow

- [`.agent-fabric/memory/db-admin/workflow/delivered-jobs-close-on-merge.md`](.agent-fabric/memory/db-admin/workflow/delivered-jobs-close-on-merge.md) — A job delivered as a for/ branch or a memory stays "delivered" until closed with fabric-jobs done; check it when the caller's PR merges or the drain lands
- [`.agent-fabric/memory/db-admin/workflow/reply-only-job-close.md`](.agent-fabric/memory/db-admin/workflow/reply-only-job-close.md) — how to close a job whose only artifact is a GZCoord reply (start it first, evidence as reply:<id>)

## recall

- [`../blueteam-fabric/identities/roles/db-admin/recall.md`](../blueteam-fabric/identities/roles/db-admin/recall.md) — Where db-admin's knowledge lives — charter, remit, distilled slices, this agent's memory — and how to trace a claim to its sources.
