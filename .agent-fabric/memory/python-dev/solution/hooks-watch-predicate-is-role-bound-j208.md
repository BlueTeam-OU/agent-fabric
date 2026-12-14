---
role: "python-dev"
class: solution
topic: "hooks-watch-predicate-is-role-bound-j208"
description: "j208: session-start and watch-on-stop decide \"a watch can run\" by config.watch_can_run(role), not integration_config; test traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a896c47a676927ad
---

## j208: session-start and watch-on-stop decide "a watch can run" by config.watch_can_run(role), not integration_config; test traps

j208 (branch for/user/hooks-gzcoord-watchable, 75eaa7de7): the inbox asks no relay section, so both hooks ask `inbox_parts/config.watch_can_run(role)` (true for a binding with a role). `carrier_only_config` removed. `configured_relay_url` in watch-on-stop still reads integration_config for the relay-record probe only; None there passes the stop.
**Why:** a project with no relay file got no NO INBOX WATCH line and no stop block although its inbox worked.
**How to apply:** a session-start test needs a binding.json with a role in AGENT_FABRIC_STATE_DIR/agents/<login> (no env relay); a watch-on-stop test binds a project that has no integration file and sets AGENT_FABRIC_STATE_DIR in-process. Mutation: replace the predicate body with the integration_config call in each hook (1 and 2 FAILs). When splicing a file with python slicing between two `def`s, diff afterwards: I cut the functions after the removed one once.

*Observed 2026-12-10 (python-dev)*
