# ADR-065 — The reviewer reads through pinned tools, says what it covered, and the next round starts where the last one stopped

**Date:** 2026-10-23
**Status:** Accepted
**Ratified:** owner, 2026-10-23, in the session, answering §8's questions: checks run in a sandboxed shell ("Sandboxed shell"), a `not read` path uncounts the review ("Uncount it"), and the record is accepted and built ("Accept and build")
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** the review class's tools (`runtime/claude-code/agents/code-review.md`), a read-only review tool server beside `tools/fabric/memory_mcp/`, the sandbox the reviewer's checks run in, the posted review object (`tools/fabric/github/post_review.py` and its readers), the re-review range (`tools/fabric/review_brief.py` `card_base`), and the arm's reading of a review; the Codex engine (ADR-053) only where it posts through the same object
**Pillar:** P3
**Class:** engine

## 1. Context and Problem

The review class runs in the session's clone without a worktree (ADR-020,
ADR-005 §5 rule 3), with `Read, Glob, Grep, Bash`. The only fence between
the reviewer and the session's branch is `review-bash-guard.py`, a
PreToolUse hook that reads each shell command and decides whether it
could write. It is a parser of bash, written as regular expressions, and
says of itself that it is "a fence against the ROUTINE path … not a
sandbox".

Keeping that parser right has been expensive. On 2026-10-23 it is 466
lines with a 2141-line case table of 475 commands. 32 commits have
touched it or its table since 2026-08-01. Eleven of them answer review
rounds of the two pull requests that built it (#96 rounds 1–8, #97
rounds 1–4), and eleven more on 2026-10-10 alone, most of them closing
`cd` spellings one at a time (a glob, a brace, an option, a continuation,
a double-quoted word). Each round found
another way to say a forbidden thing. There is no last round: a shell has
more spellings than a pattern list.

What the reviewer needs from a shell is narrow. Its charter names it:
history (`git log`, `git show`, `git blame`, `git diff`), a search, the
range's files in full, and the project's checks run "from what is already
restored". Everything else the guard refuses.

Two neighbouring gaps share the cause, which is that a review's extent is
asserted rather than recorded:

- **"No findings" does not say what was read.** A review that ran out of
  budget on a forty-file range and a review that read all forty post the
  same body. The arm counts both (ADR-020 §5 rule 6 pins the head, not the
  coverage). `codex-empty-review-missing-tool-host` is the one case caught
  so far, by reading a log after the fact.
- **A re-review's range is typed.** `card_base` and `previous_findings` are
  request fields the dispatcher fills by hand (`review_brief.py`); a wrong
  base narrows the re-review silently. The posted review already carries
  `<!-- agent-fabric-review v1 -->` and the `head_sha` it read, but nothing
  reads that back as the start of the next round.

alibaba/open-code-review (`ocr`, read 2026-10-21 at the owner's request;
not adopted, §3) does each of these three things differently, and the
three ideas below are taken from it.

The sandbox §2 B relies on was read back on develop-qzapp on 2026-10-23:
bubblewrap 0.12.0 at `/usr/bin/bwrap`, and
`bwrap --ro-bind / / --dev /dev --proc /proc --unshare-net` refused a
`touch` under the home.

## 2. Decision

**Three parts, built in that order, as commit ranges on one PR.**

**A. Pinned read tools in place of the reviewer's Bash.** The review class
loses `Bash`. It keeps `Read, Glob, Grep`, and gains the tools of a
read-only review server (`tools/fabric/review_mcp/`, stdlib, the same
shape as `memory_mcp`, ADR-040, ADR-049):

| tool | runs | bound |
|---|---|---|
| `review_diff` | `git diff <base>..<head> [-- <paths>]` | any two commits the clone has |
| `review_log` | `git log` over the range or a path, any depth | read-only history |
| `review_show` | `git show <rev>:<path>` and `git show <rev>` | any commit the clone has |
| `review_blame` | `git blame <rev> -- <path>` with a line span | any commit the clone has |
| `review_grep` | `git grep <pattern> <rev> -- <pathspec>` | any commit the clone has |
| `review_check` | an argv the reviewer gives | a proved read-only sandbox over the head worktree, §2 B |

Each tool builds a fixed argv and calls `git` with no shell, a clean
environment (the guard's `CLEAN_ENV`), `--no-pager`, no external diff or
textconv, `core.fsmonitor` and hooks off, and a bounded output that says
when it was cut. Arguments are data: a revision is resolved by
`git rev-parse --verify <rev>^{commit}` before use, a path is a pathspec
after `--`, and no argument may start with `-`. Nothing in the server can
write, fetch or change a ref, because nothing in it names a verb that does.

**B. Checks run in a proved read-only sandbox.** `review_check` takes an
argv from the reviewer, not a shell line, and runs it under bubblewrap:
an allowlist of system paths and the head worktree's git data bound
read-only, the home an empty tmpfs, a fresh tmpfs at `/tmp` and as
`TMPDIR`, no network (`--unshare-net`), a new session and process group,
the clean environment, the head worktree as its working directory, and a
time budget after which the whole group is ended. Before the first check
of a review the server proves the sandbox as the Codex engine does
(`review_codex.prove_sandbox`): it must start, and it must refuse a write
at a fresh random path in the head worktree; a sandbox that cannot be
proved runs nothing, with one line saying why, and there is no fallback
to a wider one. A check that needs to write outside `/tmp` — an install,
a restore, a build into the tree — fails inside the sandbox and is
reported as not run; the dispatcher runs it. The host's bubblewrap was
read back before this was decided (§1).

**C. The report says what it covered, and the next round reads it.**

- *Coverage manifest.* The report carries a `coverage` block: every path
  in `git diff --name-only base..head`, each `read` or `not read` with a
  reason, and each lens of the brief `applied` or `not applied`.
  `post-review` computes the path set itself and refuses a report whose
  block omits one. A block may instead carry a `default` entry, read or
  not read with a reason, standing for every path of the range it does
  not name; a named path keeps its own entry, and a path named outside
  the range is still refused. A review with a `not read` path, or a
  `not read` default, posts, says so in its first lines, and the arm
  does not count it as coverage of the head, unless every path it did
  not read came in only through an imported history, or is a drain
  writers file whose shape a machine checks (§5 rule 4).
- *Checkpoint marker.* The marker becomes
  `<!-- agent-fabric-review v2 base=<sha> head=<sha> card=<sha> config=<sha256>[ engine=<sha40>[-dirty]|unknown] -->`,
  where `base..head` is the range that review read, `card` the commit
  its project card was read at (`card_base`: the card is never read from
  the range under review, so on a re-review it is not `base`),
  `config` hashes the review class's agent file, that card's text and
  the brief renderer's versions, and the optional `engine` is the
  control plane's commit that rendered the brief (§5 rule 8; a marker
  without it still reads). The next review of the same PR is a
  re-review of `head..<current head>` with the card at `card` only when
  every check holds: the review object was posted by `post-review` on
  this PR, its `head` is an ancestor of the PR's current head, and
  `config` computed today for the same `card` matches. Any doubt — a
  force-push, a changed agent file, an unreadable marker — is a full
  review. `card_base` and `previous_findings` are then derived, not
  typed: a typed `card_base` that disagrees is refused, and so is any
  typed `previous_findings`, since the previous report is that review's
  posted body. For a report `post-review` moved to a PR comment (one
  over the 65000 characters a review holds) that body is the marker,
  the partial line, the report's `Finding:` and `Judgement:` lines, the
  block and the comment's link: the re-review answers each finding by
  its line and the tree, and its brief does not fetch the comment
  (A 2026-11-04).
- *Posting is the dispatcher's.* The reviewer returns its report; the
  session posts it. The post-review admission in the guard goes, since the
  reviewer has no shell to post with.

## 3. Alternatives Considered

**Keep the guard and keep patching it.** The status quo. Each spelling
found costs a review round, and the guard cannot be complete by design;
it fences the routine path and leaves the rest to the charter. Rejected
because part A removes the class of defect rather than its instances.

**A worktree for the reviewer, with Bash.** Isolation would keep the
session's branch safe from a push, but not the shared object store, the
secrets a shell can read, or an install that writes outside the worktree.
It also gives the reviewer a writable tree, which ADR-020 deliberately
does not.

**Declared checks: the project's card lists them, the reviewer names
one.** The narrowest surface. Not chosen: every project
would have to write and keep a check list before its reviewer could run
anything, and the check nobody declared is the one a finding needed. The
sandbox makes the argv harmless, so it need not be enumerated.

**Bubblewrap around Claude Code's own Bash.** No sandbox the fabric can
prove at dispatch time wraps the harness's Bash tool, and the reviewer
would keep a shell whose every line the guard still had to read. The
sandbox goes around one argv, inside a tool the fabric owns.

**No checks at all; the dispatcher runs the suite and hands over the log.**
Simplest, and it keeps the reviewer purely a reader. Not chosen because
"run this and see" is often the decisive evidence for a finding (the
agent file says so), and a log the author's session produced is the
author's material.

**Adopt `ocr`.** A second LLM key and a second posting path, and its
`--background` passes the author's reasoning to the reviewer, which ADR-020
forbids. Its ideas are taken, not its tool.

## 4. Rationale

A fence that reads a language is only as good as its reading of that
language. A fence that offers verbs has no reading to get wrong: what the
reviewer can do is the list in §2, and a new need is a new tool, reviewed
once. Where the reviewer does need to run something, the fence is the
kernel's (a read-only mount namespace, proved before use), not a reading
of the command. The cost moves from an open-ended pattern list to a
closed tool list and one sandbox proof, both of which a review can read
whole.

The manifest and the marker turn two claims the gate takes on trust ("I
read it all", "this is the fix range") into records the gate can check.
Both fail closed: a missing path refuses or uncounts, a doubtful marker
means a full review.

## 5. Binding Rules

1. The review class's agent file lists no `Bash`, no `Write`, no `Edit`
   and no `NotebookEdit`. Its tools are `Read`, `Glob`, `Grep` and the
   review server's.
2. Every review-server tool calls its program with a fixed argv and no
   shell, in the clean environment, and refuses an argument that starts
   with `-` or a revision `rev-parse --verify` does not resolve to a
   commit; `review_check` refuses it only as its program (`argv[0]`),
   since a check's own options are data inside the sandbox (rule 3). A
   tool that can write, fetch or change a ref is not added.
3. `review_check` runs one argv, never a shell line, under a bubblewrap
   sandbox that binds the filesystem read-only, gives a fresh `/tmp`, has
   no network, and was proved by a start probe and a refused write for
   this review; an unproved sandbox runs nothing, and nothing names a
   wider one.
4. A posted review carries the `v2` marker and a coverage block naming
   every path of its range, or naming some and carrying an optional
   top-level `default` entry for every path it does not name.
   `post-review` refuses a block that omits one without a default, or
   names one outside the range; a review with a path `not read`, or a
   `not read` default, is not coverage of its head. A path not read,
   named or under the default, is read as covered when its content came
   in only through a history `policies/signing.json` `imported` lists
   for the PR's repository, as ADR-057 §5 rule 10 leaves its signatures
   unjudged (A 2026-12-07): a listed tip is an ancestor of the head, the
   path's blob at the head is the tip's, and its blob at the base is
   the one the base and the tip last shared, or none where they share
   no history. A path the merge that brings the history in altered, or
   one the base changed since that shared commit, is read as any other,
   as that merge is judged as any other commit. The policy is
   the control plane's, never the tree under review's, so a tip covers
   once its own policy change has merged. A tip the clone lacks, or a
   reader with no clone of the repository, reads the path as not read.
   A drain writers file (`drain-writers.json`, ADR-050 §5 rule 3) not
   read is read as covered when its blob at the head passes the gate's
   check of its closed shape: a JSON object, each key once, every key
   `<path>#<heading>` naming a section of a slice at that head, every
   value exactly `agent`, `host` and `observed`, a login, a host and a
   date (A 2026-12-23). Only at the places the control plane's registry
   and layout keep one for the repository, never a path the tree under
   review names; a file that fails the check is read as not read, and
   the reader says the first key that failed.
5. A re-review's base is the `head`, and its `card_base` the `card`, of
   the last `v2` marker on the PR that `post-review` posted, whose `head`
   is an ancestor of the current head and whose `config` matches;
   otherwise the review is a full one. A typed `card_base` that disagrees
   is refused; the previous findings are that review's posted body (for a
   report moved to a comment, its `Finding:` and `Judgement:` lines, never
   the comment), and a typed `previous_findings` on a PR's re-review is
   refused. A PR's full
   review starts a chain of its own, so its brief carries every finding
   an earlier chain of the PR left open (the reading `fabric-pr arm`'s
   gate 4c refuses on), except one raised on the head under review, for
   the reviewer to judge by label, and has it number its own findings
   past every label the PR's reviews used; reviews that cannot be listed,
   or a listed one that cannot be read, refuse the render (A 2026-10-31).
   A PR's re-review numbers its new findings past them the same way, and
   the labels of one PR never collide: `post-review` refuses a report
   whose `Finding:` line raises a label any marked review of the PR
   already raised, whoever posted it, and refuses when a review of the
   PR came back without a body; a marked review whose machine lines do
   not parse is refused on as well, since the labels it took are
   unknown, unless a later trusted review supersedes it
   (`Supersedes:`), as gate 4c lifts it (A 2026-12-19); a
   `Judgement:` line names an
   earlier label, which is what it is for (A 2026-12-16). Reviews of
   one head briefed side by side all start from the same label, so the
   session posts them one at a time, and renumbers a refused report's
   finding labels, and nothing else in it, past the highest posted
   before it posts again.
   An adjudication judges an earlier round's findings at a later commit:
   its base is the head of an earlier posted review of the PR that raised
   findings, its report only `Judgement:` lines on labels raised on that
   base and `Finding: none`. `post-review` marks it on the line after the
   marker; gate 4c applies its judgements to the findings raised on its
   base and nowhere else; it is never a checkpoint, no link of a chain
   and no review of its head at gates 4 and 4b, and its brief lists the
   findings raised on its base from the posted reviews (A 2026-11-13).
   What makes a report an adjudication is its dispatch headers' `purpose`
   `finding-adjudication` on a range whose base is not its head, whoever
   rendered it, never which base `post-review` would otherwise accept:
   such a report is held to the adjudication's checks alone, wherever its
   base is, and every other report to the merge-base or the checkpoint
   alone; headers naming different purposes are refused (A 2026-12-06).
   A `fixed` or `not-real` judgement from a review whose range holds the
   finding's path (its path part, either name of a rename) and whose
   coverage block marks that path `not read`, counts as absent at gate
   4c. A path the judging range deletes is judged the same way, by the
   block's mark on it: a fix that deletes the file leaves nothing to
   read at the head, so marking it `read` is the reviewer's word that the
   deletion was read; the judgement's prose is never read for it. Counted
   absent, the finding keeps what
   the judgements before it left, and one that stays open for it is named
   `not_reviewed`; a range gate 4c cannot read holds such a path the
   same way; a path outside the judging range, a finding with no path,
   and a review with no readable block are judged as before
   (A 2026-12-07).
6. The reviewer does not post. The session posts its report with
   `fabric-pr post-review`.
7. `review-bash-guard` stays as the fence `subagent-clone-guard` applies to
   other classes dispatched without a worktree, until those are gone; it
   is no longer the review class's.
8. A review of a change to the review machinery counts only when the
   machinery that rendered it was a clean commit of the default branch
   (A 2026-12-27). The machinery is one path set, named once in the code
   and held by a test: the brief builder, the card, the lenses and the
   dispatch text, the reviewer's agent file and its installer, the review
   server and its registration, `post-review`, and the readers that
   decide whether a review counts (the checkpoint, coverage, posters,
   gate 4c and the arm). The brief writes the engine root's commit into
   its dispatch headers as `engine_commit` (`engine` there already names
   the engine that ran), marked dirty when a machinery path in the root's
   work tree differs from that commit, or `unknown` when the root is not
   the checkout whose code renders the brief; `post-review` carries it into
   the v2 marker as `engine=`. The rule judges only a PR of the engine's
   own repository, the one its root's `origin` names: the set's paths are
   agent-fabric's, and elsewhere they name nothing that reviews. For such
   a PR whose changed paths meet the set, `post-review` refuses a report whose `engine` is missing, dirty or
   not an ancestor of the default branch on `origin`. Gate 4d of `fabric-pr
   arm` does not count such a review of the head for any engine `reviews`
   or `boundary_reviews` names, and a marker posted before this rule,
   which has no `engine`, counts as missing. Only the owner's word in the
   basis arms past it; no waiver role and no authorization stand in. The
   check runs where the control plane's own code runs, never in CI, which
   runs the PR's code: what a PR changes cannot judge that PR. Like the
   boundary's other guards, it stops an accident (a root pointed at a job
   copy, a branch checked out in the control plane), not a session that
   misstates its root.
9. A finding cites the tool results it stands on, and the citation gates
   nothing (A 2026-12-27). Every `review_*` result opens with `OBS:
   obs-<n>` and the review server logs the call: its tool, arguments,
   outcome and the commits it resolved. A Claude reviewer writes, beside
   each `Finding:` line, `Evidence: F<n> | obs-<n>[, obs-<n>...]`, one
   cited call showing the finding's path (a `review_show` or
   `review_blame` of it, a `review_grep` or patch `review_diff` that takes
   it in); a judgement cites nothing, and an id in prose is no citation.
   The shape is `review_lines.EVIDENCE_SHAPE`, which the brief and the
   agent file teach and `github/review_observations.py` reads, outside
   the machine-line parser. `post-review` prints that reader's problems
   for a Claude report with findings as warnings and posts as before; no
   reader counts, uncounts or refuses a review for its citations. A
   Codex report has no ids and is not checked. The citation becomes a
   gate only by amendment, on a measured record of reviews that cite
   cleanly.

## 6. Consequences

- The review server executes code for a session, so ADR-043 §5 rule 8
  governs it: it is admitted by that rule's sandbox clause, since every
  execution is `review_check`'s, in the sandbox §2 B names (environment,
  files, network), and it is one of the servers `allowedMcpServers`
  names when a host's managed settings are in force.

- The reviewer runs any check that can run read-only with a scratch
  `/tmp`; anything that must write the tree, restore or reach the network
  is reported as not run, and the dispatcher runs it.
- A host without unprivileged user namespaces (CI's Ubuntu 24.04, as for
  the Codex engine) runs no checks in review: the review reads, and says
  so. Every developer host is read back before the part B commit.
- `bwrap` is in the fabric's host contract (package `bubblewrap`,
  `runtime/provisioning/platform/`), though no hook or script calls it:
  a host without it is told at provisioning, not by a review whose
  checks all came back not run.
- The `v1` marker stays readable: a `v1` review counts as coverage of its
  head as today, and never as a checkpoint, so the first review after the
  change is a full one.
- The Codex engine already reads through a sandbox; it gains the manifest
  and marker through the shared `post-review`, and nothing else.
- Code: the review server and the readers of the marker are in
  python-dev's entry and go out as REQUESTs; the agent file, the brief
  renderer and the guards are on the contributor never-list and are
  fabric-coordinator's.

## 7. Future Evolution

- The sandbox proof is shared code with the Codex engine; if the two
  diverge, one module serves both, by amendment.
- Two other `ocr` ideas were weighed against this record and declined,
  each until a measure asks for it. A narrow fact-check pass that may
  only flag a finding the diff contradicts answers a precision problem
  nobody has measured: ADR-066's adjudication agreement is that
  measure, and it is taken up when a held-out rate shows false
  findings worth a second dispatch. Per-path review lenses in the card
  answer a missed lens, and no miss has yet been traced to one: ADR-066
  seeded recall is that measure. A lens bound to a path would first need
  ADR-066 §2's configuration, which holds the engine, model, effort and
  the rendered instructions' hash, to take in the lenses and the card,
  or its rule 9 would compare nothing when one changed.
- An `excluded` set in the coverage block, sealed by the dispatcher
  before dispatch and outside the denominator, was declined: the
  author would choose what the review need not read. A `default`
  `not read` with its reason already says what was skipped, and a
  kind of path that needs no reading is exempted by code, as imported
  history and drain writers files are (§5 rule 4), by amendment.
- A `judged` set in the coverage block, letting a judging review vouch
  for out-of-range paths it read, was declined: no judgement on an
  out-of-range path has been seen to close a finding wrongly or unread
  (python-dev-01's REPLY 01a2ccdd, whose earlier point was structural).
  An out-of-range path closes on its judgement as before (§5 rule 5);
  a case where that closed one wrongly reopens it.

## 8. Decision Status

Accepted on the owner's word (the Ratified line). The two
questions this record left open were answered then: checks run in the
proved sandbox of §2 B rather than from a declared list or by the
dispatcher alone, and a review with a path `not read` is not counted as
coverage of its head (§5 rule 4).

## References

- ADR-005, ADR-015, ADR-020, ADR-040, ADR-043, ADR-049, ADR-053.
- `runtime/claude-code/agents/code-review.md`,
  `runtime/claude-code/hooks/review-bash-guard.py`,
  `tests/fixtures/review-bash-guard-cases.json`,
  `runtime/claude-code/hooks/subagent-clone-guard.py`,
  `tools/fabric/github/post_review.py`, `tools/fabric/review_brief.py`,
  `tools/fabric/review_codex.py`, `tools/fabric/memory_mcp/`.
- #96, #97 (the guard's review rounds).
- alibaba/open-code-review, read 2026-10-21 at HEAD #1773: its read-only
  tools, `ocr.run-manifest/v1`, and the incremental checkpoint marker.

## Amendments

The body above reads current; each change's full note is in [history/ADR-065-amendments.md](history/ADR-065-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-10-31 | A full review carries the findings earlier chains left open | §5 rule 5: a PR's full-review brief lists the open findings of the PR's earlier review chains to judge by label, and numbers its own past every used label |
| 2026-11-01 | A coverage block may carry a default entry | §2 C, §5 rule 4: an optional top-level `default` stands for every range path the block does not name; a `not read` default makes the review partial |
| 2026-11-04 | A moved report's re-review reads its machine lines | §2 C, §5 rule 5: for a report moved to a PR comment, the previous findings are the posted body's `Finding:`/`Judgement:` lines; the brief does not fetch the comment |
| 2026-11-13 | An adjudication closes a finding from any earlier round | §5 rule 5: a judgements-only review based on an earlier round's head, marked on its second line, closes the findings raised there; never a checkpoint, a chain link or a review of its head |
| 2026-12-05 | bwrap is in the fabric's host contract | §6, §5 rule 3: `bwrap` (package `bubblewrap`) is in every profile's package list, and provisioning's host audit names a host without it, before a review there runs nothing |
| 2026-12-06 | The brief's purpose decides an adjudication | §5 rule 5: a report whose headers name `finding-adjudication` on base..head, base ≠ head, posts as an adjudication or not at all, whatever its base; every other report is held to the merge-base or checkpoint; the brief no longer refuses checkpoint ranges |
| 2026-12-07 | An imported path counts as read | §2 C, §5 rule 4: a path not read whose content came in only through a `policies/signing.json` `imported` tip (ADR-057 §5 rule 10), its blob at the head the tip's and at the base the shared one, is covered; the policy is the control plane's; no clone or no tip, not covered |
| 2026-12-07 | A judgement on a path its review did not read is absent | §5 rule 5: at gate 4c a `fixed` or `not-real` judgement from a review whose range holds the finding's path and whose block marks it `not read` (or that path deleted at its head) counts as absent; a finding left open by it is named `not_reviewed`; an unreadable range holds it the same way; out-of-range paths, no path and no readable block unchanged |
| 2026-12-14 | a deleted path is judged by its block's mark | §5 rule 5: a path the judging range deletes is no longer absent whatever the block says; the block's mark on it decides, as for any path, and the judgement's prose is never read for it |
| 2026-12-16 | The labels of one PR never collide | §5 rule 5: a PR's re-review brief numbers new findings past every label the PR's reviews used; `post-review` refuses a `Finding:` label a marked review of the PR already raised, and a review returned without a body; parallel reviews of one head post one at a time, a refused one renumbered past the highest |
| 2026-12-19 | a marked review whose machine lines do not parse is refused on | §5 rule 5: `post-review` refuses the post, since the labels it took are unknown, unless a later trusted review supersedes it (`Supersedes:`), as gate 4c lifts it (#902 round 1 F4, j1540; #909 round 1 F1) |
| 2026-12-23 | A drain writers file counts when its shape checks | §2 C, §5 rule 4: a `drain-writers.json` not read, at a place the control plane keeps one, is covered when its blob at the head passes a closed-shape check (keys sections of slices at the head, values exactly agent, host, observed); a failing or unplaced one is not read; the brief says so (#925, j360, j446) |
| 2026-12-27 | A change to the review machinery is reviewed by main's | §5 rule 8: the brief records the engine root's commit and whether its machinery paths are clean (`engine_commit`); for an agent-fabric PR touching that path set, `post-review` refuses, and gate 4d does not count, a review whose engine is missing, dirty or not on the default branch; only the owner's word arms past it (j1334, the owner's choice of 2026-12-26) |
| 2026-12-27 | A finding cites the tool results it stands on | §5 rule 9: each `Finding:` line of a Claude review has an `Evidence: F<n> \| obs-<n>` line citing the `review_*` calls it stands on, one showing its path; `post-review` warns on a missing, unknown or failed citation and refuses nothing; a gate only by a later amendment on measured clean citing (j1335, after #818) |
| 2026-12-31 | Three review ideas declined until a measure asks | §7: the fact-check pass waits on ADR-066 adjudication agreement, per-path lenses on ADR-066 seeded recall; a dispatcher-sealed `excluded` coverage set is declined, `default` `not read` and code-decided exemptions (§5 rule 4) cover it (j151) |
| 2026-12-31 | Judged out-of-range paths declined | §7: a coverage `judged` set vouching for out-of-range paths is declined, no wrong closing seen; out-of-range judgements close as before (§5 rule 5) until a case shows one (j151, j1342) |
| 2027-01-02 | A path-bound lens is not yet in ADR-066's configuration | §7: the per-path-lens decline no longer says a lens change is compared by ADR-066 rule 9; it would first need ADR-066 §2's configuration to take in lenses and the card (review of #973, F4) |
