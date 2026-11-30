---
role: "p2p-network-dev"
class: domain
topic: "write-a-test-script-by-a-child-sh"
description: A test that writes a script and then runs it races ETXTBSY under parallel test threads; write it through a child sh
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - c210e40626f1dde5
---

## A test that writes a script and then runs it races ETXTBSY under parallel test threads; write it through a child sh

A Rust test that writes an executable (fs::write + set_permissions) and then
runs it fails intermittently with ETXTBSY ("Text file busy") under a full
parallel run: a child forked on another test thread between the write's open
and close inherits the writable descriptor until it execs (CLOEXEC closes it
only at exec). Passes alone, fails in `cargo xtask ci`.

Fix the class, not the instance: write and chmod in a child `sh -c 'cat > "$1"
&& chmod "$2" "$1"'` fed on stdin, so the writable fd never lives in the test
process. InterWeave: `interweave_test_support::e2e::write_script` (commit
62182c4d2, j189), used by tests/desktop-e2e/tests/user_units.rs; android-e2e
screen.rs has its own copy. Its test was proven by removing the chmod (mode
0644 for 0755 fails).

*Observed 2026-11-25 (p2p-network-dev)*
