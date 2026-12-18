---
role: "python-dev"
class: solution
topic: "registry-names-reaching-ssh-must-match-login-pattern-at-every-reader"
description: "A login name taken from the hosts registry and passed to ssh account@addr must match the schema pattern [a-z_][a-z0-9_-]* (a -oProxyCommand= name runs a local command); the registry reader does not validate, so hold the pattern at every…"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e7c07350dc177940
---

## A login name taken from the hosts registry and passed to ssh account@addr must match the schema pattern [a-z_][a-z0-9_-]* (a -oProxyCommand= name runs a local command); the registry reader does not validate, so hold the pattern at every reader, and remote refusals never advise --via sudo.

- `fabric-host placement <login>` answers local | remote <host> | none; moveto asks it only when getent fails. Remote is ssh_pin only; `--via sudo`/clone are refused; an unreadable registry and "cannot say" are refusals, not crashes.
- The pattern lives in `runtime/hosts/schema/hosts.schema.json`; enforce it at both readers.
- Refusal text on the ssh path must not advise `--via sudo` (`way_out`).
- `test_moveto_cli`'s stub fabric-host answers `sudo` to every subcommand: a new subcommand's unknown answer must map to "cannot say".
- Arm below the work minimum: `fabric-pr arm N --authorization <msg id> --defer "<head8>:F<n>" "<why>"`, from the job worktree (the guard refuses the main checkout).

*Anchors: `runtime/provisioning/moveto/moveto.py::placed_elsewhere`, `tools/fabric/fabric_host.py::placement_of`*

*Observed 2026-12-13 (python-dev)*
