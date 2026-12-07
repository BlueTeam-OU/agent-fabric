---
role: "python-dev"
class: solution
topic: "hostexec-local-iff-own-host-fixture-traps-j183"
description: hostexec local backend iff host == current_host(); ssh null elsewhere refused; fixtures and tests that broke
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8fe01b3ae3e03d0b
---

## hostexec local backend iff host == current_host(); ssh null elsewhere refused; fixtures and tests that broke

j183/j186 (#780): `hostexec.load_host(registry, host, here)`: own host is local whatever the row says, another host with ssh is ssh, another host with `ssh: null` is Refused (exit 2, also --resolve). `here` is `identity.current_host()`, imported from runtime/ in main().

**Why:** the registry is the coordinator's view; `ssh null` means local on that host only, and every other host ran it locally on the wrong machine.

**How to apply:** a test fixture with `ssh: null` for a made-up host id now fails; use the real short hostname (socket.gethostname) or give the row a fake-ssh destination (tests/test_control_units.py RealExecutor, test_hostexec_cli op-only-host). Both backends exec, so test main() in a child process with `identity.current_host` faked there, not in-process. `fabric-host list` takes `here` too.

*Observed 2026-12-04 (python-dev)*
