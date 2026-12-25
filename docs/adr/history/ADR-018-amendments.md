# ADR-018 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-28 — The charter tripwire runs on every branch

§6 recorded a known gap: `check_charter_authority.sh` was tested but
no CI step ran it, so its one property the repository-wide fence lacks —
reading `policies/authority.json` from the base of the diff, so that a
branch cannot appoint itself — was not in force, and
`policies/AUTHORITY.md` named it as the enforcement for charters,
briefs and the catalogue. §6 left the choice open between wiring it
into `tests/run.sh` and retiring it. An audit of the coordinator's
queue on 2026-09-28 found it still open; it is wired, beside the
`.agent-fabric/` tripwire, with the same base.

### Amendment 2026-09-30 — Doppler is retired: the stores replace it

Doppler is removed (ADR-038, agent-fabric #69): the reference names credentials and the stores as this role's, not the Doppler project.

### Amendment 2026-10-01 — A contributor role commits its entry's paths

The owner asked for a Python developer to share the port of the
fabric's bash (ADR-040) and its new tooling, and chose, of the two
options put to them, to let that role commit agent-fabric's code rather
than only send patches. The fence admitted no role but the coordinator
outside a locale: a second role could not make one commit, and
`policies/AUTHORITY.md`'s "open a pull request" was a step no other role
could take. The carve-out names the role and its paths in
`policies/authority.json`, read from the base in CI as the owner role
already was; definitions stay out of every entry, and every contributed
commit reaches main inside the coordinator's pull request, under its blind
review.

### Amendment 2026-10-01 — The fence's own code stays out; a guarded commit declares its binding

The blind review of the carve-out reproduced a contributor committing
its own charter: the hook read the entry from the working tree, where
an unstaged edit widened it, and `commit-msg` kept a typed owner
trailer, which CI then accepted. It also found the first entry
admitting the code that enforces the fence — `git.py`, which the CI
guard imports, the reviewer's agent file, the harness hooks and their
installers — and a lint that only caught rules broader than its sample
files. The hooks now read the entry as HEAD has it, a guarded commit
declaring a role other than its binding is refused, what a role is and
what enforces the fence is never in an entry, and lint compares rules
by prefix.

### Amendment 2026-10-01 — CI judges a branch with main's guards

The re-review of the carve-out found that a contributor's entry, which
admits `tools/` and `tests/`, could reach the guard that judges it in
CI: a module beside the guards named after a standard-library module
they import is imported in its place, and a helper the suite runner
sources runs before the check. The first was run and confirmed
(`docs/live-checks/2026-10-01-guard-shadowing.md`). Python resolves an
import by name, so no exclusion closes the class; CI now runs main's
copy of the guards, isolated, before any of the branch's code.

### Amendment 2026-10-04 — A merge is judged on its own change

Rule 3 exempted a merge whose guarded tree equalled one parent's, and
rule 4 had CI skip merges. Two consequences, both reported: a branch
carrying a coordinator-supplied `fabric-ref` could not fold a main that
a drain had moved, since the merged `.agent-fabric/` equalled neither
parent (devex-tooling, gzapp #1028); and a hand edit carried in a merge,
a conflict resolution or a commit made past the hook, passed CI unseen.
Both now compare a merge with the clean three-way merge of its parents
(`git merge-tree --write-tree`), with renames off, so a move out of a
guarded path shows its source; without a clean merge, the merge is
judged against every parent. The blind review of agent-fabric #96 found
the rename case and the `-s ours` fallback; both are closed in the same
pull request.

### Amendment 2026-10-07 — A contributor that merges its own pull request

§5 rule 8 extended. The owner: "we should authorize python-dev to
directly merge their work", approved on these terms: a per-role flag,
python-dev only; its own blind review and gate; arming by the team's
count rule; paths outside its entry supplied by the coordinator onto
its branch; distribution kept by the coordinator, whose key signs it.
The fold through the coordinator cost a round trip per delivery, and
the CI fence already judged contributor commits against the base's
entry, so the merge needs no coordinator in the loop. What CI could not
yet refuse — a pull request opened by a contributor that does not
merge, or from a supply branch — it now does.

### Amendment 2026-10-08 — A role that merges its own work may fold another contributor's supply

python-dev-02's #116 folded devex-tooling's InterWeave configs, as the coordinator had routed them, and CI refused it: only a PR with an owner-role commit could carry a non-merging contributor's supply. A role whose entry merges already opens, reviews and merges its own pull request; it may now fold another contributor's supply as the coordinator does, being the one that merges. Each commit is still held to its own entry by the path check. The guard (tools/fabric/guards/contributors.py pull_request_problem) and its tests change with this rule.

### Amendment 2026-10-18 — The shared prompt pieces' renderings are language-culture's

ADR-060's stage 3 moved the header, team, memory and brief-missing renderings out of `identities/roles/language-culture/locale/<suffix>/` into `identities/prompt/locale/<suffix>/`, so that a holder of any role in that language reads them (abdf5db8). The carve-out matched only the first directory, so the holder that writes those renderings could no longer commit them. The pattern the pre-commit hook and the CI check share (`policies/githooks/locale-carve-out.sh`, `tools/fabric/guards/agent_fabric_dir_authority.py`) now takes either, and counts a prompt-locale path as `language-culture`'s; two suffixes, or another role's locale beside it, are refused as before.

### Amendment 2026-11-07 — A supply tier between a contributor's paths and the fence

§5 rule 8 extended. The owner, asked on 2026-11-07 to review the
never-list ("likely a bit too strict"), chose a supply tier over keeping
it and over letting contributors merge those paths themselves. The list
fenced 133 files, 28k of the fabric's 261k code lines, and delegating into
it meant hand-applied patches (j319, j334).

The list is now two. Hard (`CONTRIBUTOR_NEVER`): the definitions, and
whatever judges a contributor's own commit or its review — the guards and
`git.py`, lint and what it loads by path, the suite runners, the
authority suites, the review brief and its tooling, the role and routing
code and the binding (`identity.py`, which the commit hooks run;
`role.py`, `bin/fabric-role`; `routing.py`, which the runner and the
dispatch guard run; `fabric_settings.py`, which lint loads), the managed
settings' installer, every hook the managed settings run, `hook_jq.py`
and `session-seal.py`, which guards load, the carrier's fence and
GitHub's host keys. Supply (`CONTRIBUTOR_SUPPLY`): the prompt renderer,
bootstrap and what it installs, the workspace trust writer, the Python
pin, the episodic history, relay and reflection code, and the workspace
hooks that refuse nothing a commit or review depends on, named file by
file so a new hook is hard until listed. The test for moving a path is
whether a guard, lint or runner loads or runs it; four files the first
draft put in supply went back to hard on it before anything landed.

A supply path is admitted by an entry's `supplies` whatever its `paths`,
`excluding` and `merges` say, so an entry keeps it excluded from `paths`
and names it again; the keyboard admits it only on
`<host>/<login>/for/<holder>/<what>` with the caller a holder of the owner
role, and CI refuses a pull request carrying such a commit unless a commit
in it declares the owner role. `merges` never reaches supply, and a
merging role folds none (the 2026-10-08 carve-out stops short of it).
python-dev's entry supplies the whole tier, devex-tooling's the
workspace hooks. The guard (`tools/fabric/guards/contributors.py`,
`agent_fabric_dir_authority.py`), lint (`tools/fabric/lint.py`) and their
suites (`tests/test_contributors.py`, `tests/test_lint.py`) change with
this rule.

### Amendment 2026-12-05 — A contributor commit from before a move is read through the base's link

ADR-045 step B moved the operator's data into `operator/` and left a
symlink at each old path (`docs/legal -> ../operator/docs/legal`). The
contributor entries were rewritten to name the new place
(`operator/docs/legal/`), and CI matches a commit's touched paths as
text, so every contributor commit made before the move — six `for/`
branches from four holders on 2026-12-05, the legal drafts among them —
was refused when folded, though the merge applied its content to the
moved path cleanly (j775, j1287).

CI now reads each touched path through the base's symlinks before
asking the entry: a path at or under a link the base holds is judged at
the link's target, when the commit was made where that path was no
link — none of its parents holds the link, and its own tree has nothing
at the target. A commit that replaces the link (a parent holds it), or
a contributor's commit that writes into the directory the owner put in
its place (the target is still in its tree), is judged as written and
refused as before. Only the base's links are read, so a branch that
adds a link moves nothing, and a link whose target is absolute or
leaves the repository is never read through. The commit hooks are
unchanged: git stages nothing under a symlink, so a commit made today
names the new place.

The guard is `tools/fabric/guards/agent_fabric_dir_authority.py`
(`base_links`, `through_base_links`), its suite
`tests/test_agent_fabric_dir_authority.py`. CI runs main's copy of the
guard, so the change lands before any pre-move branch is folded.

### Amendment 2026-12-25 — What would be imported in place of an excluded module is excluded

The blind review of #941 (§2 item 1) found that the fence names files
and Python imports modules. Within one directory Python's path finder
takes a package `<stem>/__init__.*` first, then an extension module
(`<stem>.cpython-*.so`, `<stem>.abi3.so`, `<stem>.so`), then
`<stem>.py`. So `tools/fabric/cli/checks/__init__.py` stands in for the
fenced `tools/fabric/cli/checks.py`, and `tools/fabric/agent_text/__init__.py`
for `tools/fabric/agent_text.py`, though neither path is in any rule.
Lint, the guards and the hooks put `tools/fabric/` (and the other
directories below) at the front of `sys.path`, so a module named for
the standard library there, `tools/fabric/ast.py`, is imported in place
of the standard library's. A contributor whose entry covers `tools/`
could replace what lint and the commit hooks run without staging a
fenced path. The review reproduced both on Python 3.14.

`tools/fabric/guards/contributors.py` now reads an exclusion of
`D/<stem>.py` as also excluding anything under `D/<stem>/` and
`D/<stem>` with an extension-module suffix, and refuses to every entry a
module named for the standard library (`sys.stdlib_module_names`) at a
directory the fence's code puts on `sys.path` (`IMPORT_ROOTS`, read from
every `sys.path` insert in fenced code and every fenced script's own
directory): the repository root (CI's `python3 -` in
`pr-counts.yml`), `bin/`, `runtime/`, `runtime/claude-code/`,
`runtime/claude-code/hooks/`, `runtime/claude-code/managed/`, `tests/`,
`tools/`, `tools/fabric/`, `tools/fabric/github/` and
`tools/fabric/guards/`. The module is `<name>.py`, `<name>.pyc`, an
extension module, or a package `<name>/__init__.*`; a directory without
`__init__` is a namespace portion, which loses to the standard
library, so `operator/` at the root stays admitted. A module in a
package below them (`tools/fabric/control/queue.py`) is imported by its
package name and stays admitted. The extension suffixes are every
`.<tag>.so`, not only the running interpreter's: CI judges on one
Python and the hooks import on each host's pin. Not every `<stem>.*`
is excluded: `roots_bypass.json` and `run.sh` are legitimate siblings
of fenced modules.

The standard library's names are, for the same reason, not only the
judging interpreter's: the judge (CI's runner Python, a host's hook)
and the importer (CI's legs run 3.12 to 3.15) differ, and a name only
the importer has (`annotationlib` from 3.14, `_compression` until
3.13) would pass the judge and be imported in the library's place.
`tools/fabric/guards/stdlib_names.py` holds the union of every
measured interpreter's `sys.stdlib_module_names`, generated; the guard
takes it with the running interpreter's, refuses when it cannot read
it, and the suite fails when a Python's names are not all in it
(review F2; the union, not the pin's names alone, review F6).

Bytecode is refused to every entry, anywhere in the tree: a path
ending `.pyc`. What Python 3 never loads, a `.pyo` or a file in
`__pycache__/` that is no `.pyc`, stays the entry's (review F8). The source loader
reads `__pycache__/<stem>.cpython-<tag>.pyc` in place of `<stem>.py`,
and an unchecked-hash cache file (PEP 552) is never compared with its
source, so one committed with `git add -f` beside a fenced module runs
in its place. No one commits bytecode as source, so the rule names no
directory. The blind review of this amendment's branch found it (F1);
its first text said the source outranked a `.pyc`, which holds only
for a `.pyc` beside the `.py`, not one in `__pycache__/`.

Lint gives the same three findings on the tree, the shadows for every
`.py` rule in `CONTRIBUTOR_NEVER`, whoever committed the path. It decides from the
path listing alone, and the rule runs in agent-fabric's own CI.

What was considered and not done: running lint with `-P` or `-I`, as
the review suggested. `-P` drops only the script directory, and
`lint.py` puts its own directory first on `sys.path` itself, so the
flag changes nothing. `-I` would also drop user site. The verdict that
counts is the guard in CI's authority step, which is main's copy run
with `python3 -I` against the branch's paths. There, the importing tree
is not the judged tree.

The keyboard hook is no fence against this class. It imports the
branch's working tree before it judges, so a planted shadow runs inside
the contributor's own `pre-commit`: a broken one crashed it at
`commit_hooks.py`'s `from fabric_cli import checks`. The hook still
catches the accident. CI's authority step is what stops the intent.

Left open, the same class: a same-named module at a root that fenced
code puts ahead of a sibling's own directory (`guards/branch_size.py`
puts `tools/fabric/` and `runtime/` first, then imports `common`), and a
third-party name at a root (`jsonschema.py`). Closing either needs each
root's import order. That is a design of its own, not an exclusion.
