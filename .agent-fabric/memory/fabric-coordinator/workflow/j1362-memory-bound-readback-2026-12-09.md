---
role: "fabric-coordinator"
class: workflow
topic: "j1362-memory-bound-readback-2026-12-09"
description: "how to read back the host memory bound live (slice cap, oomd, cargo wrapper slot + need-mem floor) without a real heavy build"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 6a90c31d82f7749f
---

## how to read back the host memory bound live (slice cap, oomd, cargo wrapper slot + need-mem floor) without a real heavy build

j1362 closed 2026-12-09 on BlueTeam-OU/agent-fabric#831 + #834. Live read-back on develop-qzapp:
- `memory.max` = 12G on 33/33 `/sys/fs/cgroup/user.slice/user-*.slice`; systemd-oomd inactive + disabled.
- the 7 rust accounts' `~/.local/bin/cargo` is #834's sh wrapper (sets AGENT_FABRIC_CPU_TOOLS=~/.cargo/bin).
- slot: `/run/lock/agent-fabric/cpu.N` names the holder; a live rust-ui-dev-02 `cargo test` held cpu.2 as the
  `~/.rustup/toolchains/.../cargo` (pid checked alive with ps).
- floor: as rust-ui-dev-01, in a fresh `cargo new` crate, `AGENT_FABRIC_MEMINFO=<file with MemAvailable 1000 kB> cargo build`
  → `fabric-lease: reason=memory`, exit 75; control with real meminfo built (cargo 1.98.1, rustup).

**How to apply:** the floor is checked only AFTER a cpu slot is taken, so the test waits up to `wait_s` (1500 s)
when both slots are busy: run it in the background with a bound > 1500 s, script on stdin to
`fabric-host <host> run --as <login> -- bash -l`. A foreground `timeout 300` orphans the remote shim; kill it by
exact pid (a `pgrep -f <login>` trips the session-kill hook, since the login is in the opening prompt).
Related: [[owner-word-memory-quota-2026-12-08]], [[cpu-shim-shadowed-by-rustup-link]].

*References: cpu-shim-shadowed-by-rustup-link, owner-word-memory-quota-2026-12-08*

*Anchors: `tools/fabric/cpu_shim.py::AGENT_FABRIC_MEMINFO`, `policies/host-load.json::cargo_need_mem_mb`*

*Observed 2026-12-09 (fabric-coordinator)*
