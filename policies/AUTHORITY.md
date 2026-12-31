# Authority

Decisions: agent-fabric ADR-018 (docs/adr/)

Who may change what in agent-fabric, and why that is not the same
question as who is currently doing what.

## The distinction

```text
an agent operating WITHIN a role's charter      -> the role's runtime binding
who may REDEFINE that charter                   -> a policy, attached to a role
```

An agent holds a role by binding it from a login shell (`bin/fabric-role`,
`tools/fabric/role.py`) and being launched with it: the launcher puts the
role into the session's system prompt, and nothing inside a session
changes it.
Holding a role gives the agent that role's remit for its work. It gives
the agent nothing over the role's definition: a `flutter-dev` instance
does not widen `flutter-dev`'s charter, and the account it runs under is
irrelevant to the question. Authority attaches to roles and to policy
files, never to Linux logins and never to directories, unless a policy
explicitly names one.

## The repository is read-only for every role but `fabric-coordinator`

Every file here — and `.agent-fabric/` in every managed repository — is
written only by a session whose binding holds `fabric-coordinator`.
Other roles read; a change they need is proposed to that role, and a
contributor role commits the code its entry names (below). The
table below says which role *owns* what, for the questions of review
and consent; who may *commit* is answered once, here, and enforced by
the fence and tripwire described under `.agent-fabric/` below, which
apply to this whole repository.

## The rules

The files these rows name under `identities/roles/`, `routing/policies/`, `policies/authority.json` and
`memory/` live in the operator repository, `~/projects/blueteam-fabric` (ADR-045), and the rules apply to them
there; the checks and guards named beside them are here.

| what | who may change it | how it is made visible |
|---|---|---|
| `identities/roles/<role>/charter.md` (any role) | `fabric-coordinator` | `policies/check_charter_authority.sh` |
| `identities/roles/<role>/brief.md` (any role) | `fabric-coordinator` — written from the holders' own accounts of the role (GZCoord replies), named in `origin` | `policies/check_charter_authority.sh` |
| `identities/roles/catalog.json` | `fabric-coordinator` | same |
| a project's taxonomy — where roles apply in its repository: `<working copy>/.agent-fabric/taxonomy.json` | `fabric-coordinator` | the `.agent-fabric/` fence and tripwire |
| `routing/policies/review-grade.json`, the review class's model | `fabric-coordinator` | same; `tools/fabric/lint.py` and `runtime/openrouter/launch` refuse a profile outside it |
| `policies/authority.json`, who holds `fabric-coordinator` | `fabric-coordinator` | same, read from the base side of the diff so a branch cannot appoint itself |
| `communication/gzcoord/protocol/*` | `fabric-coordinator` | the repository-wide fence and tripwire below: every commit here carries the role that made it, so a protocol change by any other role is refused at the keyboard and visible in CI; the charter states the rule in words |
| a managed project's architecture (gzapp: ADRs, contracts) | that project's roles (`architect-cto`) | the project's own guards, in its repository |
| a commit message or PR description (no machine attribution) | every agent, by writing it right | `policies/ban_generated_by_attribution.sh` on the commits a branch adds |
| a commit carries a signature (no unsigned commit is pushed or merged, but a history `policies/signing.json` names as imported, ADR-057 §5 rule 10) | every agent, by signing | `policies/githooks/pre-push` on the refs pushed; `tools/fabric/guards/ban_unsigned_commits.py` in CI on the commits a branch adds |
| a distilled slice under `memory/domains/`, `memory/shared/` | any agent, through a drain (`memory/README.md`) | `tools/fabric/lint.py` demands provenance |
| `.agent-fabric/` in a managed repository — the project's distilled knowledge (`memory/<role>/`); in the operator repository also `projects/<id>/memory/`, the corpus of a project that keeps it there (ADR-075) | the `fabric-coordinator` ROLE, whoever holds it: the drain writes it, every other role reads it | a fence at the keyboard — `policies/githooks/pre-commit` refuses the commit unless the binding holds the role, `commit-msg` records it as `Fabric-Role:` — and a tripwire in CI, `policies/check_agent_fabric_dir_authority.sh`, which reads that trailer (for `.agent-fabric/` only: the operator's `projects/<id>/memory/` has the keyboard fence and the hooks' ADR-075 refusal, no CI tripwire yet); `lint.py` demands provenance |
| `recall.md` for a role | the role itself | authored, exempt from provenance; must stay under `identities/roles/` |

## Three carve-outs

### A locale's translations

`identities/roles/<role>/locale/<suffix>/` — a locale's rendering of
the role's charter and brief, and for language-culture of the harness's
own text, its worker and its search locale — is authored by the holder
of `<role>` whose login is named for `<suffix>` (`language-culture-ge`
writes `locale/ge/`): the CEO's rule of 2026-09-17 that no text in a
locale has any author but its holder. The shared prompt sections'
renderings, which every role reads, live once per language in
`identities/prompt/locale/<suffix>/` and are the
`language-culture-<suffix>` holder's, under the same fence (agent-fabric
ADR-060 stage 3). A role's charter is translated
only for a holder whose work is in that language, and
`language-culture-<suffix>` reviews it. The holder may start from that
specialist's draft and is still the author, as the role that commits the
text and answers for it: it reads the whole text against the English
source before the pull request is opened, both passes of ADR-027 §5
rule 3 (the target first, then against the source) still run on it, and its last commit before the pull request names the draft
and that reading (agent-fabric ADR-027 §5 rule 11, A 2026-10-16). The fence meets it halfway: a
commit that stages nothing but that subtree, from a session bound to
that role on that login, passes the pre-commit hook and is recorded as
`Fabric-Role: <role>`; CI admits such a commit for that subtree alone.
Anything staged beside it, another role, another suffix, an amend, is
refused as before, and the merge into `main` stays
fabric-coordinator's — the holder opens the pull request and does not
merge it. A merge the other way, `main` folded into such a branch, is
judged by what the branch adds over `main` (the ge holder,
2026-09-18: the index of a merge carries everything, and a translation
branch could never take `main` in once `main` had moved). Lint holds the
translation to its source (`tools/fabric/lint.py`, the digest, the
budget, every protected identifier), so what the carve-out admits is
prose in the locale, never a change to what a role is.

### Dependabot's action-pin bumps

The workflows pin every third-party action by commit SHA
(`policies/check_actions_pinned_by_sha.py`), and Dependabot keeps those
pins current (`.github/dependabot.yml`). Its commits carry no
`Fabric-Role:` trailer. CI admits a commit authored by
`dependabot[bot]` that changes nothing but `.github/workflows/`; anything
beside it is refused as before. The pull request is reviewed and merged
by fabric-coordinator. The author name is text, so this is a tripwire
like the trailer, not a proof.

### A contributor role's code

A role `policies/authority.json` names under `contributors` commits, in
agent-fabric itself, the paths its entry lists and none it excludes. A
rule ending in `/` is a directory and everything under it; any other
rule is one file; there are no globs. Each entry keeps out what a role
*is* and what enforces the fence: identities, routing, policies, the
lint's exception lists beside their checkers in `tools/fabric/` (but the
bash allowlist the port shrinks), the protocol, the decision records,
the guards and the `git.py` they import, the lint, the suite runners and
the helper they source, `runtime/claude-code/` (the reviewer's agent
file, the guard hooks and the settings that register them, the workspace
prompt, `bootstrap.sh`), and the role, routing and review-brief code —
but the supply tier below, which an entry admits only as supply. CI judges a branch with main's copy of the
guards, run isolated before any of the branch's code
(`docs/live-checks/2026-10-01-guard-shadowing.md`), since a module
beside the guards can shadow one they import whatever an entry excludes.
Lint holds every entry to that list (`CONTRIBUTOR_NEVER` in
`tools/fabric/lint.py`), comparing rules as prefixes. The owner chose
this for a Python developer sharing the port of the fabric's bash
(ADR-040), over sending patches (agent-fabric ADR-018 §5 rule 8).

Between the entry and the fence lies the **supply tier**
(`CONTRIBUTOR_SUPPLY`, the owner 2026-11-07): code that runs with an
account's reach but that no guard, lint or runner loads or runs — the
prompt renderer, bootstrap and what it installs, the Python pin, the
episodic history and relay readers, and the workspace hooks that refuse
nothing a commit or review depends on (file by file; every guard hook
stays hard). An entry names such paths under `supplies`. Its role
commits them, whatever `paths`, `excluding` and `merges` say, only on a
branch `<host>/<login>/for/<holder>/<what>` whose caller holds the owner
role in this file, and CI refuses a pull request carrying such a commit
unless a commit in it declares the owner role: the coordinator folds,
reviews blind and merges supply, never the contributor itself.

- **At the keyboard**, `pre-commit` and `commit-msg` admit a commit from
  a session bound to that role, on a branch
  `<host>/<login>/for/<caller>/<what>` of its own login (or, where its
  entry carries `"merges": true`, `<host>/<login>/<type>/<what>`), staging only
  its entry's paths, read from the entry as HEAD has it (never an
  uncommitted edit). A move is judged by its source and its destination;
  an amend with nothing staged, a merge that hand-edits outside the
  entry, and anything on another branch are refused. `commit-msg`
  records `Fabric-Role: <role>`, and refuses any guarded commit whose
  message types another role — so an amend of another role's commit,
  which keeps its trailer, is refused too.
- **The checkout stays put.** A contributor's agent-fabric checkout stays
  on its default branch and current, because the launcher, hooks and
  prompt run from it (a fleet upgrade skips an off-main checkout; a
  relaunch fast-forwards the checked-out branch to origin/main when it
  can and refuses one that has diverged); branch work goes in a
  worktree off origin/main (`git worktree add ../af-<what> -b <branch>
  origin/main`).
- **In CI**, `check_agent_fabric_dir_authority.sh` admits such a commit
  against the entry **as the base has it**: a branch that widens its
  own entry is judged by main's. Its paths are read where the base
  keeps them: a commit made before a move (ADR-045 step B left a symlink
  at each old path) is judged at the link's target, and one that
  replaces the link is judged as written (ADR-018 A 2026-12-05).
- **The contributor opens no pull request** unless its entry carries
  `"merges": true`, and dispatches no review of what it supplies (ADR-020
  §5 rule 11). Otherwise it tells fabric-coordinator the branch is
  ready; the coordinator folds it unrebased into its own pull request,
  the blind review covers it, and the coordinator merges. A finding on a
  contributed hunk goes back to the contributor. A role that merges
  carries its own pull request as every agent does (its own blind
  review, the gate, the team's arming rule); what lies outside its entry
  the coordinator commits onto its branch, and the coordinator
  distributes the merge. CI refuses a pull request from a `for/` branch,
  and one with no owner-role commit whose contributor role does not
  merge.
- `.agent-fabric/` in a managed project admits no contributor: it is
  the drain's.

One module decides for all three, `tools/fabric/guards/contributors.py`,
and `tests/test_contributors.py` plants each violation.

## `.agent-fabric/` in a managed repository

A project's knowledge lives in the project's own repository, under
`.agent-fabric/memory/<role>/` — versioned with the tree it describes,
under the project's license — unless the project's registry entry keeps
it in the operator repository at `projects/<id>/memory/<role>/`, as
every project of the operator's own client's must, the operator
repository itself excepted (ADR-075); its tree then holds a one-line
pointer at `.agent-fabric/memory`, and the same rule of who may write
holds there. Who may write it is the **role**, not the
account: a session launched with `fabric-coordinator` bound
(`bin/fabric-role bind fabric-coordinator`, from a login shell, then a
relaunch) may commit under `.agent-fabric/`; any other
session, whatever login it runs as, may not. The reason is the same as
for the corpus here: a slice is a claim with provenance, and the drain
is the only thing that makes one. A `backend-dev` session working in
gzapp reads `.agent-fabric/memory/backend-dev/` and may not edit it;
what it learns goes to its own Claude memory, and the next drain — run
by a session holding `fabric-coordinator` — distils it in with the
agent's name on it. A slice found wrong is corrected at the memory it
was drained from, or by a memory of the same class carrying
`merge_target` with the stale section's heading, which the next drain
puts in its place — never fixed in the slice (ADR-014).

This is the one rule with a **fence** rather than only a tripwire,
because the binding is readable where the commit is made: the git hooks
`bootstrap.sh` installs — in this checkout and in every registered
working copy (`policies/githooks/`) — refuse a commit that stages
`.agent-fabric/` in a project, or *anything* in agent-fabric itself,
unless the live binding holds the role, and write the role they
verified into the message as `Fabric-Role: fabric-coordinator`. CI
cannot read a binding, so `check_agent_fabric_dir_authority.sh` reads
the trailer on every commit a branch adds — under `.agent-fabric/**` in
a project, everywhere in this repository — a tripwire with the usual
limits: text anyone can type, `--no-verify` skips the hooks. It stops
the accident and makes the deliberate change visible. The login in the
branch name plays no part.

**Every commit carries the trailer, not only a guarded one** (since
2026-09-16). Every account commits under one git author, so the author
line says nothing about the lane; the branch name says it once and a
merge folds it away; the trailer travels with the message through
rebase, cherry-pick and `am`. `commit-msg` writes `Fabric-Role: <the
bound role>` on any commit whose account has a binding, and nothing on
one that has none — a fact about the account, never a claim it cannot
make. Only under guard is the role also checked against the owner; on a
code commit the trailer is attribution, not authorisation, and CI reads
it nowhere but under guard.

A merge commit that only folds its parents' `.agent-fabric/` — the
routine "update from main" after a drain, even when the branch also moved
`.agent-fabric/`, as a branch carrying a supplied `fabric-ref` does —
changes nothing of its own: the hooks compare the staged guarded tree with
the clean three-way merge of the parents (`git merge-tree --write-tree`)
and let it through, with the folding account's role as its trailer like
any commit. The CI tripwire judges merge commits the same way. What a
conflict resolution or a hand edit changes in a merge, including keeping
one side's guarded tree where the other moved it, is the merge's own
change and is judged like any other (`tools/fabric/guards/commit_hooks.py`,
`tools/fabric/guards/agent_fabric_dir_authority.py`).

## What the tripwire can and cannot do

`check_charter_authority.sh` reads the agent segment of the branch name
(`<host>/<agent>/<type>/<desc>`) and passes a recognised holder of
`fabric-coordinator`: a login listed in `policies/authority.json` (at the
base of the diff, never the branch's own copy). A role authority.json lists
is held by its list alone; the name convention stays for roles it does not
list.
Every session pushes as the same GitHub account, so there is no identity
to check; the branch name is self-declared. This is a **tripwire**: it
stops the accident and the absent-minded edit, and it makes a deliberate
change visible in review. A session that means to route around it can,
by naming its branch differently, and nothing in this repository would
catch that. It also does not confuse the two questions above: an agent
named `flutter-dev-02` editing `flutter-dev`'s charter is refused, and so
is `architect-cto-01` — gzapp's architecture authority is not the control
plane's (`test_check_charter_authority_cli.py`).

## What did not weaken in the migration

- The charter and taxonomy authority rule, and its tripwire, moved from
  `tools/checks/` to `policies/`, widened to the catalogue, every
  project's taxonomy, the routing policies and the holders file. The
  owning role changed from `architect-cto` (the legacy repository's
  architecture role, which owned charters only because they lived there) to
  `fabric-coordinator`, the role whose remit is this repository.
- The review-grade gate moved from "the opus tier" to "the review
  capability" and is enforced in the same two places (lint on the
  committed files, the launcher on the merged result).
- The no-model-pins guard on committed settings is unchanged
  (`policies/check_repo_settings_carry_no_model_pins.sh`); the launcher
  fences the same scopes at launch and additionally refuses
  `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`.
- GZCoord's separation of identity claims from authentication is
  unchanged (the extraction record, kept in the project it was extracted from).
- The dispatch guard still denies a subagent with no model or no worktree
  isolation and asks on a premium model.

## An identity's secrets

Each agent's secrets are its own store, `BlueTeam-OU/fabric-agent-<id>`
(its agent id, ADR-039), encrypted to its key alone (ADR-038): the login writes and reads it; its parent,
the `fabric-coordinator` login that provisioned it, may add an entry
(`fabric-secrets store put`) and certifies its key, and reads nothing.
Making a key and store (`tools/fabric/store_enroll.py`), certifying keys
(`identities/keys/`), and the Claude-account templates in the
coordinator's store are `fabric-coordinator`'s, and so is filling a
child's store (`fabric-secrets provision`: identity, the shared names,
a key of its own on each API). `fabric-secrets sync` refuses a store
whose `AGENT_LOGIN` is not the login running it. No value from any store
ever enters this tree or a managed repository; the guards that keep
credentials out of commits apply unchanged.

**A holder's addenda** (ADR-060) are the one part of a store its own
login does not write: `settings/roles/<role>/` (a charter and a brief
addendum, `holder.json`) is installed by the parent alone, with
`fabric-secrets child roles-put`, after the holder drafted it, the
reviews it needs (language-culture's two passes for one in a locale) and
the owner's approval; the agent's `settings-put` refuses that path, and
the launcher renders only the files of the parent's last signed
install, as its commit's tree holds them. An addendum narrows or specialises its role and never repeals
a rule of the role's charter or brief, or another role's authority.

## Proposing a change

Send it to the role that owns the file: a GZCoord message naming the
file, the change, and what the role is being asked to take on or give
up. The fence refuses any other role's commit here, so a pull request is
not a step another role can take, except a contributor within its entry,
which delivers its contributor branch instead (or, where its entry
merges, carries its own pull request). Do not self-approve on the grounds of being the only
session that understands the surface; that is the argument these rules
exist to refuse.
