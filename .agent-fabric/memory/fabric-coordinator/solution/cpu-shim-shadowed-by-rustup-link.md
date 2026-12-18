---
role: "fabric-coordinator"
class: solution
topic: "cpu-shim-shadowed-by-rustup-link"
description: "/usr/local/bin/cargo shim installed ≠ in effect: tools_install links ~/.local/bin/cargo (rustup) ahead of it on PATH; read back per account with command -v"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a3df8d74a2ad8a8a
---

## /usr/local/bin/cargo shim installed ≠ in effect: tools_install links ~/.local/bin/cargo (rustup) ahead of it on PATH; read back per account with command -v

2026-12-09 (j1362), after `fabric-host develop-qzapp persist` installed the cpu shims (#831):
`command -v cargo` via `fabric-host develop-qzapp run --as <login> -- bash -lc` resolved the shim on 22
accounts but `~/.local/bin/cargo -> ~/.cargo/bin/cargo` on the 7 that build Rust (devex-tooling,
p2p-network-dev-01/02, rust-services-dev-01/02, rust-ui-dev-01/02) and on `user`. A running harness has the
same PATH order (read from /proc/<pid>/environ). The link is tools/fabric/tools_install.py's own.

The naive fix breaks builds: the shim execs /usr/bin/cargo (Fedora 1.100), these accounts build on rustup
1.98.1 with its targets. REQUEST 01a2588c to python-dev-04 asks for a shim path that runs the rustup cargo.

**How to apply:** "shim installed" is never the read-back; resolve the tool per account, and on a harness's
environ, before claiming a lease is in effect. Related: [[owner-word-memory-quota-2026-12-08]].

Resolved by #834 (wrapper, not a link). Read back 2026-12-09 19:53Z (j1397,
operator/docs/live-checks/2026-12-09-rustup-cargo-wrapper.md): the 7 + `user` resolve the wrapper, cargo
1.98.1 through PATH; `~/.cargo/bin` is on no login's PATH, login shell or harness, so the 10-28 rejection's
reason did not occur. ADR-010 A 2026-12-09 narrows that rejection.

*References: owner-word-memory-quota-2026-12-08*

*Anchors: `tools/fabric/tools_install.py::RUSTUP_LINKS`, `tools/fabric/cpu_shim.py::DEFAULT_TOOLS`*

*Observed 2026-12-09 (fabric-coordinator)*
