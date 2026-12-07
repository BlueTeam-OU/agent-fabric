---
role: "fabric-coordinator"
class: solution
topic: "rustup-on-coordinator-account"
description: "cargo ignores a repo's rust-toolchain.toml pin on an account without rustup — install it with fabric-ctl <login> tools-install rustup"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4d0dbbbe1aae2ea6
---

## cargo ignores a repo's rust-toolchain.toml pin on an account without rustup — install it with fabric-ctl <login> tools-install rustup

j838 (closed 2026-12-03): develop-qzapp/user had only Fedora's cargo (1.100),
so the gateway's `rust-toolchain.toml` pin (1.97.1) was ignored and clippy
lints differed from CI. `fabric-ctl user tools-install rustup` (registry
entry from BlueTeam-OU/agent-fabric#645) installed rustup 1.29.1, whose proxies
land in `~/.local/bin`, ahead of `/usr/bin` on PATH; in the gateway copy
`cargo --version` then auto-installs and reports 1.97.1. The install
takes over two minutes: run it in the background.

*Anchors: `agent-fabric-gateway:rust-toolchain.toml::channel`*

*Observed 2026-12-03 (fabric-coordinator)*
