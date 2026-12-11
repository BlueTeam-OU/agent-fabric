# A managed project's hooks, rendered with `--project`, run from a clone not beside agent-fabric

*fabric-coordinator's session on fabric-h2, job j162, 2026-12-09. Claim: the rendered hook commands as bash runs them on this host. No Claude Code session was started in the clone.*

## Sweep

Every project in `projects/registry.json`, read from its GitHub default branch on 2026-12-09:

| project | `.claude/settings.json` | sibling-path commands | last change |
|---|---|---|---|
| gzapp | yes | 12 | 21c9418f8 |
| gzapi.ge | yes | 14 | 9ff7f7f13 |
| gzapi.brand | yes | 12 | 2a13233fb |
| blueteam.ee | yes | 14 | 23c208a3a |
| blueteam.brand | yes | 14 | 027e04f03 |
| interweave | yes | 12 | 9fe2cd19b |
| gzapp.decks | yes, `enabledPlugins` only, no hooks | 0 | 96e8ca0ed |
| agent-fabric | its own render (`fabric_settings.py --check` clean) | 0 | — |
| kutaisi-shop-transit, both settings repositories, agent-fabric-gateway, agent-fabric-fleetdeck, radicle-spike, blueteam-fabric, blueteam-accounting | no `.claude/` directory | — | — |

Control for each "no `.claude/`": `gh api repos/<repo>` returned the repository's full name, so each 404 means no directory there, not no access.

## Read-back

blueteam.brand was cloned at its head into the session scratchpad, which is not beside agent-fabric. It was rendered with `fabric_settings.py --project <clone> --write`; `--check` reported 1 before the write and 0 after it. The PreToolUse command for `subagent-clone-guard` was run as a hook runs it: `bash -c`, `CLAUDE_PROJECT_DIR` set to the clone, a Bash tool call on stdin. `grep` was shadowed so that the managed-settings short-circuit did not answer, as on a host without managed settings:

- rendered, `AGENT_FABRIC_ROOT` set: the guard ran and answered nothing (allow);
- rendered, `AGENT_FABRIC_ROOT` unset: the guard ran, through `$HOME/projects/agent-fabric`, and answered nothing;
- control, the committed `$CLAUDE_PROJECT_DIR/../agent-fabric` form, in the same clone: `permissionDecision: "ask"`, "The subagent clone guard script was not found". This is what the owner saw on every Bash call in a drain worktree.

`AGENT_FABRIC_ROOT` was present in this session's claude process environment (`/proc/<claude pid>/environ`). `tools/fabric/launch.py` sets it on every launch, and a hook inherits it.

## Not measured

- A Claude Code session started inside a resynced clone. The hook commands above are what such a session runs; the harness's own hook invocation was not observed.
- Hosts other than fabric-h2. The develop-qzapp accounts report managed settings missing, so there the project copy is the only source of the guards.

## What the fabric does with it

ADR-022 rule 9, amended 2026-12-09: a managed project's copy is the template rendered by `fabric_settings.py --project`. Each of the six projects above is asked to resync through the role that holds its checkout wiring.
