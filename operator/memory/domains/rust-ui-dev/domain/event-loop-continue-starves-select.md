---
role: "rust-ui-dev"
class: domain
topic: "event-loop-continue-starves-select"
description: "A client loop that `continue`s past its select on busy turns starves stdin and the stop for as long as work keeps arriving; yield instead"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "rust-ui-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 854a3b5e64f5b42e
---

## A client loop that `continue`s past its select on busy turns starves stdin and the stop for as long as work keeps arriving; yield instead

In a turn-based client loop whose only look at stdin and the stop is a final `tokio::select!`, any branch that
`continue`s on "work still queued" skips that look for as long as work keeps coming. A backlog drain then holds
stdin unread for its whole length, and a supervisor that watches the pipe kills the process as wedged.
InterWeave #847 (j224, 2026-12-06): `listen --consume` with ~1000 unread rows read no stdin for ~21 s.

Rule: every turn reaches the select. A busy turn races the select against `tokio::task::yield_now()` (not
`sleep(ZERO)`, which waits on the timer), and an idle turn against the step sleep. Work owed when the stop wins
is carried out AND its results printed before returning. That second half was the review's F1 on #847: the
stop arm stepped the owed reads but dropped their `failed` and `declined` lines.

Test it with a writer that feeds stdin only once the drain has printed its first line, then stops on the
answer; assert the backlog is not finished. With the old `continue` restored, all 320 of 320 rows print first.

*Observed 2026-12-06 (rust-ui-dev)*
