# ADR-019 — Work arrives as pull requests: one open PR per agent and repository, the minimum of work commits to arm, the gate read before arming, no machine attribution, repository settings

**Date:** 2026-09-18
**Status:** Accepted
**Ratified:** owner, 2026-09-27, by arming agent-fabric #52 (ratification by merge, the owner's rule of 2026-09-27)
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** identities/prompt/git.md, identities/prompt/team.md and policies/pull-requests/SKILL.md (the PR rules every session reads); fabric-pr gate, tools/fabric/github/commit_class.py, fabric-pr review-status; tools/fabric/guards/ban_generated_by_attribution.py and policies/githooks/commit-msg; .github/workflows/ci.yml; `fabric-repo-settings` and the GitHub-side settings of gzapi-org/agent-fabric
**Pillar:** P3
**Class:** engine

## 1. Context and Problem

Until 2026-09-18 the coordinator committed to agent-fabric's `main`
directly, and the note that recorded the repository's settings said so.
Every managed project already took its work as pull requests, gated by a
review and CI, and the fabric's own changes had begun to break those
projects' runs. A pull request is where a change becomes an artifact
others can check before it lands (ADR-000, P3: a conversation is not a
decision until it reaches an artifact).

Two failures shaped the rules around it. PRs were opened per topic — two
one-commit PRs from one session in one morning (2026-09-19) — so each
paid a full review and CI cycle and the owner's attention for a sliver of
work; and a PR's size was judged by eye. Separately, the harness injects
an instruction to add a `Co-authored-by:` trailer and a session URL, and
it re-arrives with every model change: two sessions, days apart, lost the
rule against it in two different shapes.

## 2. Decision

**Work arrives as pull requests.** Every change reaches `main` through a
pull request; on agent-fabric every change from #11 onward has been a
merged PR.

**One open pull request per agent and repository**. While an
agent has a PR open in a repository, its next piece of work there is
another commit on it, if the branch is still addable; otherwise it is built locally and waits for
the merge. Concerns are commit boundaries, not PR boundaries.

**A PR is armed by its work-commit count**: the
commits of work as opened, review fixes excluded. The minimum
`policies/arming.json` sets or more arm once
the gate is met, without the owner's word, a security-boundary change
too. Under it the agent first bundles: its queued jobs in that
repository ride the PR as further work, whatever their topic, until
the count reaches the minimum; only work that cannot wait asks for
the word of the owner or the repository's arming authority;
the policy's batch size is the size to open a batch at, not a condition for arming it.

**The gate is read before arming.** `fabric-pr gate` gives each open PR one
verdict from its checks, its review, its threads and its merge state;
arming follows a `MERGEABLE` verdict and nothing else.

**No machine attribution, anywhere** — no `Co-authored-by:` or
`Claude-Session:` trailer, no session URL, no "Generated with" footer, in
a commit message or a PR description.

**The repository's GitHub settings are recorded here**, since they live
outside git, and `fabric-repo-settings` reapplies the
part it covers.

## 3. Alternatives Considered

- **Direct commits to `main` by the coordinator** (the earlier practice,
  §1).
  Rejected in practice: no review before landing, no CI before landing,
  and a fabric change reached every project's check unreviewed.
- **A PR per topic, or "small, reviewable pull requests"** (the
  coordinator's earlier charter wording). Rejected by the
  owner: each costs a review, a CI run and an arming; topics are commits.
- **No exceptions to one-open-PR.** Tried and withdrawn within a
  day: a finding on the queued PR itself and an urgent fix are
  real exceptions.
- **Counting all commits.** Rejected: review fixes would push a PR over
  the band for being reviewed; they are excluded by their `Kind:`
  declaration (`commit-class.sh`).
- **Reading the kind from the subject.** Replaced: a fix without
  the trailer read as work, a "findings" commit as a fix, and a
  conventional `fix:` names a project's bug fix, which is work; the
  author declares the kind instead, and the hook refuses forgetting it.
- **Trusting the harness settings alone for attribution.** Rejected: the
  setting reaches an account only through its last bootstrap (ADR-008),
  so the commit-time and CI guards stay.

## 4. Rationale

The band spends the owner's attention where it matters: a PR large enough
to be worth a review round is armed by the gate, a security-boundary
change and an oversized one included, and a small one is the owner's
call; the policy's batch size keeps a batch reviewable as advice, not as a gate. One PR per
agent makes a session's in-flight work one artifact to review and one
place to look. Reading the gate's verdict before arming — rather than
chaining a merge after a check — makes the arming depend on the verdict,
not on a pipe's exit status.

## 5. Binding Rules

1. Every change reaches a repository's `main` through a pull request;
   the author opens it, and it lands only through the gate (rule 5).
   Except where a project's `arm.json` declares `direct` (A 2026-10-10):
   a holder of one of its `roles` commits straight to the default
   branch, and only a change to a file matching its `pr_paths` (the
   harness, what installs, builds or runs, CI, deployment, `.env*` and
   `.gitignore`, scripts and any file with the executable mode,
   secret-shaped names) arrives as a pull request under rules 2 to 6;
   styles, tokens, fonts, images, content and pages do not. A direct
   push is always a fast-forward. `policies/githooks/pre-push`
   refuses a direct push that breaks this; in a project without
   `direct` it applies no direct-push rule, and still refuses a push
   that adds an unsigned commit, as in every project (but an
   imported history, ADR-057 §5 rule 10). Declared for the projects
   whose `arm.json` declares `direct`, where one agent
   writes copy, or keeps a record of documents with no build, a commit
   at a time and the band, the gate and the branch cost more than they
   catch (A 2026-12-10); such a record's `pr_paths` also hold the
   instruction files that steer its sessions and `.agent-fabric/`. A PR whose every file matches the
   `direct.record_paths` of such a project (a decision record put to
   the owner for a ruling), none `pr_paths` or the boundary, and every
   file it leaves at the head a regular file (mode 100644 in the head's
   tree: no executable, symlink or submodule), arms on the owner's word
   with no review-class review: the roles the content touches review it as the project's
   remit says, and the ruling is the approval (A 2026-11-05).
2. One open pull request per agent and repository (A 2026-10-06): a
   branch in another repository is never addable to the open one. While
   one is open — unarmed, armed
   or queued — the next work is another commit on it while the branch is
   addable. A branch stops being addable when the next piece depends on
   something merged, the branch is queued or merged, it touches a slow or
   flaky surface that would hold the rest hostage, the urgency differs, or
   it holds `commits.advice_over` work commits, the size a batch is opened at. Two exceptions, each stated in the new
   PR's description: a finding on the queued PR itself (prefer dequeuing
   and fixing on the same head), and a fix that must land now (a
   user-visible or CI-blocking defect).
3. Every commit declares its kind in a `Kind:` trailer: `work`, or
   `review-fix` with the `Answers: <labels or thread>` it answers. The
   `commit-msg` hook stamps `review-fix` on a commit that carries
   `Answers:` alone and `work` on a hand-committed revert, and refuses
   any other commit without the trailer; a merge declares nothing
   (A 2026-10-08). Work commits are counted by
   `tools/fabric/github/commit_class.py` from the declaration: a merge is a
   merge; `Kind: work` is work; `Kind: review-fix` is a fix, unless what
   it answers is another pull request's review, when it is this one's
   work, except a pull request folded into this one (closed unmerged,
   its head inside this range), whose review fixes are fixes here (pr-gate,
   the compliance check and the after-the-fact split in
   `tools/fabric/results.py` read a fold from the PR's head, the
   last through GitHub's compare API); a revert and the commit it reverts, both in the range, count in
   no column. The hook is the rule's only check until the branches opened
   before it have merged: a commit that reaches a branch without the
   hook is not refused in CI yet. A commit with no `Kind:` (made before
   the rule, or without the hook) is read as before: an `Answers:` trailer is a review fix; a
   subject that names a review and says it answers one is a fix;
   everything else is work.
4. At `commits.min` work commits or more: arm once the gate is met, without the
   owner's word, a security-boundary change (at `commits.boundary_min`) and over `commits.advice_over` too
   (A 2026-10-05). The counts are `policies/arming.json`'s values, which a
   repository's settings may override, never this record's. Under the
   minimum, bundle first: the agent's queued jobs in that repository
   ride the PR as further work commits, whatever their topic, while
   the branch is addable (rule 2), until it reaches the minimum, since
   each PR costs a full CI run, a review and an arming (A 2026-11-14).
   Under the minimum, only work that cannot wait for them (a broken
   `main`, a path the owner has put first) asks for a word, and its
   basis says why. Under the minimum, or for a security-boundary change
   under `boundary_min`, the word is the owner's, who arms, or that of
   the role the repository's arming policy names in their place: `commits.below_min_authority` for a PR under the
   minimum, `commits.boundary_authority` for a security-boundary change
   under `boundary_min`. That holder gives its word by an `AUTHORIZES`
   message to the arming session naming the PR and its head, or by
   arming from a session bound to the role, and on its own PR only where
   `commits.authority_own_prs` is true; the review gate binds every word
   alike (A 2026-10-19). An `AUTHORIZES` message named beside the owner's
   word is that word as relayed: read and checked as any authorization,
   but for the role, it can only refuse, and the arming comment records
   who relayed it (A 2026-11-03). A settings repository and the
   operator repository name no arming authority, since a PR there
   changes the rules every PR is armed under; the engine's repository,
   which holds some of those rules until ADR-045's split moves them to
   the operator, keeps its authority meanwhile; and the owner's no-CI word (a PR-mode repository with no CI
   at all) is the owner's alone, never an authority's: a repository
   without CI is given direct mode or CI in its policy rather than an
   authority's word per PR (A 2026-11-21). Nobody waits idle on a word: where
   the dry-run names an arming authority the agent asks it by
   `REQUEST`, never the owner, and works on a job in another repository
   until the word arrives, since a commit on this PR would move the
   head the word names (A 2026-11-21). A branch is measured from its
   first commit, not from its PR (A 2026-11-24). Its count at a commit
   is the work commits, by their rule 3 declaration (a commit that declares nothing is work), among that commit's
   ancestors not on the default branch, folded commits included. At
   `commits.advice_over` the branch lands before more is added (rule 2):
   the `commit-msg` hook, `fabric-pr gate` and the session-start jobs
   line say so, and a change whose pieces must land together opens its
   PR at its first fold, each fold reviewed as its own range. A commit
   whose count is over `commits.refuse_over` and over its first
   parent's (a work commit, or a merge that brings work) needs the
   owner's word, carried in that commit as a trailer
   `Owner-Word: <YYYY-MM-DD> "<the owner's words>"`. Only a commit on
   the branch's own line, its head's first-parent chain, is judged so;
   a commit off it, folded or synced in, is judged at the merge on that
   line that brings it, and that merge's word admits it: an upstream
   sync merged with `--no-ff` takes one word, a fast-forwarded one a
   word on each commit past the line (A 2026-12-05). Like the basis
   "the owner's word" at arming, it is the committing session's claim;
   no arming authority gives it. A review fix and a merge that brings
   no work never need it. `commits.refuse_over` is a setting of its
   own, greater than `commits.advice_over` (the schema and the policy
   reader both refuse otherwise), never a multiple of it. Three places
   check it: the hook, against the repository's policy as this account
   last read it from GitHub, else the fleet's value, saying which; CI,
   on every commit of the branch's own line, against the fleet's value
   on the default branch, since CI cannot read a settings repository; and
   `fabric-pr gate`, which reads the repository's own policy and is not
   `MERGEABLE` while a commit over it lacks the trailer.
5. The gate is `fabric-pr gate`'s verdict for the PR, read
   before arming: `MERGEABLE` needs checks green, a review on the current
   head (`fabric-pr review-status`), no unresolved thread, no conflict, no
   draft and no unfolded supply. The verdict does not read the review's
   findings; the session also has no open P1 or P2 finding before it arms
   (`policies/pull-requests/SKILL.md`). Arming is a separate command, run on a
   verdict read — never chained behind the gate's own run. An arming
   holds for the head it was made on, and the head says so, never a
   clock: before it enables auto-merge, `fabric-pr arm` posts the commit
   status `fabric/armed` on exactly the sha its gates read, and refuses
   when pr-gate or a fresh read of the PR shows another head. The name
   is fixed: the arming policy's `armed_status` is that name or null,
   never another, because the workflow below reads no policy. In a
   repository of mode `auto` the ruleset requires that status beside
   `required_checks`, so a head pushed after an arming cannot merge on
   it; and a push takes auto-merge off unless the PR's head, read when
   the workflow runs, carries the status
   (`.github/workflows/disarm-on-push.yml`, which says so on the PR). The
   new head is armed again only through the gate. A merge made outside
   `fabric-pr arm` in such a repository posts the status itself
   (A 2026-11-01). An arming is withdrawn as it is given, with a basis
   on the PR: `fabric-pr disarm` sets the head's `fabric/armed` to
   pending, takes the PR out of the merge queue and off auto-merge, and
   posts "Disarming basis: …" naming the role and the head. The
   session whose PR it is may disarm it; another session's PR only on
   the owner's word or the word of the arming authority of rule 4, held
   by the session's binding, never on --any-owner alone; the gate's
   checks never read
   `fabric/armed` as a check of the head (A 2026-11-10).
6. What arming is depends on the repository. agent-fabric's `main` is
   held by a ruleset (`tools/fabric/github-ruleset-main.json`): a pull
   request, CI's aggregate check `ci-ok`, the arming status `fabric/armed`
   (rule 5) and signed commits are required,
   and deletion
   and force-pushes are refused. With auto-merge on, a PR there is armed
   with `gh pr merge --auto --merge`, which waits for green; every merge
   is made from the operator's GitHub account, and a PR that
   introduces a new direction is merged only on the owner's word (ADR-001
   §5 rule 2). A managed project with a merge queue is armed with its own
   `fabric-pr arm`.
7. No commit message or PR description carries `Co-authored-by:` or
   `Claude-Session:` as a trailer, a "Generated with Claude Code" footer or
   a session URL: `policies/githooks/commit-msg` refuses the message,
   `tools/fabric/guards/ban_generated_by_attribution.py` checks every commit a branch
   adds and the PR description in CI and in `tests/run.sh`.
8. agent-fabric's GitHub settings are the table in §6. A change to them
   is a change to this record, and `fabric-repo-settings`
   is changed with it.
9. (A 2026-11-25) How a session works with git, branches and pull
   requests in a repository is one text, `git.md`, given to the session
   by hook for the working copy it is in; never the instruction file,
   read from a working copy at its own commit, and never the launch
   prompt. Three layers, the first found wins and replaces the others
   whole: the repository's `repos/<repo>.git.md` in its client's
   settings repository, read from that repository's default branch and
   written by the owner; `operator/prompt/git.md`; the engine's
   `identities/prompt/git.md`. A `{dotted.name}` in it is filled from
   that repository's merged arming policy (`{commits.min}`,
   `{commits.advice_over}`, `{commits.refuse_over}`, `{reviews}`,
   `{method}`), `repo.*` from `projects/registry.json`, `signing.*`
   from `policies/signing.json` and `integration.*` from the project's
   `integration/gh/arm.json`; a name without a value is an error, never
   a blank. The hook calls no API: it reads the account's copy of the
   policy and of the repository's `git.md`, which `arm_policy.load`
   writes on each read (every `fabric-pr` gate and arm); with no copy it gives the operator's text on the
   fleet policy, and with an unreadable repository layer the operator's
   text, each said so. Prose never stops a session. Session start gives
   it, and the first prompt in another working copy gives it again;
   `fabric-git-rules` prints it for any harness. agent-fabric's
   `AGENTS.md` keeps its own rules and a pointer; a managed project's
   instruction file holds no git section, removed by its own role.

## 6. Consequences

- **agent-fabric on GitHub, as read with `gh api`:**

  | setting | value |
  |---|---|
  | visibility, default branch | public, `main` |
  | description | "Control plane for the agents working on sibling repositories: identities, roles, memory, model routing, messaging." |
  | topics | agent-memory, agent-orchestration, ai-agents, claude-code, control-plane, developer-tools, llm-ops, multi-agent-systems |
  | features | issues, projects, wiki on; discussions off |
  | merge methods | merge commit (title `MERGE_MESSAGE`, message `PR_TITLE`), squash (`COMMIT_OR_PR_TITLE`, `COMMIT_MESSAGES`), rebase — all allowed by the repository; a pull request into `main` merges by merge commit only (the ruleset's `allowed_merge_methods`) |
  | auto-merge | on (it waits for the ruleset's required checks) |
  | delete branch on merge, suggest updating branches | off |
  | web commit sign-off | not required |
  | ruleset on `main` | `tools/fabric/github-ruleset-main.json`: deletion and force-push refused; a pull request (merge commits only, no approval count); one CI check required, `ci-ok`, which fails unless `static`, `reuse`, `authority` (A 2026-12-25) and every `guards-and-suites` and `platform-smoke` leg succeeded (the AlmaLinux 10 leg runs nightly in `stripped-nightly.yml`, outside it (A 2026-11-21)); signed commits required. No merge queue, no branch protection beside it |
  | Actions | enabled, all actions allowed, SHA pinning not required; default workflow permissions read, may not approve pull requests |
  | secrets, variables, environments, self-hosted runners | one secret, `OPERATOR_DEPLOY_KEY`, an Actions and a Dependabot secret, referenced by the `authority` job alone (agent-fabric ADR-045 rule 7); no variables, environments or self-hosted runners (A 2026-12-25) |
  | code scanning | CodeQL default setup (actions, JavaScript/TypeScript, Python), weekly and on every PR |
  | secret scanning | on, with push protection, validity checks and non-provider patterns; AI detection off |
  | Dependabot security updates | off |
  | access | the repository's administrators; no teams, no webhooks |

  Everything the fabric's own CI runs is in the tree (`.github/workflows/ci.yml`,
  `tests/run.sh`, `policies/`); CodeQL's default setup and secret scanning
  are the GitHub-side exceptions, and `fabric-repo-settings` sets
  neither. The check names a PR reports are per matrix leg —
  `guards-and-suites (python, 3.13, 20)` and its siblings, `static`,
  `platform-smoke (…)`, cut by GitHub past a length — so the ruleset
  requires only `ci-ok`, the job that needs them all, and a leg renamed
  or added changes nothing there.
- Nothing on GitHub enforces rules 1, 2, 4 or 5 on agent-fabric; they are
  practice, given to every session in `git.md` (rule 9) and the pull-requests skill, and visible in the history.
- A managed project's CI checks this public repository out without a
  credential, at the commit its `fabric-ref` pins (ADR-011).
- A red scheduled run reaches a person as a job, not only the Actions tab:
  scheduled-red (`tools/fabric/github/scheduled_red.py`) adds one job to the
  list of the login that runs it for the newest completed scheduled run,
  naming in its title each failed job that no open job covers. A job covers
  the failed jobs its title names while it is in any state but `done` or
  `dropped`; a red after a drop or a done files a new job, and an open job for
  one failed job never hides another's (A 2026-12-28).

## 7. Future Evolution

- The note this record replaces said agent-fabric's commits go to `main`
  directly and gave the description ending "GZCoord" and a required-check
  context `ci / guards-and-suites`; the first no longer holds (§1), the
  second was changed on GitHub, the third is not a name GitHub reports.
  `fabric-repo-settings` now writes the live description.

## 8. Decision Status

Accepted and in force: the attribution ban, pull requests only, the
band, one open PR per agent and repository. The settings note is now a
stub pointing here.

## References

- `policies/pull-requests/SKILL.md` (the band, one open PR, the gate's
  conditions), `identities/prompt/git.md` (rule 9).
- `fabric-pr gate`, `tools/fabric/github/commit_class.py`,
  `fabric-pr review-status`, and their tests.
- `policies/ban_generated_by_attribution.sh`, `policies/githooks/commit-msg`.
- `fabric-repo-settings`, `.github/workflows/ci.yml`.
- `.agent-fabric/memory/fabric-coordinator/workflow/pr-band-accumulate.md`,
  `.agent-fabric/memory/fabric-coordinator/workflow/check-exit-status-not-pipe.md`.
- ADR-000 (P3), ADR-001 (ratification by merge), ADR-008 (attribution in
  user settings), ADR-011 (fabric-ref), ADR-018 (the commit-time guards).

## Amendments

The body above reads current; each change's full note is in [history/ADR-019-amendments.md](history/ADR-019-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-10-04 | `main` is protected | §5 rule 6, §6: a ruleset requires a pull request, the CI checks and signed commits; auto-merge on, so arming waits for green |
| 2026-10-05 | Eight or more arm without the owner's word, over sixteen too | §1, §5 rule 4: the owner's rulings of 2026-10-05; sixteen is batch-size advice only |
| 2026-10-05 | One required check | §5 rule 6, §6, §7: the ruleset requires CI's aggregate job `ci-ok` alone, in place of eleven per-leg names; the topics join the settings |
| 2026-10-06 | One open pull request per agent and repository | title, §2, §5 rule 2, §8: the limit is per repository; a branch in another repository is never addable |
| 2026-10-08 | Every commit declares its kind | §5 rule 3, §7: a `Kind:` trailer (`work` or `review-fix`) the commit-msg hook requires; the count reads it before the subject |
| 2026-10-08 | A folded pull request's review fixes are fixes | §5 rule 3: a PR closed unmerged with its head inside this range was folded in; its review fixes count as fixes here, not as follow-up work |
| 2026-10-09 | results.py reads a folded PR's review fixes | §5 rule 3: the after-the-fact split reads a fold too; the PR description's interim naming of a folded PR's fixes is withdrawn |
| 2026-10-09 | A push after the arming takes auto-merge off | §5 rule 5: an arming holds for its head; `.github/workflows/disarm-on-push.yml` takes auto-merge off an arming older than a push and comments |
| 2026-10-10 | Brand repositories commit straight to main | §5 rule 1: a project's arm.json `direct` names the roles that push to the default branch and the `pr_paths` that still need a pull request; policies/githooks/pre-push enforces it |
| 2026-10-11 | pre-push also checks signatures in every project | §5 rule 1: the hook refuses a push that adds an unsigned commit in any project; without `direct` it applies no other rule |
| 2026-10-19 | an arming authority's word beside the owner's | §5 rule 4: below the minimum or at the boundary, the role the repository's arming policy names may give the word, by AUTHORIZES or its own bound session; the review gate unchanged |
| 2026-11-01 | An arming is tied to its head by a status | §5 rule 5: `fabric-pr arm` posts `fabric/armed` on the gated sha; mode `auto` rulesets require it (`armed_status`, not `required_checks`); disarm-on-push keeps only an arming its new head carries, no longer compares times (audit F02) |
| 2026-11-03 | The owner's word as relayed is read | §5 rule 4: an `--authorization` beside a basis giving the owner's word under the minimum is checked (addressee, sender, PR, head) and recorded as the word relayed; before, it was dropped unread |
| 2026-11-05 | A decision record arms on the owner's ruling | §5 rule 1: a PR wholly of a direct project's `record_paths` arms on the owner's word without the review class, as the brand remit has said since 2026-09-17; lint holds its cases out of `pr_paths` and the boundary |
| 2026-11-10 | An arming is withdrawn on the record | §5 rule 5: `fabric-pr disarm` takes off `fabric/armed`, the queue entry and auto-merge and posts its basis; who may disarm is who may arm, never on `--any-owner` alone; the gate ignores `fabric/armed` as a check |
| 2026-11-12 | the record names no organisation's projects, counts or accounts | §5 rules 1, 4, 6, §6 access row, title: the direct projects and the counts are `policies/arming.json`'s; the merging account is the operator's; access is the repository's administrators |
| 2026-11-14 | under the minimum, bundle first | §2, §5 rule 4: an agent's queued jobs ride its open PR, whatever their topic, until it reaches the minimum; a word below it is for work that cannot wait |
| 2026-11-21 | the settings repositories and the no-CI word stay the owner's | §5 rule 4: a settings or operator repository names no arming authority; the no-CI word is never an authority's, a repository without CI gets direct mode or CI in its policy |
| 2026-11-21 | nobody waits idle on a word | §5 rule 4: the agent asks the arming authority the dry-run names by `REQUEST`, never the owner, and works on a job in another repository until the word arrives |
| 2026-11-21 | the AlmaLinux leg runs nightly | §6: the almalinux:10 platform leg leaves `ci.yml` and `ci-ok` for the scheduled `stripped-nightly.yml`; an EL 10 break merges green; scheduled-red files one job per workflow, so an open job for the stripped run hides it until python-dev-02's j176 |
| 2026-11-24 | a branch is refused past `commits.refuse_over` | §5 rule 4: counted from the branch's first commit, folds included; warned at `advice_over`; past `refuse_over` a commit needs an `Owner-Word:` trailer, checked by the hook, CI and the gate; sixteen stops being advice only |
| 2026-11-25 | the git rules are `git.md`, by hook | §5 rule 9: repository, operator and engine layers, first found whole; placeholders from the repository's merged policy; delivered by session start and on a working-copy change, `fabric-git-rules` for any harness; AGENTS.md and `team.md` give their git prose to it |
| 2026-12-05 | a fold or a sync is judged at its merge | §5 rule 4: only the branch's first-parent line is judged; a commit off it is admitted by the word on the merge that brings it, so an upstream sync longer than `refuse_over` takes one word; a fast-forwarded sync is judged commit by commit |
| 2026-12-10 | A record of documents commits straight to main too | §5 rule 1: direct mode is not only for brand copy; a repository one role keeps as a record of documents, with no build, declares it as well, its `pr_paths` adding the instruction files and `.agent-fabric/` (the owner, 2026-12-10) |
| 2026-12-12 | an EL 10 red is filed while another stripped job is open | §6: scheduled-red's marker names the failed job since #681 (python-dev-02's j176), so an open job for one job of `stripped-nightly.yml` no longer hides the other's red; the 2026-11-21 row's gap is closed |
| 2026-12-25 | ci-ok needs the authority job, and the repository has one secret | §6 settings table: `ci-ok` needs `authority`, the job ADR-045 rule 7 moved the operator's read into; the settings row names `OPERATOR_DEPLOY_KEY`, which it said was none since step D (j452) |
| 2026-12-28 | A scheduled-red job is closed by done or dropped, and §6 says so | §6, new bullet: scheduled-red files one job per red scheduled run naming each failed job no open job covers, and a job covers the failed jobs it names in any state but `done` or `dropped`, so a red after a drop files a new job; the notes of 2026-11-21 and 2026-12-12 said only "open" (#462 F2) |
