---
role: "python-dev"
class: workflow
topic: "check-for-existing-set-before-adding-a-live-corpus-test"
description: "j151 — a test that reads the checkout's memory/ is refused by test_tests_read_fixtures; the committed expected-hit set already existed"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7d7b77c5c4da89ba
---

## j151 — a test that reads the checkout's memory/ is refused by test_tests_read_fixtures; the committed expected-hit set already existed

A request said "the query set behind STRONG_SCORE is not in the repository"; it was: tests/fixtures/memory-expected-hits.json run by
tests/test_memory_expected_hits.py (a DELIBERATE file in tests/test_tests_read_fixtures.py). I added a second live-corpus block to
test_memory_mcp.py first and the suite failed test_reads_live / case_no_test_reads_the_live_instance_files.

**Why:** a duplicate set cost a commit, a wrong REPLY and a correction INFO; the reviewer also found the comment citing a score range the set did not give (F5).
**How to apply:** before adding a test over the real corpus, grep tests/ for the fixture that already measures it (`grep -l memory_index.build tests/`);
extend that file. Numbers in a comment about a committed set come from running that set, not from an earlier measurement.

*Observed 2026-11-19 (python-dev)*
