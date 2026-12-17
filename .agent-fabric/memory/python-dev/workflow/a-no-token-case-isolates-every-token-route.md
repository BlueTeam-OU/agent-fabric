---
role: "python-dev"
class: workflow
topic: "a-no-token-case-isolates-every-token-route"
description: "A 'no token' case must isolate every route of the token reader: synced env file, env var, the cwd's git toplevel settings, and the hosting account's bridge-token; a stripped copy has no origin"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 626ef80f5b3e5aa6
---

## A 'no token' case must isolate every route of the token reader: synced env file, env var, the cwd's git toplevel settings, and the hosting account's bridge-token; a stripped copy has no origin

- A "no token" case isolates every route of the token reader: the synced secrets env (HOME), the env var, the cwd's git toplevel `.claude/settings.local.json` (chdir to a non-repo temp dir), and `<dirname(AGENT_FABRIC_ROOT)>/.gzcoord/bridge-token` (the hosting account has one). Plant a decoy there to reproduce; remove it after.
- A stripped copy is a one-commit repo with no `origin`: `gh.this_repo()` fails; name the repo with GH_REPO in the test. The stripped run fetches the tree's history so a port's oracle (`git show <old sha>:file`) reads; old commits hold instance data, so no test may read it through git.
- A CI runner has no `claude`: an assertion that passes on an account with claude can fail on every CI leg; use the stand-in env var.
- A fixture must hold a name/value the live data lacks, proven by pointing the reader back at live data (fixtures reusing live ids and channel: a P2).
- A status reader takes its root from its own realpath: its test needs real copies of bin/ and tools/, not links.
- fill-then-send: `compose && fill && send` chained with `;` sent an EMPTY INFO when the fill raised; chain with &&.
Related: [[stripped-run-and-the-nightly-skip-list]], [[chain-message-fill-to-send]].

*References: chain-message-fill-to-send, stripped-run-and-the-nightly-skip-list*

*Observed 2026-12-13 (python-dev)*
