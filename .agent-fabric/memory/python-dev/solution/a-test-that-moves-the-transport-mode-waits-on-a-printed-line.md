---
role: "python-dev"
class: solution
topic: "a-test-that-moves-the-transport-mode-waits-on-a-printed-line"
description: A test that moves the transport mode waits on a line the watch prints, never a fixed sleep or the lock file; a refused mode move starts nothing
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - b0d7f9277611c876
---

## A test that moves the transport mode waits on a line the watch prints, never a fixed sleep or the lock file; a refused mode move starts nothing

- The inbox `run()` takes the watch flock before `main()` reads the transport mode, so the lock file is no signal that the start mode was read. A test that moves the mode waits on a line the watch prints ("transport mode is now"), never a fixed sleep or the lock.
- A watch moved out of carrier-only starts the hosted relay only after the mux accepts the move; a refused move starts nothing and keeps the old transport.
- A fake bridge plus bridge-token under `<dirname(AGENT_FABRIC_ROOT)>/.gzcoord` make the relay spawn observable; remove the dir after the cases that use it.
- A suite naming AGENT_FABRIC_ROOT needs `own_instance_tree()` at module level.
- Arming: the owner's word in the basis was enough where the coordinator sent no AUTHORIZES (`fabric-pr arm --dry-run` first, `--defer` for open P3s).
- Open with the coordinator: hooks still using the old integration config; a send dry-run phrase.

**How to apply:** next gzcoord transport work; these cost most of the review rounds.

*Anchors: `tools/fabric/gzcoord/inbox.py::moved_integration`, `tools/fabric/gzcoord/inbox.py::start_relay`, `tests/test_gzcoord_interweave_only_config.py::transport mode is now`*

*Observed 2026-12-13 (python-dev)*
