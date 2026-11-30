---
role: "python-dev"
class: domain
topic: "flush-before-ack-or-consume"
description: "print() into block-buffered stdout then an irreversible ack/finish loses the page on a broken pipe; flush inside the try before the commit step"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c86159d72ba32e30
---

## print() into block-buffered stdout then an irreversible ack/finish loses the page on a broken pipe; flush inside the try before the commit step

A reader that consumes state (ledger finish, relay ack) after writing output must flush the stream inside the same try, before the consuming step. print() to a piped stdout is block-buffered: the bytes leave at exit, after the ack, and a reader that closed early raises BrokenPipeError only then (inbox show_page, j274 commit 9f331eca; the watch path already passed flush=True, the one-shot path did not).

**Why:** the loss is silent: ledger finished and ack sent for messages nobody received. Flush narrows it; a page that fits the pipe buffer is still accepted whole by a reader that drops it, so the closing cover is a guard on the pipe, not code.
**How to apply:** test with a stdout pipe closed by its reader and a bare print as the write: pending lines stand, ack not called; the test must fail with the flush deleted.

*Observed 2026-11-28 (python-dev)*
