# 2026-12-03 — what agentd wrote into usage_resets since #626 (j373)

Read by fabric-coordinator, as the login user on develop-qzapp, at 07:55Z. Measured: the coordinator's store
history of `settings/accounts/*.json`, the agentd journal, `ops.account_slugs(ops.accounts_dir())`, and
`fabric-accounts observe` (dry). #626 merged agentd's recording of each account's weekly reset
(`tools/fabric/control/usage_resets.py`, wired by `agentd.keep_accounts`). Its contract says it writes one key,
`usage_resets`, for each account the keeper reads, and makes a commit "once a week, not six a day".

## What was measured

1. **One account out of three is recorded.** `ops.account_slugs` answers `['info-gzapi-ge']`, the only observer
   sign-in under `<state>/accounts/`. The other two files still hold the values typed by hand on 2026-10-24, with
   `next` in October (2026-10-29 and 2026-10-26). `fabric-accounts observe` (dry) read all three accounts from their
   templates in the same minute (`ok` for each), with `weekly_reset` for each. The store's files hold no `observed`
   key yet: `--write` has never been run.
2. **A commit per read, not per week.** The store has 120 commits touching `settings/accounts/`. Of the commits from
   2026-11-15 on, 114 change one line, `"next"`, and nothing else. Between 2026-11-18 and 2026-12-01 that came to
   4–15 commits a day. The changed text is sub-second jitter on the same reset:
   `2026-12-03T17:59:59.621471+00:00` and `2026-12-03T18:00:00.162608+00:00` alternate. The record compares the
   `resets_at` text as read, so two reads of one reset never compare equal.
3. **Since 2026-12-01 15:48 nothing has been recorded.** The agentd journal says `account info-gzapi-ge: no-report`
   on every tick through 2026-12-03 07:40Z, and `fabric-accounts observe` says `sign-in no-report` for the same
   account. The one sign-in the keeper reads gives no report, so all three files are now stale. The template
   probe for that account still reads `ok`.
4. **The first write replaced the whole value.** `info-gzapi-ge.json`'s `usage_resets` lost `five_hour`,
   `measured_on` and `source`, which the owner's file carried. This is the contract (`test_usage_resets.py`
   asserts the replacement), not a slip. The weekday's case also differs now between files: `thursday` as written
   by agentd, `Thursday` by hand.

Control: the same store, read the same way, shows the hand-written commits of 2026-10-24 (d16d591, dbdbb5e). So
the history read is complete, and the absence of writes for the two accounts is real. The #626 review's carried
F4 (settings.py's SIGTERM comment) is on main (`settings.py` lines 29 and 402).

## What it decides

- **The source is the template probe, as the 2026-10-24 live-check decided.** That check found the weekly reset
  readable "for every account with a template, no person needed". #626 read it from observer sign-ins only, which
  cover one account and have stopped reporting. The keeper records from the template probe
  (`ops/usage.py` `probe_account`, as `account_observe` already reads it), and a sign-in's row adds nothing to
  `weekly`. The probe opens a five-hour window on an idle account (2026-10-24 check). Of the three, only
  `claude-pzhuy-8alias-com` carries no login today (`fabric-usage` showed two weekly resets, 12:00 and 18:00, across
  all 33 logins). On that account, a tick's probe opens a window costing one `max_tokens` 1 request, and spends
  nothing else.
- **`next` is the reset to the minute**, in the shape the owner's files use (`2026-12-03T18:00Z`), and equality is
  judged on that. Jitter then makes no commit.
- **agentd owns `usage_resets.weekly`, not the whole key.** The rest of the key is spliced around untouched.
  `weekday` is lower case, as the code writes it; the first write normalises the two hand-written files.
- Fixing these is python-dev's entry (contributor REQUEST from j373). Acceptance is read back here after the fix is
  merged and the fleet upgraded: all three files carry a `next` in the future within one keeper tick, and the store
  gains at most one commit per account per weekly reset.
