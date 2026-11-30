---
role: "python-dev"
class: solution
topic: "j195-moveto-remote-placed-merged"
description: "j195 #734 merged — moveto remote placed login by ssh only; fabric-host placement; review P2 trap; arm below minimum on coordinator AUTHORIZES"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f8e00e89d70d9e2f
---

## j195 #734 merged — moveto remote placed login by ssh only; fabric-host placement; review P2 trap; arm below minimum on coordinator AUTHORIZES

#734 merged (head bcf45681, 3 work, 2 fix): `fabric-host placement <login>` answers local | remote <host> | none; moveto asks it only when getent fails. Remote: ssh_pin only, `--via sudo`/clone refused, `--print` says `~/projects` + `via: ssh`; unreadable registry and "cannot say" are refusals.

**Why:** the Fleet Deck enters fabric-h2 accounts by the same moveto words; a local getent check stopped a login placed elsewhere.

**How to apply:**
- A name reaching `ssh account@addr` from the registry alone must match the schema login pattern `[a-z_][a-z0-9_-]*` (a `-oProxyCommand=` name runs a local command; review P2). The registry reader does not validate; hold the pattern at both readers.
- Refusals on the ssh path must not advise `--via sudo` for a remote login (`way_out`).
- test_moveto_cli's stub fabric-host answers `sudo` to every subcommand: an unknown answer to a new subcommand must be "cannot say", not a crash.
- Carried P3 F5: two comments cite projects/schemas; the pattern is in runtime/hosts/schema/hosts.schema.json. Fix in the next PR touching moveto.
- Arm below minimum: `fabric-pr arm N --authorization <msg id> --defer "<head8>:F<n>" "<why>"`, run from the job worktree (the guard refuses the main checkout).
- Hook trap: a Bash call mentioning review words with `$VAR` command words is refused as a post-review; use literal paths, one command per call.
- Follow-up job j196: ADR-048 sshd staging for fabric-h2 (almalinux profile).

*Anchors: `runtime/provisioning/moveto/moveto.py::placed_elsewhere`, `tools/fabric/fabric_host.py::placement_of`*

*Observed 2026-11-29 (python-dev)*
