---
role: "python-dev"
class: solution
topic: "j253-interweave-only-merged-638"
description: "j253 merged in #638 on the owner's word at 3 work commits; watch lock is taken before main reads the mode; move tests must order on the watch's own line"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d919ccd209477b8b
---

## j253 merged in #638 on the owner's word at 3 work commits; watch lock is taken before main reads the mode; move tests must order on the watch's own line

#638 (3 work, 7 fix) merged 2026-11-18 on head d7f66abf after the owner's "arm 638"; the coordinator never sent an AUTHORIZES word, the owner's word in the basis was enough (`fabric-pr arm --dry-run` first, `--defer` for open P3s).

- `gzcoord-inbox` `run()` takes the watch flock before `main()` reads the transport mode, so the lock file is no signal that the start mode was read. A test that moves the mode must wait on a line the watch prints ("transport mode is now"), never a fixed sleep or the lock.
- A watch moved out of carrier-only starts the hosted relay only after `open_mux` accepts the move; a refused move starts nothing and keeps the old transport.
- Fake `claude-bridge` plus `bridge-token` under `<dirname(AGENT_FABRIC_ROOT)>/.gzcoord` make `ensure_relay` spawn observable; remove the dir after the cases that use it.
- A suite naming AGENT_FABRIC_ROOT needs `own_instance_tree()` at module level (tests/test_own_instance_tree.py).
- Open at merge, with the coordinator: hooks session-start.py and watch-on-stop.py still use integration_config (F2); send.py dry-run phrase (F3).

**Why:** these cost most of the review rounds. **How to apply:** next gzcoord transport work.

*Anchors: `tools/fabric/gzcoord/inbox.py::moved_integration`, `tools/fabric/gzcoord/inbox.py::start_relay`, `tests/test_gzcoord_interweave_only_config.py::transport mode is now`*

*Observed 2026-11-18 (python-dev)*
