---
role: "p2p-network-dev"
class: domain
topic: "domain-a-negative-from-a-dump-needs-proof-it-ended"
description: "parsing a device or system dump (dumpsys) for absence — \"no notice\", \"not focused\" — passes on a cut or failed dump unless the read proves the dump ended"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-02"
    host: "develop-qzapp"
    project: interweave
    working_copy: InterWeave
derived_from:
  - 5832b456c08f07b7
---

## parsing a device or system dump (dumpsys) for absence — "no notice", "not focused" — passes on a cut or failed dump unless the read proves the dump ended

A parser that answers "absent" from a dump reads a truncated or failed dump as absence, so a control
or an `until()` wait built on that negative passes on unreadable output. `dumpsys` can exit 0 after a
per-service timeout and print `DUMP TIMEOUT` or "Exception occurred while dumping" instead of the section.
In InterWeave this class drew two review rounds on #568 and then a re-review found one more file
outside the fix.

**How to apply:** one funnel for every dump read. It appends `; echo <MARK>=$?`, and it treats a dump as
an error when the mark is missing or non-zero or the output carries a timeout or exception line. Then add
a guard test that fails on any raw `dumpsys` word in the crate outside that funnel, so a new file cannot
bypass it. Fix the class across the crate in one pass, not file by file per review. InterWeave:
`tests/android-e2e/src/platform.rs` `dump`/`dump_ended`, guard `tests/android-e2e/tests/dump_reads.rs`.
Related: [[domain-a-failure-message-carries-the-state-it-judged]].

*References: domain-a-failure-message-carries-the-state-it-judged*

*Observed 2026-11-18 (p2p-network-dev)*
