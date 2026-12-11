# 2026-12-09 — the rustup cargo wrapper resolves first, and runs the account's cargo through the cpu shim

Measured on develop-qzapp by login `user` (fabric-coordinator), 2026-12-09 19:53Z–19:56Z, for job j1397, the
ADR-010 amendment of that date. The question: after BlueTeam-OU/agent-fabric#834 (j1362) replaced
`~/.local/bin/cargo`, a link to the rustup proxy, with a wrapper, does `cargo` on the accounts with a rustup pin
resolve to that wrapper, does anything rustup put on PATH precede it, and does it run the account's rustup cargo
rather than `/usr/bin/cargo`? Read only; nothing was installed or changed.

## How

- Each account through `fabric-host develop-qzapp run --as <login> -- bash -lc`, a login shell: `command -v
  cargo`; the second line of `~/.local/bin/cargo` (the wrapper's mark) or the link's target; the positions of
  `~/.local/bin`, `~/.cargo/bin`, `/usr/local/bin` and `/usr/bin` in `PATH`.
- The 8 accounts with a rustup pin: the 7 contributors devex-tooling, p2p-network-dev-01, p2p-network-dev-02,
  rust-services-dev-01, rust-services-dev-02, rust-ui-dev-01, rust-ui-dev-02; and `user` (fabric-coordinator,
  the gateway's pin), in its own shell.
- Control: python-dev-01, which has no rustup pin.
- On rust-ui-dev-01 only, the running harness's `PATH` from `/proc/<claude pid>/environ`, and `cargo --version`
  through PATH against `/usr/bin/cargo --version`. The directory it ran in was not recorded (a `bash -lc`
  through `fabric-host run` starts in the login's home unless told otherwise); rustup is installed with
  `--default-toolchain none`, so 1.98.1 is the toolchain that applied there, not necessarily a project's pin.

## What was measured

| account | `command -v cargo` | `~/.local/bin/cargo` | `~/.cargo/bin` on PATH |
|---|---|---|---|
| the 7 rustup accounts | `~/.local/bin/cargo` | the wrapper (mark line present) | absent |
| `user` | `~/.local/bin/cargo` | the wrapper | absent |
| python-dev-01 (control) | `/usr/local/bin/cargo` | none | absent |

- On every account `~/.local/bin` comes before `/usr/local/bin` on PATH, and `/usr/local/bin` comes before `/usr/bin`.
- rust-ui-dev-01's harness (pid 3922112) has the same order: `~/.local/bin` at 2 and 5, `/usr/local/bin` at 6,
  `/usr/bin` at 7, and no `~/.cargo/bin`.
- `cargo --version` through PATH gives `cargo 1.98.1 (797e8a9bc 2026-08-05)`, the rustup toolchain. `/usr/bin/cargo
  --version` gives `cargo 1.100.0 … (Fedora 1.100.0-1.fc43)`.
- `/usr/local/bin/cargo` is present (the forwarder, `#!/bin/bash`), so the wrapper takes the shim branch and not
  its fallback.

## What it decides

- A per-login `~/.local/bin/cargo` is what puts a rustup account's cargo behind the cpu shim. Before #834 it was a
  link, and it sent those accounts past the shim, because `~/.local/bin` precedes `/usr/local/bin`.
- The October rejection's reason, rustup's `~/.cargo/bin` preceding the shim, is not present here.
  tools_install's rustup does not put `~/.cargo/bin` on a login shell's PATH on any of the 8 accounts, nor on
  the one harness read (rust-ui-dev-01).

## Not re-measured here

- A slot actually taken through the wrapper, and the need-mem floor refusing a build. Both were read at j1362's
  close on 2026-12-09, about 13:50Z, by this login: a live rust-ui-dev-02 `cargo test` held `cpu.2` as the rustup
  cargo; `AGENT_FABRIC_MEMINFO` with MemAvailable 1000 kB gave `fabric-lease: reason=memory`, exit 75. That read is
  in the session's notes, not in a record of its own, and was not repeated for this check.
- An account whose own profile adds `~/.cargo/bin` (rustup's installer's default `~/.cargo/env`). None was found
  among the 8 accounts.
