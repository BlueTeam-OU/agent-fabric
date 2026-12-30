---
name: repo-lifecycle
description: "Move, rename or import a managed repository: ordered checklists of who does each step and why the order matters. Load it whenever the owner says a repository moves, is transferred, renamed, imported or made a managed project; before editing projects/registry.json, projects/clients.json or policies/auto-mode.json for a repository's name; when a clone's origin or a push names a renamed repository (HTTP 307 on a write); and when fabric-pr arm refuses naming a client's settings repository."
---

# Moving and importing a repository

Two procedures, each an ordered checklist. Four lanes do the work; name the
lane before you act, because a step in another lane is a request over GZCoord
(`gzcoord-send` skill), not something to do yourself. The order is the
substance: each step is placed so that nothing in between arms, merges or
resolves wrongly.

| lane | does |
|---|---|
| owner's hand | GitHub transfer, rename, create; GitHub settings and secrets the session cannot change; any `!` command |
| fabric-coordinator | in the operator repository `BlueTeam-OU/blueteam-fabric`: `projects/registry.json`, `projects/clients.json`, `projects/<id>/integration/`, `policies/auto-mode.json`; in agent-fabric, the tests that name them; the project's `.agent-fabric/` |
| devex-tooling | the client's settings repository (`repos/<repo>.json`), `fabric-repo-policy`, CI wiring and rulesets |
| the project's agents | their own clones: origin and `GH_REPO` |

**Where the files are.** The registries, `projects/<id>/`, `policies/*.json` and the
roles are the operator's data, in `BlueTeam-OU/blueteam-fabric` since ADR-045 step D.
Each step below that edits one is a pull request there, in the clone beside agent-fabric
(`~/projects/blueteam-fabric`). A step that names a file of agent-fabric (a test, the
engine's `tools/fabric/hygiene-hashes.json`) is a pull request on agent-fabric.

**Not automated.** No command performs a move or an import end to end.
`fabric-repo-policy apply <owner/repo> --yes` writes a repository's arming
policy to GitHub (`plan` shows what it would change, `verify` reads it
back); it is run only once `repos/<repo>.json` has landed (A, step 7). The settings
repository's validator runs in that repository's CI, not in this tree.

## A. Moving a repository (another organisation, or a rename)

Why this order: `fabric-pr arm` finds a repository's policy through the
registry (project, then client, then the client's `settings_repo`); the
settings repository's validator accepts `repos/<repo>.json` only once the
pinned registry names that client; and old names must keep resolving until
every clone is re-pointed. So the registry lands first, the new settings
file second, the old file last. Between registry and file, arms fail
closed (the fleet default is read, GitHub has no `fabric arming policy`
ruleset, the arm refuses on drift).

1. **Owner:** give fabric-coordinator the old and new `<owner>/<repo>` and
   whether the client changes. The transfer or rename itself (step 8) may
   happen before or after the registry PR; nothing below depends on that,
   only on its being done before step 9.
2. **fabric-coordinator**, blueteam-fabric's `projects/registry.json`, one PR:
   - `remotes`: new ssh then https remotes first (`new_agent.py` takes the
     first `git@`, `results.py` the first GitHub one), the old two kept
     after them so an old clone still resolves to the project.
   - `moved_from`: the old ssh and https remotes. `repoint` in
     `tools/fabric/bootstrap.py` rewrites an origin naming one of them to
     the first current remote of the same scheme, on each account's next
     bootstrap. Each must also be in `remotes` (asserted by
     `tests/test_workingcopy.py`).
   - `client`, when the organisation changes.
   - the `note`: one line saying the project moved.
   - then `fabric-hygiene export-hashes` from the same checkout, into the
     same PR: the new repository name reaches the engine's
     `tools/fabric/hygiene-hashes.json`, by which lint keeps it out of
     agent-fabric's generic files where no operator is present (agent-fabric
     ADR-050 §5 rule 12). `fabric-hygiene check-hashes --engine .` says
     whether the file is in step, in counts.
3. **fabric-coordinator**, same PR, `projects/clients.json`: the new client
   has `settings_repo` (lint refuses a client with projects and none),
   `secrets_store` and `channel`. If the project's work used a credential
   from the old client's store, ask the owner; the store changes with the
   client.
4. **fabric-coordinator**, same PR, blueteam-fabric's `policies/auto-mode.json`: in `Repository
   visibility` and the secrets `hard_deny` sentence, the new name; in
   `Source control`, the old name as "the older name GitHub redirects to
   <new>". Unmoved clones keep pushing through the old name, and a
   classifier that does not know it blocks them. Update the sentence
   `tests/test_auto_mode_policy.py` quotes.
5. **fabric-coordinator**, same PR, `tests/test_workingcopy.py`
   (`test_blueteam_projects_resolve_under_both_github_orgs`): add the
   project, so both names are proved to resolve to it. Run both tests.
6. **Merge the registry PR first.** Tell the project's agents that arms
   refuse until step 7 lands, and why (fail closed, correct).
7. **devex-tooling:** one PR per settings repository. Each settings
   repository validates against its pinned agent-fabric commit
   (`AGENT_FABRIC_REF` in its `.github/workflows/validate.yml`; its
   `tools/validate_policies.py` reads `projects/registry.json` and
   `clients.json` from that checkout). So the PR sets `AGENT_FABRIC_REF`
   to an agent-fabric main commit at or after the step 6 merge AND adds
   `repos/<repo>.json` (new client) or removes it (old client); either
   alone fails CI. Same client, renamed repository: rename the file.
   **Nobody applies the policy by hand until the file has landed**: an
   apply under the fleet default would replace the queue, required checks
   and rulesets with the default.
8. **Owner:** transfer or rename on GitHub, then what a transfer does not
   carry: Actions secrets and variables, deploy keys, apps, webhooks,
   team access. Rulesets, branch protection and workflows travel with it.
9. **devex-tooling:** `fabric-repo-policy verify <new owner/repo>` exits 0
   (1 is drift, 2 unreadable); `fabric-repo-policy plan <owner/repo>` says
   "no change" or what differs. Confirm CI runs under the new name.
10. **fabric-coordinator:** find what still names the old repository,
    `grep -rn "<old owner>/<repo>" projects/ policies/ docs/` in blueteam-fabric,
    `grep -rn "<old owner>/<repo>" docs/ communication/` in agent-fabric,
    and in the working copy's `.agent-fabric/` and CLAUDE.md. Fix
    `projects/<id>/integration/`; the project's own files go by a PR there
    (the `.agent-fabric/` fence). `fabric-ref` stays: only a drain moves
    it (ADR-011). `communication/` protocol examples are a normative
    contract (ADR-032): changing one is an amendment, queue it.
11. **fabric-coordinator:** `fabric-ctl all upgrade fabric`, so every
    account's bootstrap runs `repoint`. `status` prints no clone's remote,
    and only the accounts holding a clone have one to read back:
    `fabric-ctl all branches` names each account's working copies, then
    `fabric-ctl <login>… clone <id>` for those logins reports the clone
    `present` with `origin` `keep` (already the registry's SSH remote) or
    `set` (re-pointed by this call: the upgrade did not). `unreadable`, a
    push-URL warning, or a copy not at `~/projects/<id>` (which `clone`
    does not read) goes to that account's agent as step 12.
12. **The project's agents**, until their clone is re-pointed: API writes
    through the old name fail with HTTP 307, fetch and read still work.
    `export GH_REPO=<new owner>/<repo>` and `git remote set-url origin
    <new remote>` (same scheme as the old one) fix it by hand.
13. **fabric-coordinator:** broadcast to the project's agents: the new
    name, steps 6 and 12. Read back in `fabric-history` that it was sent.

Lessons: a registry-only move left old clones unable to write (hence
`moved_from`); a registry change without its settings file puts the
repository on the fleet default (hence steps 6 and 7); an auto-mode
policy that dropped the old name blocked unmoved clones (step 4). Compare
earlier moves with `grep -n moved_from projects/registry.json`.

### Renaming a project's id, and a project's program names

A repository's rename changes its remotes (above); the project's *id* is a separate name, stored where nobody rewrites it
(other logins' job rows, memory anchors `<id>:<path>`, slices' `origin`, a taxonomy's `project`, a working copy's marker), so
renaming it keeps the old one resolvable. In the project's registry entry:

- `renamed_from: [<old id>, …]`: the ids the project had. `workingcopy.canonical_project` maps an old id to the current one, and
  every reader that takes an id as input goes through it (`fabric-jobs --project`, `fabric-ctl clone`, anchors, the drain's
  `--project`, `fabric-memory` filters, `fabric-history --project`, a marker). Nothing emits an old id: a job, a clone
  directory or a slice's origin is written with the current one. Lint refuses an old id that is malformed, is the current id
  of a project, is the project's own, or is listed by two projects; `fabric-project import --id` refuses it as a new id.
- `programs: [<name>, …]`: the names of the project's own binaries and config (a project whose id is also its
  program's name is the usual case). The generic-file rule (agent-fabric ADR-004 §5 rule 2) does not count a declared program name
  as naming the project; an id that is not declared, or that continues a declared name (`proj.part` after a program
  `proj`), is still refused, and a program may not be another project's id.
- Either change is followed by `fabric-hygiene export-hashes`, as a move is (step 2 above): the engine's hashes carry every
  id, repository name and program, and no old id as one.

The old id is not added to the generic-file rule: upstream's name for a fork stays writable. Unless it is also a
repository name the registry lists (any project's `remotes` or `moved_from`): it is hashed as that name, and a generic
file that writes it is still refused.

## B. Importing a repository (making it a managed project)

Why this order: the registry entry is what makes a working copy a project
and names its client; the client's settings repository must hold the
arming policy before anything arms there; and the project's CI pins the
fabric by `fabric-ref`, so the project's files exist before its CI runs.

1. **Owner:** say which repository, which client (an existing entry in
   `projects/clients.json`; a new client is a decision of its own), which
   roles work there and its visibility; create or transfer it on GitHub.
   Steps 2 to 4 start from one command, `git fetch` first:
   `<checkout>/bin/fabric-project import --id ID --like SIBLING --client
   CLIENT --remote SSH --remote HTTPS --default-branch B --license SPDX
   --role ROLE … --title T --working-copy <the project's clone>`, and
   `--corpus operator` for every project of the operator's own client,
   public or private (never the operator repository itself, never a
   customer's project): its memory corpus then lives in blueteam-fabric's `projects/<id>/memory/` and the clone
   gets the pointer file instead (agent-fabric ADR-075 §5 rule 2). It
   writes the registry and `projects/<id>/` into the operator tree
   (`AGENT_FABRIC_OPERATOR`, else the login's blueteam-fabric clone) and
   the hashes into the agent-fabric checkout its own `bin/` sits in,
   never the directory you stand in, so run it by the path of your
   branch's checkout, with `AGENT_FABRIC_OPERATOR` naming your
   blueteam-fabric branch's checkout. Without `--working-copy` it writes no step 4 file
   and says nothing of it. It prints the plan; `--write` writes the
   files (never commits, never overwrites) and regenerates the engine's
   `tools/fabric/hygiene-hashes.json`. What it leaves to you is in
   each step below and in the lines it lists as still naming the
   sibling.
2. **fabric-coordinator**, blueteam-fabric's `projects/registry.json`, one new entry
   (the import takes the sibling's keys in its order; `title` is the
   sibling's unless `--title`; `tools` empty, and `agent_env` and
   `plain_env` too where the sibling has them; `note` is `imported
   <date>`; `moved_from` never copied):
   `client`, `title`, `remotes` (ssh then https),
   `default_branch`, `taxonomy` (`.agent-fabric/taxonomy.json`), `memory`
   (`projects/<id>/memory` for a project of the operator's own client,
   `.agent-fabric/memory` for a customer's, never a sibling's value), `integration` (`projects/<id>/integration`),
   `license`, `tools` (each with `proof`, `where`, `why`; `roles` to limit
   it; an `install` block with a pinned `sha256` for what an account
   fetches), `agent_env`/`plain_env` for variables, a `note`. Check the
   tools with `bin/fabric-tools` in the working copy. Lint refuses a
   project id named in a generic file, so the name stays under
   `projects/<id>/`.
3. **fabric-coordinator**, `projects/<id>/integration/`: compare two
   projects (`find projects/<a> projects/<b> -type f`). Typical:
   `gh/arm.json` (`boundary.paths` and `boundary.cases`, `exempt`,
   `waiver_role`, `classes` that arm under the floor and their reasons,
   a `direct` block where a role pushes to main), `gh/guards.json`,
   `gh/collisions.json`,
   `gzcoord/config.json`, `gzcoord/CLAUDE.snippet.md`, `gzcoord/CLAUDE.md`.
   `gh/compliance.json`, `gh/trial.json` and `pr-tools.json` exist only
   where the project uses those `fabric-pr` verbs (`--with-compliance`,
   `--with-trial`, `--with-pr-tools`). The import copies the sibling's
   files with its id replaced and every value as the sibling has it, so
   every key of every copied file is the sibling's until you check it
   against the new project; the list above is examples, not the whole.
   Three need more than a check: `boundary.changes` and
   `boundary.retired` record the sibling's own approvals, and lint
   passes them because they cite one, so delete them; `direct` (`roles`,
   `pr_paths`, `cases`, `not_cases`) lets the sibling's role push
   straight to the new project's main, and lint does not see it, since
   the copied cases still match; and `eviction_note` is printed as the
   new project's own sentence, so keep it only if it is true there.
4. **fabric-coordinator**, in the project's working copy, by a PR there
   (only fabric-coordinator commits under `.agent-fabric/`):
   `taxonomy.json` (shape: `projects/schemas/taxonomy.schema.json`),
   `roles/<role>.md` remits for the roles that work there (the import
   copies the sibling's, from `--like-working-copy` or the sibling's
   clone beside the checkout; it writes a stub for a role that clone
   lacks, and for every role when no clone is found; each stub is
   marked `[stub remit]` in the plan and named with its reason on
   stderr; charters are never copied), `memory/` (a
   drain fills it; with `--corpus operator` it is the pointer file the
   import writes, committed as is, and the drain fills the operator's
   `projects/<id>/memory/`), `fabric-ref` (one line, a full commit id of this
   repository, ADR-011; the import writes origin/main as last fetched).
   The import writes the taxonomy with an empty rule per role, to be
   filled.
5. **devex-tooling:** one PR in the client's `settings_repo`. It validates
   against its pinned agent-fabric commit (`AGENT_FABRIC_REF` in
   `.github/workflows/validate.yml`; `tools/validate_policies.py` reads
   `projects/registry.json` and `clients.json` from that checkout). So the
   PR sets `AGENT_FABRIC_REF` to an agent-fabric main commit at or after
   the step 2 merge AND adds `repos/<repo>.json`; either alone fails CI. Then `fabric-repo-policy plan
   <owner/repo>`. `fabric-repo-policy apply <owner/repo> --yes` waits
   until the file is on the settings repository's default branch and,
   when the policy names `required_checks`, until step 7's CI has merged:
   a required check no workflow reports blocks every pull request.
6. **fabric-coordinator**, blueteam-fabric's `policies/auto-mode.json`: name the repository
   under PUBLIC, INTERNAL or PRIVATE in `Repository visibility` (an
   unnamed repository is outside the trust boundary), and in `Source
   control` where main protection is described; keep
   `tests/test_auto_mode_policy.py` in step.
7. **devex-tooling:** the project's CI: a workflow that checks out this
   repository at the `fabric-ref` commit and runs the fabric's guards and
   corpus lint (ADR-011), actions pinned by sha
   (`policies/check_actions_pinned_by_sha.py`), the policy's
   `required_checks` matching the job names.
8. **Roles:** each role that works there has its remit (step 4); a
   contributor role also needs an entry in blueteam-fabric's `policies/authority.json`
   (fabric-coordinator's PR). After `fabric-ctl all upgrade fabric`,
   bootstrap installs the hooks in the registered working copy.
9. **Read-back, fabric-coordinator:** `python3 tools/fabric/lint.py
   --no-siblings`; `fabric-adr lookup <topic>` for each decision the
   project touches; `fabric-repo-policy verify <owner/repo>`; the first
   `fabric-pr arm` reads the project's file (a missing file is no error: a
   404 falls to the fleet policy, a drift refusal or a plan against the
   fleet ruleset, so step 5 not landed shows there; an error naming the
   settings repository means the client or its `settings_repo` is wrong or
   unreadable). Then message the
   roles that work there.

Not automated yet: the CI workflow (step 7). The arming policy reaches
GitHub through `fabric-repo-policy apply` (step 5). The entry, the integration directory and the `.agent-fabric/`
files are scaffolded by `fabric-project import` and finished by hand.
