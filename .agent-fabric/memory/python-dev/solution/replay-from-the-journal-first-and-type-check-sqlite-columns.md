---
role: "python-dev"
class: solution
topic: "replay-from-the-journal-first-and-type-check-sqlite-columns"
description: "A message replay reads the account's journal first and the relay second; SQLite stores any type in any column, the relay history page is not the journal's, and a carrier's verification does not rename its carrier"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 786b12402206166e
---

## A message replay reads the account's journal first and the relay second; SQLite stores any type in any column, the relay history page is not the journal's, and a carrier's verification does not rename its carrier

`gzcoord-inbox --replay <id>` reads the journal first, `--history` lists the journal's non-relay rows after the relay's list, the journal alone where no relay answers.
- The inbox never journals carrier records: the carrier journals them itself with its own `carrier` name; the default carrier is always a relay row. A verified copy sets `sender_verified` and leaves `carrier` (first arrival) as it was, so never say "verified by <carrier>".
- SQLite stores any type in any column: type-check content, time, sender and carrier_seq (BLOB rows reached main's catch-all at exit 0).
- The relay's history page is channel-wide newest 500; the journal's 500 reach further back, so "not in the relay's page" is not "carried another way".
- New journal-row lines are untranslated: a dictionary key is outside python-dev's entry.

**Process traps:** a docstring commit after the last review moved the head and arming refused ("needs a review of the exact head"): push every fix before the final post-review and make the last range code-complete. An open P3 from round 1 needs `--defer "<head8>:F<n>"` even when out of entry. TaskStop on a background suite ends only the wrapper: kill the real pids (`kill <pid>`; a -f pattern is refused).

*Anchors: `tools/fabric/gzcoord/inbox_parts/records.py::history_journal_only`, `tools/fabric/gzcoord/inbox_parts/records.py::_typed`, `tests/test_gzcoord_journal_replay.py::journal_files`*

*Observed 2026-12-13 (python-dev)*
