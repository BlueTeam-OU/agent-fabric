# The move plan: instance data into the operator repository (ADR-045)

What leaves agent-fabric for the operator repository, `BlueTeam-OU/blueteam-fabric`
(private, created by the owner on 2026-11-10, empty), and in what order. The list is
`tools/fabric/roots.py`'s instance data, the paths the seam already routes through
`operator_root()`. Each path keeps its relative path in the operator repository, so a
reader that asks `roots` for the operator's tree needs no change. Every other reader is
listed in "Readers outside the seam" below, and each one is fixed or shimmed in a named step.
`inventory.md` classes every top-level path. This plan covers the part that moves first,
at the extraction stage (the inventory's stage 4, ADR-045 §7's third).

Counts are tracked files on main at 6fa97620 (2026-11-11).

## 1. The move list

| Path | Files | `roots` helper |
|---|---|---|
| `identities/roles/` (catalogue, charters, briefs, locales) | 78 | `role_catalog`, `roles_dir`, `role_dir`, `locale_dir` |
| `identities/personas/` | 3 | `personas` |
| `identities/keys/`, `identities/agents/README.md` | 32 | `keys_dir` |
| `identities/recovery.asc` | 1 | `recovery_key` |
| `projects/registry.json`, `projects/clients.json`, `projects/<id>/` | 62 | `projects_registry`, `clients_registry`, `projects_dir`, `project_integration` |
| `runtime/hosts/registry.json` | 1 | `hosts_registry` |
| `policies/` instance files: `arming`, `authority`, `auto-mode`, `host-load`, `hygiene`, `signing` (`.json`) | 6 | `policy` |
| `policies/forge-keys/`, the keys `signing.json` lists (added 2026-11-22, precondition 5) | 1 | `policy` |
| `policies/handoff-grants.json`, the sealed-handoff grant policy (added 2027-01-01, ADR-076): born in the operator repository after step D, so no step below moves, shims or filters it | 0 | `policy` |
| `routing/profiles.json` | 1 | `routing_profiles` |
| `routing/policies/` (`account-switch`, `availability`, `review-grade`) | 3 | `routing_policy` |
| `memory/domains/`, `memory/shared/`, `memory/agents/` | 618 | `memory_dir` |
| `docs/live-checks/` | 79 | `live_checks_dir` |

884 files, and `docs/legal/`'s 3 with them in step B. `memory/README.md` and `memory/RUBRIC.md` stay: they say how a corpus
works, not what this one knows.

### Readers outside the seam

What reads a §1 path without asking `roots` for the operator's tree. These come from the
tree at 6fa97620, by text search and by reading each hit. A path that is only named in a
comment or a message is not counted here.

- **Readers of git objects** read main's copy through `git show <rev>:<path>`,
  `git cat-file` or `git archive`, so that a branch cannot vouch for itself. A symlink
  shim does not serve them: `git show` of a path under a linked directory fails, `git show`
  of a linked file prints the link's text, and `git archive` stores the link and not its
  target. The readers are:
  - CI's authority step, `.github/workflows/ci.yml` (`git archive origin/main tools/fabric policies`);
  - CI's signing step, the same file (`git archive origin/main … policies identities/keys identities/roles projects/registry.json`);
  - `tools/fabric/secretstore/trust.py` `_main_show` (`identities/keys/`);
  - `tools/fabric/guards/agent_fabric_dir_authority.py`, including `is_fabric_itself`, and
    `charter_authority.py` (`<base>:policies/authority.json`);
  - `tools/fabric/guards/contributors.py` (`HEAD:policies/authority.json`).
- **Seam callers that hand `roots` the engine's tree.** `operator_root()` returns its
  `engine=` argument when no operator is exported. At 6fa97620 that is 118 call lines in
  41 modules, `lint.py` and `lint_rules/docs.py` the most
  (`git grep -nE 'roots\.[a-z_]+\([^)]*engine=' -- 'tools/**/*.py' 'runtime/**/*.py' 'bin/*'`).
  `assembler/report.py` and `assembler/anchorkeep.py` pass `root=layout.FABRIC_ROOT`, the
  engine root, for `memory_dir`. `assembler/links.py` and `memory_flagrun.py` pass a
  `fabric_root` their callers fill in with the same engine root.
- **Shell readers of the working tree:**
  - `runtime/provisioning/moveto/completion.bash` and `tools/fabric/control/completion.bash`
    join `$AGENT_FABRIC_ROOT/runtime/hosts/registry.json` by hand;
  - `runtime/provisioning/platform/qubes/ssh-operator.sh` does the same, unless
    `AGENT_FABRIC_HOSTS_REGISTRY` is set.

### What `roots.py`'s list names that does not move

- **`policies/*.json` is not all instance.** Nine of the fifteen are the engine's own
  exception lists, naming engine modules a checker admits: `bash-allowlist`,
  `command-names`, `context-reads`, `evidence-caps`, `mechanisms`, `process-spawns`,
  `state-writers`, `transport-calls`, `work-writes`. They change with the code they judge,
  so they stay with it. Step A moves them out of `policies/` beside their checkers, as
  `tools/fabric/roots_bypass.json` already is. That leaves `policies/*.json` meaning
  instance data, which is what rule 2 says. `bash-allowlist.json` was classed instance in
  the inventory. It lists tracked engine bash files, so it is engine.
- **`docs/adr/` is classified, record by record** (the owner, 2026-11-11, Q1). A purely
  organisational record moves to the operator's `docs/adr/` and keeps its number. Rule 4
  forbids a renumbering, not a move. An engine record stays. A mixed record stays too, and its organisation's rules
  leave it either by amendment or, where it serves, by splitting the record (the owner, the
  same day): the engine's part keeps the number, and the organisation's part becomes a new
  operator record that cites it.
  The engine's `index.json` keeps every moved number as reserved ("moved to the operator"),
  so no new record reuses one, and the public engine names no private content.
  `fabric-adr lookup` reads both trees: `adr_dir()` for the operator's records, and an
  engine lookup for the engine's. The classification is its own pull request, before step B
  (`adr-classification.md`): each record carries `**Class:**`, and step B's commit adds every
  number it moves to the engine's `docs/adr/reserved.json`.

### Instance data outside this move, each with its own later step

These paths are not in `roots.py` because no engine reader resolves them through an
operator tree. Each one needs a design before it moves:

- `.agent-fabric/` (961 files): this repository's own remits, taxonomy and project
  memory. The session-start hook reads them from the working copy, so they live wherever
  the engine's working copy is. They leave when the engine is published with a fresh
  history (ADR-045 §7, last stage), or earlier only once the resolver can serve a project's
  remit from the operator's tree.
- `docs/legal/`: the company's legal opinions. No reader exists. The files move by
  `git mv` in step B with the rest; they are listed here because `roots` does not name them.
- The mixed files (`identities/prompt/team.md`, `policies/AUTHORITY.md`,
  `code-as-memory.md`, `AGENTS.md`, `CLAUDE.md`, `README.md`, the role library): each is
  split by amendment (`inventory.md`), not moved.

## 2. Preconditions (each its own job, before step B)

1. **The stripped suite is clean.** Rule 3 requires `tests/stripped_skip.txt` to be empty,
   because step B is where a live-tree read stops finding its file. Done: #568 fixed the
   four files that still read the live instance tree (`test_gateway_plan.py`,
   `test_repo_settings_cli.py`, `test_session_start.py`, `test_subagent_ledger.py`;
   python-dev-03's j62 to j64), and the list names none since.
2. **Every admitted bypass is judged against the move.** `tools/fabric/roots_bypass.json`
   admits 16 modules. Read at 6fa97620, each one finds a tree, a variable or its own
   policy file, and none joins a §1 path. A bypass admitted later is judged the same way
   before step B. The hooks (`runtime/claude-code/`) and `runtime/identity.py` lie outside
   every contributor's entry, so their fix is fabric-coordinator's.
3. **The second checkout is provisioned** (ADR-045 §6). Bootstrap, the upgrade, the
   launcher's pull, the control agent's unit, moveto and new-agent learn
   `<home>/projects/blueteam-fabric` beside the engine, and the operator pins the engine's
   version in `engine-ref` (ADR-045 §5 rule 8). Needed before step D, not step B.
4. **The operator repository is a managed project.** It needs an entry in
   `projects/registry.json` (client `blueteam`), a `.agent-fabric/taxonomy.json`, a
   `policies/signing.json` row and an arming policy in `BlueTeam-OU/agent-fabric-settings`.
   Needed before step C. Registered 2026-11-12 (j766): the entry, its integration and its
   visibility. The signing row waits for the signing rollout, which lists agent-fabric first
   once the fleet readiness check passes (the owner, 2026-10-13); until then no repository is
   listed. The taxonomy and the remits are the operator's own first commit.
5. **The git-object readers name the operator's path.** Each reader in that list asks
   `roots` for the relative path of what it reads (for example `operator/policies/authority.json`
   once step B lands), and CI's authority-and-signing step archives it. A shim cannot do this
   (§1). That step asks main's `roots`, the copy inside the `tools/fabric` they archive from
   `origin/main`, for the paths and for the operator prefix that `AGENT_FABRIC_OPERATOR`
   names under `$base`. The branch's `roots` would name `operator/` in step B's own pull
   request, before main has it. Needed before step B. `policies/forge-keys/` was left open
   after the readers moved: `ban_unsigned_commits.py` and the signing lint read it beside
   `signing.json`, through the operator's tree. The owner chose on 2026-11-22 that the keys
   move with `signing.json` (ADR-045 A 2026-11-22): §1 lists the folder, `roots` names it, and
   CI's signing check archives `<main's prefix>policies/forge-keys` beside what `git_path`
   names, since main's `roots` does not know the folder until step B is on main.
6. **The authority guards read the operator's `main`, or refuse.** After step D, agent-fabric
   has no `policies/authority.json`. `is_fabric_itself` would then answer False, and the
   authority check would narrow to `.agent-fabric/**` without a word, letting every other
   commit pass unchecked. The guards and the signing check, in one CI step, must read the operator's `main`
   through the deploy key (§5, Q2), and a guard that cannot read it must refuse, not
   narrow. Needed before step D. Done for the guards (ADR-045 rule 7, A 2026-11-27):
   both guards read `contributors.fabric_authority`. It knows the engine by
   `tools/fabric/roots.py` at the base. Past step D it reads
   `AGENT_FABRIC_OPERATOR_GIT` at `AGENT_FABRIC_OPERATOR_REF`, or else the account's clone,
   and refuses with exit 4 when it cannot; every other refusal is exit 2. CI's authority
   step checks out the operator's `main` alone at depth 1, names it to the two guards and the signing check only,
   archives only the paths main has, and deletes the checkout when that step ends; the step's
   job (`authority`) is the only one that references the key, and it runs none of the branch's
   code (ADR-045 rule 7, A 2026-12-25). The suites' own run of the guards has no operator; CI marks it with
   `AGENT_FABRIC_AUTHORITY_GATED_ELSEWHERE=1`, so there a guard's exit 4 is NOT ENFORCED
   and any other status still fails; anywhere else exit 4 fails too. The signing check
   (the key-trust hazard, §4) runs in that same step and, past step D, reads the same
   checkout at its own root (j1119). With no operator named and none on disk it answers
   exit 4 as the guards do, set aside alike where the gate is elsewhere (j1432); with an
   operator named, a missing `policies/signing.json` refuses, exit 1 (j1431). The owner adds the key
   as `OPERATOR_DEPLOY_KEY`, an Actions secret and a Dependabot secret both.

7. **The shell readers prefer the engine's `operator/` while it exists.** Step A's three
   shell readers (both completions and `ssh-operator.sh`) take the operator clone as soon as
   it holds `runtime/hosts/registry.json`, before the engine's `operator/`. Until step D the
   Python seam answers `<engine>/operator`, so once step C gives the clone that file, the
   shell readers would read a copy that agent-fabric no longer writes, while `roots` reads
   the live one. They must ask for `<engine>/operator/runtime/hosts/registry.json` first
   when it exists, then the clone, as `roots` will after step D. Found by the step C dry
   run (2026-12-05). Needed before step C lands.
8. **A project INDEX's control-plane links follow the operator.** `layout.link_rel` writes
   a file of the operator's tree at its old place in the engine, behind the sibling prefix
   (`../agent-fabric/identities/roles/<role>/charter.md`), so every project's `INDEX.md`
   reaches it through step B's shims. On disk the link resolves. A reader of git objects
   (GitHub, `review_show`, `git cat-file`) sees the shim as a symlink blob and the link as
   dead: gzapi.ge#39's review read it so at 265b0dc (R3, j171). Spelling the link
   `../agent-fabric/operator/...` now would only move the break to step D, which removes
   `operator/` and the shims both. At step D, `link_rel` links a file of the operator's tree
   through the operator clone beside it (`../blueteam-fabric/identities/...`), the engine's
   own files keep `FABRIC_LINK_PREFIX`, every reader of an index link follows it
   (`fabric_path`, the lint's two callers of `link_rel`, the lint's `_operator_link` and
   `layout.resolve_link`, which know only `../agent-fabric/`, `memory_index.py`'s slice ids),
   and the first drain after step E
   re-renders every project's index (drains are held from step C until then, §4). Needed
   before step D.

## 3. The steps

Each step is one pull request on agent-fabric unless it says otherwise. Each is read back on
one account before the fleet takes it (`fabric-ctl <login> upgrade fabric`, then
`fabric-status` and a launch).

**Step A: separate what stays from what moves, inside the engine.** `git mv` the nine
exception lists to `tools/fabric/<checker>.json` (for example `policies/mechanisms.json` →
`tools/fabric/mechanisms.json`), with their readers and the lint's tables. `roots` gains an
engine ADR lookup beside `adr_dir()`, and the DIGEST readers read both. The four
memory readers that are handed the engine root ask for the operator's tree instead. The
three shell readers (both completions and `ssh-operator.sh`) resolve the hosts registry as
`roots` will: `AGENT_FABRIC_HOSTS_REGISTRY`, then `AGENT_FABRIC_OPERATOR`, then the
engine's `operator/` while it holds the file (precondition 7, from step B until step D), then the
operator clone `<home>/projects/blueteam-fabric` when it exists, then the engine root. A
registry that resolves to no file is said, not completed silently. So the shell readers
are fixed here and never depend on a shim. `roots.py`'s docstring list
is corrected to this plan (it lacks `identities/personas/`, `routing/policies/` and
`projects/clients.json`). No file leaves the repository, and behaviour does not change.

**Step B: the move, inside one repository.** Every path in §1's list is moved with
`git mv` into `operator/<same path>`. `operator_root()`'s fallback changes in both of its
forms: with no operator exported, it is `<engine>/operator`, whether the engine tree came
from the environment or from an `engine=` argument. A shim is left at each old top-level
path, as a relative symlink (`identities/roles` → `../operator/identities/roles`). It
serves readers of the working tree only: people, the skills' prose, other checkouts and
anything the text search missed. No reader in §1's list depends on a shim. The git-object readers were moved in precondition 5. With `AGENT_FABRIC_OPERATOR` set, the suite reads the fixtures it
always read. Unset, it reads `operator/`. Both pass, or step B is not done. Reverting the
step is one commit. This is the change of one root that ADR-045 §4 asks to be read back
before anything crosses a repository boundary.

```sh
mkdir -p operator/identities operator/projects operator/runtime/hosts operator/policies operator/routing operator/memory operator/docs/adr/history
git mv identities/roles identities/personas identities/keys identities/agents identities/recovery.asc operator/identities/
git mv projects/registry.json projects/clients.json operator/projects/   # then each projects/<id>/ but schemas/
git mv runtime/hosts/registry.json operator/runtime/hosts/
git mv policies/{arming,authority,auto-mode,host-load,hygiene,signing}.json policies/forge-keys operator/policies/
git mv routing/profiles.json routing/policies operator/routing/
git mv memory/domains memory/shared memory/agents operator/memory/
git mv docs/live-checks docs/legal operator/docs/
# --root . is the engine's own tree: unnamed, list reads the operator's, which an exported
# AGENT_FABRIC_OPERATOR or the mkdir above makes empty, and an empty answer would move nothing.
moved=$(python3 tools/fabric/adr.py --root . list --class organisational) || exit 1
[ -n "$moved" ] || { echo "no organisational records listed: step B would move none" >&2; exit 1; }
for r in $moved; do   # ADR-059, ADR-069 to ADR-071 (adr-classification.md)
  git mv docs/adr/"$r"-*.md operator/docs/adr/
  if [ -e docs/adr/history/"$r"-amendments.md ]; then git mv docs/adr/history/"$r"-amendments.md operator/docs/adr/history/; fi
done
```

**Step C: the operator repository takes its history.** In a fresh clone of agent-fabric's
`main`, `git filter-repo` keeps each §1 path (the old path and its `operator/` path), drops
the shims (the symlink entries at the old paths, which exist from step B on), and renames
`operator/` to the root. Without that drop, step B's commit would hold `identities/roles`
both as a link and as a directory. A bare `policies/`, `projects/`, `memory/` or
`docs/adr/` is never kept: the engine's exception lists, `projects/schemas/`, the corpus's
`README.md` and `RUBRIC.md` and the engine's records stay out. Each file keeps its history,
and agent-fabric is not touched.

`BlueTeam-OU/blueteam-fabric` is no longer empty: since 2026-11-18 its `main` holds
`legal/` and since 2026-12-04 its own `.agent-fabric/` (PR #1 there). So the filtered
history is not pushed as `main`. It is merged into a branch off that `main` with
`--allow-unrelated-histories`, and lands as one pull request there, on the owner's word,
since every filtered commit counts as work. Nothing is force-pushed. Neither tree names a
path of the other (read back below), so the merge has no conflict.

The run is deterministic: the same callback on the same source commit gives the same tip,
and a commit's sha depends only on its ancestors. A run at a later `main` therefore extends
the same history. Step C can land before step D, and step D re-runs it at a `main`
commit S, the source its `imported` entry names (below), and merges only what is new.
From S until step D's `git rm -r operator/`, operator data are frozen fleet-wide: no
commit on agent-fabric touches `operator/` but step D's own signing entry, and no
commit on blueteam-fabric touches a §1 path but step D's import pull request. Run on a
`main` that already holds the removal, the callback imports the removal too, a delete
of the whole operator tree; the tree check below fails there, since
the source has no `operator/` left (j1318). Step D proves that the operator's
`main` holds exactly `origin/main:operator`, or it does not land. Between the two, the
operator's data are still written only in agent-fabric's `operator/`; a change to a §1 path
on blueteam-fabric before step D is refused in review, except the signing entry step D's
import pull request carries by hand.

The filtered commits carry no signatures: `git filter-repo` rewrites
every commit and drops its signature, and the pre-push hook refuses an
unsigned commit in every project. They are not re-signed, and the push
does not skip the hook. They land as an imported history (ADR-057 §5
rule 10, the owner's choice of 2026-12-06): `policies/signing.json`
`imported` names, for `BlueTeam-OU/blueteam-fabric`, the filtered tip
and the agent-fabric commit it was filtered from. The checker leaves out
what that tip reaches, and the merge that brings it in is signed and
judged as any other. That entry lands in agent-fabric before step C's
pull request is pushed. Step D adds its own tip beside it, after its
re-run and before its merge is pushed. That entry is itself a change to
`operator/policies/signing.json` after the commit the re-run was filtered
from, so the filtered tip cannot hold it: it is the one §1 change step D
carries by hand. The pull request that merges the tip into
blueteam-fabric adds the same entry to its `policies/signing.json` as an
ordinary signed commit, and step D's check that the operator's `main`
holds exactly `origin/main:operator` then holds with the entry on both
sides.

```sh
git clone --no-local --no-tags --single-branch --branch main <agent-fabric> scratch && cd scratch
git remote remove origin
git filter-repo --force --commit-callback "$(cat step-c-callback.py)"
git rev-parse HEAD^{tree}        # must equal: git -C <agent-fabric> rev-parse <source sha>:operator
```

with `step-c-callback.py` (the body filter-repo runs for each commit):

```python
import re
KEEP = re.compile(rb'^(?:'
    rb'identities/(?:roles|personas|keys|agents)/|identities/recovery\.asc$'
    rb'|projects/(?!schemas/)[^/]+/|projects/(?:registry|clients)\.json$'
    rb'|runtime/hosts/registry\.json$'
    rb'|policies/(?:arming|authority|auto-mode|host-load|hygiene|signing)\.json$|policies/forge-keys/'
    rb'|routing/profiles\.json$|routing/policies/'
    rb'|memory/(?:domains|shared|agents)/'
    rb'|docs/(?:live-checks|legal)/'
    rb'|docs/adr/ADR-0(?:59|69|70|71)-[^/]*$|docs/adr/history/ADR-0(?:59|69|70|71)-amendments\.md$'
    rb')')
kept = []
for c in commit.file_changes:
    if c.type == b'D' and c.filename is None:
        continue
    name = c.filename
    if name.startswith(b'operator/'):
        c.filename = name[len(b'operator/'):]
    elif KEEP.match(name):
        if c.mode == b'120000':
            continue  # a step-B shim at the old path
    else:
        continue
    kept.append(c)
# a path deleted at its old place and added from operator/ in one commit: the delete must not win
adds = {c.filename for c in kept if c.type == b'M'}
commit.file_changes = [c for c in kept if not (c.type == b'D' and c.filename in adds)]
```

The ADR numbers are `adr.py list --class organisational` at the source commit; a record
classified organisational later is added to the pattern before the run. The dry run of
2026-12-05 (`operator/docs/live-checks/2026-12-05-step-c-filter-dry-run.md`) read this back
at 3876ffb45.

**Step D: the engine lets go.** `git rm -r operator/` and the shims. `operator_root()`
falls back to the account's operator clone, `<home>/projects/blueteam-fabric`, beside
`account_clone`. `home` is the home directory of the login the process runs as, as
`checkout_root` already takes it. It is never read from the session's environment. Rule 1's transition ends here as
the record says: `engine_root()` stops honouring `AGENT_FABRIC_ROOT`. The owner chose a pull
request of its own right after step D (2026-12-10; ADR-045 A 2026-12-31, j1429). Engine CI reads its
instance data from the operator's `main` (§4). The checks that read operator data (the corpus lint's operator rules, `routing.py check`'s review grade, the
live-data tests) run from then on in blueteam-fabric's CI against `engine-ref`, agent-fabric's CI probes (`ci.yml`, `stripped-nightly.yml`), finding no
operator tree on `origin/main` or the head under test, set `AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1`, as does `tests/stripped_run.py`'s `ci_env` for every file it runs, so each says it was skipped
(ADR-045 rule 9).

**Step E: distribution.** One account first: pull both checkouts, relaunch, run
`fabric-status`, `fabric-adr lookup`, a dispatch and a commit (signing reads the moved
keys). Then `fabric-ctl all upgrade fabric`. An account that has not pulled the operator
repository still resolves its operator to a missing tree, and that is reported, never
silently replaced by the engine's tree (`roots`: "a missing root is a path that does not
exist").

## 4. Hazards

- **The key-trust anchor moves** (ADR-045 §6). CI's signing check judges a branch by
  main's keys, holders and registry (`git archive origin/main … identities/keys …`), so
  that a branch cannot admit its own key. After step D those are the operator's `main`.
  Engine CI reads the operator's `main` through a read-only deploy key on
  `blueteam-fabric`, held as an agent-fabric CI secret (§5, Q2). Until that key exists, step D
  cannot pass.
- **A path a reader joins by hand is found only when it breaks.** The bypass lint sees
  Python only. Bash, the systemd units, CI and the skills' prose are found by text search,
  and a git-object reader looks like a plain string. Step B's shims cover what a search
  missed in the working tree only. A git-object reader the search missed fails at step B,
  and loudly.
- **The authority guard can narrow without a word** (precondition 6). Of everything that
  breaks, this is the one that would pass rather than fail.
- **An operator-data check could pass on nothing after step D.** It is set aside only where the run is marked
  `AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1` and no operator tree is found, with a line naming it, and runs in
  blueteam-fabric's CI instead (ADR-045 rule 9); unmarked, a missing operator still fails.
- **Two copies between steps C and D.** After step C the operator's `main` holds a copy of
  data agent-fabric still writes. A reader that takes the clone first reads it stale
  (precondition 7), and a §1 change made there would conflict with step D's re-run. Until
  step D, the copy is read by no reader and written by no one.
- **Memory drains write into `memory/`.** A drain that runs between steps B and D writes
  through the shim. One that runs after step D must target the operator clone: with no
  `operator/` in the engine the assembler takes the login's own clone
  (`~/projects/blueteam-fabric`) by default, and `assemble.py --operator DIR` names another
  tree on purpose (#879); an exported `AGENT_FABRIC_OPERATOR` naming any other tree is still
  refused before a write. No two-repository drain has run yet: the first one after step D
  reads back that the engine stayed unwritten. Drains are held from step C until step E is
  read back.

## 5. The owner's answers (2026-11-11)

- **Q1, the records:** classify them and move the organisational ones; a mixed record may
  be split (§1). That is not the
  plan's first proposal, which was to keep every record in the engine.
- **Q2, CI's signing check:** a read-only deploy key on `blueteam-fabric`, held as an
  agent-fabric CI secret. The check stays where the commits are.
