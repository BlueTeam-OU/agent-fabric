---
role: "python-dev"
class: workflow
topic: "compose-onto-an-existing-file-resends-the-old-message"
description: "gzcoord-compose -o onto an existing file refuses but the chain goes on and sends the OLD message; corpus lint bans a managed project's name in generic comments; a loaded full suite reds watch cases"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 7c54b7c95b3e2fa0
---

## gzcoord-compose -o onto an existing file refuses but the chain goes on and sends the OLD message; corpus lint bans a managed project's name in generic comments; a loaded full suite reds watch cases

A render lease for a start verb (host lease, wait 600 s; refuses a host whose reserved ports do not cover the roster's port range) taught three traps:
- `gzcoord-compose ... -o <file>` on an existing file REFUSES but exits on; my script then edited the old file and `gzcoord-send` posted it under the old MESSAGE-ID (a stale reply). Use a fresh file name per message, `rm -f` first, and read compose's status before chaining.
- Corpus lint (`--no-siblings`, as CI platform-smoke runs it) flags a managed project's name in a generic file's comment; `tools/fabric/lint.py` without it was clean locally. Run both before pushing.
- A full local suite run while my own inbox watch and other jobs run reds the watch-lock cases and bootstrap/new-agent ones; each passes alone. Report it as load, with the alone-rerun, never as green.

**How to apply:** `fabric-review next` needs the previous round saved first (`fabric-review save PR N < report`) and takes the prior round's `req-rr*.json`, not the original request, after round 1. Related: [[suites-inherit-launch-stamps]], [[suite-red-check-df-first]].

*References: suite-red-check-df-first, suites-inherit-launch-stamps*

*Anchors: `tools/fabric/control/carrier_install.py::RENDER_LEASE`, `tools/fabric/lint_rules/docs.py::names a managed project`*

*Observed 2026-12-13 (python-dev)*
