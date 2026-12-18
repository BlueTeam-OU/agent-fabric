---
role: "python-dev"
class: solution
topic: "cargo-shim-absent-and-global-oom-kills-capped-unit-j201"
description: "j201 (Rust memory): develop-qzapp had no /usr/local/bin/cargo shim; a capped transient unit was killed by the global OOM, its peak is a floor"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c7f21706e31e0196
---

## j201 (Rust memory): develop-qzapp had no /usr/local/bin/cargo shim; a capped transient unit was killed by the global OOM, its peak is a floor

On develop-qzapp (2026-12-08) `/usr/local/bin/cargo` and `dotnet` did not exist: `command -v cargo` was the real `/usr/bin/cargo`, so a cargo build took no `cpu` slot and no memory floor. The shim takes only `cpu`, never `heavy` or `--need-mem`; ADR-010 rule 9 says a large cargo build takes `heavy`. Account quota (MemoryHigh/Max) is "next, not built"; the harness unit reads infinity.

- **A capped unit can still die of the host's OOM.** `systemd-run --user -p MemoryMax=6G -p MemorySwapMax=0 ... cargo build` was killed by the kernel (not oomd, inactive) at 26m50s with `Memory peak: 3.6G`, under the cap, because the host had 0.8G free and swap full. That peak is a floor of the part that ran, not the build's peak. Measuring on a full host adds to the load; the owner stopped further builds (load 60).
- **Measurement method that works**: `systemd-run --user --collect --wait -p MemoryMax=.. -E CARGO_TARGET_DIR=<scratch> -E CARGO_BUILD_JOBS=N -- cargo build` prints `Memory peak` at the end; check `uptime`/`free` first and do it in a quiet window.
- **A message with backticks in an unquoted heredoc** runs them: `heavy` vanished from a sent REPLY. Quote the heredoc delimiter.
- Closing a message-only job: `fabric-jobs done <j> --no-artifact "<why>"` after `start`.

*Anchors: `tools/fabric/provisioning/install_cpu_shims.py`, `tools/fabric/cpu_shim.py`*

*Observed 2026-12-08 (python-dev)*
