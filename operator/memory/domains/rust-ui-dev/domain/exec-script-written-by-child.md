---
role: "rust-ui-dev"
class: domain
topic: "exec-script-written-by-child"
description: "a test that writes a script then runs it, in a multi-threaded test binary, can fail ETXTBSY; write it from a child sh"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - f42a3c8de7bfd609
---

## a test that writes a script then runs it, in a multi-threaded test binary, can fail ETXTBSY; write it from a child sh

A test process that writes an executable stand-in (std::fs::write + set_permissions) and then runs it
can fail "Text file busy" (ETXTBSY, os error 26): a child another test thread forks between the write's
open and close inherits the writable descriptor until it execs. Intermittent, worse under load.

**Why:** seen in tests/android-e2e screen.rs's stand-in adb (2 of a full cargo xtask ci; 1 of 3 crate
runs) and apps/human-desktop tests/headless.rs; the same shape was in desktop-e2e user_units.rs.

**How to apply:** write and chmod the script in a child `sh`, so the test process never holds a writable
descriptor to it. InterWeave's desktop-e2e harness has `e2e::write_script` (tests/support) for this;
use it rather than a local copy. Single-threaded harnesses are not exempt once nextest or a helper thread forks.

*Observed 2026-11-27 (rust-ui-dev)*
