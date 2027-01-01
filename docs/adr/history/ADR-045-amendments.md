# ADR-045 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-08 — The engine root honours AGENT_FABRIC_ROOT until stage 4

Rule 1 said `engine_root()` is the code's own location. The seam's first
implementation (python-dev-03, #119) kept honouring `AGENT_FABRIC_ROOT`
when it is set: every wrapper and test fixture sets it, and in production
it names the code's own location anyway, so dropping it would have
rewritten every fixture for no change in behaviour. It is accepted as a
transition until stage 4, when the operator's data moves out and the
variable stops meaning both trees. Meanwhile a fixture that stands in
for instance data sets `AGENT_FABRIC_OPERATOR`, so the double meaning the
record ends is not extended.

### Amendment 2026-11-11 — The operator repository is named, and the move has a plan

The owner created the operator repository on 2026-11-10 as
`BlueTeam-OU/blueteam-fabric`, private and empty. `docs/split/inventory.md`
had named it `gzapi-org/blueteam-fabric` and is corrected. It is not one of
the settings repositories (`BlueTeam-OU/agent-fabric-settings`, and the
one gzapi-org has): each of those holds one organisation's arming policy
for `fabric-pr arm`, stays its own repository and takes nothing from this
move.

The extraction's order is written in `docs/split/move-plan.md`. The list
comes from `tools/fabric/roots.py`. The files move inside this repository
first, behind a changed fallback, with the git-object readers moved
before them and symlink shims for readers of the working tree only. Only
then do they cross into the operator repository. The owner chose on 2026-11-11 to classify
`docs/adr/` record by record. An organisational record moves with its
number, and the engine keeps that number reserved. Rule 4 forbids
renumbering, not moving. A mixed record may also be split: the
engine's part keeps the number, and the organisation's part becomes an
operator record that cites it. Engine CI reads the operator's main for the
signing check through a read-only deploy key (the owner, the same day).

The Scope line, rule 1 and §8 named a `runtime/control/roots.mjs`. It
was deleted with the Node control plane on 2026-10-10 (a20b4159), and
those mentions are struck.

### Amendment 2026-11-11 — Rule 2's list matches the tree

Rule 2's list did not match the tree it describes. The review of #557
found the gap, and `tools/fabric/roots.py` is the source of the
corrected list. `identities/personas/` and the clients registry are
instance data, and `roots` already resolved both under the operator's
tree. `routing/policies/` (account switching, availability, the review
grade) is instance data too: it records how this fleet chooses, and
`roots.routing_policy` resolves it there. The inventory had classed it
with the routing defaults. Nine of the fifteen `policies/*.json` files
are the guards' exception lists: each one names engine modules that a
checker admits, and it changes with that code. Rule 2 therefore keeps
them with the guards in the engine, and `docs/split/move-plan.md` step A
moves them out of `policies/`.

### Amendment 2026-11-22 — Step B: the operator falls back to operator/, and the forge keys move with signing.json

Step B of `docs/split/move-plan.md` moves the instance data into
`operator/` inside this repository. Rule 1 said the operator root falls
back to the engine root when `AGENT_FABRIC_OPERATOR` is unset; from step B
it falls back to `operator/` under the engine root, whether the engine
tree came from the environment or from an `engine=` argument, and step D
replaces that with the account's operator clone. python-dev-02's j175
changed `roots.operator_root()` and `operator_prefix()` to match.

The plan's precondition 5 left one question open: `policies/forge-keys/`
was not on the move list, yet `ban_unsigned_commits.py` and the signing
lint read it beside `signing.json`, through the operator's tree. The two
options were to move the keys with `signing.json` or to have both readers
ask the engine for them. The owner chose on 2026-11-22 to move them: the
`forge_keys` list and the key files it names are one trust decision, so
they live in one repository, and a change to either is reviewed where the
other is. The keys are GitHub's and the same for every operator, which was
the case for the engine; it lost because the list would then sit in one
repository and its files in another. Rule 2 names the folder, `roots`
lists it among the paths that move, and CI's signing step archives it
under main's operator prefix.

### Amendment 2026-11-27 — After step D the authority guards read the operator's main, or refuse

`docs/split/move-plan.md` precondition 6 named the one failure of the
move that would pass instead of fail. Two guards read
`policies/authority.json` at the base: `agent_fabric_dir_authority` and
`charter_authority`. `agent_fabric_dir_authority` decided whether a
repository is agent-fabric itself by whether that file was present.
After step D the engine keeps no such file. The guard would then take
agent-fabric for a managed project and check only `.agent-fabric/**`,
and every other commit would pass unchecked, without a word.

Rule 7 closes it in three parts. First, the engine is recognised by its
own code at the base, `tools/fabric/roots.py`, and a branch cannot move
that by adding or deleting an operator tree, nor a managed project's
branch by adding that file. Second, the file is read where the base
keeps it: in the repository while the base has `operator/` or the old
path, and from step D in the operator repository's committed `main`.
In CI that is a checkout of `main` alone at depth 1 through the deploy
key, which the authority step names to the two guards alone
(`AGENT_FABRIC_OPERATOR_GIT`, at the commit checked out) and deletes
before any of the branch's code runs: the operator repository is
private, and this repository's CI logs are public. On an account it is
the login's own clone (`roots.operator_clone`), found from the password
database, never `$HOME`; the documented variables choose another.
Third, past step D a read of the
operator's file that fails is a refusal, exit 4, naming what could not
be read. A git read at the base that cannot run is a refusal too, exit 2,
as is every other refusal. While the base still holds the tree, a file
it lacks is read as before: the default role, no contributors, a
charter refusal.

CI's probe step fails the run when main has neither tree and the
`OPERATOR_DEPLOY_KEY` secret is empty. Once main lacks the operator's
paths, the authority step archives only the paths main has. The
suites' own run of the guards (`tests/run.py`'s bash section, in both
CI jobs) is handed no operator, so past step D the guards refuse there;
CI sets `AGENT_FABRIC_AUTHORITY_GATED_ELSEWHERE=1`, and with it an exit 4
from one of the two guards is a NOT ENFORCED line, the authority step
being the gate. The status is the guard's own word for why it refused;
any other status of those guards, exit 2 included, still counts. A
run without the variable, as on an account, still fails on it. The
key's other use, the signing step's archive of the keys, holders and
registry, is still the key-trust hazard in the plan's §4 (job j1119):
that step will fetch its own copy the same way, before any of the
branch's code runs. Step D cannot pass until the key exists.
Dependabot runs read only Dependabot secrets, so the owner adds the key
under both.


### Amendment 2026-12-06 — Step C's history lands as an imported history

Step C was built and read back on 2026-12-06 (job j1283): the filter on
agent-fabric 2a38b0be12b8c5119c1c53b347aaa5e36aea8d98 gives tip
98c0c82904866e478a519cd52640f62dab7b79c0, whose tree is that commit's
`operator/`, and merges into blueteam-fabric's `main` without conflict.
It could not be pushed: `git filter-repo` strips every signature, so its
1396 commits are unsigned, and the pre-push hook refuses an unsigned
commit in every project (ADR-019 §5 rule 1). The plan had not said so.

The owner chose, on 2026-12-06, that the guard admits a history the
signing policy names ("Guard admits import"), over re-signing the
filtered commits with fabric-coordinator's key and over a push past the
hook. The rule is ADR-057 §5 rule 10, amended the same day; this record
says what it means for the move. The `imported` entry for
BlueTeam-OU/blueteam-fabric names the tip and its source. The commit that
merges the history into blueteam-fabric is signed and judged as any
other. Step D re-runs the filter on the `main` it removes `operator/`
from; the run extends the same history, and its new tip is added to the
entry before step D's merge is pushed. The step C pull request on
blueteam-fabric waits for this record's pull request on agent-fabric,
which carries the policy, the checker and the hook together.


### Amendment 2026-12-09 — The operator pins the engine in `engine-ref`, never in ADR-011's `fabric-ref`

§6 said the operator pins the engine's version and no rule said where.
fabric-coordinator decided it on 2026-11-12, in a REPLY to python-dev-01's
proposal (job j229), and the decision was never recorded, although
`tools/fabric/operator_checkout.py` cites it as an amendment: the pin was
`.agent-fabric/fabric-ref` in the operator repository, ADR-011's shape, one
full 40-hex engine commit; one reader for the upgrade and the launcher's
pull; the engine fast-forwards to the pin and never past it; no pin tracks
`origin/main`, a malformed one is refused.

The file was the wrong one. The operator repository is a managed project,
so ADR-011 gives it a `fabric-ref` too: the commit at which its CI runs the
fabric's guards, which the drain writes as it lands (ADR-011 §5 rule 2).
The drain of 2026-12-07 (blueteam-fabric 72fb753, job j131) wrote agent-fabric
265b0dcd2, as it should. The upgrade of 2026-12-09 then read that commit as
the engine pin, and held the three accounts whose operator checkout had
synced (edge-hosting, legal-expert-ch and legal-expert-ge at a6a90c47c,
already past it): "the engine is ahead of the operator's pin". The drain was
right and the reader was wrong. One file with two writers and two meanings
pins whichever wrote last.

The other accounts were not held because their operator checkout is empty.
It was cloned while the remote had no commit, so its `main` is unborn. The
sync cannot count how far behind an unborn HEAD is and leaves it as it is,
and the pin reads as absent. Read on this account's own clone on 2026-12-09;
the rest of the fleet is inferred from the same clone date. Filling those
checkouts without moving the pin would have held every account at the
drain's commit.

So: the engine pin is `engine-ref` at the operator repository's root, a
fact about the operator, not about a managed project's `.agent-fabric/`.
Its shape, its one reader and its states are the 2026-11-12 decision's. An
empty operator checkout on `main` is filled from `origin/main`; one on
another branch, or one a file of its own keeps from filling, is left, and
the tool says so. Nothing commits
`engine-ref` until a rule says how the pin moves on each distribution: who
commits it, and whether `fabric-ctl all upgrade fabric` moves it. That
rule is still open, and step D needs it. Until then the fleet tracks
`origin/main`, which it did in fact before this record.

As a stopgap on 2026-12-09, the owner approved moving blueteam-fabric's
`fabric-ref` to agent-fabric 4b097457 by hand, which releases the three
accounts. Because the old reader still honours that file, the engine code
that reads `engine-ref` reaches those accounts only once `fabric-ref` is at
or past its merge. That makes a second hand move, the last one.

### Amendment 2026-12-10 — CI's signing check reads the operator checkout too

Rule 7 named the operator checkout's consumers as the two authority guards alone. #856 (j1119) moved CI's signing check into the same step: past step D it reads the agent keys, lineage, role holders, `policies/signing.json`, the forge keys and the project registry from that checkout (`AGENT_FABRIC_OPERATOR`), and before step D from main's archive, as before. The bound stays what the rule meant: main's code only, one step, before any of the branch's code, the copy deleted on every exit. The #856 round-2 review (F6) raised the stale count.

The same date's rule text also names the checker's two statuses that only the guards' exit 4 described before (j1431, j1432; #860 review, F7). With no operator named and none on disk, which is past step D the suites' run of the branch's own copy, the checker answers exit 4, a status of its own, and a run that marks the gate as elsewhere (`AGENT_FABRIC_AUTHORITY_GATED_ELSEWHERE`) sets it aside as it does the guards'. With an operator named, which is CI's gate, a missing `policies/signing.json` is a refusal, exit 1: read as the unconfigured default, a main that lost the file would admit every commit without a word.

### Amendment 2026-12-12 — After step D the operator-data checks run in the operator's CI

Step D removes `operator/` from agent-fabric, and its CI keeps no copy of the operator: rule 7 hands the operator's `main` to the authority-and-signing step alone and deletes it before any of the branch's code runs. Three kinds of check read the operator's data all the same: the corpus lint's rules on the roles, the policies, the registries, routing's overlays and the corpus; `routing.py check`'s review grade and profiles overlay; and the tests that read the live data through `tests/instance_fixtures`' `live` helpers (R2a, #873). On a step-D copy of the tree, without them, the lint reports 993 findings and the routing check 3, and every one of them is a missing operator file, not an engine defect.

The owner chose on 2026-12-12 ("R1c A") that those checks run in `BlueTeam-OU/blueteam-fabric`'s own CI, against the engine at the commit its `engine-ref` pins, and that agent-fabric's CI keeps its engine checks and the authority-and-signing step. The private operator never enters a job that runs a pull request's code. Where a check needs operator data and none is present, it says it was skipped, in one line naming the check; it never passes in silence. Until step D nothing changes.

The run says so with one marker, `AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1`. `ci.yml`'s platform-smoke and `stripped-nightly.yml`'s AlmaLinux leg set it from a probe of `origin/main` and the head under test, so it is empty while both keep the tree and set on step D's own pull request, whose head has none. `tests/stripped_run.py`'s `ci_env` sets it for every file it runs, probe or not (A 2026-12-28). `roots.operator_checks_elsewhere` is its one reader: the marker is exactly `1` and the operator tree is no directory. It looks at the tree, never at one file, so a present operator that lacks a file still fails, and an unmarked run without an operator fails as it did. The lint prints one `corpus lint: SKIPPED` line for each operator rule and counts them in its last line. It still judges the engine's half of a mixed rule (the repository's licence, the skills, the harness capture's shape, every cited path except a live check). The routing check leaves out the review grade and the overlay and judges the capabilities, shims, aliases and effort. A live-data test raises a skip that names the path it did not read, and the engine cases in the same file still run. The blueteam-fabric workflow that runs these checks is its own pull request there.

### Amendment 2026-12-13 — Step D: the engine keeps no operator tree

Step D of `docs/split/move-plan.md` removes `operator/` and step B's shims from agent-fabric. The operator's data is
read from its own repository from then on. Rule 1 named `operator/` inside the engine as the fallback until step D, so
the rule now names what replaces it.

With no `AGENT_FABRIC_OPERATOR` exported, `roots.operator_root()` is `<home>/projects/blueteam-fabric`: the clone
provisioning puts beside the engine. `home` is the password database's home of the login the process runs as, never
the session's `HOME`. No engine tree selects the operator any more: the helpers' `engine=` argument is gone, so a
caller handed an engine tree cannot read an `operator/` in it by mistake. A clone that is missing is a path that does
not exist, said by its reader, never replaced by the engine's tree. A git reader handed that clone reads it as the
operator repository at its `main` (`roots.reads_operator_repository`).

A project's `INDEX.md` linked the operator's files as if they were still in the engine
(`../agent-fabric/identities/...`, bare in agent-fabric's own index), served by the shims. `layout.link_rel` now links
them through the operator's clone (`../blueteam-fabric/...`). Until the first drain after step E renders every index
again, the readers (the corpus lint's index checks, `layout.resolve_link`, the memory index) take both spellings.

### Amendment 2026-12-24 — arm.py's import closure is judged in agent-fabric's authority step

Rule 9 sent every check that reads operator data to the operator's CI. One of them,
`tests/test_arm_fabric_config.py`'s case that every module `arm.py` imports is inside agent-fabric's security boundary,
judges a property of a pull request's code. The operator's CI runs it only against the engine at `engine-ref`, after
the merge. #925 added imports that took `arm.py`'s closure 14 modules past the boundary. Its own CI skipped the case,
and blueteam-fabric's `main` went red on 2026-12-23 until #938 narrowed the closure again (j1634).

The case is now a guard, `tools/fabric/guards/arm_closure_boundary.py`. It runs in the authority step, the one step
that holds the operator's checkout. Main's copy runs there, as for the other checks in that step, and reads the
branch's tree as data: imports found by `ast`, never by importing a branch module. It prints the branch's engine paths
and never the boundary's patterns, because the operator is private and the logs are public. While main has no copy,
a branch that adds one passes with a notice, and a branch where neither has one is refused, so the tolerance ends on
the merge that brings the guard. The suite's test computes the closure with the guard's function. It also holds the
guard's reading of the boundary equal to `arm_rules.load_config`'s on the live file. Read back: red on #925's merge
(5db8f62a1: 16 modules, the 14 #938 removed and two `lint_rules/` siblings reached only by relative imports, which the
suite's old walk skipped), green on its first parent (49) and on main (50).

The guard follows a relative import against its module's directory, as strict as Python's resolution or stricter, and refuses one that climbs out of `tools/fabric/`. It
refuses any module reached through a symbolic link, whether or not the link's target exists. The operator's checkout
sits beside the tree in that step, and a followed link would make the verdict itself, not only its text, answer
whether a guessed private file exists (review of #939, F1).

Rule 7 lists the readers of CI's operator checkout and said "to nothing else". It now names this guard and the
branch-size guard, which has had the checkout since 98b305425 (2026-12-14) moved it into the authority step after
step D, and was missing from the list.

### Amendment 2026-12-24 — The operator's private corpus may carry what was learned in a client's work

Rule 6 said a client's project knowledge stays in that client's repositories and that a drain refuses to carry it
into the operator's corpus. Read whole, that held every slice of the operator's own roles that names a client's
repository, pull request or commit, though the lesson in it is the operator's: the fabric's own roles work in a
client's checkouts and learn the control plane there. Drain j473 found such slices in the operator's own projects'
corpora, and its review held them under the rule. The owner ruled on 2026-12-24 that a slice landing in the
operator's private repository may tell about a customer's private repositories, because the customer is the
operator's; asked whether that covered a slice describing a customer's change in detail, a security fix included, the
owner answered that it did.

The rule now separates the two things it had joined. A client's project *corpus*, the slices that describe that
client's system, stays in that client's repositories, and the operator form is refused for it (ADR-075 §5 rule 2,
whose lint is this half's enforcement, so §8 no longer lists a drain refusal still to come). A slice of the operator's
own corpus, which is private, may name and describe a client's repositories, pull requests, commits and changes,
security fixes included. No client reads the operator's repository, which is what makes this safe; the rule widens
nothing a client's own repositories, or another client's, may hold. The owner's ruling of the same day that a host's
security state is held and rewritten at source is a hygiene rule for every corpus, not a client one, and is not
recorded here.

ADR-075's alternatives cite rule 6 for a customer's corpus, and its wording follows; the corpus lint's message names
the corpus, not the knowledge (j480).

### Amendment 2026-12-25 — The deploy key's job runs no branch code

Rule 7 had the authority step delete the operator's checkout "before any of the branch's code runs". The step stood
first in `guards-and-suites`, whose later steps install with pip and run the bash suites from the branch. A secret a
job references is handed to that job's runner for the whole job. Removing the checkout removes only the copy on disk,
so a branch's test or module could still reach `OPERATOR_DEPLOY_KEY`. This is the shape devex-tooling's
BlueTeam-OU/InterWeave#956 was reviewed for (its F1), and rule 9's "the private operator never enters a job that runs a
pull request's code" did not hold here until now.

The probe, the operator's checkout, the judging step and its cleanup are now a job of their own, `authority`, with
the branch's checkout and the timestamp-proof fetch. It runs main's code only and treats the branch's tree as data.
It has no setup action, no pip, no suite and no step after the cleanup. It is one leg, since every check in it runs
the runner's `/usr/bin/python3`. `ci-ok` needs it. `guards-and-suites` keeps its own proof fetch for the branch's
signing check in the bash suites, which runs without an operator as before. `tests/test_ci_operator_step_order.py`'s
rule (a) now says that no other job references the key and that no step of this one runs the branch's code, before
the judging step or after it.

What this does not change: on `pull_request` the workflow file is the branch's own, so a branch that edits `ci.yml`
can reach the key whatever the job layout. That boundary stays with the review of `.github/`, which is
fabric-coordinator's alone (`policies/AUTHORITY.md`) and moves the pin in
`tests/test_ci_operator_step_order.py` (j452).

### Amendment 2026-12-28 — The stripped-run marker is also set by tests/stripped_run.py

What changed: rule 9, the 2026-12-12 row, its DIGEST bullet and its note said a CI probe sets `AGENT_FABRIC_OPERATOR_CHECKS_ELSEWHERE=1`. Two things set it. The CI probes in `ci.yml` and `stripped-nightly.yml` do, as before. `tests/stripped_run.py`'s `ci_env` does too, on every file it runs: its copy of the tree holds no instance data and no operator tree by design, and `NOT_CI` strips every `AGENT_FABRIC_*` the workflow exported, so the marker is set there.

Why: a case that reads the operator's committed data (`instance_fixtures.live()`) went red on a runner with no operator clone from 2026-12-23 on, until `ci_env` set the marker (j343). The record said the probe alone sets it, and a reader would have looked for the marker in the workflow. The marker's one reader, `roots.operator_checks_elsewhere`, is unchanged: exactly `1` and no operator tree. A present operator is still checked.

### Amendment 2026-12-30 — Each distribution moves engine-ref first, by an engine-pin pull request

What changed: rule 8 said `engine-ref` is not committed until a rule says how the pin moves on each distribution. This
is that rule. After an engine pull request merges, fabric-coordinator opens a pull request in
`BlueTeam-OU/blueteam-fabric` that changes `engine-ref` alone, to a commit on the engine's `origin/main` that descends
from the pin in force. The operator's arming policy gains a class, `engine-pin`, whose every file is `engine-ref`: it
arms below the floor without the owner's word, and the review gate stays. The operator's CI (rule 9) runs its checks
against the engine the pin names on that pull request, so the operator's data is judged against the new engine before
any account can move to it; `fabric-ctl all upgrade fabric` runs after the merge. Several engine merges may ride one
move. The reader holds the engine at a pin that is not on the engine's `origin/main`, as it does at a pin it lacks. An
operator change that needs the new engine rides the pin's pull request, which is then not an `engine-pin` pull request
and takes every gate. The first `engine-ref` is committed once the class and that check are on their mains.

Why: the owner's choice on 2026-12-30 (j1396), between three ways. The owner's word on every pin pull request, which
sits below the floor of eight, costs a round trip on every distribution. A `direct` entry for `engine-ref` lets the
pin reach `main` before the operator's CI has judged it, so an upgrade could run first. The class keeps the operator's
CI ahead of the fleet and asks for no word. The pin moves forward only, because `engine_plan` leaves an engine that is
ahead of the pin where it is: a rollback is a revert on the engine's `main` and the pin moved to the revert, as the
InterWeave 0.5.0 cutover plan's rollback rows already assume. The `origin/main` check closes a gap found while
designing this rule. The reader asked only that the pin be in the checkout and descend from `HEAD`, so a pin naming
an unmerged commit that the checkout held would have been followed.

Written by fabric-coordinator as job j1396.

### Amendment 2026-12-31 — The pin is read from the operator's origin/main, never its HEAD

What changed: rule 8 said the pin is read from the committed HEAD of the account's operator checkout. It is read from
that checkout's `origin/main`, as its last fetch left it, whatever branch is checked out. Every caller syncs the
operator checkout first, so that is the operator's latest unless the remote is unreachable, and then the pin last
fetched holds. A local branch, a commit not yet pushed and the working tree are never the pin. A checkout with no
`origin/main` and no commit of its own has no pin, as an empty clone had none before; one that has commits but no
`origin/main` is refused, because unknown is not absent.

Why: the live check of 2026-12-31 after the first pin (BlueTeam-OU/blueteam-fabric#65, read back in #67, j1724) found
two operator clones, develop-qzapp/user's and operator-develop-qzapp's, on merged branches older than `engine-ref`.
HEAD had no pin, `read_pin` said absent, and both engines tracked `origin/main` to 49 commits past the pin. HEAD stood
for the pin only on a clean, current `main`. The pin is what a merged `engine-pin` pull request put on the operator's
`main` after its CI judged it (the 2026-12-30 amendment), so a branch carrying another `engine-ref`, the pin pull
request's own branch included, or an unpushed edit on a local `main` would have pinned too. The owner's choice on
2026-12-31, over refusing the move while the checkout is off `main`, which stops that account's upgrades until someone
switches the clone, and over saying it in one line while the engine still runs past the pin.

Written by fabric-coordinator as job j1725.

### Amendment 2026-12-31 — The engine root is the code's own; the transition ends

What changed: rule 1 let `engine_root()` honour `AGENT_FABRIC_ROOT` until stage 4, as a transition while the
wrappers and the fixtures set it. The transition ends here. `engine_root()` is the checkout its own code is in and
takes no environment; `runtime/identity.py`'s `FABRIC_ROOT`, which is loaded by path before `roots` can be imported
and repeated the rule, follows. A fixture that needs another engine tree runs a copy of the code from that tree, so
the copy's own location answers, or passes the explicit engine a helper takes (`engine_adr_dir(engine=…)`, a tool's
`--root`); an instance fixture exports `AGENT_FABRIC_OPERATOR`, as before. The variable stays for the readers that
answer for the account and not for the code they were loaded from: `checkout_root()` (agentd, the control ops,
`fabric-ctl`) and `sibling_checkout()`, for the wrappers that choose which checkout's code to run, and for the
harness hooks `tools/fabric/roots_bypass.json` lists, which run before `roots` is importable.

Why: step D took the operator's data out of the engine, so the variable no longer told the code where an
organisation's data was. What it still did was let the environment pick which engine tree the running code read as
its own. In production it named that same tree, so dropping it changes nothing on an account. Anywhere else it
could only disagree with the code: a session's exported root, the main checkout, read by a job copy's code judged
the main checkout's files, not the branch's. Move-plan step D left whether this lands in step D or right after it to
the owner. The owner chose a pull request of its own, right after step D (2026-12-10).

Written by fabric-coordinator as job j1429.

### Amendment 2027-01-01 — check-hashes judges the operator against the pinned engine

Rule 9 listed three operator-data checks for the operator's CI and left out `fabric-hygiene check-hashes`, which ADR-050 §5 rule 12 names "for blueteam-fabric's CI" without saying which engine's hashes it compares with. The workflow that ran it first (BlueTeam-OU/blueteam-fabric#6, j1459) compared against agent-fabric's `main`, because no `engine-ref` existed then. Rule 8 (A 2026-12-30, the owner's choice) has since said that the operator's CI runs its checks against the engine the pin names, and `operator-checks.yml` checks the engine out at the pin before every step, check-hashes included. This amendment writes down what those two already imply.

The pin is the right engine because a host lints with the pinned engine's `hygiene-hashes.json`: that file, not `main`'s, is what refuses a name in engine text on an account. Walking one new literal through it: `fabric-hygiene add` writes the operator's list and the engine's hashes, two repositories. The engine pull request merges first, and its `main` then hashes a literal the operator does not list yet; against `main` the operator's scheduled run would turn red on `stale 1` until the operator merged, and an operator pull request opened first would be red on `missing 1` until the engine merged, whichever landed second. Against the pin, the operator's change rides the pull request that moves the pin past the engine change (rule 8: an operator change that needs the new engine rides the pin's pull request, and takes every gate), so the list and the hashes a host uses land together, and neither repository's `main` is red between them. A registry entry added by `fabric-project import`, and a literal dropped, go the same way. With no pin the engine is `main`, said, as rule 8 has it.

Written by fabric-coordinator as job j1465.
