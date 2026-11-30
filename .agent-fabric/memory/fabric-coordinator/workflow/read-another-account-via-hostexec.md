---
role: "fabric-coordinator"
class: workflow
topic: "read-another-account-via-hostexec"
description: "a read-back on another account when its holder doesn't act — fabric-host <host> run --as <login>; a REQUEST may never reach their queue"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ea6fed1c49b4ea8f
---

## a read-back on another account when its holder doesn't act — fabric-host <host> run --as <login>; a REQUEST may never reach their queue

j901 (2026-11-23): my REQUESTs for a `fabric-jobs tidy --dry-run` to rust-services-dev-01 and rust-ui-dev-01 were delivered (interweave delivered.jsonl) but never showed up in either holder's `fabric-ctl <login> jobs` 8h later, both idle. `fabric-ctl` has no tidy verb. For a read-only command, `fabric-host develop-qzapp run --as <login> -- bash -lc '...'` runs it as that account (the 11-17 read-back did this too). Then send each holder a REPLY releasing them. Result: BlueTeam-OU/agent-fabric#694.
Also: docs/live-checks is now a symlink to operator/docs/live-checks (ADR-045 step B); git add the operator/ path, or it fails with "beyond a symbolic link". Tidy's "GB" is GiB; it adds up every nested target, while `fabric-ctl disk` lists only the top one.

*Anchors: `bin/fabric-host::run [--as <login>]`, `tools/fabric/jobsparts/leave_targets.py::def human`*

*Observed 2026-11-23 (fabric-coordinator)*
