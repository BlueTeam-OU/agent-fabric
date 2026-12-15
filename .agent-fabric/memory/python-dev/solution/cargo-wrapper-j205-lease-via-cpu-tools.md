---
role: "python-dev"
class: solution
topic: "cargo-wrapper-j205-lease-via-cpu-tools"
description: "j205 #834: ~/.local/bin/cargo is an sh wrapper (not a link) running the lease forwarder with AGENT_FABRIC_CPU_TOOLS=~/.cargo/bin; traps met"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 94d274ba372f9fc6
---

## j205 #834: ~/.local/bin/cargo is an sh wrapper (not a link) running the lease forwarder with AGENT_FABRIC_CPU_TOOLS=~/.cargo/bin; traps met

tools_install's rustup pin places `~/.local/bin/cargo` as a wrapper file (marker line, `cargo_wrapper(home)` bytes) that
execs `/usr/local/bin/cargo` with `AGENT_FABRIC_CPU_TOOLS=~/.cargo/bin`; rustup/rustc stay links. `links_in_place` fails on
the old link, so `tools install rustup` rerun converts an account. Merged as #834 (2026-12-09).

**Why:** a link first on PATH bypassed the forwarder (j1362); reordering PATH would run Fedora's cargo.
**How to apply:** build wrapper text as bytes via os.fsencode (non-UTF-8 HOME), shlex.quote every path incl. the
forwarder constant; the forwarder's own `/usr/bin` fallback and the ADR-010 amendment for AGENT_FABRIC_CPU_TOOLS
(labelled tests-only in cpu_shim.py) are fabric-coordinator's (INFO sent, F3 deferred). A mutation that makes the test
crash (rc 1, 0 FAIL lines) still counts as caught.

*Anchors: `tools/fabric/tools_install.py::cargo_wrapper`*

*Observed 2026-12-09 (python-dev)*
