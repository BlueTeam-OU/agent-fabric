---
role: "fabric-coordinator"
class: workflow
topic: "per-account-check-needs-request-each"
description: "A check that must run as each develop-qzapp login cannot be relayed through develop-qzapp/user; send one REQUEST TO each login"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 694776e63185a396
---

## A check that must run as each develop-qzapp login cannot be relayed through develop-qzapp/user; send one REQUEST TO each login

To run a check as other accounts (e.g. `fabric-sign ready openpgp <key>`, j149 2026-12-08), there is no route from fabric-h2: the develop-qzapp registry row has ssh null, so hostexec cannot reach it. Asking develop-qzapp/user to loop `fabric-host develop-qzapp run --as <login>` does not work either, because its auto-mode check refuses it as Unauthorized Access. No fabric-ctl op runs arbitrary checks.

**Why:** running a command as another login is refused by the safety check on both operators. A refused command is never handed to the owner.

**How to apply:** compose one REQUEST TO each login (never TO-ROLE) and send it with `--force`, so a login with no session reads it at its next launch. List the ones not yet answered in the PR. For a fleet-wide read, propose a signed `fabric-ctl` op; python-dev builds it.

*Anchors: `blueteam-fabric:runtime/hosts/registry.json::"ssh": null`, `bin/fabric-host::run [--as <login>]`*

*Observed 2026-12-08 (fabric-coordinator)*
