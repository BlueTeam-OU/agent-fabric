---
role: "python-dev"
class: solution
topic: "install-short-circuit-on-current-skips-sidecar-programs"
description: "An install that short-circuits on 'current' never installs the program beside the release; end it with the sidecar install and let the read report client status ok|absent|differs|unreadable"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1bdf31f33fd5536e
---

## An install that short-circuits on 'current' never installs the program beside the release; end it with the sidecar install and let the read report client status ok|absent|differs|unreadable

`interweave-install` pinned the release and returned at "current", so accounts upgraded earlier never got the client program. Fix: end the verb with the client install for "installed" and "current" (reply `client`: installed|already|failed), and give the read a `client.status` ok|absent|differs|unreadable. Only a missing path is *absent*; lstat/open errors are *unreadable* (lexists/same() fold every OSError, so use lstat).

**How to apply:**
- A contract change from the coordinator may arrive as commits onto your branch (ADR rows amended there): merge, do not overwrite.
- An arm under the minimum may be refused by the auto-mode classifier ("Merge Without Review") even with the coordinator's AUTHORIZES; the owner or coordinator arms it. Do not retry; report and wait.
- A re-review request must omit `previous_findings` (read from the last posted review); post each round on the head it read. The job guard refuses commands mixing `$HOME`-like words with commits/publishes: keep `env -i HOME=...` out of commands that also run `fabric-pr`. See [[arming-minimum-1-and-boundary-authorization]].

*References: arming-minimum-1-and-boundary-authorization*

*Observed 2026-12-13 (python-dev)*
