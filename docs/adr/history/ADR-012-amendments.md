# ADR-012 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-30 — The Doppler layout is replaced by each login's own store (ADR-038); rules 1-4 and 8 restated, 5-7 stand

Every account reads its own store (ADR-038; the fleet's enrolment is
recorded in docs/live-checks/2026-09-29-fleet-secrets-enrolment.md), so
the Doppler project this record chose is removed: the reader in
`fabric-secrets`, `enroll.sh` and its worker, the migration action, the
Doppler templates of `fabric-accounts`. What `enroll.sh` did for a new
account is `fabric-secrets provision`, which fills a child's store with
the parent's `put`. One rule changed its form: fill-from's denylist of
names never copied became an allowlist of names shared, with the
coordinator's credentials refused even when named — a denylist missed
the provisioning key once. The rules on a secret's shape and locator, a
destination with its credential, and tests by shape stand unchanged.

### Amendment 2026-10-30 — A commit or a push holding a value of the account's own secrets is refused at the keyboard

Rule 1 said no credential is committed, and until now nothing but an
instruction kept it: an auto-mode deny line and the project instruction
files. Pattern scanners (gitleaks, TruffleHog) look for what a key looks
like and miss a key of a shape they do not know; omerta, read on
2026-10-27, searches for the account's actual values instead. Rule 9
borrows its method, not the tool: omerta reads `.env` files at a
repository's root and depends on hyperscan, while an agent's values are
in `~/.config/agent-fabric/secrets.env` and a guard is stdlib (ADR-040).
The same 8-character floor and an ignore list keep ports and counts out.

The check runs in pre-commit (the staged blobs and the names), commit-msg
(the message) and pre-push (every object the push adds, which catches a
commit made with --no-verify, or before the check existed, while it is
still local). A CI leg was planned and is not built: CI holds none of an
account's values, so it would pass by never searching. The `history`
verb is the audit of a repository's reachable objects.

### Amendment 2026-12-04 — In a partial clone the scan leaves the promisor remote's objects unfetched and unread, and the audit says how many

On fabric-h2 the pre-push scan in the interweave clone, a `blob:none`
partial clone, refused pushes. Its `git rev-list --objects` took 4m38s
of wall time and 6 s of CPU against a 120 s budget. The disk was not the
cause: the whole-history walk with nothing fetched takes 3.2 s. Each
absent blob was fetched lazily, one ssh round trip at about 2.2 s, one
after another (docs/live-checks/2026-12-04-fabric-h2-partial-clone-lazy-fetch.md).
Raising the budget would only have moved the limit.

An object the promisor remote holds was put there by a push that has
already happened, so a push from this account cannot be what leaks it.
The walk therefore skips such objects (`--missing=allow-promisor`), and
every git call runs with `GIT_NO_LAZY_FETCH`. A missing object the
remote did not promise is damage, and it still refuses. The cost is that
a path name reaching only such an object goes unread, which a commit
adding that name could only do by reusing a blob it never fetched. A
partial clone's audit is partial, so `history` says how many objects it
did not read, whether or not it found anything.
