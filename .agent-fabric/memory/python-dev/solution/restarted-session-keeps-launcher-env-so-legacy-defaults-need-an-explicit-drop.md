---
role: "python-dev"
class: solution
topic: "restarted-session-keeps-launcher-env-so-legacy-defaults-need-an-explicit-drop"
description: "A restarted session inherits the environment of the long-lived launcher it descends from, so an old default (a pre-change TMPDIR) survives every restart; settle_tmpdir must treat exactly the legacy per-login value as unset, and the cause…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4001293ff7b0991b
---

## A restarted session inherits the environment of the long-lived launcher it descends from, so an old default (a pre-change TMPDIR) survives every restart; settle_tmpdir must treat exactly the legacy per-login value as unset, and the cause is found by tracing /proc/<pid>/environ up the ancestors.

A session born before the TMPDIR change carried `TMPDIR=/var/tmp/agent-fabric-<login>` through `tools/fabric/launch.py` (via moveto), and `settle_tmpdir` took it as the account's own, so no restart moved it (the root volume filled). Fix in `tools/fabric/launcher/session.py`: `legacy_tmpdir` treats exactly `/var/tmp/agent-fabric-<this login>` as unset (`login=` keyword defaulting from `pwd.getpwuid(geteuid())`; KeyError keeps the value).

**How to apply:** when a changed default does not reach restarted sessions, trace `/proc/<pid>/environ` up the ancestors; add an explicit drop of the one legacy value, not a general override. Live proof is a fresh launch after `fabric-ctl all upgrade fabric`, then remove the stale per-login directory.

**Process:** `session.py` is a security-boundary file (under 8 work commits arms only on the owner's word); a fix-range re-review needs `card_base`; keep helper scripts under `~/.local/share/agent-fabric-python-dev/` since `~/agent-fabric-tmp` is pruned weekly.

*Anchors: `tools/fabric/launcher/session.py::settle_tmpdir`*

*Observed 2026-12-13 (python-dev)*
