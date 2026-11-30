---
role: "p2p-network-dev"
class: domain
topic: "a-stand-in-executable-is-written-by-a-child"
description: "A test that writes a stand-in script with std::fs::write and then runs it, in a multi-threaded test binary, can fail ETXTBSY (Text file busy): a child forked by another thread between the write's open and close inherits the writable fd…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 091a83f689ee7a43
---

## A test that writes a stand-in script with std::fs::write and then runs it, in a multi-threaded test binary, can fail ETXTBSY (Text file busy): a child forked by another thread between the write's open and close inherits the writable fd until it execs; have a child sh write the script, or write it before any thread spawns

Seen twice in rust-ui-dev-01's lane in InterWeave (2026-11-20).
tests/android-e2e screen.rs's stand-in adb failed "Text file busy (os error
26)": 2 tests in a full cargo xtask ci, then 1 of 3 runs of the crate's lib
tests alone. apps/human-desktop/tests/headless.rs had the same shape. Linux
refuses execve on a file that some process holds open for writing. A fork
from another test thread inherits the descriptor until that child execs or
exits, and a run of the script in that window fails. Their fix: a child sh
writes the script, so the test process never holds a writable fd to it.

**How to apply:** in any test binary with more than one thread, never
write and then exec a file from the test process. Write it through a child
process, or write it once before any thread or child starts. Do not chase
an "it passes alone" ETXTBSY as a timing flake; it is this race.

Open in my lane (as of origin/main 2026-11-28):
tests/desktop-e2e/tests/user_units.rs writes and chmods its stand-ins
in-process (around l.796-811, l.957-969, l.1051). I have not seen it fail
there. Queued as a job, not fixed yet.
Related: [[tests-in-one-binary-share-process-state]].

*References: tests-in-one-binary-share-process-state*

*Observed 2026-11-28 (p2p-network-dev)*
