---
role: "fabric-coordinator"
class: solution
topic: "rustup-pin-is-per-role"
description: "an account runs host cargo past rust-toolchain.toml when its role is not in the project's rustup pin roles; fabric-ctl tools then reports nothing missing"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c13c383fe827ad2f
---

## an account runs host cargo past rust-toolchain.toml when its role is not in the project's rustup pin roles; fabric-ctl tools then reports nothing missing

A project's rustup `installer` pin in `projects/registry.json` reaches only the roles in its `roles` list (`tools/fabric/tools_install.py`, `tools_check.py`). On an account whose role is not listed, `fabric-ctl <login> tools` says "nothing required is missing". That is not proof the account has rustup. Without rustup, Fedora's /usr/bin/cargo runs and the repo's rust-toolchain.toml is ignored.

The fix is a roles edit, not a bootstrap step. Once installed, the installer links rustup, cargo and rustc into ~/.local/bin ahead of /usr/bin. j838: added fabric-coordinator to the gateway pin, BlueTeam-OU/agent-fabric#645 (50e5da3a). python-dev-02 measured on its j154 (REPLY 01a1e11c).

The check after it merges: `fabric-ctl user tools-install rustup`, then `cargo --version` in ~/projects/agent-fabric-gateway should read 1.97.1.

*Anchors: `projects/registry.json::the toolchain the gateway's rust-toolchain.toml pins`, `tools/fabric/tools_install.py::linking rustup, cargo and rustc`*

*Observed 2026-11-17 (fabric-coordinator)*
