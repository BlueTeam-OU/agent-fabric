# ADR-045 — Engine, operator and clients

**Date:** 2026-10-08
**Status:** Accepted
**Ratified:** owner, 2026-10-09, in the coordinator's session ("accept adr 045"), carried by the pull request that marks it Accepted
**Decision Makers:** the owner (the three layers and the open engine); drafted by fabric-coordinator
**Scope:** what agent-fabric holds and what moves out of it: the engine (this repository, to be published), the operator repository of the company that runs the agents, and each client's engagement; the seam that lets one engine read either (`roots`, `tools/fabric/roots.py`); how a working copy resolves to its client; decision-record numbering across the split
**Pillar:** P1
**Class:** engine

## 1. Context and Problem

agent-fabric is two things in one repository. One is the technology: the launcher, the control plane, GZCoord, the guards and the tools. The other is one organization's instance of it: its hosts, keys and lineage, its roles as adapted, its rulings, its memory corpus and its projects. Another company cannot use the first without inheriting the second.

A survey of the tree's 919 tracked files found:
- 475 engine files;
- 222 files of instance data;
- 222 files mixing both: the decision records, the charters and catalogue, the routing data and the team rules.

Of 44 decision records, 34 are engine and 10 mixed, and none is purely the organization's.

The engine reads instance data in about 85 places, through four styles of root resolution. One variable, `AGENT_FABRIC_ROOT`, means both "where the code is" and "where the organization's data is".

A second need comes from the work itself:
- the company that runs the agents (the operator) builds for clients;
- each client has rules for agents of its own;
- an agent moves between clients' projects in a day.

All the repositories live in one GitHub organization, the only one with a merge queue. So the organization cannot tell whose a repository is.

## 2. Decision

Three layers, each a repository:
- **The engine** is agent-fabric. It holds the code, the protocol, the guards, the schemas, the prompt templates, the routing defaults, a generic role library, and the engine's own decision records. It becomes public.
- **The operator** is a private repository of the company that runs the agents. It holds its hosts and placements, keys and lineage, its roles as it adapts them, its policies, its routing choices, its memory corpus, its rulings and decision records, and its list of clients.
- **Each client** has an engagement repository. It holds that client's rules for agents: its projects, coordination channel, secrets namespace and hygiene names. Its projects keep their own truth in their `.agent-fabric/`, as today.

The engine reads instance data only through one seam: `roots`, an engine root and an operator root. With no operator root configured, the engine's own tree is both, which is today's layout.

The client is resolved from the working copy, never from the GitHub organization:
- the working copy's remote leads to a project in the operator's registry;
- the project leads to its client;
- the client leads to its engagement.

Switching client is context, never identity, and needs no relaunch.

## 3. Alternatives Considered

- **Publish the repository as it is.** It would publish one organization's hosts, rulings and memory with the code, and no other company could run it without editing them out. Rejected.
- **Two layers: an engine and one instance per client.** The company running the agents is one and the same across clients: its hosts, keys, roles and knowledge do not belong to any client. Folding it into each client's instance would copy it into every one. Rejected.
- **The client from the GitHub organization.** Every repository sits in one organization for its merge queue, so the organization says nothing about whose it is. Rejected.
- **Renumber the records after the split.** About 330 files cite records by number, and other repositories cite 16 of them. Rejected: numbers are frozen (rule 4).

## 4. Rationale

- **The seam comes first, in one repository.** Every later stage is then a move of files behind an interface that already works both ways. The risky stage, moving the organization's content out, becomes a change of one root, read back on one account before the fleet.
- **The client resolves from the working copy.** That extends the invariant the fabric already keeps: the login is the agent, the filesystem is context. A client is more context.

## 5. Binding Rules

1. Engine code reads instance data only through `roots` (`tools/fabric/roots.py`). `engine_root()` is the code's own location and never the environment (A 2026-12-31): a fixture that needs another engine tree runs a copy of the code from that tree or passes a helper's explicit engine, and instance fixtures use `AGENT_FABRIC_OPERATOR`, never `AGENT_FABRIC_ROOT`, which the account-level readers (`checkout_root()`, `sibling_checkout()`), the wrappers that choose which checkout's code runs, and the harness hooks `tools/fabric/roots_bypass.json` lists still take. `operator_root()` is `AGENT_FABRIC_OPERATOR` when set, else the clone `<home>/projects/blueteam-fabric` of the login the process runs as, its home from the password database, never the session's environment and never a tree inside the engine (A 2026-12-13). Lint refuses an engine module that joins an instance path itself.
2. Instance data is: the hosts, projects and clients registries, `identities/keys/`, `identities/personas/`, the role catalogue and the roles as adapted, the organization's policies in `policies/*.json` with the forge keys `policies/signing.json` lists, in `policies/forge-keys/` (A 2026-11-22), the routing overlays and policies (`routing/profiles.json`, `routing/policies/`), `memory/`, the organization's decision records, and `docs/live-checks/` (A 2026-11-11). The engine keeps the code, the schemas, the templates, the routing defaults (`capabilities.json`, `effort.json`, the shims), the guards with their exception lists, and the engine's records.
3. Engine tests read instance fixtures, never the live instance files, and the suite passes with `AGENT_FABRIC_OPERATOR` unset and set.
4. Decision-record numbers are frozen: no record is renumbered. An organisation's own record moves to the operator with its number, which the engine keeps reserved (A 2026-11-11). A mixed record stays in the engine, and its organization-specific rules leave it either by amendment or by splitting the record: the engine's part keeps the number, and the rules move into an operator record that cites it.
5. A working copy's client is resolved as remote → project (the operator's registry) → client → engagement, and never from the GitHub organization. Switching client changes the channel, the secrets namespace, the hygiene names and the client's rules in the session-start context, never the login or the role.
6. A client's credentials reach only that client's working copies. A client's project corpus stays in that client's repositories, and a drain never writes a project half of another client into the operator (ADR-075 §5 rule 2). A slice of the operator's own corpus, which is private, may name and describe a client's repositories, pull requests, commits and the changes they made, its security fixes included, where what the operator's roles learned in that client's work carries them, since no client reads the operator's repository (A 2026-12-24).
7. The guards that judge a branch by the organisation's `policies/authority.json` read it as the base has it: in the repository while the base holds the operator's tree, and from step D the operator repository's `main` (A 2026-11-27). A repository is agent-fabric itself when the engine's own code is at the base (`tools/fabric/roots.py`), which a branch that adds or deletes that code does not change; the operator's file at the base or in the working tree, as before step D, says so too, the stricter scope. Where the file is read is chosen by the base alone, never by an operator tree a branch adds or deletes. CI's authority-and-signing step reads the operator's `main` through its read-only deploy key, at depth 1, names that checkout to the two guards, in `AGENT_FABRIC_OPERATOR_GIT`, and to main's signing checker, which reads the keys, holders and registry there in `AGENT_FABRIC_OPERATOR` (A 2026-12-10), to main's branch-size guard, and to main's `arm_closure_boundary.py`, which reads the branch's tree as data under rule 9 (A 2026-12-24), and to nothing else, and deletes it when that step ends. That step is the job of its own that references the deploy key (`authority`), which runs none of the branch's code, before the step or after it: a secret a job references is the whole job's, whatever a step removes (A 2026-12-25). An account reads its own operator clone. The suites' own run of the guards, which has no operator, is gated by that step. Past step D, a guard that cannot read the operator's file refuses with exit 4, a status of its own, and never narrows its check; any other refusal, as of a guard whose git read cannot run, is exit 2. The suites' run sets aside exit 4 alone. The signing checker, with no operator named and none on disk, answers exit 4 too, set aside alike where the gate is elsewhere (`AGENT_FABRIC_AUTHORITY_GATED_ELSEWHERE`); with an operator named, a missing `policies/signing.json` is a refusal, exit 1, never the unconfigured default (A 2026-12-10). While the base holds the tree, a file it lacks is read as before: the default role, no contributors.
8. The operator pins the engine's version in `engine-ref` at the operator repository's root: one line, the full 40-hex engine commit, read from the account's operator checkout at its `origin/main` as last fetched, whatever branch is checked out, by one reader (`tools/fabric/operator_checkout.py`), for the upgrade and the launcher's pull alike (A 2026-12-31): a local branch, an unpushed commit and the working tree are never the pin, and an offline checkout keeps the pin it last fetched. A checkout with no `origin/main` and no commit of its own has no pin; one with commits and no `origin/main` is refused, because unknown is not absent. The engine fast-forwards to the pin and never past it. A pin the engine lacks after its fetch, or one it is ahead of or has diverged from, leaves the engine where it is, said; a malformed pin is refused. With no pin, or no operator checkout, the engine tracks `origin/main` and says so. An operator checkout cloned before its remote had a commit is filled from `origin/main` as a checkout on `main` is fast-forwarded; one on another branch, or one a file of its own keeps from filling, is left as it is, said. The pin is never `.agent-fabric/fabric-ref`: that is ADR-011's pin of the guards a project's CI runs, which the drain moves, and the operator repository is a managed project like any other (A 2026-12-09). Each distribution moves the pin before any account moves, the owner's choice (A 2026-12-30): once an engine pull request has merged, fabric-coordinator opens an operator pull request that changes `engine-ref` alone, to a commit on the engine's `origin/main` that descends from the pin in force, under the operator's arming class `engine-pin`, which arms below the floor without the owner's word and keeps the review gate; the operator's CI runs its checks (rule 9) against the engine that pin names before the merge, and `upgrade fabric` runs only after it. Several engine merges may ride one move. The pin moves forward only: a rollback is a revert on the engine's `main` and the pin moved to the revert. A pin that is not on the engine's `origin/main` after its fetch leaves the engine where it is, said, as a pin it lacks does. An operator change that needs the new engine rides the pin's pull request, which then is no `engine-pin` pull request and takes every gate. `engine-ref` is first committed once the `engine-pin` class and the reader's `origin/main` check are on their mains; until then the engine tracks `origin/main`.
9. After `docs/split/move-plan.md` step D the checks that read operator data run in `BlueTeam-OU/blueteam-fabric`'s own CI, against the engine at its `engine-ref`, the owner's choice A (A 2026-12-12): the corpus lint's rules on the roles, the policies, the registries, routing's overlays and the corpus; `routing.py check`'s review grade and profiles overlay; and the tests that read the operator's data through `tests/instance_fixtures`' `live` helpers. `fabric-hygiene check-hashes` (ADR-050 §5 rule 12) runs there too, against that same engine and never agent-fabric's `main` (A 2027-01-01): a host lints with the pinned engine's hashes, so they are the ones the operator's literals must match. A literal or registry entry the operator adds, or drops, needs the engine pull request that rehashes it, and rides the pin's pull request that moves past it (rule 8); alone, it is refused as missing or stale, and the engine's `main` may run ahead of the operator until the pin moves. With no pin the engine is `main`, said, as rule 8 has it. agent-fabric's CI keeps its engine checks and the authority-and-signing step (rule 7), and the private operator never enters a job that runs a pull request's code. Its suite jobs mark a run that has no operator by design with `AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1`, set by a CI probe only when `origin/main` or the head under test keeps no operator tree (step D's own pull request included), and by `tests/stripped_run.py`'s `ci_env` for every file it runs, since its copy holds no operator tree (A 2026-12-28), and read only through `roots.operator_checks_elsewhere`. There, and only where no operator tree is found, each such check says in one line that it was skipped and what it would read, and does not fail. Without the marker a missing operator fails as before; an operator tree that is present is checked, marker or not, and a file it lacks still fails. The marker never sets an engine check aside. One operator-data check runs in agent-fabric's authority step as well, because the operator's CI judges the engine only at `engine-ref`, after a merge: `tools/fabric/guards/arm_closure_boundary.py` holds `arm.py`'s import closure inside the boundary of the operator's agent-fabric `arm.json` (A 2026-12-24). Main's copy runs there, reads the branch's tree as data and prints engine paths only.

## 6. Consequences

- **The engine can be published,** and another company runs it with an operator repository of its own.
- **Every engine reader of instance data moves onto `roots`** (about 85 sites) before any file moves. That is stage 2: no behaviour changes, and the suite and lint output are unchanged.
- **Each account will hold two checkouts,** the engine and the operator. Bootstrap, the upgrade, the launcher's pull, the control agent's unit, moveto and new-agent learn both, and the operator pins the engine's version (§5 rule 8).
- **The key-trust anchor moves** to the operator's main branch with the keys.

## 7. Future Evolution

The stages that follow this record, each its own pull request:
- the seam;
- client resolution, with per-client secrets and channels;
- the extraction of the organization's content into the operator repository;
- the first client's engagement;
- publishing the engine, with a fresh history, a generic role library and an init command that creates an operator repository.

When the forge the fleet is evaluating offers a merge-queue equivalent, each company may hold its repositories there. The client layer needs no change, because it never relied on the GitHub organization.

## 8. Decision Status

Accepted; the inventory rule 2 applies is `docs/split/inventory.md`. Built so far:
- rule 1's seam exists (`tools/fabric/roots.py`; its Node twin went with the Node control plane) and the engine's readers use it; lint and the pre-commit hook enforce it (`tools/fabric/roots_bypass.py`, each exception with its reason in `tools/fabric/roots_bypass.json`);
- rule 3: most tests read fixtures (`tests/stripped_run.py` runs a file on a copy without the instance files); `.github/workflows/stripped-nightly.yml` runs every test file that way each night, failing on a red file not in `tests/stripped_skip.txt` (each line naming the job that owns its fix) and on a listed file that passes;
- rule 2's list is applied by the extraction stage. The operator repository is `BlueTeam-OU/blueteam-fabric`, private, created by the owner (A 2026-11-11). What moves, the shims and the order of steps are in `docs/split/move-plan.md`. The history step C filters out of agent-fabric arrives unsigned, and lands as an imported history: `policies/signing.json` names its tip and source (ADR-057 §5 rule 10), and step D's re-run adds its own tip (A 2026-12-06). The settings repositories (`BlueTeam-OU/agent-fabric-settings` and gzapi-org's) hold one organisation's arming policy each and are not the operator repository;
- rule 5: `projects/clients.json` and a `client` on every project, which lint holds to each other; the resolver exists (`workingcopy.resolve_client`, and the `client` and `operator` in `resolve`) and session start names the client, its channel, secrets store and engagement. Rule 6's corpus half is ADR-075 §5 rule 2's lint, which refuses the operator form for another client's project (A 2026-12-24). Still to come: per-client channels and secrets reaching only their working copies; how a client's secrets reach them is decided in ADR-038 rule 10, its tooling contracted in `docs/split/company-stores.md`.

Rule 4 holds today: no record has been renumbered.

## References

- ADR-001 (the records and their numbering), ADR-011 (a project's pin of the fabric), ADR-013 and ADR-014 (the memory corpus and its drain), ADR-038 and ADR-039 (keys, stores, the agent id), ADR-044 (identity kinds).
- `tools/fabric/layout.py`, `tools/fabric/workingcopy.py`, `tools/fabric/control/gzcoord.py`: today's readers of instance data.
- `tools/fabric/lint_rules/docs.py` `project_name_findings`: the boundary lint the seam's rule extends.

## Amendments

The body above reads current; each change's full note is in [history/ADR-045-amendments.md](history/ADR-045-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-10-08 | The engine root honours AGENT_FABRIC_ROOT until stage 4 | §5 rule 1: a transition while wrappers and fixtures set it; instance fixtures use AGENT_FABRIC_OPERATOR |
| 2026-11-11 | The operator repository is named, and the move has a plan | §5 rule 4: an organisation's record moves with its number, a mixed one is amended or split; §8: `BlueTeam-OU/blueteam-fabric`, `docs/split/move-plan.md`, the settings repositories apart, `roots.mjs` struck |
| 2026-11-11 | Rule 2's list matches the tree | §5 rule 2: personas, the clients registry and `routing/policies/` are instance; the guards' exception lists and the routing defaults are engine |
| 2026-11-22 | Step B: the operator falls back to operator/, and the forge keys move with signing.json | §5 rule 1: with no operator exported, `operator_root()` is `<engine>/operator` until step D; §5 rule 2: `policies/forge-keys/` is instance, beside `signing.json` |
| 2026-11-27 | After step D the authority guards read the operator's main, or refuse | §5 rule 7, new: the engine is known by its code at the base; the authority file is read where the base keeps it, from step D the operator's `main` (CI's authority step, through the deploy key, or the account's clone); past step D an unreadable file is exit 4, never a narrower check |
| 2026-12-06 | Step C's history lands as an imported history | §8: the filtered history carries no signatures and is admitted by a `policies/signing.json` `imported` entry naming its tip and source (ADR-057 §5 rule 10), not re-signed and not pushed past the hook; step D adds its own tip |
| 2026-12-09 | The operator pins the engine in `engine-ref`, never in ADR-011's `fabric-ref` | §5 rule 8, new: the engine pin's file, its one reader and its states, recorded from fabric-coordinator's 2026-11-12 answer to python-dev with the path moved off `.agent-fabric/fabric-ref`; an empty operator clone on `main` is filled, otherwise left and said; no `engine-ref` until the distribution rule |
| 2026-12-10 | CI's signing check reads the operator checkout too | §5 rule 7: the checkout's consumers are the two guards and main's signing checker, in one CI step, before any branch code (j1119, #856); the checker's missing operator is exit 4, set aside where gated elsewhere, and a named operator without `signing.json` refuses, exit 1 (j1431, j1432) |
| 2026-12-12 | After step D the operator-data checks run in the operator's CI | §5 rule 9, new: the corpus lint's operator rules, `routing.py check`'s review grade and overlay, and the live-data tests run in blueteam-fabric's CI against `engine-ref`; agent-fabric's CI marks a run with no operator by design (`AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1`, from a probe of `origin/main` and the head under test, and from `tests/stripped_run.py`'s `ci_env`), where each such check says it was skipped; unmarked, a missing operator fails as before; a present operator is checked |
| 2026-12-13 | Step D: the engine keeps no operator tree | §5 rule 1: with no operator exported, `operator_root()` is the login's clone, `<home>/projects/blueteam-fabric`; no engine tree selects it; a project index links the operator's files through `../blueteam-fabric/`, and readers take the old spelling until the indexes are rendered again; `operator/` and its shims leave agent-fabric |
| 2026-12-24 | arm.py's import closure is judged in agent-fabric's authority step | §5 rules 9 and 7: `arm_closure_boundary.py`, main's copy, judges the branch's closure against the operator's agent-fabric `arm.json` in the step that holds the operator; the suite's case was skipped there and #925 widened the closure unseen (j1634); rule 7's list of the checkout's readers names it and the branch-size guard |
| 2026-12-24 | The operator's private corpus may carry what was learned in a client's work | §5 rule 6: a client's project *corpus* stays in its repositories (ADR-075 §5 rule 2); a slice of the operator's own corpus may name and describe a client's repositories, pull requests, commits and changes, security fixes included, on the owner's word in drain j473; §8: the drain refusal still to come is struck (j480) |
| 2026-12-25 | The deploy key's job runs no branch code | §5 rules 7 and 9: the authority step moves out of `guards-and-suites`, whose suites ran the branch's code in the job that referenced `OPERATOR_DEPLOY_KEY` (BlueTeam-OU/InterWeave#956's F1 shape), into a job of its own, `authority`, which `ci-ok` needs (j452) |
| 2026-12-28 | The stripped-run marker is also set by tests/stripped_run.py | §5 rule 9: the marker is set by the CI probes and by `tests/stripped_run.py`'s `ci_env`, not by a probe alone; the 2026-12-12 row, DIGEST bullet and note say so too (j343) |
| 2026-12-30 | Each distribution moves engine-ref first, by an engine-pin pull request | §5 rule 8: fabric-coordinator moves the pin forward to a commit on the engine's `origin/main` in a one-file operator pull request under the class `engine-pin` (below the floor, no owner word, review gate kept), the operator's CI judges it before the merge, then the upgrade; rollback is a revert and a forward move; a pin off `origin/main` holds the engine; first committed once the class and that check land |
| 2026-12-31 | The pin is read from the operator's origin/main, never its HEAD | §5 rule 8: `read_pin` reads `engine-ref` at the operator checkout's `origin/main` as last fetched, on any branch; a local branch, an unpushed commit or the working tree is no pin; commits with no `origin/main` are refused; found when two clones on old branches read absent and their engines ran 49 commits past the pin (j1724, j1725) |
| 2026-12-31 | The engine root is the code's own; the transition ends | §5 rule 1: `engine_root()` no longer honours `AGENT_FABRIC_ROOT` and takes no environment, nor does `runtime/identity.py`'s `FABRIC_ROOT`; an engine fixture is a copy of the code or a helper's explicit engine; `checkout_root()` and `sibling_checkout()` keep the variable (j1429) |
| 2027-01-01 | check-hashes judges the operator against the pinned engine | §5 rule 9: `fabric-hygiene check-hashes` runs in the operator's CI against the engine at `engine-ref`, as the other operator checks do, never agent-fabric's `main`; a literal or registry change rides the pin's pull request past the engine change that rehashes it (j1465) |
