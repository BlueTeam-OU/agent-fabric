#!/usr/bin/env python3
"""tools/fabric/github/arm.py — arm auto-merge on a pull request with the
gates the managed projects put before the arming applied by the tool, not
by memory (ADR-019's count rule; `fabric-pr arm` runs it). Ported from
the first managed project's tools/gh/arm.sh, whose test is the oracle
(ADR-040 §5 rules 3–5); what was that project's own — the security-boundary paths and the classes that
arm under the floor without asking — is now the project's arm.json.

CONTRACT, frozen from the bash (ADR-040 §5 rule 3), its argv amended
since (agent-fabric #92): a boundary is waived only on the waiver role
holder's message, so --no-boundary alone — the bash's form — is now a
usage error, on a PR with no boundary file too, where a waiver of
nothing wrote a false record; and --basis may be left out of a --dry-run
(agent-fabric #676), which then says whom to ask or that a basis is all
a real arm still needs, and shows no comment.
  argv      <pr-number> --basis "<one line>"
            [--boundary | --no-boundary "<why>" --waiver <message-id|seq>]
            [--authorization <message-id|seq>]
            [--defer "<review-head8>:F<n>" "<why>"]...
            [--defer-job j<n> "<why>"]...
            [--any-owner] [--dry-run] [-h|--help]
            --no-boundary and --waiver come together; either alone is
            usage (exit 2)
  env       AGENT_FABRIC_PR_GATE (the count reader, run as a program),
            AGENT_FABRIC_PR_REVIEW_STATUS (the review reader, run as a
            program), AGENT_FABRIC_PR_SESSION (<host>/<login>),
            AGENT_FABRIC_ARM_CONFIG (an arm.json used instead of the
            project's), AGENT_FABRIC_GZCOORD_INBOX (the inbox, run as a
            program: <it> --replay <id> --json), AGENT_FABRIC_CTL
            (fabric-ctl, run as a program: <it> <login> presence
            --json), AGENT_FABRIC_WHOAMI (fabric-whoami, run as a
            program: <it> --json; the role of this session by its
            binding), AGENT_FABRIC_JOBS (fabric-jobs, run as a program:
            <it> list --all --json, <it> show <id> --json),
            AGENT_FABRIC_REVIEW_POSTERS (who besides the PR's author posts
            a counted review; gate 4c; on an app's PR the account gh acts
            as is added), AGENT_FABRIC_ROOT
  stdout    `arm: ` lines — what each gate found, and the watcher line
            (none for a PR that merged on the arming)
  stderr    `arm: REFUSED #N — <why>` on a refusal; `arm: <why>` when a
            question could not be answered, or on a usage error
  exit      0 read back armed, queued or merged, each on the head the
            gates read, or that head found in the base branch while the
            PR still reads open or cannot be read back (or, with
            --dry-run, would arm); on a
            direct repository only merged; 1 refused — the
            reason is the last line; 2 gh / pr-gate / pr-review-status /
            the project's arm.json / the relay / fabric-ctl / fabric-whoami
            / the role catalogue / fabric-jobs / the PR's reviews could
            not answer, the read-back is idle with the head not in the base,
            closed or on another head (on a direct repository, anything
            but merged), or usage

THE WAIVER:
the security-boundary gate is waived only on a message from the holder
of the project's waiver role, read from this login's journal or the
relay (gzcoord-inbox --replay) and checked here, never
on the caller's say-so. Read only when a boundary matched: on a PR that
matched none the waiver is said, not read, and not recorded. It is
refused (exit 1) unless ALL of —
  - the replay says it is addressed to this session, and its TO is this
    session's own <host>/<login>: a BROADCAST or a TO-ROLE is not a
    waiver given to this session;
  - its type is DECISION or REPLY;
  - its sender is a <host>/<login>, its FROM says the same, and it is
    not this session's own login (no self-waiver); a row counts only with
    the sender its carrier verified (sender_verified), never with a
    claimed one, so a row the relay brought (unverified) is refused;
  - it carries the metadata line the approver writes on purpose,
        WAIVES: <owner>/<repo>#<n>@<head sha, 8 or more hex>
    naming this repository (case-insensitive), this PR, and a prefix of
    its CURRENT head — a message that only mentions the PR, a decline
    included, waives nothing, and an approval of one head arms no other;
  - fabric-ctl's presence of that login, on that host, reports the
    role arm.json's `waiver_role` names — the fabric's record of the
    login's binding, never the message's ROLE line.
Unanswerable (exit 2, nothing posted): the replay not giving its JSON
(not in the journal and the relay down, no such message, a refused
token), a waiver with no
MESSAGE-ID, fabric-ctl not answering for the login, and an arm.json
whose waiver_role is missing while a waiver is asked, or is not a role
of identities/roles/catalog.json. The arming comment records "Boundary
gate waived by <login> (<message-id>): <why>". A boundary that is NOT
waived still needs the review of the head and no open thread, and,
under the policy's boundary minimum (commits.boundary_min, 8 by default) work commits, the owner's word, or where
the policy names commits.boundary_authority that role holder's --authorization (THE ARMING POLICY below).

THE ARMING POLICY (tools/fabric/github/arm_policy.py; the 8 and the 16 in the gates below are its defaults): the
fleet's policies/arming.json with the repository's file in its client's settings repository over it. Read before
the count rule, and a policy or a comparison with GitHub's settings that cannot be read is exit 2, never the
default. A repository in mode owner-only is not armed here; one in mode direct has no server-side rule to arm under
(auto-merge off, no ruleset), so the same gates end in an immediate gh pr merge, without --auto, on the head
they read; there every PR, boundary or not and waived or not, needs the review of its head and no open
thread, and a head with no check at all merges on that review alone — except a record PR, which needs the
owner's ruling in place of the review and merges with no check on that ruling alone (THE RECORD PATH below). A difference between the policy and GitHub in how a merge is held (auto-merge off, a ruleset or required check missing or changed) is a refusal; in which
merge methods are allowed, advisory. The minimum is the stated class's, else the author's role's (the
Fabric-Role trailer every commit of the PR carries, when they agree and fabric-ctl's presence of the login the
branch is named for reports that role bound, as a waiver's sender is checked; presence that cannot say is exit 2),
else commits.min; a boundary change gets
max(commits.min, commits.boundary_min) whatever role or class; commits.below_min "refuse" is a refusal the owner's
word does not lift; the merge method is the policy's; a repository with no required check, and every direct
repository whatever its policy lists, is armed only with every check on the head green, except a direct
repository whose policy names no required check and whose head has no check at all, which merges on its review.

AUTHORIZATION (the policy's authority role: commits.boundary_authority for a security-boundary change,
commits.below_min_authority for any other PR — THE WORD OF A ROLE UNDER THE MINIMUM below): a PR under its minimum
arms without the owner's word on `--authorization <MESSAGE-ID|seq>`: a DECISION or REPLY sent TO this session
(never a broadcast or a role address), from another login whose presence (fabric-ctl, never the ROLE line) reports
that role, carrying
        AUTHORIZES: <owner>/<repo>#<n>@<head sha, 8 or more hex>
for this repository, PR and current head. The same checks and exit codes as a waiver; unlike a waiver it drops no
gate: the head's review and the open threads are judged first, whatever it says. A policy with no boundary_authority
refuses it for a security-boundary change; one with no below_min_authority does not read it for any other PR, which
then needs the owner's word. The comment records who authorized it and the message. Beside a basis that gives the
owner's word on a PR under its minimum it is that word as relayed: read and checked the same way but for the role (the
owner holds none), it can only refuse, and the comment records who relayed it. arm.json's waiver_role stays the
waiver's.
THE WORD OF A ROLE UNDER THE MINIMUM (the owner, 2026-10-19). A PR under its minimum arms without the owner's word on
the word of the policy's authority role: commits.boundary_authority for a security-boundary change,
commits.below_min_authority for any other PR (each a role slug, absent: none). Two ways, neither the PR's own
author's unless commits.authority_own_prs is true (default false; the owner's choice per repository): (a) the
--authorization above, from a holder of that role; (b) this session holding the role by its binding (fabric-whoami,
never a message's ROLE line), with the basis "<role>'s word" — the phrase is the claim and the binding is the check,
as "the owner's word" is the owner's claim — and with --any-owner when the PR is another session's (gate 2), always
where authority_own_prs is false. The review gate, the open threads and the green checks stand either way;
commits.below_min "refuse" is not lifted by either. A refusal names the role, the holders running now and the basis.

WHAT THIS DOES NOT PROVE: a row counts only with a sender its carrier
verified, equal to FROM (the owner's D4, 2026-11-13; the relay's rows,
whose sender is the poster's claim, count for nothing since W15). Beyond
that the check stops a mistake (the wrong message, the wrong PR, a
decline, a stale head, a role not held), not a forger: a session able to
forge a waiver can run gh pr merge itself. A signed waiver is a protocol
question, not this tool's.

THE PROJECT'S RULES, projects/<id>/integration/gh/arm.json, found from
this clone's remote as trial.json is (or AGENT_FABRIC_ARM_CONFIG):
  boundary.paths    a regular expression, matched CASE-INSENSITIVELY
                    against each changed file: the project's
                    security-boundary list in path form. Over-matching
                    costs a review; under-matching costs a boundary.
  boundary.exempt   a regular expression for the files dropped BEFORE
                    the pattern is applied (documentation, tooling — a
                    wording PR on a privacy ADR says "regime" in its
                    filename: a managed project's PR #886, re-review
                    finding 1).
  boundary.cases    paths that must stay boundary: a case the patterns
                    miss is exit 2, never a judgement (lint also refuses
                    one dropped without boundary.retired's why and word).
  classes           {"<class>": "<regex every changed file must match>"}:
                    the classes the project lets arm under the floor
                    without the owner's word, stated in the PR body as
                    "Class: <class>". None is a project that has none.
  waiver_role       the catalogue slug whose holder may waive the
                    boundary gate: [a-z0-9][a-z0-9-]*, and a role of
                    identities/roles/catalog.json. Optional; a waiver
                    asked of a project without one, or with one that is
                    not a catalogue role, is exit 2.
  direct            optional: {"roles": [...], "pr_paths": "<regex>",
                    "cases": [...], "record_paths": "<regex>",
                    "record_cases": [...]}. A holder of one of `roles` pushes
                    straight to the project's default branch, unless a
                    file the pushed commits change matches `pr_paths`
                    (case-insensitive) or has the executable mode (100755),
                    and unless the push rewrites the branch (it must
                    fast-forward): those still come by pull request.
                    `cases` are paths that must need a PR; lint refuses
                    one pr_paths misses. Optional `not_cases` are the
                    opposite floor, paths that must go direct (a design
                    token, a key visual; not a decision record, which the
                    pre-push hook refuses direct under `record_paths`); lint refuses
                    one pr_paths matches. The push rule is policies/githooks/
                    pre-push's (a direct push has no PR to arm; agent-fabric
                    ADR-019 §5 rule 1), which also refuses a direct push that
                    changes, deletes or renames (either name) a file matching
                    `record_paths`: a record goes by PR; fabric-pr arm reads only
                    `record_paths` (case-insensitive) and pr_paths, and only
                    where the repository's arming policy is direct: THE
                    RECORD PATH below. `record_cases` are lint's.

THE RECORD PATH (agent-fabric ADR-019 §5 rule 1, A 2026-11-05): on a
repository whose policy mode is direct, a PR is a record PR when every
changed file (a rename by both names) matches direct.record_paths, and none
matches direct.pr_paths or the security boundary (boundary.paths minus
exempt; --boundary forces the gates), and every file it leaves at the head
is a regular file (mode 100644, read from GitHub's tree of the head). A
tree that cannot be read whole, or record_paths that cannot be compiled,
is said and judged as no record, every gate applying, as pr-gate judges
it. The owner's ruling is its approval: gate 4 reads no review-class review of it and gate 4b asks no
engine, and gate 5 arms it only on the owner's word in the basis, at any
count — no authority role's word stands in (commits.below_min_authority is
not read), and an --authorization beside the word is read as that word
relayed, its AUTHORIZES head checked. Its unresolved threads (gate 4),
gate 4c, commits.below_min "refuse" and the checks (gate 6) stand. The
comment adds "Record path: no review-class review (agent-fabric ADR-019
rule 1, A 2026-11-05)". A PR with any other file takes every gate.
A project with no arm.json is exit 2: a boundary the tool cannot read is
never judged absent.

GATE 4c (REQUEST 01a18fe0; #437 review 1): a finding open in any review
chain refuses (arm_findings), --defer "<review-head8>:F<n>" "<why>"
lifting one; then a blocked job of this login on the head branch refuses,
unless every one of its blockers has cleared (fabric-jobs list --json
`cleared`: true), which waits on nothing and is said. A parked job keeps
the branch it started on, so a wait on another PR reads here as well: the
default stays refuse, and --defer-job j<n> "<why>" lifts that one job,
recorded in the comment as --defer is; one naming no blocked job on the
branch is refused.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gh  # noqa: E402
import git  # noqa: E402
import review_brief  # noqa: E402
import roots  # noqa: E402
from github import arm_findings, arm_policy, common, evidence, landed, pr_gate, repo_policy, review_coverage, review_posters as posters_of  # noqa: E402
# The rules' names stay importable from here, where the oracle and callers
# reach them as arm.<name>.
from github.arm_rules import (  # noqa: E402, F401
    RECORD_NOTE, Refused, Unanswered, config_path, has_no_ci_word, has_owner_word, head_lines, head_modes, load_config,
    load_record_rules, record_pr, stated_class, unmet_supply)

FABRIC = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))

HELP = """Arm auto-merge on a PR — with the gates the project puts before the
arming applied by the tool, not by memory.

  fabric-pr arm <pr-number> --basis "<one line>" [options]

What it refuses, in order, and why:
  1. a PR that is not OPEN, or is a draft;
  2. another session's PR — the head branch's <host>/<login> prefix
     is not this session's (the lane rule: never arm, retarget or
     merge a PR you did not open; --any-owner overrides, for the
     owner's own hand, or for a holder of the policy's authority role
     arming on its own word — way (b) of THE WORD OF A ROLE UNDER THE
     MINIMUM above);
  3. a body that names an AWAITING-SUPPLY with no range line for that
     login — supply asked for and not folded (fabric-pr owed-supply lists
     these; the caller arms never with its own REQUEST unanswered);
  4. a SECURITY-BOUNDARY change without the REVIEW CLASS'S review of
     the CURRENT head, or with an unresolved review thread, at any
     count (its owner's word is the count rule's, gate 5). Read from fabric-pr review-status --json: a
     `blind.rows` entry whose commit_sha8 is the head, and
     `unresolved_threads` 0 ("no open P1 or P2"); a missing field or a
     null count is exit 2, never a pass. Its exit status is NOT the
     gate: exit 0 means ANY counted review, an empty thread-reply review
     included. The boundary is read from the changed files against the
     project's patterns (projects/<id>/integration/gh/arm.json in
     agent-fabric). --boundary forces the gate on. --no-boundary
     <reason> --waiver <message-id|seq> waives it, on a message from the
     holder of the project's waiver role (arm.json "waiver_role") that
     this login's journal holds (a row only with the sender its carrier
     verified; a relay row is refused): a DECISION or REPLY sent TO this login (not a
     broadcast, not a role), from another login, carrying the line
         WAIVES: <owner>/<repo>#<n>@<head sha, 8+ hex>
     for this repository, this PR and its CURRENT head, from a sender
     fabric-ctl presence reports holding the role — never the message's
     ROLE line. Any of those not so is refused; a replay or fabric-ctl
     that cannot answer, or a message with no MESSAGE-ID, is exit 2.
     The comment records who waived it, the message
     and the reason. A PR that matches no boundary ignores a waiver.
     On a direct repository every PR needs that review, except a RECORD
     PR (every file a record under arm.json's direct.record_paths, a
     regular file, outside pr_paths and the boundary; a head tree that
     cannot be read is said and is no record): it needs only no
     unresolved thread, and arms on the owner's word alone (gate 5; THE
     RECORD PATH above, agent-fabric ADR-019 rule 1, A 2026-11-05);
  4b. the review engines (the policy's `reviews`: ["claude"] in the fleet's
     default; an engine in `additional_reviews` never blocks): EVERY PR,
     ["claude"] alone included and a waived boundary too, needs a review of the CURRENT head by each engine named, claude's
     being the review class's `fabric-pr post-review --model fable` and codex's
     one posted with --model codex,
     and no unresolved review thread (an open P1 or P2 of either engine). The
     refusal opens with the line fabric-pr gate and fabric-pr counts print too,
     "review=claude ✗ codex ✓ (head 6bc0ad18)" ("head reviewed: " opens it only
     when every required engine is there; an additional one with neither its
     review nor its marker reads "codex absent"), and names the engine missing.
     `boundary_reviews` adds engines for a
     security-boundary change not waived; agent-fabric ADR-053 rule 6.
     A record PR (gate 4) asks no engine.
     An engine in `additional_reviews` is asked too, never required: its
     review of the head, or its unavailable marker for that exact head
     (posted when it cannot run: "codex unavailable (allowance)" on the
     line), lets the arm proceed, and the basis says it armed without it;
     with neither it is absent, and the arm proceeds on the required
     reviews ("codex: absent, no review or marker on <head>" in the output
     and the basis). Its open P1 or P2 still blocks. The marker counts only as the first line of a review
     object on the head, from the account a blind review counts from.
  4d. a change to the review machinery (agent-fabric ADR-065 §5 rule 8): a PR
     whose changed files meet review_brief.REVIEW_MACHINERY needs, for each
     engine gate 4b required (reviews, and boundary_reviews for a boundary not
     waived; never an additional one), a review of the CURRENT head among the
     ones 4b counts whose marker's engine= is a clean commit that the default
     branch on origin contains, in the engine root (in this clone only where
     the engine root's default branch cannot be found). A dirty or unknown engine, one
     not on that branch, and a marker with no engine (posted before the rule)
     do not count. Only the owner's word in the --basis arms past it, and the
     comment says so; no waiver and no --authorization stand in. A PR that
     changes no such path is said and not asked; a record PR is not asked,
     nor a PR of another repository than the one the engine root's origin
     names (an origin that cannot be read asks every one).
  4c. a finding left open in ANY review chain, not only the latest: every
     review object whose first line is the v2 marker, from an account the
     blind review counts from (the PR's author, AGENT_FABRIC_REVIEW_POSTERS,
     on an app's PR the account gh acts as), read oldest first; a review whose base= is an earlier one's head=
     continues its chain, any other starts one. A `Finding:` stays open until
     a LATER review's `Judgement:` of its label says fixed or not-real, unless that review's
     coverage block marks the finding's path "not read" and the path is in its range (then the judgement
     counts as absent and the finding is named NOT_REVIEWED) (the
     latest judgement wins; it goes to the newest earlier finding of that
     label in its own chain, then in earlier chains). Every open finding
     refuses, at any P-level, named by review id, head, label, level, path
     and summary. An adjudication (fabric-pr post-review's, based on the head
     a finding was raised on, judgements only) closes the findings raised on
     that head, in whichever round. A review with no body, no machine lines or a malformed one
     is unknown and refuses too. The remedy: a re-review on that chain, whose
     body carries a line `Supersedes: <id of the unparsed review>` (a later
     v2 review of a trusted account lifts an unparsed one only), or
     --defer "<review-head8>:F<n>" "<why>", which lifts that one finding and
     goes into the comment; a --defer naming no open finding is refused.
     Then this login's jobs (fabric-jobs list --all --json, show for a job
     the list gives no branch): a BLOCKED job whose branch is the PR's head
     ref refuses, naming it and its blocker. A blocked job whose blockers have
     all cleared (`cleared`: true) waits on nothing: said, not refused. A job
     keeps the branch it started on when it is parked, so a wait on another
     PR reads here too: --defer-job j<n> "<why>" lifts that one job and goes
     into the comment; one naming no blocked job on the branch is refused.
     Another login's PR (--any-owner): its jobs are not readable here, said
     and not refused (and a --defer-job has nothing to lift: refused);
  5. the count rule (fabric-pr gate's classifier; the 8 and the 16 here are
     the default numbers of the repository's arming policy, tools/fabric/
     github/arm_policy.py: the fleet's, with the settings repository's file for
     the repository over it; one that cannot be read is exit 2): 8 or more arms at the
     review gate; at or over commits.advice_over the branch should have landed before
     more was added (said, not refused; gate 5b refuses what lacks its Owner-Word); under
     8 is armed on the owner's word — the --basis must carry the phrase
     "owner's word" — or, where the policy names commits.below_min_authority,
     that role's (THE WORD OF A ROLE UNDER THE MINIMUM above) — EXCEPT a class the project's arm.json lets arm at
     the gate (none, in a project that declares none; a class arms at its own
     minimum, one for the older form, and under it only on the owner's word or the role commits.below_min_authority
     names), STATED in the PR body
     ("Class: <class>") and confirmed by the changed files; a stated
     class the files contradict is refused, not trusted. A
     security-boundary change under 8 needs the owner's word whatever
     class it states (or, where the policy names commits.boundary_authority, that role holder's
     --authorization or word; any other PR under its minimum, the commits.below_min_authority's: THE WORD OF A ROLE
     UNDER THE MINIMUM above); at 8 or more it needs none, boundary or not. A waived boundary is judged as no boundary.
     A record PR (gate 4) arms only on the owner's word, at any count: no role's word or authorization stands in, and
     an --authorization beside the word is read as it relayed.
     (8 and 16 are the default numbers; the policy's, read as THE ARMING POLICY above, are the ones applied.)

  5b. a branch past commits.refuse_over (the live policy's) with a commit on its
     first-parent line (a fold or a sync at its merge) that raised its count and
     carries no `Owner-Word: <YYYY-MM-DD> "<words>"` trailer
     (agent-fabric ADR-019 §5 rule 4): refused naming each such commit; no basis
     lifts it, the owner's word at arming is not the trailer on the commit;

  6. the checks, on a repository with no required check (and on a direct one): every check on the head
     must be green. A direct repository whose policy names no required check merges with no check on
     the head. A PR-mode repository (auto, queue) with no required check and no CI at all reads
     "none-yet" and is refused; the owner's word for that is its own phrase, "owner's no-CI word"
     in the --basis (the owner's word of the count rule does not stand in for it, nor it for that),
     and it lifts the gate only when GitHub answers 404 for .github/workflows on the PR's base
     branch and the PR changes no file under .github/workflows/ (a rename's old name included): CI
     that exists, or that the PR adds, is waited for. A red, pending or unreadable check is refused
     with or without it; any other answer for the workflows directory is exit 2. The comment then says
     "No CI: <base> has no workflow...". Where it is not needed (a direct repository, a required check,
     green checks) it is said so and not read: no No CI sentence is added, the basis is posted as given.

Then: reads the PR's head again and refuses when it is not the head the gates read (pr-gate's own read of
the head included: a count of another head is no count of this one); posts the policy's armed_status
(always fabric/armed, the one name disarm-on-push reads; none where a repository sets it null), state success, on that head — the
check an auto repository's ruleset requires, so a head pushed after this arming waits for an arming
of its own, and the one disarm-on-push keeps an arming by; posts the arming basis as a comment ("Arming basis: <text> —
<W> work commits, head <sha>"; a security boundary armed at 8 or more
without the owner's word adds a sentence saying so), runs `gh pr merge <n> --merge --auto
--match-head-commit <head>` (--squash or --rebase where the policy's method is that; no --auto on a direct
repository, which merges at once and has no watcher line) — pinned to the head the gates read — and prints the
watcher line to run — it is not started here, because
a watcher must be the SESSION's child for its exit to be the
session's callback. The PR is then read back, and the read-back decides, also
when gh pr merge failed: GitHub can merge a PR on a call that reports failure. When --auto is refused as
"is in clean status" and the PR reads open on the head with nothing armed or queued, the same merge runs once
without --auto (a repository whose mode is auto; never queue or direct), and the PR is read back again.
A PR that reads open, or cannot be read, while its head is in the base branch
just fetched (git merge-base --is-ancestor) has merged, and the PR API is lagging.

Options:
  --basis "<text>"      the one-line arming basis; required, but for --dry-run
  --boundary            treat as a security-boundary change regardless of paths
  --no-boundary "<why>" waive the boundary gate, with --waiver; the reason goes in the comment
  --waiver <id|seq>     the waiver role holder's message (MESSAGE-ID or relay seq)
  --authorization <id|seq>  the policy's authority role holder's message (AUTHORIZATION above), for a PR under its minimum
  --any-owner           arm a PR whose branch is not this session's
  --defer "<head8>:F<n>" "<why>"  lift one open finding of gate 4c (repeatable); recorded in the comment
  --defer-job j<n> "<why>"  lift one blocked job of gate 4c whose wait is not this PR's (repeatable); recorded in the comment
  --dry-run             evaluate every gate, arm nothing, post nothing; --basis may be
                        left out, and the count gate then says the minimum and whom to ask
  --repo <owner/name|project>  the PR's repository, whose arm.json and policy apply, not the cwd checkout's

Exit codes:
  0  armed or merged (or, with --dry-run, would arm — given a --basis, when none was)
  1  refused — the reason is the last line
  2  gh / pr-gate / pr-review-status / arm.json / the relay / fabric-ctl /
     fabric-whoami / the role catalogue / fabric-jobs could not answer, or usage

Environment: AGENT_FABRIC_PR_GATE, AGENT_FABRIC_PR_REVIEW_STATUS,
AGENT_FABRIC_PR_SESSION, AGENT_FABRIC_ARM_CONFIG,
AGENT_FABRIC_GZCOORD_INBOX, AGENT_FABRIC_CTL, AGENT_FABRIC_WHOAMI,
AGENT_FABRIC_JOBS, AGENT_FABRIC_REVIEW_POSTERS."""


WORKFLOWS = ".github/workflows"


def why_not_no_ci(repo: str, base: str, files: list[str]) -> str | None:
    """Why the no-CI word does not apply (the base has a workflow, or the PR adds one), None when it holds. Only
    GitHub's 404 for the directory says "no CI": any other error or shape is Unanswered. An empty answer (gh.api
    reads it as None) is no answer, so a flag, not None, carries the 404."""
    if not base:
        raise Unanswered("cannot tell which branch the PR targets, so whether it has CI")
    try:
        listing, absent = gh.api(f"repos/{repo}/contents/{WORKFLOWS}?ref={urllib.parse.quote(base, safe='')}"), False
    except gh.GhError as e:
        if e.status != 404:
            raise Unanswered(f"cannot read {WORKFLOWS} on {base}: {e.reason}") from None
        listing, absent = None, True
    if not absent:
        if isinstance(listing, list) and listing:
            return (f"{base} has workflows: none-yet is a check not reported yet, and the owner's no-CI word"
                    " does not stand in for CI that exists")
        raise Unanswered(f"cannot read {WORKFLOWS} on {base}: the answer is not a list of files")
    added = [f for f in files if f.startswith(f"{WORKFLOWS}/")]
    if added:
        return f"this PR adds CI: wait for its checks ({head_lines(added)})"
    return None


def say(msg: str) -> None:
    print(f"arm: {msg}", flush=True)


ROLE_TRAILER = re.compile(r"^Fabric-Role:[ \t]*([a-z][a-z0-9-]*)[ \t]*$", re.M)
# GitHub cuts a status description at 140 characters.
ARMED_DESCRIPTION = "Armed through fabric-pr arm: this head passed its gates"
# gh's text when GitHub declines --auto on a PR that needs no waiting (enablePullRequestAutoMerge).
CLEAN_STATUS_REFUSAL = "is in clean status"
# The merge method as the flag gh takes: a fixed table, not the policy's text put into an argument.
MERGE_FLAGS = {"merge": "--merge", "squash": "--squash", "rebase": "--rebase"}


def author_role(repo: str, num: str) -> str | None:
    """The role the pull request's own commits are stamped with (the Fabric-Role trailer the commit-msg hook adds
    to every commit an account makes): the one role of its non-merge commits, or None when there are none, none
    carries a trailer, or they name several. A role is a minimum the repository may lower for it, so the answer is
    None unless it is certain. Raises Unanswered when GitHub cannot list the commits."""
    try:
        listed = evidence.PrEvidence(repo, num).commits()
        # A role is not read from a part of the commits.
        if isinstance(listed, evidence.Incomplete):
            return None
        roles = set()
        for c in listed:
            if len(c.get("parents") or []) > 1:
                continue
            # The trailer block: the message's last paragraph, where the commit-msg hook writes it.
            found = ROLE_TRAILER.findall(str((c.get("commit") or {}).get("message") or "").rstrip().split("\n\n")[-1])
            if not found:
                return None
            roles.update(found)
    except (gh.GhError, AttributeError, TypeError):
        raise Unanswered(f"cannot list #{num}'s commits to read the author's role") from None
    return roles.pop() if len(roles) == 1 else None


# ── the project's rules ──────────────────────────────────────────────


# ── readers run as programs: the seams the oracle mocks ──────────────

def program(env: str, default: str) -> list[str]:
    """A reader that is a program of its own: the env override, else the default path."""
    return [os.environ.get(env) or default]


def fabric_pr(env: str, verb: str) -> list[str]:
    """A reader that is a `fabric-pr` verb of this checkout (ADR-040 §5
    rule 7), or the env override, which stays one program."""
    return [os.environ[env]] if os.environ.get(env) else common.fabric_pr_verb(FABRIC, verb)


def run_reader(head: list[str], args: list[str], timeout: int = 600) -> tuple[int, str]:
    try:
        r = subprocess.run([*head, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout)
    except OSError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, ""
    return r.returncode, r.stdout


# ── the gates ────────────────────────────────────────────────────────


ADDRESS = re.compile(r"[a-z0-9._-]+/[a-z0-9._-]+")
# The line an approver writes on purpose: a message that only mentions the
# PR — "I do NOT waive #7" included — waives nothing (review of 0c2498a,
# F1), and the head it names ties the approval to the code it was given
# for (F2).
WAIVES = re.compile(r"([\w.-]+/[\w.-]+)#(\d+)@([0-9a-fA-F]{8,40})")
SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")


def catalogue_roles(what: str) -> set:
    """The role slugs of identities/roles/catalog.json; Unanswered when it cannot be read (`what` is what asked)."""
    try:
        with open(roots.role_catalog(), encoding="utf-8") as fh:
            return {r.get("id") for r in json.load(fh).get("roles", []) if isinstance(r, dict)}
    except (OSError, ValueError, AttributeError) as e:
        raise Unanswered(f"the role catalogue could not be read to check {what} ({type(e).__name__}: {e})") from None


def waiver_role_checked(role: str | None) -> str:
    """arm.json's waiver_role, a slug the catalogue holds; anything else is
    unanswerable — a misspelt role would refuse every waiver as the
    approver's fault (review of 0c2498a, F5)."""
    if not role:
        raise Unanswered("a boundary waiver was asked, and this project's arm.json names no waiver_role — nobody"
                         " can be checked as holding it")
    roles = catalogue_roles("waiver_role")
    if not SLUG.fullmatch(role) or role not in roles:
        raise Unanswered(f"arm.json's waiver_role {role!r} is not a role of identities/roles/catalog.json")
    return role


def authority_role_checked(role: str | None, repo: str, key: str = "boundary_authority") -> str:
    """The policy's commits.<key> (boundary_authority, below_min_authority), a slug the catalogue holds. None is a
    refusal's business (the caller says the policy names none); one the catalogue lacks is unanswerable, as a
    misspelt waiver_role is."""
    if not role:
        raise Unanswered(f"{repo}'s arming policy names no {key}")
    roles = catalogue_roles(key)
    if not SLUG.fullmatch(role) or role not in roles:
        raise Unanswered(f"{repo}'s arming policy names the {key} {role!r}, which is not a role of identities/roles/catalog.json")
    return role


def session_role(session: str) -> str:
    """The role this session is bound to, as fabric-whoami reports it (the binding, never a message's ROLE line), or
    "" for a session bound to none. Unanswered when whoami cannot say, or says it for another address than the
    session arming: a role read for someone else is not this session's."""
    rc, out = run_reader(program("AGENT_FABRIC_WHOAMI", os.path.join(FABRIC, "bin", "fabric-whoami")), ["--json"], timeout=30)
    try:
        me = json.loads(out)
    except ValueError:
        me = None
    if rc != 0 or not isinstance(me, dict):
        raise Unanswered(f"fabric-whoami could not say which role this session holds (exit {rc})")
    if me.get("address") != session:
        raise Unanswered(f"fabric-whoami answers for {me.get('address')}, not for {session}: the role of this session cannot be read")
    role = me.get("role")
    return role if isinstance(role, str) else ""


def author_of(branch: str) -> str:
    """The login a pull request's branch is named for (<host>/<login>/<what>), or "" when it is not so named. It is
    the only evidence of authorship there is: every account commits under one git author and one GitHub login, so a
    session that names its own branch for another login is believed, here as in the --authorization path."""
    m = re.fullmatch(r"[a-z0-9._-]+/([a-z0-9._-]+)/.+", branch)
    return m.group(1) if m else ""


def holders_running(role: str) -> tuple[list[str], list[str], str]:
    """(logins whose presence reports `role` with a session running now, accounts that did not answer, "") or
    ([], [], why the fleet could not be read). The fabric keeps no list of which login holds a role (an account's
    binding is its own state), so an account with no session running is not found here, and one that did not
    answer may be the holder."""
    rc, out = run_reader(program("AGENT_FABRIC_CTL", os.path.join(FABRIC, "bin", "fabric-ctl")), ["all", "presence", "--json"], timeout=120)
    rows = []
    for line in out.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("account"), str):
            rows.append(row)
    if not rows:
        return [], [], f"fabric-ctl all presence exit {rc}"
    running, silent = [], []
    for r in rows:
        p = r.get("presence")
        if r.get("status") != "ok" or not isinstance(p, dict) or p.get("status") != "ok":
            silent.append(r["account"])
        elif p.get("online") is True and p.get("role") == role:
            running.append(r["account"])
    return sorted(running), sorted(silent), ""


def ask_a_holder(role: str, field: str, repo: str, num: str, head: str, option: str, exclude: tuple = ()) -> str:
    """Who to ask for what a message can give, and the line to ask for: a refusal that a role's holder could lift
    says so (the owner, 2026-10-11). `exclude` are logins whose message would be refused (the arming login, the
    pull request's author): they are not named."""
    running, silent, why = holders_running(role)
    others = [a for a in running if a not in exclude]
    refused = len(others) != len(running)
    running = others
    article = "an" if role[:1] in "aeiou" else "a"
    unanswered = f"; {', '.join(silent)} did not answer and may hold it" if silent else ""
    if why:
        who = f"{article} {role} holder (who holds it could not be read: {why})"
    elif running:
        who = f"{article} {role} holder with a session running now ({', '.join(running)}){unanswered}"
    else:
        who = (f"{article} {role} holder (no {'other ' if refused else ''}holder has a session running now, and the fabric keeps no list of an offline"
               f" account's role: fabric-coordinator knows who holds it{unanswered})")
    return (f"ask {who} to send you, TO this session, a DECISION or REPLY carrying `{field}: {repo}#{num}@{head[:8]}`, then"
            f" give its id with {option} <id>")


OWNER_WORD = "ask the owner: their word (\"arm <n>\", relayed to you) goes in the basis as \"the owner's word\""


def authority_known(role: str) -> bool:
    """Whether the policy's authority role is a role of the catalogue. An unreadable catalogue is Unanswered, not
    False: "not a role" sends the agent to the owner, which an unanswered read does not justify (review 0b3aece7)."""
    return bool(SLUG.fullmatch(role)) and role in catalogue_roles("authority")


def lift_hint(authority: str | None, key: str, repo: str, num: str, head: str, session: str, author: str, own_prs: bool,
              *, another_holder: bool = False) -> str:
    """Whom to ask for the word a count gate wants: the policy's authority role with the holders running now, the
    line to ask for and the basis a holder arms on; the owner only where the policy names no authority, or one that is
    not a role. another_holder: the session asking is the PR's author, refused under authority_own_prs false before
    its role is read, so the arming route is offered to another holder only — offered to this session, it would be
    the refusal again."""
    if not authority:
        return OWNER_WORD
    if not authority_known(authority):
        return f"the policy names the {key} {authority!r}, which is not a role of identities/roles/catalog.json: {OWNER_WORD}"
    ask = ask_a_holder(authority, "AUTHORIZES", repo, num, head, "--authorization", (session.split("/")[-1], *(() if own_prs else (author,))))
    # A holder arming on its own word arms another session's PR, which gate 2 refuses without --any-owner; only where
    # authority_own_prs lets the author hold the role can that PR be the holder's own.
    flag = f"--basis \"{authority}'s word\" (and --any-owner, on a PR not its own)" if own_prs \
        else f"--any-owner --basis \"{authority}'s word\""
    # No owner fallback here: where the policy names an authority the agent asks it, never the owner (ADR-019 rule 4,
    # A 2026-11-21); ask_a_holder says who knows the holders when none is running.
    if another_holder:
        return f"{ask}; that holder arms it from its own session, {flag}"
    return f"{ask}; or, in a session that holds {authority}, {flag}"


def verify_grant(ref: str, num: str, repo: str, head: str, session: str, role: str, refuse, *, word: str, field: str,
                 author: str = "") -> tuple[str, str]:
    """(login, message-id) of a message that grants what `word` is (a "waiver" carrying WAIVES, an "authorization"
    carrying AUTHORIZES) for this repository, PR and head, from another login whose presence reports `role`, or
    Refused / Unanswered. Every refusal is a fact of the message or of the fabric's record; a question neither
    could answer is never read as a refusal or a pass. A row counts only with the sender its
    carrier verified, equal to FROM (the owner's D4, 2026-11-13); the relay authenticates no sender, so a row it brought is
    refused (W15). A refusal of the message
    says whom to ask for another. `author` is the login of the pull request's own branch, when the grant may not
    be the author's (an authorization; a waiver has always been allowed to be)."""
    option = "--waiver" if field == "WAIVES" else "--authorization"

    def deny(why: str):
        """The refusal, with whom to ask for a message that would hold."""
        if not role:
            return refuse(f"{why} — ask whoever relayed the owner's word to send you, TO this session, a DECISION or REPLY"
                          f" carrying `{field}: {repo}#{num}@{head[:8]}`, or arm on the basis alone without {option}")
        return refuse(f"{why} — {ask_a_holder(role, field, repo, num, head, option, (session.split('/')[-1], author))}")
    rc, out = run_reader(program("AGENT_FABRIC_GZCOORD_INBOX",
                                 os.path.join(FABRIC, "bin", "gzcoord-inbox")),
                         ["--replay", ref, "--json"], timeout=120)
    try:
        msg = json.loads(out)
    except ValueError:
        msg = None
    # The replay exits 0 with {"addressed": true, ...} for a message
    # addressed to this session and 2 with {"addressed": false} for one
    # that is not; any other failure (no such message, a relay that did
    # not answer, a refused token) prints no JSON object. A status and an
    # object that disagree are an answer of a shape it never gave.
    if not isinstance(msg, dict) or (rc, msg.get("addressed")) not in ((0, True), (2, False)):
        raise Unanswered(f"the {word} {ref} could not be read from the journal or the relay"
                         f" (gzcoord-inbox --replay exit {rc})")
    if not msg["addressed"]:
        raise deny(f"the {word} {ref} is not addressed to this session")
    meta = msg.get("metadata") if isinstance(msg.get("metadata"), dict) else {}
    mid = meta.get("MESSAGE-ID")
    if not isinstance(mid, str) or not mid:
        # The comment names the message by its id; a seq is the relay's
        # position, not the message (review of 0c2498a, F6).
        raise Unanswered(f"the {word} {ref} carries no MESSAGE-ID — the arming comment could not name it")
    # A broadcast or a role address is "addressed" to every holder; the message
    # is given to the session that arms (review of 0c2498a, F3).
    if meta.get("TO") != session:
        raise deny(f"the {word} {ref} is not sent TO {session} "
                     f"({'TO ' + meta['TO'] if meta.get('TO') else 'a broadcast or a role address'})")
    if msg.get("type") not in ("DECISION", "REPLY"):
        raise deny(f"the {word} {ref} is a {msg.get('type')}, not a DECISION or REPLY")
    sender = str(msg.get("sender") or "")
    # Every row counts on the sender its carrier verified, equal to FROM. The relay vouched for no sender (a row it
    # brought is unverified, a replay older than W3 names no carrier), so such a row is refused with the rest: the
    # relay is no longer a way to grant (W15, gate 2).
    carrier = msg.get("carrier")
    # A verification that no carrier made is an absent value read as a verified one: the carrier is named too.
    if not (isinstance(carrier, str) and carrier) or msg.get("sender_verified") is not True:
        raise deny(f"the {word} {ref} was carried by {carrier or 'no carrier'} from {sender or 'nobody'},"
                   f" a sender it did not verify — a grant counts only with a sender its carrier verified")
    if not ADDRESS.fullmatch(sender) or meta.get("FROM") != sender:
        raise deny(f"the {word} {ref} was carried by {carrier} from the verified sender {sender or 'nobody'}"
                   f" but says FROM {meta.get('FROM')}")
    # The login, not the address: the same login on another host is the
    # same agent, and the message is another agent's (re-review of b1a8e41).
    if sender.split("/", 1)[1] == session.split("/", 1)[-1]:
        raise deny(f"the {word} {ref} is from {sender}, the login arming: a {word} is another login's")
    if author and sender.split("/", 1)[1] == author:
        raise deny(f"the {word} {ref} is from {sender}, the pull request's own author: an {word} is another login's")
    m = WAIVES.fullmatch(str(meta.get(field) or "").strip())
    if not m:
        raise deny(f"the {word} {ref} has no {field}: {repo}#{num}@<head sha> line — a message that mentions"
                     f" the PR {'waives' if field == 'WAIVES' else 'authorizes'} nothing")
    if m.group(1).lower() != repo.lower() or m.group(2) != num:
        raise deny(f"the {word} {ref} {field} {m.group(1)}#{m.group(2)}, not {repo}#{num}")
    if not head.lower().startswith(m.group(3).lower()):
        raise deny(f"the {word} {ref} {field} head {m.group(3)}, and #{num}'s head is now {head[:12]}"
                     f" — an approval of one head arms no other")
    host, login = sender.split("/", 1)
    if not role:
        return login, mid
    held = held_role(host, login, f"the {word}")
    if held != role:
        raise deny(f"the {word} {ref} is from {login}, who holds {held or 'no role'}, not {role}")
    return login, mid


def presence_of(login: str, what: str) -> tuple[str, str]:
    """(host, role) fabric-ctl's presence reports for `login` (role "" for none) — the fabric's record, never a line a
    message or a commit carries. Unanswered when presence cannot say (`what` is what it checks)."""
    rc, out = run_reader(program("AGENT_FABRIC_CTL", os.path.join(FABRIC, "bin", "fabric-ctl")),
                         [login, "presence", "--json"], timeout=120)
    try:
        row = json.loads(out.strip().splitlines()[0]) if rc == 0 and out.strip() else None
    except ValueError:
        row = None
    p = row.get("presence") if isinstance(row, dict) else None
    if (not isinstance(p, dict) or row.get("status") != "ok" or p.get("status") != "ok"
            or row.get("account") != login or not row.get("host")):
        raise Unanswered(f"fabric-ctl could not say which role {login} holds (presence, exit {rc}) — {what}"
                         f" cannot be checked")
    return str(row["host"]), str(p.get("role") or "")


def held_role(host: str, login: str, what: str) -> str:
    """The role presence reports `login` on `host` bound to ("" for none). Unanswered when presence cannot say, or
    places the login on another host — an answer about another account, named as that, not as a silent presence."""
    at, role = presence_of(login, what)
    if at != host:
        raise Unanswered(f"presence places {login} on {at}, not {host} — {what} cannot be checked")
    return role


def role_bound(role: str, branch: str) -> str | None:
    """`role`, the PR's commits' Fabric-Role trailer, when the login its branch is named for (<host>/<login>/…) is
    bound to it by presence, as a waiver's sender is; else None, said. The trailer is text a committer can type and
    the commit-msg hook keeps a typed one, so a minimum lowered for a role is taken only on the fabric's record of
    who holds it (reviews of BlueTeam-OU/agent-fabric-settings#8 F2, gzapi-org/agent-fabric-settings#7 §3). The
    branch name is typed too: this stops a mistake, not a forger. Unanswered when presence cannot say."""
    m = re.fullmatch(r"([a-z0-9._-]+)/([a-z0-9._-]+)/.+", branch)
    if not m:
        say(f"the commits say Fabric-Role: {role}, and the branch {branch} names no <host>/<login>/… to check it"
            f" against: the repository's minimum, not the role's")
        return None
    host, login = m.groups()
    at, held = presence_of(login, f"the role {role} the commits carry")
    if at != host:
        say(f"the commits say Fabric-Role: {role}, and the branch names {host}/{login}, but presence places {login}"
            f" on {at}: the repository's minimum, not the role's")
        return None
    if held != role:
        say(f"the commits say Fabric-Role: {role}, and {login}, whose branch it is, holds {held or 'no role'}:"
            f" the repository's minimum, not the role's")
        return None
    return role


def verify_waiver(waiver: str, num: str, repo: str, head: str, session: str, role: str | None,
                  refuse) -> tuple[str, str]:
    """(login, message-id) of a waiver that holds, or Refused / Unanswered (verify_grant, for WAIVES)."""
    return verify_grant(waiver, num, repo, head, session, waiver_role_checked(role), refuse, word="waiver", field="WAIVES")


def review_status(num: str) -> dict | None:
    """pr-review-status --json for #num: its object, or None for an answer that is not JSON (each field read from it
    fails closed: never "no review" nor zero threads). Unanswered on its exit 2."""
    rc, out = run_reader(fabric_pr("AGENT_FABRIC_PR_REVIEW_STATUS", "review-status"), [num, "-q", "--json"])
    if rc == 2:
        raise Unanswered(f"pr-review-status could not answer for #{num} (exit 2)")
    # The --json object is the reader's documented contract; the report's layout is not.
    try:
        return json.loads(out)
    except ValueError:
        return None


def unresolved_count(rs: dict | None, num: str) -> int:
    """The unresolved review threads pr-review-status counted; Unanswered for a null (its lookup failed) or no count."""
    unresolved = rs.get("unresolved_threads") if isinstance(rs, dict) else None
    if not isinstance(unresolved, int) or isinstance(unresolved, bool):
        raise Unanswered(f"pr-review-status reported no unresolved_threads count for #{num} (null: the lookup"
                         f" failed) — cannot judge the open findings")
    return unresolved


def check_engines(num: str, head: str, engines: list[str], refuse, additional: list[str] = ()) -> str:
    """Refuse until every engine in `engines` has a review of `head` and no review thread is open (an open P1 or P2 of
    either engine is an unresolved thread, as in the review-class gate). The refusal names the engine missing. An
    engine in `additional` never blocks (agent-fabric ADR-055 rule 8): one with neither a review of `head` nor its
    unavailable marker for it is absent — a failed run, a timeout, never run — and the arm proceeds on `engines` (#264
    F1). Returns what the basis records of an additional engine that could not run or is absent, or ""."""
    rc, out = run_reader(fabric_pr("AGENT_FABRIC_PR_REVIEW_STATUS", "review-status"), [num, "-q", "--json"])
    if rc == 2:
        raise Unanswered(f"pr-review-status could not answer for #{num} (exit 2)")
    try:
        rs = json.loads(out)
    except ValueError:
        rs = None
    rows = rs.get("blind", {}).get("rows") if isinstance(rs, dict) and isinstance(rs.get("blind"), dict) else None
    if not isinstance(rows, list):
        raise Unanswered(f"pr-review-status --json carried no blind.rows for #{num} — cannot judge the review engines")
    marked = rs.get("unavailable", {}).get("rows", []) if isinstance(rs.get("unavailable", {}), dict) else None
    if not isinstance(marked, list):
        raise Unanswered(f"pr-review-status --json carried an unavailable that is not {{rows: [...]}} for #{num}")
    have = arm_policy.engines_on_head(rows, head)
    out_of = {e: why for e, why in arm_policy.engines_unavailable(marked, head).items() if e in additional and e not in have}
    summary = arm_policy.review_summary(have, engines, head, additional=list(additional), unavailable=out_of)
    for engine in engines:
        if engine not in have:
            # A command the operator can run as written: the PR and the head are in scope (#283 round 4).
            how = (f"`fabric-review --engine codex {num} REQUEST` with a ranged request ending at {head}; it posts"
                   f" its own review") if engine == "codex" \
                else (f"the review class on a brief of a range ending at {head}, then `fabric-pr post-review {num}`"
                      f" with its report")
            raise refuse(f"review={summary}: this repository's arming policy requires a review by the {engine} engine of"
                         f" the current head {head}, and there is none (a review of an older head does not count): run"
                         f" {how}, then arm (engines required: {', '.join(engines)})")
    absent = [e for e in additional if e not in have and e not in out_of]
    unresolved = rs.get("unresolved_threads")
    if not isinstance(unresolved, int) or isinstance(unresolved, bool):
        raise Unanswered(f"pr-review-status reported no unresolved_threads count for #{num} (null: the lookup"
                         f" failed) — cannot judge the open findings")
    if unresolved != 0:
        raise refuse(f"{unresolved} unresolved review thread(s) on a PR that needs the {', '.join(engines)} review(s):"
                     f" answer and resolve them first (no open P1 or P2 from either engine)")
    say(f"review={summary}, and no unresolved thread")
    for engine, why in out_of.items():
        say(f"the {engine} engine could not run on {head[:8]} ({why}): arming on the required review(s) alone")
    for engine in absent:
        say(f"{engine}: absent, no review or marker on {head[:8]}: arming on the required review(s) alone")
    return " ".join([*(f"The {e} engine could not run on head {head[:8]} ({why}): armed on the {', '.join(engines)}"
                       f" review alone." for e, why in out_of.items()),
                     *(f"{e}: absent, no review or marker on {head[:8]}: armed on the {', '.join(engines)} review alone."
                       for e in absent)])


def check_review_machinery(repo: str, num: str, head: str, files: list[str], engines: list[str], basis: str,
                           refuse) -> str:
    """Gate 4d (agent-fabric ADR-065 §5 rule 8): a PR whose changed files meet review_brief.REVIEW_MACHINERY needs, for
    each engine in `engines` (gate 4b's required ones; an additional engine is never required), a review of `head`
    among pr-review-status's blind rows, the ones 4b counts, whose marker's engine is a clean commit of the default
    branch on origin as the engine root holds it, the PR's clone answering only where the engine root's cannot be
    found (review_brief.engine_problem, the reading post-review applies). A marker with no engine, posted
    before the rule, is missing. Only the owner's word in the basis arms past it, as gate 5 reads that word: no
    waiver and no authorization stand in, since what is in doubt is the review that would judge them. Returns what
    the comment records of an arming on that word, or "". Only a PR of the engine's own repository is judged
    (review_brief.machinery_applies): elsewhere the set's paths name nothing that reviews."""
    if not review_brief.machinery_applies(repo):
        say(f"gate 4d: {repo} is not the engine's repository (its root's origin), so agent-fabric ADR-065 §5 rule 8"
            " is not asked")
        return ""
    if not review_brief.touches_machinery(files):
        say("gate 4d: no review-machinery path changed, so the engine that rendered the review is not asked")
        return ""
    rs = review_status(num)
    rows = rs.get("blind", {}).get("rows") if isinstance(rs, dict) and isinstance(rs.get("blind"), dict) else None
    if not isinstance(rows, list):
        raise Unanswered(f"pr-review-status --json carried no blind.rows for #{num} — cannot judge gate 4d")
    clone = review_coverage.clone_for(repo)
    short: list[str] = []
    for engine in engines:
        on_head = [r for r in rows if isinstance(r, dict) and r.get("commit_sha8") == head[:8]
                   and r.get("engine", "claude") == engine]
        problems = [review_brief.engine_problem(r.get("engine_commit"), fallback=clone) for r in on_head]
        if not on_head or all(problems):
            short.append(f"{engine}: " + (problems[-1] if problems else f"no review of {head[:8]}"))
    if not short:
        say(f"gate 4d: the review-machinery change has each engine's review ({', '.join(engines)}) of {head[:8]}"
            " rendered by a clean commit of the default branch")
        return ""
    if has_owner_word(basis):
        say(f"gate 4d: NOT MET ({'; '.join(short)}): arming on the owner's word in the basis")
        return (f"Gate 4d (agent-fabric ADR-065 §5 rule 8) armed on the owner's word: no review of head {head[:8]}"
                f" rendered by a clean commit of the default branch ({'; '.join(short)}).")
    raise refuse(f"gate 4d: #{num} changes the review machinery ({head_lines([f for f in files if review_brief.touches_machinery([f])])}),"
                 f" and its review of {head[:8]} does not count under agent-fabric ADR-065 §5 rule 8 — {'; '.join(short)}:"
                 f" render the brief again from a clean control plane at main, review, post it, then arm; only the owner's"
                 f" word in --basis arms past it")


def review_posters() -> set[str]:
    """AGENT_FABRIC_REVIEW_POSTERS as pr-review-status binds it. Unreadable is exit 2 here, never none: fewer
    trusted accounts is fewer reviews read, and a finding in an unread review would arm."""
    try:
        posters = json.loads(os.environ.get("AGENT_FABRIC_REVIEW_POSTERS") or "[]")
    except ValueError:
        posters = None
    if not isinstance(posters, list) or not all(isinstance(x, str) for x in posters):
        raise Unanswered("AGENT_FABRIC_REVIEW_POSTERS is not a JSON array of logins: the reviews gate 4c reads cannot be told")
    return set(posters)


def check_open_findings(repo: str, num: str, pr: dict, defers: list, refuse) -> str:
    """Gate 4c (arm_findings): refuse on every finding open in any chain and every review read as nothing, at any
    P-level; a --defer lifts one named finding, and one naming no open finding is refused, so a typo cannot pass.
    Returns what the comment records of the deferrals, or ""."""
    author = str((pr.get("author") or {}).get("login") or "")
    try:
        trusted = set(posters_of.for_pr(pr.get("author"), review_posters())) | ({author} if author else set())
    except gh.GhError as e:
        raise Unanswered(f"cannot read the account this session posts as ({e.reason}): #{num} is an app's, and gate 4c"
                         f" reads its reviews from that account") from None
    try:
        reviews = gh.api(f"repos/{repo}/pulls/{num}/reviews?per_page=100", paginate=True)
    except gh.GhError as e:
        raise Unanswered(f"cannot list #{num}'s reviews ({e.reason}): gate 4c reads every chain") from None
    if not isinstance(reviews, list):
        raise Unanswered(f"#{num}'s reviews did not read as a list: gate 4c reads every chain")
    range_records = review_coverage.range_reader(review_coverage.clone_for(repo))
    got = arm_findings.read(reviews, trusted, range_records)
    if got.unknown:
        ids = ", ".join(got.supersedable)
        raise refuse(f"{len(got.unknown)} review(s) whose findings cannot be read — {'; '.join(got.unknown[:3])}"
                     f"{f' (and {len(got.unknown) - 3} more)' if len(got.unknown) > 3 else ''}: an unread review is unknown,"
                     f" never clean; " + (f"review again, and post that review with a line `Supersedes: <review-id>` naming the"
                                          f" unread one (ids that can be named: {ids})" if ids else
                                          "a body or id the API did not return is its answer to ask again"))
    still = got.open
    lifted = []
    for what, key, why in defers:
        hit = [f for f in still if arm_findings.matches(f, key)]
        if not hit:
            raise refuse(f"--defer {what} names no open finding (open: "
                         f"{', '.join(f'{f.head[:8]}:{f.label}' for f in still) or 'none'}): a deferral must name one")
        still = [f for f in still if f not in hit]
        lifted += [(f, why) for f in hit]
    if still:
        named = "; ".join(f"{f.label} | {f.level} | {f.path} | {f.summary} (review {f.review_id}, raised on head"
                          f" {f.head[:8]}, its chain now at {got.chains[f.chain][:8]})"
                          + ((f" NOT_REVIEWED: review {f.not_reviewed_by} judged it fixed or not real, but gate 4c could"
                              f" not read that review's range (run arm from a clone of {repo} that has its commits)"
                              if f.range_unknown else
                              f" NOT_REVIEWED: review {f.not_reviewed_by} judged it fixed or not real but its coverage did"
                              f" not read {f.path}, so it closes nothing; a review that reads it, or that marks it"
                              f" read where its range deletes it, must judge it (ADR-065 rule 5)")
                             if f.not_reviewed_by else "") for f in still[:5])
        rest = still[5:]
        more = (f" (and {len(rest)} more, {sum(1 for f in rest if f.not_reviewed_by)} of them NOT_REVIEWED)"
                if rest else "")
        raise refuse(f"{len(still)} finding(s) open in a review chain — {named}{more}: a re-review on that chain"
                     f" (base = the chain's head) or an adjudication (base = the head it was raised on, judgements only)"
                     f" judging each fixed or not-real, or --defer \"<head8>:F<n>\" \"<why>\"")
    for f, why in lifted:
        say(f"finding {f.head[:8]}:{f.label} ({f.level}, review {f.review_id}) DEFERRED: {why}")
    say(f"no finding open across {got.reviews} review(s) in {len(got.chains)} chain(s)"
        f"{f', {len(lifted)} deferred' if lifted else ''}")
    return " ".join(f"Deferred {f.head[:8]}:{f.label} ({f.level}, review {f.review_id}): {why}." for f, why in lifted)


def check_jobs(branch: str, session: str, any_owner: bool, defer_jobs: list, refuse) -> str:
    """Gate 4c, its jobs half: refuse while a job of this login whose branch is the PR's head ref is blocked on a
    blocker not cleared. Another login's PR (--any-owner) has jobs this login cannot read: said, not refused. A
    --defer-job lifts one such job, and one naming no blocking job is refused, so a typo cannot pass. Returns what
    the comment records of the lifted jobs, or ""."""
    if not branch.startswith(f"{session}/"):
        say(f"jobs: not read — {branch} is another login's, whose jobs this login cannot read")
        if defer_jobs:
            raise refuse(f"--defer-job {defer_jobs[0][0]} names no blocked job: {branch}'s jobs are not read here")
        return ""
    jobs_cmd = program("AGENT_FABRIC_JOBS", "fabric-jobs")
    rc, out = run_reader(jobs_cmd, ["list", "--all", "--json"])
    try:
        jobs = json.loads(out) if rc == 0 else None
    except ValueError:
        jobs = None
    if not isinstance(jobs, list):
        raise Unanswered(f"fabric-jobs list --all --json could not answer (exit {rc}): a blocked job on {branch} cannot be told")
    blocking, cleared = [], []
    for job in jobs:
        if not isinstance(job, dict) or job.get("state") != "blocked":
            continue
        jid = str(job.get("id") or "")
        on = job.get("branch") if "branch" in job else None
        if on is None:
            # The list leaves the key out where a job has none recorded; show is its whole record.
            rc, shown = run_reader(jobs_cmd, ["show", jid, "--json"])
            try:
                on = (json.loads(shown) if rc == 0 else None) or {}
            except ValueError:
                on = None
            if not isinstance(on, dict):
                raise Unanswered(f"fabric-jobs show {jid} --json could not answer (exit {rc}): its branch cannot be told")
            on = on.get("branch")
        if on != branch:
            continue
        # `cleared` is true only when every checkable blocker has cleared; false, null (none told yet) or absent (a
        # free-text blocker) all still wait.
        if job.get("cleared") is True:
            cleared.append(jid)
        else:
            blocking.append(job)
    for jid in cleared:
        say(f"jobs: {jid} on {branch} is blocked, but every blocker has cleared: it waits on nothing")
    lifted = []
    for jid, why in defer_jobs:
        hit = [j for j in blocking if str(j.get("id")) == jid]
        if not hit:
            raise refuse(f"--defer-job {jid} names no blocked job on {branch} (blocked: "
                         f"{', '.join(str(j.get('id')) for j in blocking) or 'none'}): a deferral must name one")
        blocking = [j for j in blocking if j not in hit]
        lifted += [(hit[0], why)]
    if blocking:
        job = blocking[0]
        more = f" (and {len(blocking) - 1} more: {', '.join(str(j.get('id')) for j in blocking[1:])})" if len(blocking) > 1 else ""
        raise refuse(f"job {job.get('id')} on {branch} is blocked — {job.get('blocked_on') or 'no blocker recorded'}{more}:"
                     f" the work it waits on is not in this head; unblock it (fabric-jobs), or, when its wait is not"
                     f" this PR's, --defer-job {job.get('id')} \"<why>\"")
    for job, why in lifted:
        say(f"job {job.get('id')} on {branch} DEFERRED: {why}")
    say(f"jobs: none blocked on {branch}{f', {len(lifted)} deferred' if lifted else ''}")
    return " ".join(f"Deferred job {job.get('id')} ({job.get('blocked_on') or 'no blocker recorded'}): {why}."
                    for job, why in lifted)


def arm(argv: list[str]) -> int:
    num = basis = no_boundary = waiver = authorization = ""
    boundary = any_owner = dry = False
    defers: list[tuple[str, tuple[str, str], str]] = []
    defer_jobs: list[tuple[str, str]] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--defer":
            what, why = (argv[i + 1:i + 3] + ["", ""])[:2]
            key = arm_findings.defer_key(what)
            if key is None:
                raise Unanswered(f"--defer needs \"<review-head8>:F<n>\" \"<why>\", not '{what}' (try --help)")
            if not why.strip() or why.startswith("--"):
                raise Unanswered(f"--defer {what} needs the reason, the next argument")
            defers.append((what, key, why.strip()))
            i += 3
            continue
        if a == "--defer-job":
            jid, why = (argv[i + 1:i + 3] + ["", ""])[:2]
            if not re.fullmatch(r"j[1-9][0-9]*", jid):
                raise Unanswered(f"--defer-job needs j<n> \"<why>\", not '{jid}' (try --help)")
            if not why.strip() or why.startswith("--"):
                raise Unanswered(f"--defer-job {jid} needs the reason, the next argument")
            defer_jobs.append((jid, why.strip()))
            i += 3
            continue
        if a == "--basis":
            basis = argv[i + 1] if i + 1 < len(argv) else ""
            i += 2
            continue
        if a == "--boundary":
            boundary = True
        elif a == "--no-boundary":
            no_boundary = argv[i + 1] if i + 1 < len(argv) else ""
            if not no_boundary:
                raise Unanswered("--no-boundary needs the reason")
            i += 2
            continue
        elif a == "--waiver":
            waiver = argv[i + 1] if i + 1 < len(argv) else ""
            if not waiver or waiver.startswith("-"):
                raise Unanswered("--waiver needs the waiver's MESSAGE-ID or relay seq")
            i += 2
            continue
        elif a == "--authorization":
            authorization = argv[i + 1] if i + 1 < len(argv) else ""
            if not authorization or authorization.startswith("-"):
                raise Unanswered("--authorization needs the authorization's MESSAGE-ID or relay seq")
            i += 2
            continue
        elif a == "--any-owner":
            any_owner = True
        elif a == "--dry-run":
            dry = True
        elif a in ("-h", "--help"):
            print(HELP)
            return 0
        elif a.startswith("-"):
            raise Unanswered(f"unknown option '{a}' (try --help)")
        else:
            if num or not re.fullmatch(r"[0-9]+", a):
                raise Unanswered("one PR number, then options (try --help)")
            num = a
        i += 1
    if not num:
        raise Unanswered("the PR number is required")
    no_basis = not basis
    if no_basis:
        if not dry:
            raise Unanswered('--basis "<one line>" is required — the arming comment is the record')
        # A dry run posts no comment, so it needs no record: without a basis it carries no word, and the count gate
        # says the minimum and whom to ask (git.md and the pull-requests skill cite a bare `fabric-pr arm --dry-run`).
        basis = "(dry run: no basis given)"   # carries no word; never shown as a comment (no_basis below)
    if boundary and no_boundary:
        raise Unanswered("--boundary and --no-boundary contradict")
    if bool(no_boundary) != bool(waiver):
        raise Unanswered('--no-boundary "<why>" and --waiver <message-id|seq> come together: a boundary is waived'
                         " only on the waiver role holder's message (try --help)")
    if not shutil.which("gh"):
        raise Unanswered("gh is required")

    def refuse(why: str) -> Refused:
        return Refused(f"REFUSED #{num} — {why}")

    try:
        repo = gh.this_repo()
    except gh.GhError as e:
        raise Unanswered(f"cannot read the repository: {e.reason}") from None
    try:
        pr = json.loads(gh.run(["pr", "view", num, "--json", "number,state,isDraft,headRefName,headRefOid,baseRefName,body,title,author"],
                               what=f"gh pr view {num}"))
    except (gh.GhError, ValueError):
        # The repository named: from another project's checkout, #N is looked for in the cwd's (2026-10-18).
        raise Unanswered(f"cannot read #{num} in {repo} (gh pr view failed; --repo names another repository)") from None
    owner, name = repo.split("/", 1)
    state, branch = str(pr.get("state")), str(pr.get("headRefName") or "")
    head, title, body = str(pr.get("headRefOid") or ""), str(pr.get("title") or ""), str(pr.get("body") or "")
    base = str(pr.get("baseRefName") or "")

    # 1. open, not a draft
    if state != "OPEN":
        raise refuse(f"it is {state}, not open")
    if pr.get("isDraft") is True:
        raise refuse("it is a draft")

    # 2. this session's PR
    session = pr_gate.session_prefix()
    if not branch.startswith(f"{session}/"):
        if not any_owner:
            raise refuse(f"its branch {branch} is not this session's ({session}/…): never arm another session's PR"
                         " (--any-owner for the owner's own hand, or for a holder of the policy's authority role arming on"
                         " its word)")
        say(f"arming another session's PR on --any-owner ({branch})")

    # 3. AWAITING-SUPPLY with no range line
    unmet = unmet_supply(body)
    if unmet:
        raise refuse(f"the body names AWAITING-SUPPLY {', '.join(unmet)} with no range line for it — supply asked for"
                     " and not folded; fold, add the range line, then arm")

    # The project's rules are read only now: gates 1–3 hold for any
    # project, and refuse without them.
    boundary_re, exempt_re, classes, waiver_role = load_config(config_path())
    # The count rule's numbers are the repository's arming policy (arm_policy.py): the fleet's, with the settings
    # repository's file for this repo over it. One that cannot be read is exit 2, never the default: a default more
    # permissive than the repository's own would arm what it meant to hold.
    try:
        policy = arm_policy.with_classes(arm_policy.load(repo), {c: r.pattern for c, r in classes.items()})
    except (arm_policy.PolicyError, arm_policy.PolicyUnavailable) as e:
        raise Unanswered(f"the arming policy for {repo} cannot be read ({e}); the count rule is not applied to a guess") from None
    # The mode first: some repositories are not armed at all.
    if policy["mode"] == "owner-only":
        raise refuse(f"{repo}'s arming policy is owner-only: fabric-pr arm never arms it and no word changes that; the mode must"
                     f" change in the repository's file in its client's settings repository (or the owner merges it by hand)")
    # GitHub's side must be what the policy says it is: arming on a repository whose ruleset lost its required
    # check, or whose auto-merge is off, would rely on rules that are not there. A difference in which merge
    # methods are allowed (the repository's allow_*_merge fields, or a ruleset that allows the policy's method and more) is
    # said and does not stop the arming; a ruleset without the policy's method does. One that cannot be
    # read is exit 2, never "no difference".
    try:
        found = repo_policy.check(repo, policy)
    except repo_policy.Unreadable as e:
        raise Unanswered(f"{repo}'s GitHub settings cannot be compared with its arming policy ({e})") from None
    for line in found:
        if line.endswith("(advisory)"):
            say(f"arming policy, advisory: {line[:-len(' (advisory)')]}")
    hard = repo_policy.blocking(found)
    if hard:
        raise refuse(f"{repo}'s GitHub settings differ from its arming policy — {'; '.join(hard[:3])}"
                     f"{f' (and {len(hard) - 3} more)' if len(hard) > 3 else ''} — fabric-repo-policy plan shows all of it")
    min_work = policy["commits"]["min"]
    # A policy that raises the minimum above the default advice size does not make every PR "too big".
    advice_over = max(policy["commits"]["advice_over"], min_work)
    # The classes are the policy's, whole: its regex and its minimum go together (the project's arm.json classes
    # ride under it as {paths, min: 1}, and one the policy states wins).
    classes = {name: re.compile(spec["paths"]) for name, spec in policy["commits"]["classes"].items()}

    # 4. the security boundary. The changed files come from the paginated
    # REST list, not `gh pr view --json files`, which stops at 100 — a
    # boundary path past the 100th file would otherwise hide (a managed project's PR #886
    # review, pre-existing in gh).
    # A rename is judged by both of its names: a file moved OUT of a
    # boundary directory and edited on the way is a boundary change, and
    # GitHub names it by where it ended up (previous_filename is the
    # other; review of this port, pre-existing in the bash it was ported from).
    try:
        listed = evidence.PrEvidence(repo, num).files()
        if not isinstance(listed, evidence.Incomplete):
            files = [f.get("filename", "") for f in listed]
            files += [f["previous_filename"] for f in listed if f.get("previous_filename")]
    except (gh.GhError, AttributeError, TypeError):
        raise Unanswered(f"cannot list #{num}'s files") from None
    # At the cap the list is a part of the change: the boundary, the class and the no-CI checks below would each
    # judge only that part, so none of them is read from it (external review F08).
    if isinstance(listed, evidence.Incomplete):
        raise Unanswered(f"#{num} lists {listed.count} files, GitHub's cap: the list may be cut, so neither the boundary"
                         f" nor a class can be read from it; split the PR, or the owner merges it by hand")
    boundary_files = [f for f in files if not (exempt_re and exempt_re.search(f)) and boundary_re.search(f)]
    is_boundary = False
    if boundary:
        is_boundary = True
        say("security boundary: forced by --boundary")
    elif boundary_files:
        is_boundary = True
        say(f"security boundary: {len(boundary_files)} changed file(s) match — {head_lines(boundary_files)}")
    else:
        say("not a security-boundary change by its paths")
        if waiver:
            say(f"no boundary matched: the waiver {waiver} is not needed, not read, and not recorded")
    waived_by = ""
    boundary_unwaived = False
    # A direct repository merges at once (no --auto, no ruleset holding the merge), so every PR
    # there needs the review of its head and no open thread, boundary or not (review of #212, F1),
    # except a record PR, whose review is the owner's ruling (below).
    direct = policy["mode"] == "direct"
    # A record PR on a direct repository (agent-fabric ADR-019 §5 rule 1, A 2026-11-05): the owner's ruling is its
    # approval, so gates 4 and 4b ask no review of it and gate 5 asks the owner's word whatever the count. Any file
    # that is not a plain record (another path, a pr_paths one, a boundary one, an executable) takes every gate.
    record = False
    if direct and not is_boundary:
        try:
            record, not_record = record_pr(listed, load_record_rules(config_path()), boundary_re, exempt_re,
                                           lambda paths: head_modes(repo, head, paths))
        except Unanswered as e:
            # No record is the side that keeps every gate, and pr-gate's record_of reads an unread tree the same way:
            # an exit 2 here would leave a reviewed record-shaped PR unarmable while GitHub's tree read fails (#488 F2).
            record, not_record = False, f"whether it is a record PR could not be read ({e}): judged as any other"
        if record:
            say(f"record path: every changed file is a record under direct.record_paths — {head_lines(files)}")
        elif not_record != "this project's arm.json names no direct.record_paths":
            say(f"not a record PR: {not_record}")
    if record:
        unresolved = unresolved_count(review_status(num), num)
        if unresolved != 0:
            raise refuse(f"a record PR with {unresolved} unresolved review thread(s): answer and resolve them first")
        say("record path: no review-class review is asked of the head (the owner's ruling is its approval), and no"
            " unresolved thread")
    elif is_boundary or direct:
        if is_boundary and waiver:
            login, mid = verify_waiver(waiver, num, repo, head, session, waiver_role, refuse)
            waived_by = f"Boundary gate waived by {login} ({mid}): {no_boundary}."
            say(f"boundary gate WAIVED by {login}, {waiver_role} ({mid}): {no_boundary}")
        # A waiver lifts the boundary's gate only; on a direct repository the PR still merges at once,
        # so its head's review and threads are read whatever the waiver says (re-review of #212, 1).
        if direct or not (is_boundary and waiver):
            rs = review_status(num)
            rows = rs.get("blind", {}).get("rows") if isinstance(rs, dict) and isinstance(rs.get("blind"), dict) else None
            if not isinstance(rows, list):
                raise Unanswered(f"pr-review-status --json carried no blind.rows for #{num} — cannot judge the review-class review")
            # The review class's review is the claude engine's; a Codex review of the head is the second
            # engine's, counted by gate 4b only (review of #220, F1).
            if "claude" not in arm_policy.engines_on_head(rows, head):
                # An independent or automated review is not the boundary's
                # review: the reader counts any non-author review object
                # (a managed project's PR #930 blind review, F1).
                what = "a security-boundary change" if is_boundary else "a PR on a direct repository (merged at once)"
                raise refuse(f"{what} with no review-class review of the current head: dispatch the"
                             f" review class on a brief of a range ending at {head}, then `fabric-pr post-review {num}`"
                             f" with its report, then arm (an independent or automated review does not count here)")
            unresolved = unresolved_count(rs, num)
            if unresolved != 0:
                what = "a security-boundary change" if is_boundary else "a PR on a direct repository (merged at once)"
                raise refuse(f"{what} with {unresolved} unresolved review thread(s): answer and"
                             f" resolve them first (no open P1 or P2)")
            say(f"the current head {head} has the review class's review, and no unresolved thread")
            # Its owner's word follows the count (gate 5): only under the repository's minimum (8
            # by default), and there no class stands in for it.
            boundary_unwaived = is_boundary and not waiver

    # 4b. the review engines the policy requires (ADR-053 rule 6, ADR-020 rule 1); the fleet's default requires claude
    # alone (reviews ["claude"]); additional_reviews names the engines that never block. Every PR but a record PR
    # (whose review is the owner's ruling, above) needs EACH named engine's review of the current head, and no open
    # thread from either — ["claude"] alone included: gate 4 asks a review only of a boundary or a direct
    # repository, so skipping this for a Claude-only policy armed a plain PR with no review at all (#235, Codex
    # finding 1).
    # An additional engine (additional_reviews) never blocks: its review counts (an open P1 or P2 of it is a thread),
    # its unavailable marker or its absence lets the arm proceed on the required ones, and the basis says which.
    if record:
        engines_out = ""
        say("record path: the policy's review engines are not asked (gate 4b)")
    else:
        engines = arm_policy.required_engines(policy, is_boundary and not waiver)
        engines_out = check_engines(num, head, engines, refuse, arm_policy.additional_engines(policy, is_boundary and not waiver))

    # 4d. a change to the review machinery is reviewed by main's (agent-fabric ADR-065 §5 rule 8): the engines 4b
    # required, each with a review of the head that a clean commit of the default branch rendered.
    if record:
        machinery_out = ""
        say("record path: gate 4d is not asked (no review-class review is)")
    else:
        machinery_out = check_review_machinery(repo, num, head, files, engines, basis, refuse)

    # 4c. a finding left open in any review chain, not only the latest (REQUEST 01a18fe0: #425 merged with F5 open)
    deferred = check_open_findings(repo, num, pr, defers, refuse)
    # …and a job of this login on the PR's branch that is blocked: the work it waits on is not in the head
    deferred_jobs = check_jobs(branch, session, any_owner, defer_jobs, refuse)

    # 5. the count rule, from pr-gate's classifier
    rc, out = run_reader(fabric_pr("AGENT_FABRIC_PR_GATE", "gate"), ["--json", num])
    try:
        row = json.loads(out)[0] if rc == 0 else None
    except (ValueError, IndexError, KeyError, TypeError):
        row = None
    if not isinstance(row, dict):
        raise Unanswered(f"pr-gate could not answer for #{num}")
    # A count that was never measured is not zero: commits_known=false
    # when the head or the base is not in the local clone (a managed project's PR #886
    # review F2 — 0 read as "under 8" and armed).
    if row.get("commits_known") is not True:
        try:
            ours = landed.origin_is(repo)
        except git.GitError:
            ours = True   # git unaskable here: the gate's own note says why, and the fetch remedy stays
        if not ours:
            # The fetch remedy would fetch the wrong repository again (review F3 on #300).
            raise Unanswered(f"pr-gate could not count #{num}'s commits: this clone's origin is not {repo}, and the"
                             f" count is read from git — run from a clone of {repo}; the count rule is not applied"
                             f" to a guess")
        raise Unanswered(f"pr-gate could not count #{num}'s commits (head or base not in the clone — git fetch origin,"
                         f" then retry); the count rule is not applied to a guess")
    work = row.get("work_commits")
    if not isinstance(work, int) or isinstance(work, bool) or work < 0:
        raise Unanswered(f"pr-gate reported no commit count for #{num}")
    # pr-gate reads the PR for itself, so its count and checks are of the head it read, which a push between
    # the two reads makes another one than every other gate's.
    gate_head = row.get("head")
    if not isinstance(gate_head, str) or not gate_head:
        raise Unanswered(f"pr-gate named no head for #{num}: its count cannot be tied to {head[:8]}")
    if gate_head != head[:8]:
        raise refuse(f"pr-gate read head {gate_head}, and the other gates {head[:8]}: a push landed while they ran;"
                     f" review the new range, then arm again")
    # ADR-019 §5 rule 4: past commits.refuse_over each commit on the branch's first-parent line that raised the count
    # carries its own Owner-Word trailer; a fold or a sync is judged at its merge. Arming is a later, separate word, so
    # no basis lifts this: it would stand in for a trailer the commit hook already refused to let through. The policy
    # is the live one this run loaded, as the gate judged by.
    no_word = row.get("no_owner_word")
    if isinstance(no_word, str):
        raise Unanswered(f"pr-gate could not walk #{num}'s branch ({no_word}); the Owner-Word rule is not applied to a guess")
    if not isinstance(no_word, list):
        raise Unanswered(f"pr-gate reported no Owner-Word reading for #{num}")
    if no_word:
        raise refuse(f"over commits.refuse_over {policy['commits']['refuse_over']}, no Owner-Word: <YYYY-MM-DD> \"<the owner's"
                     f" words>\" trailer on {', '.join(str(sha)[:12] for sha in no_word)}; no basis lifts it, each commit"
                     f" carries its own (ADR-019 §5 rule 4) — land the branch smaller, or have the owner's word recorded on them")
    # At or over advice_over the branch should have landed before more was added: said, never refused here. Judged by
    # the branch's own count (branch_size's, which the gate's row carries), not the arming count (review of #703, F8).
    size = row.get("branch_work_commits")
    if not isinstance(size, int):
        raise Unanswered(f"pr-gate reported no branch size for #{num}")
    if size >= advice_over:
        say(f"the branch holds {size} work commits — at or over commits.advice_over {advice_over}: it should have landed"
            f" before more was added; arming on the basis given")
    cls = stated_class(body, classes)
    if cls:
        offlist = [f for f in files if not classes[cls].search(f)]
        if offlist:
            raise refuse(f"the body states Class: {cls} but the changed files are not that class — {head_lines(offlist)}")
        say(f"class stated and confirmed by the files: {cls}")
    # The author's role is the one the PR's own commits are stamped with (the Fabric-Role trailer the commit-msg
    # hook adds), held by the branch's login; several roles, or none, is no role: the repository's minimum, never a
    # lower one.
    role = author_role(repo, num)
    # Presence is asked only where the role lowers the floor: a class, a boundary or a role the policy does not
    # name leaves it at what no role gets, and a fleet read that answers nothing would stop an arm it cannot change.
    # A role minimum above the repository's lowers nothing, so it stands as the trailer states it, with no fleet
    # read: presence saying the login holds another role must not drop it to the repository's (#312 review F1).
    if role and arm_policy.threshold(policy, role, cls, boundary_unwaived) < arm_policy.threshold(policy, None, cls, boundary_unwaived):
        role = role_bound(role, branch)
    floor = arm_policy.threshold(policy, role, cls, boundary_unwaived)
    # A class whose minimum is one has no lower bound than a stated, confirmed class always had (a pull request of
    # only review fixes counts zero work commits and still arms under it); above one, the class's own minimum is
    # the floor. A boundary change not waived has no such exemption: no class stands in for the owner's word there.
    under = work < floor and not (cls and not boundary_unwaived and floor <= 1)
    if under and policy["commits"]["below_min"] == "refuse":
        raise refuse(f"{work} work commits — under {floor}; this repository's arming policy refuses below the minimum"
                     f" (commits.below_min: refuse), the owner's word does not change that")
    # The word under the minimum is the owner's, or a holder of the policy's authority role in the owner's place: the
    # boundary_authority for a security-boundary change, the below_min_authority for any other PR (the owner, 2026-10-19).
    authority_key = "boundary_authority" if boundary_unwaived else "below_min_authority"
    authority = policy["commits"].get(authority_key)
    own_prs = policy["commits"].get("authority_own_prs", False)
    author = author_of(branch)
    authorized_by = relayed_by = ""
    if record:
        # The ruling is the approval, so it is the owner's alone at any count: no authority role stands in for it
        # (below_min_authority is not read), and an --authorization beside it is that word as relayed.
        if not has_owner_word(basis):
            raise refuse(f"a record PR ({head_lines(files)}) takes the record path — no review-class review, the owner's"
                         f" ruling is its approval (agent-fabric ADR-019 rule 1, A 2026-11-05) — so it arms only on the"
                         f" owner's word, at any count and whatever role or authority asks; the basis does not carry the"
                         f" phrase \"owner's word\" — {OWNER_WORD}")
        if authorization:
            login, mid = verify_grant(authorization, num, repo, head, session, "", refuse,
                                      word="authorization", field="AUTHORIZES", author="" if own_prs else author)
            relayed_by = f"The owner's word relayed by {login} ({mid})."
            say(f"the owner's word, as {login} relayed it ({mid}), authorizes {repo}#{num}@{head[:8]}")
    elif under and not has_owner_word(basis):
        # The basis claims the role's word only by the phrase, as the owner's does; the claim is then checked against
        # the session's binding, never taken as said.
        claimed = bool(authority) and re.search(rf"(?<![\w-]){re.escape(authority)}(?:'|’)s word", basis, re.I) is not None
        if authorization and not authority and not boundary_unwaived:
            say(f"the authorization {authorization} is not read: {repo}'s arming policy names no below_min_authority, so an"
                f" authorization stands in only for a security-boundary change, and this one needs the owner's word")
        elif authorization or claimed:
            if not authority:
                raise refuse(f"{repo}'s arming policy names no {authority_key}: only the owner's word arms a security-boundary"
                             f" change under {floor}, and the authorization {authorization} is nobody's to give — {OWNER_WORD}")
            if not author and not own_prs:
                raise refuse(f"the pull request's author cannot be told from its branch {branch} (it is not <host>/<login>/…), so an"
                             f" authority's word cannot be checked as another login's — {OWNER_WORD}")
            role_held = authority_role_checked(authority, repo, authority_key)
            label = "Boundary count gate" if boundary_unwaived else "Count gate"
            if authorization:
                login, mid = verify_grant(authorization, num, repo, head, session, role_held, refuse,
                                          word="authorization", field="AUTHORIZES", author="" if own_prs else author)
                authorized_by = f"{label} authorized by {login}, {authority} ({mid})."
                say(f"count gate AUTHORIZED by {login}, {authority} ({mid}), in the owner's place")
            else:
                login = session.split("/", 1)[-1]
                if login == author and not own_prs:
                    raise refuse(f"the basis gives {authority}'s word, and {login} is the pull request's own author: an authority"
                                 f" never arms its own PR here (commits.authority_own_prs is false) —"
                                 f" {lift_hint(authority, authority_key, repo, num, head, session, author, own_prs, another_holder=True)}")
                held = session_role(session)
                if held != role_held:
                    raise refuse(f"the basis gives {authority}'s word, and this session holds {held or 'no role'} by its binding,"
                                 f" not {authority}: {lift_hint(authority, authority_key, repo, num, head, session, author, own_prs)}")
                authorized_by = f"{label} lifted by {login}, holding {authority} by its binding."
                say(f"count gate lifted by {login}, who holds {authority} by its binding, in the owner's place")
    elif authorization and under:
        # The basis gives the owner's word, and a message is named as well: the word as it was relayed. Dropped
        # unread, its AUTHORIZES head was checked by nobody (REQUEST 01a19b05, 2026-11-01), so it is
        # read as any authorization is, but for the role: the owner holds none, and the basis is what arms. It can
        # only refuse, never lift a minimum the basis did not.
        login, mid = verify_grant(authorization, num, repo, head, session, "", refuse,
                                  word="authorization", field="AUTHORIZES", author="" if own_prs else author)
        relayed_by = f"The owner's word relayed by {login} ({mid})."
        say(f"the owner's word, as {login} relayed it ({mid}), authorizes {repo}#{num}@{head[:8]}")
    elif authorization:
        say(f"no authorization is needed: the authorization {authorization} is not read, and not recorded")
    word = has_owner_word(basis) or bool(authorized_by)
    hint = lift_hint(authority, authority_key, repo, num, head, session, author, own_prs) if under and not word else ""
    # Who may give the word, as the policy has it: a refusal that names the owner alone, where a role may lift it too,
    # teaches the narrower route (review of #323).
    or_role = f" or {authority}'s" if authority else ""
    if under and boundary_unwaived and not word:
        raise refuse(f"{work} work commits — a security-boundary change under {floor} arms only on the owner's word{or_role} as well"
                     f" as the review, whatever class is stated; the basis does not carry the phrase \"owner's word\" — {hint}")
    if under and cls and not word:
        raise refuse(f"{work} work commits — the class {cls} arms at {floor} or more; under that only on the owner's word{or_role},"
                     f" and the basis does not carry the phrase \"owner's word\" — {hint}")
    if under and not cls and not word:
        gate_classes = " / ".join(f"Class: {c}" for c in classes) or "none in this project"
        raise refuse(f"{work} work commits — under {floor} arms only on the owner's word{or_role}, unless the body states a class"
                     f" that arms at the gate ({gate_classes}) and the files agree; the basis does not carry the"
                     f" phrase \"owner's word\" and no class is stated — {hint}")
    # The role's minimum decided it only where it is below the repository's and nothing more specific stands.
    by_role = (bool(role) and not cls and not boundary_unwaived and role in policy["commits"]["roles"] and floor < min_work
               and work < min_work)
    if record:
        say(f"count rule: {work} work commits — a record PR, on the owner's word")
    elif under and authorized_by:
        say(f"count rule: {work} work commits — under {floor}, authorized in the owner's place")
    elif under:
        say(f"count rule: {work} work commits — under {floor}, on the owner's word")
    elif by_role:
        say(f"count rule: {work} work commits — the role {role}'s minimum is {floor}, arms at the review gate")
    elif work < min_work:
        say(f"count rule: {work} work commits — under {min_work}, arms at the gate as {cls}" if cls and not boundary_unwaived
            else f"count rule: {work} work commits — under {min_work}, on the owner's word")
    else:
        # Said whatever the branch's size: the advice line above reads the branch's count, this one the arming count,
        # and one may be at advice_over while the other is not (review of #703, F13).
        say(f"count rule: {work} work commits — {min_work} or more, arms at the review gate")

    # A repository with no required check has nothing server-side that makes the merge wait for green: arm waits
    # for it here, on the head the gates read. A direct repository has no ruleset, so a required_checks list in its
    # policy (its own or the fleet's) holds nothing on GitHub either: it is waited for here too.
    no_ci_word, no_ci_used = has_no_ci_word(basis), False
    if policy["mode"] == "direct" or not policy["required_checks"]:
        checks = str(row.get("checks"))
        held = "is direct" if policy["mode"] == "direct" else "has no required check"
        # The owner's rule for a direct repository with no CI at all: a head with no check merges on the review of its
        # head and no open thread, both gated above for every direct PR but a record PR, whose approval gate 5 read as
        # the owner's ruling; a check that exists must still be green, and a policy that names a
        # required check says CI exists, so its "none-yet" is a check not reported yet, never no CI.
        if policy["mode"] == "direct" and not policy["required_checks"] and checks == "none-yet":
            approval = "the owner's ruling" if record else "the review of its head"
            say(f"direct repository with no check on the head: it merges on {approval} alone")
        elif checks == "none-yet" and policy["mode"] != "direct" and no_ci_word:
            # PR mode has no exception of its own (the coordinator's ruling: the no-CI exception is direct's alone):
            # the owner's word, per PR, stands in for a check that never comes, and for nothing that exists.
            no_ci_not = why_not_no_ci(repo, base, files)
            if no_ci_not:
                raise refuse(no_ci_not)
            no_ci_used = True
            say(f"no CI on {base} and no check on the head: arming on the owner's no-CI word")
        elif checks != "green":
            hint = (f' — if the owner gave it and {repo} has no CI at all, the basis carries "owner\'s no-CI word"'
                    if checks == "none-yet" and policy["mode"] != "direct" else "")
            raise refuse(f"{repo} {held}, so nothing but this gate keeps a red or unfinished head from"
                         f" merging: every check on the head must be green first (pr-gate reads {checks}){hint}")
        else:
            say("direct repository: every check on the head is green" if policy["mode"] == "direct"
                else "no required check on this repository: every check on the head is green")
    if no_ci_word and not no_ci_used:
        # The basis goes into the comment as given, phrase included: what is not recorded is the No CI sentence.
        say("the owner's no-CI word is not needed here: it is not read, and no No CI sentence is added (the basis is posted as given)")

    comment = f"Arming basis: {basis} — {work} work commits{f', class: {cls}' if cls else ''}{f', role: {role}' if by_role else ''}, head {head[:8]}."
    if no_ci_used:
        comment += f" No CI: {base} has no workflow and the head carries no check; armed on the owner's no-CI word."
    if waived_by:
        comment += f" {waived_by}"
    if authorized_by or relayed_by:
        comment += f" {authorized_by or relayed_by}"
    if record:
        comment += f" {RECORD_NOTE}."
    if engines_out:
        comment += f" {engines_out}"
    if machinery_out:
        comment += f" {machinery_out}"
    if deferred:
        comment += f" {deferred}"
    if deferred_jobs:
        comment += f" {deferred_jobs}"
    # A boundary armed at the repository's minimum or more needs no owner's word (gate 5), so the
    # record says that is what happened: a reader of the PR would
    # otherwise take an unmarked boundary arming for an oversight. Gate 5
    # already refused an unwaived boundary under the minimum without the word, so
    # `work >= floor` restates it here rather than deciding anything.
    if boundary_unwaived and work >= floor and not has_owner_word(basis):
        comment += f" Security boundary, armed on the count rule ({floor} or more work commits) without the owner's word."
    # A direct repository has auto-merge off and nothing server-side to wait on, so --auto would be refused: the
    # gates above are the whole hold, and the merge happens now. The checks gate already required a green head there.
    merge_args = [MERGE_FLAGS[policy["method"]], *([] if policy["mode"] == "direct" else ["--auto"]), "--match-head-commit", head]
    # --match-head-commit keeps the merge call off a moved head; the status below would still name the gated one,
    # so the arming of a head nobody gated is refused here rather than left to fail on GitHub.
    try:
        now = str(json.loads(gh.run(["pr", "view", num, "--json", "headRefOid"], what=f"gh pr view {num}")).get("headRefOid") or "")
    except (gh.GhError, ValueError, AttributeError):
        raise Unanswered(f"cannot read #{num}'s head again before the arming") from None
    if now != head:
        raise refuse(f"its head is now {now[:8] or 'unknown'}, not {head[:8]}, the head the gates read: a push landed"
                     f" while they ran; review the new range, then arm again")
    armed_status = arm_policy.armed_status(policy)
    if dry and no_basis:
        # The placeholder is no record a real run would post: say what a real arm still needs instead (#676 F11).
        say(f"DRY RUN — the gates pass on {head[:8]}; a real arm needs --basis \"<one line>\", the comment it posts")
        return 0
    if dry:
        if armed_status:
            say(f"DRY RUN — would post {armed_status} on {head[:8]}")
        say(f"DRY RUN — would post: {comment}")
        say(f"DRY RUN — would run: gh pr merge {num} {' '.join(merge_args)}")
        return 0
    # On the sha the gates read, never the PR's head as GitHub has it by then, and before auto-merge is on: a
    # green PR merges on the merge call itself, and the ruleset holds a head without it (audit F02). No basis is
    # posted for an arming that has not got its status.
    if armed_status:
        try:
            gh.api(f"repos/{repo}/statuses/{head}", method="POST",
                   body={"state": "success", "context": armed_status, "description": ARMED_DESCRIPTION})
        except gh.GhError as e:
            raise Unanswered(f"could not post {armed_status} on {head[:8]} ({e.reason}): nothing armed, since the"
                             f" ruleset holds a head without it") from None
        say(f"{armed_status} posted on {head[:8]}: the arming is tied to the head the gates read")
    # The body on stdin: a body is data (gh.py's invariant).
    try:
        gh.run(["pr", "comment", num, "--body-file", "-"], input=comment, what=f"gh pr comment {num}")
    except gh.GhError:
        raise Unanswered(f"could not post the basis comment on #{num}") from None
    try:
        # Pinned to the head the gates read: a push between the checks and
        # this call would otherwise arm a head nobody reviewed or waived
        # (re-review of b1a8e41, pre-existing).
        gh.run(["pr", "merge", num, *merge_args], what=f"gh pr merge {num}")
        failed = ""
    except gh.GhError as e:
        # Not an answer yet: GitHub merged a CLEAN, green PR on a call that exited non-zero (gateway #33,
        # agent-fabric #237). The read-back below judges; the failure is said, and named in any exit 2.
        failed = f" (gh pr merge {' '.join(merge_args[:-2])} failed: {e.reason})"
        say(f"gh pr merge failed on #{num} ({e.reason}) — reading the PR back before judging")
    # A green PR goes STRAIGHT INTO THE QUEUE on arming, and a queued PR
    # reads autoMergeRequest null — exactly like an unarmed one (a managed project's PR
    # #881). So the read-back is the queue entry OR the arming. On a
    # repository with no queue, gh merges a PR whose checks are already
    # green at once, and a merged PR reads both null too (agent-fabric
    # #118 read 'idle', exit 2, already merged): MERGED on the head the
    # gates read is the arming done, not a question. Every exit 0 is on
    # that head: an armed or queued PR read on another one is not.
    # `merged` is its own flag, never a value of `armed`: a state read
    # back lowercased would otherwise stand for the merge it is not.
    def read_back() -> tuple[bool, str, bool]:
        # One read of the PR: (merged on the head the gates read, what it reads, whether the answer may lag).
        merged, armed = False, "unknown"
        # Whether the PR API's answer may be lagging a merge: it reads open on the head the gates read, or reads nothing.
        # Merged or open on another head is an answer about another head, and closed is not a lag.
        may_lag = True
        try:
            d = gh.graphql("query($o:String!,$n:String!,$num:Int!){repository(owner:$o,name:$n){pullRequest(number:$num)"
                           "{state headRefOid autoMergeRequest{enabledAt} mergeQueueEntry{position}}}}",
                           o=owner, n=name, num=int(num))
            p = d["repository"]["pullRequest"]
            state, read_head = p["state"], str(p["headRefOid"])
            may_lag = state == "OPEN" and read_head == head
            if state == "MERGED" and read_head == head:
                merged = True
            elif state == "MERGED":
                armed = f"merged at {read_head[:8]}, not {head[:8]}"
            elif state != "OPEN":
                armed = f"state {state}"
            elif read_head != head:
                armed = f"open at {read_head[:8]}, not {head[:8]}"
            else:
                armed = (f"queued at {p['mergeQueueEntry']['position']}" if p.get("mergeQueueEntry")
                         else "armed" if p.get("autoMergeRequest") else "idle")
        except (gh.GhError, KeyError, TypeError):
            armed = "unknown"
        return merged, armed, may_lag

    merged, armed, may_lag = read_back()
    # GitHub refuses --auto on a PR already CLEAN and green ("Pull request is in clean status"), and merges nothing
    # (2026-11-24, #696): the gates above are the hold, so the merge happens now, on the same head. Only that
    # refusal and only a PR read open on the gated head with no arming and no queue entry: any other failure keeps
    # the read-back to judge it. Mode auto only, never queue: a queue repository's merge queue owns the order and
    # the checks of every merge, so a merge made here could step round it, and a PR on its way into the queue reads
    # idle until the queue takes it, which is not a PR that was left unmerged. This refusal is not recorded as seen
    # on a queue repository, so no direct merge is written for it. Such a PR keeps the exit 2 and the read-back's judgement.
    if (not merged and armed == "idle" and policy["mode"] == "auto" and CLEAN_STATUS_REFUSAL in failed):
        direct = [a for a in merge_args if a != "--auto"]
        try:
            gh.run(["pr", "merge", num, *direct], what=f"gh pr merge {num}")
            say(f"gh pr merge --auto refused #{num} as already clean; the direct merge on {head[:8]} exited 0 — reading the PR back")
            # Kept, not cleared: an exit 2 after this must still name the refusal and that the direct merge ran.
            failed += " (the direct gh pr merge exited 0)"
        except gh.GhError as e:
            failed += f" (the direct gh pr merge failed too: {e.reason})"
            say(f"direct gh pr merge failed on #{num} ({e.reason}) — reading the PR back before judging")
        merged, armed, may_lag = read_back()
    # The read-back follows the policy's mode: a queue repository queues a green PR, an auto-merge one arms it. A
    # queue where the policy says auto is said, not refused: the PR is in and the repository is what drifted.
    if policy["mode"] == "auto" and armed.startswith("queued"):
        say(f"note: the policy's mode is auto and GitHub put #{num} in a merge queue — fabric-repo-policy plan will show the drift")
    if merged:
        say(f"MERGED #{num} ({title}) — read back merged on head {head[:8]} after the arming; basis posted.")
        return 0
    armed_ok = policy["mode"] != "direct" and (armed == "armed" or armed.startswith("queued"))
    # Asked only where the answer would otherwise be exit 2: an armed PR whose head has also landed is left to the
    # watcher, which asks the same question, and the common path costs no fetch.
    if not armed_ok and may_lag and landed.head_in_base(repo, head, base, note=say):
        say(f"MERGED #{num} ({title}) — head {head[:8]} is in origin/{base}: GitHub merged it, and the PR API is"
            f" lagging (it reads '{armed}'); basis posted.")
        return 0
    if policy["mode"] == "direct":
        raise Unanswered(f"#{num} reads '{armed}' after gh pr merge on a direct repository, not merged{failed} — check gh pr view {num}")
    if not armed_ok:
        raise Unanswered(f"#{num} reads '{armed}' after gh pr merge --auto{failed} — check gh pr view {num}")
    say(f"ARMED #{num} ({title}) — {armed}; basis posted.")
    say(f"now, in the session: fabric-pr wait-merged {num} &")
    return 0


def main(argv: list[str]) -> int:
    common.apply_project_env("arm")
    try:
        return arm(argv)
    except Refused as e:
        print(f"arm: {e}", file=sys.stderr)
        return 1
    except Unanswered as e:
        print(f"arm: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 — an answer of a shape gh never gave: unanswered, never "refused"
        print(f"arm: an unexpected answer stopped the gates ({type(e).__name__}: {e}); read gh pr view before retrying", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
