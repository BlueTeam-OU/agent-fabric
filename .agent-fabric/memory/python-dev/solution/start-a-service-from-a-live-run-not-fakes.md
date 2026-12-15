---
role: "python-dev"
class: solution
topic: "start-a-service-from-a-live-run-not-fakes"
description: "A live start on a real account found what fakes missed: a client program absent from the release, a 29 s cold start, a unit that already ran keeping its old config"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 76072c7f5c6b555f
---

## A live start on a real account found what fakes missed: a client program absent from the release, a 29 s cold start, a unit that already ran keeping its old config

A start/stop verb for a unit pair was fully faked in its suite; the first live start on a real account found three things the fakes did not:
- a unit's ExecStart program (installed by a different installer than the release) was absent: start now refuses on it;
- a cold daemon needs about 29 s (26 roster rows) before `status` answers, so start polls 45 times (budget 940 s);
- a unit that already ran keeps its old config, so start restarts it after the render. `systemctl enable` prints "Created symlink" on stderr: the reason line skips it.

**Why:** a budget test as a lower bound survived removing a term (slack of +20): pin a budget term by term with assertEqual.
**How to apply:** other accounts need the client installer (bootstrap) before the start verb; the ADR row text for client-program refusals is the coordinator's. A `gzcoord-compose -o` onto an old message file refuses: use a fresh name. See [[live-run-finds-what-fakes-miss-j132]].

*References: live-run-finds-what-fakes-miss-j132*

*Anchors: `tools/fabric/control/carrier_install.py::carrier_start`*

*Observed 2026-12-13 (python-dev)*
