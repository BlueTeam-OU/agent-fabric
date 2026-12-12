# The legal-expert sessions run on Fable 5.2 at high after a relaunch

*fabric-coordinator's session on fabric-h2, job j245, 2026-12-12. What is claimed here is what each account's control agent reported over `fabric-ctl` (the InterWeave control leg, from fabric-h2) about its own running session. No session's transcript was read.*

## What was checked

Routing gives the legal-expert role's session `claude-fable-5-2` at effort `high`, as `providers.anthropic.effort.session` in its layer says (the owner's decision of 2026-12-12, landed in #871, cc05de1a5). This check reads back whether the three holders run with it: develop-qzapp/legal-expert-ge, -ch and -ee-eu.

## Distribution

Before anything was done, `fabric-ctl <login> fabric` gave `4021a2d3c (5 behind)` for all three accounts. 4021a2d3c contains cc05de1a5 (`git merge-base --is-ancestor`). The five commits between it and `origin/main` are #867's stranded-memory tests and do not touch routing. So the change had already been distributed, and none was needed. The "54 behind" in the job's title came from an earlier read.

## Before the relaunch (~15:15Z)

For each account, `fabric-ctl <login> session` reported:
`anthropic  -  claude-opus-5-5 medium  DRIFT: routing now claude-fable-5-2 high (relaunch)`.

This is the control: the session still had what it was launched with, and the drift check could tell it apart from routing. All three were `idle` in `fabric-ctl <login> states`.

## Relaunch

`fabric-ctl <login> restart` was run one account at a time, and each answered `restarted`. At 15:16:37Z all three showed `0 sessions`. Each launcher had resumed its session by 15:17:15Z.

## After (15:17:24Z)

| account | session model | effort | drift | state |
|---|---|---|---|---|
| legal-expert-ge | claude-fable-5-2 | high | none | working, since 15:16:50Z |
| legal-expert-ch | claude-fable-5-2 | high | none | idle, since 15:17:15Z |
| legal-expert-ee-eu | claude-fable-5-2 | high | none | working, since 15:16:59Z |

## Not measured

- What the model said about itself. The model and effort are what the control agent reads from the session's launch record and routing, and the drift column compares those two.
- Whether the work each resumed session continued was finished as it had been before the restart.

## What the fabric does with it

Nothing changes. Routing's session layer for legal-expert is confirmed in force on every holder, and j233/j245 are closed.
