# ADR-065 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-31 — A full review carries the findings earlier chains left open

#425 merged with F5 open. An earlier review chain raised it, nothing judged it, and a fresh full review of the head started a chain of its own, which the review gate read as "head reviewed". Gate 4c of `fabric-pr arm` now refuses on a finding open in any chain (`tools/fabric/github/arm_findings.py`, #437). That closes the merge, but the next full review still did not know the finding existed, so the PR could only be armed by a re-review on the old chain or a `--defer`.

A PR's full-review brief now reads the PR's reviews with the same reader and from the same accounts (the PR's author and `AGENT_FABRIC_REVIEW_POSTERS`), and lists each open finding with its label, level, place and the head it was raised on, for the reviewer to answer in a `Judgement:` line. The reviewer numbers its own findings past every label the PR's reviews used, closed ones included. A judgement goes to its own chain whenever that chain raised the label, so a new F5 would take the judgement meant for the old one. A finding raised on the head under review is another engine's same round, and blind review (ADR-020) keeps it out; its label still counts. Reviews that cannot be listed refuse the render, and so does a listed review that cannot be read (no body, no machine lines, a malformed line), since rendering either as none is the gap this closes: its open findings would go uncarried and its labels reused (#437 round 3, F6). The Codex engine is handed none: its answer carries findings only and its renderer numbers them from F1, which a follow-up of its own changes.

### Amendment 2026-11-01 — A coverage block may carry a default entry

A memory drain's range is a thousand paths, and a block naming each one was 148KB against the 60000 characters a block may hold, so its review could not be posted at all (#447). A block may now carry an optional top-level `"default": {"status", "reason"}`, the entry of every path of the range the block does not name. It is a key of its own, not a path called `*`, since a file may be called that. A path the block names keeps its own entry whatever the default says, and a path named outside the range is still refused, so the default never widens what a review may claim. A `not read` default makes the review partial, and the line after the marker says so: the block alone cannot show that no path falls under it, so it is never counted as coverage of the head. A block without a default reads and posts as before. The Codex engine builds its block from its answer schema's per-path arrays and does not yet emit a default.

### Amendment 2026-11-04 — A moved report's re-review reads its machine lines

A report that with its block is over the 65000 characters a review holds is posted as a PR comment first, and the review keeps the marker, the partial line, the report's `Finding:` and `Judgement:` lines, the block and the comment's link (#370). §2 C said the previous report is the checkpoint review's posted body, which for such a review is not the report: the re-review brief quotes the body (`review_checkpoint.last_checkpoint_review`, `review_brief`), so the reviewer is handed each finding's label, level, place and summary, and not its prose. A memory of the coordinator's had read the gap as needing `previous_findings` typed as a file, which §5 rule 5 refuses on a PR's re-review (python-dev-03's REPLY 01a16fcd-3881 raised the question).

The body stays the previous report, and the rule now says what it holds. The brief does not follow the link: the comment is a second object no marker names and no check ties to `post-review`, while the body's machine lines are exactly what `fabric-errors` and gate 4c of `fabric-pr arm` read, so the re-review judges the same findings the gate counts. The reviewer reads the tree for each finding's place, and a finding whose line is too thin to judge is answered `partly` with what it could not see, which the gate keeps open. Fetching the comment would also bring back the size the move was made to avoid into a brief that already carries the re-review diff. No code changes.

### Amendment 2026-11-13 — An adjudication closes a finding from any earlier round

gzapp#1246 could not be armed. A finding raised in round 1 of a three-round review stayed open in gate 4c: the only review that could judge it was one based on round 1's head, and that base is neither the PR's merge-base nor its last checkpoint's head, so `post-review` refused to post it. A judgement in a later round went to that round's own chain, and the old finding was not in it. The owner chose `--defer` on 2026-11-12, and the gap was contracted to devex-tooling (REQUEST 01a1cf77).

`post-review` now accepts one more base: the head of an earlier posted review of the PR that raised findings, for a report whose machine lines are only `Judgement:`s of labels raised on that head and `Finding: none`, read at a later commit. It writes `review_coverage.ADJUDICATION_LINE` as the body's second line. Gate 4c (`arm_findings`) applies such a review's judgements to the findings raised on its base and to no other, which tells apart two rounds that both number an F1. One that raises a finding is read as unknown, since no later review would judge its findings. An adjudication is no link of any chain and is never a checkpoint (`review_checkpoint` sets it aside); taken as one, it would move the next review's base back to the head it adjudicated. Nor is it a review of its head at gates 4 and 4b (`review_status.verdicts.uncounted_v2` names it): its reviewer may raise no finding, so counted there it would cover commits after its base that nobody reviewed. For the same reason the brief refuses the two ranges `post-review` takes as a round and cannot tell a judgements-only report on from a clean one: from the last checkpoint's head (the next round) and the checkpoint's own range (its second engine). The brief's `finding-adjudication` mode, which had refused every range but head..head (j558), renders base..head for a PR when its base raised findings, and lists them from the posted reviews.

### Amendment 2026-12-05 — bwrap is in the fabric's host contract

§5 rule 3 runs every check under bubblewrap, and §6 had a developer host read back once, before the part B commit. A host provisioned after that was never read back: fabric-h2 had no `bwrap` until the owner installed `bubblewrap` there on 2026-12-05, and four review rounds of #789 were posted from it with every check reported as not run. The sandbox failed closed, as rule 3 asks, so nothing was counted that was not checked; the gap was that nothing said the host lacked it except a review's coverage.

`bwrap` is now in the fabric's host contract (`FABRIC_HOST_TOOLS` in `runtime/provisioning/platform/detect.sh`), mapped to the package `bubblewrap` on every profile (j210, python-dev-02, #784), though no hook or script calls it: `packages.sh` lists `bubblewrap` for every profile, and provisioning's host audit (step 0) names it with its install hint on a host without it. CI's platform-smoke jobs and the stripped nightly install it from the profile's package map, no longer as an extra (j48). A container that refuses bwrap user namespaces still runs no checks, and `test_review_mcp` still probes and skips there (j830); this changes what a host is given, not what the sandbox proves.

### Amendment 2026-12-06 — The brief's purpose decides an adjudication

#588 round 3 found what the 2026-11-13 amendment left: `post-review` asked whether a report was an adjudication only after `base_refusal` refused its base. When the base branch had reached the head an adjudication was based on, that head was also the PR's merge-base, so a judgements-only report from a reviewer the brief barred from raising findings posted unmarked, as a counted round; the brief refused neither. The brief's two refusals of a checkpoint range covered the other two such bases, but asked `checkpoint()` at render, and a GitHub error there answered none, which the post read differently (j837).

Neither the range nor the PR's reviews can tell an adjudication from a clean review; the brief that barred its reviewer from raising findings can, and its dispatch header says so. `post-review` now takes a report whose headers name the purpose `finding-adjudication` on base..head with base ≠ head as an adjudication and nothing else: it is checked by `adjudication_refusal` alone, posted marked, or refused, never accepted as a round. Every other report is checked by `base_refusal` alone, with no fallback, so a judgements-only report briefed as a review is no adjudication on any base. Headers naming different purposes are refused (devex-tooling, REQUEST 01a248d1, folded on #795). The legacy head..head adjudication stays what it was, the next round from the checkpoint at that head.

Two consequences. The header's purpose is now load-bearing, so the renderer writes `finding-adjudication` for that mode whoever renders it: a caller's purpose in its place would send a judgements-only report to `base_refusal`, which posts it on the merge-base as a counted round. The second engine passed `second-engine-review` for every mode, but writes no `Judgement:` lines and so cannot adjudicate at all; it now refuses the mode before it runs (#795 F2). The brief no longer refuses an adjudication based on the last checkpoint's head or on that checkpoint's own range, and asks no checkpoint for one: both post as adjudications now.

### Amendment 2026-12-07 — An imported path counts as read

blueteam-fabric#2 brings agent-fabric's `operator/` history into blueteam-fabric (ADR-045 step C, j1283): 1396 commits filtered by `git filter-repo`, merged with `--allow-unrelated-histories`. Its review (6215570776, `Finding: none`) read the one live-check record line by line and marked the 1125 imported data files `not read` under its default, verified instead by tree identity with the source, a mode scan and a secret scan. By rule 4 that review is not coverage of its head, and a second review reading 1125 data files line by line would check by eye what the tree hash already proves: that the files are the source's, byte for byte. ADR-057 §5 rule 10 already leaves the signatures of such a history unjudged by the tip `policies/signing.json` `imported` lists. The owner chose on 2026-12-07 that the same tip settles review coverage, over a second review.

A path not read now counts as covered when three things hold, all computed from the clone: a tip the policy lists for the PR's repository is an ancestor of the head; the path's blob at the head is the tip's; and its blob at the base is the one the base and the tip last shared, or there is none where they share no history (step C). The last condition is what makes it "only through" the imported history: a path the receiving side changed since the shared commit, or one the merge resolved differently, fails it and must be read, as ADR-057 judges that merge like any other commit. Step D (the re-run that brings the operator's later history in on top of step C's) meets it with step C's tip as the shared commit, and needs no further rule.

The policy is read from the control plane, as the pre-push hook reads it, never from the tree under review: a PR that adds a tip and imports its history in one range would otherwise excuse its own reading. A tip covers once its policy change has merged after review, which ADR-057 §5 rule 10 already asks. Where it cannot be computed, a tip the clone lacks or a reader holding no clone of the repository, the path stays not read: unknown stays unknown, as rule 4's readers have always treated it. `post-review` is unchanged and still says the review is partial: the report states what its reviewer read, and the readers decide what counts. The readers are changed in one place, `review_coverage`, so the gate, the checkpoint and the reports cannot read one review two ways (j1319, contracted to python-dev).

### Amendment 2026-12-07 — A judgement on a path its review did not read is absent

Gate 4c (`tools/fabric/github/arm_findings.py`) closes a finding when a later review judges its label `fixed` or `not-real`, whatever that review's coverage block says about the finding's path. A judging review that marked the path `not read` has not looked at what it vouches for, and its judgement is the one gate 4c lets win. alibaba/open-code-review compares two review runs the same way: an earlier finding on a file the later run never read is `not_reviewed`, never resolved (its `internal/session/compare.go`, read 2026-12-07).

Such a judgement now counts as absent: the finding keeps what the judgements before it left, so an earlier `real` stays open and an earlier `fixed` stays closed, and one that stays open because of it is named `not_reviewed`, apart from a finding nobody judged. The rule reaches only a path inside the judging review's range: `post-review` refuses a block that names a path outside its range, so a fix-range re-review could never mark an untouched path read, and holding those paths to the rule would leave every `not-real`, and every fix that landed in another file, open for ever (python-dev-01's reading of the first contract, REPLY 01a250de-7a6a). A path is matched by its path part (a `Finding:` path may carry `:<line>`) and by either name of a rename in the judging range, and a path deleted at the judging head is never read. A range gate 4c cannot read (no clone, git fails) is unknown, so a path its block leaves `not read` under its default is held the same way, never assumed outside the range. A finding with no path (`-`) and a judging review with no readable block are judged as before. Letting a judging review vouch for paths it read outside its range is a change to the block and to `post-review`, left for later. Built by python-dev-01 (job j301, REQUEST 01a250dd-b376), in the same pull request as this amendment.

### Amendment 2026-12-14 — a deleted path is judged by its block's mark

§5 rule 5. As amended on 2026-12-07 the rule counted a judgement on a
path deleted at the judging head as absent, "whatever the block says".
A fix that deletes the finding's file then left nothing a later review
could read, so the finding could never close and needed `--defer` on
every arming: gzapi-org/gzapp#1295 F2, judged fixed by re-review
6276425291 with the deleted path marked read, stayed not_reviewed. The
owner put the waiting P3s into one round on 2026-12-14 ("fix all P3
that are waiting ... in one round") and said the same day that the
word covers this round's amendments ("my word covers the amendments");
the gate change came in it (BlueTeam-OU/agent-fabric#893).

The first form of the change also closed such a finding when the
judgement's reason named the path's deletion. The blind reviews of
#893 found that matching prose closed findings on negations, gerunds,
possessives and other files' names, and missed a sentence-final path
(round 1 F1; round 2 F1, F7, F8): free text is no field a guard can
decide from. The named deletion was dropped. A deleted path is now
judged by the block's mark on it, as any other path is: its own entry,
else the default.

### Amendment 2026-12-16 — The labels of one PR never collide

§5 rule 5. Arm's gate 4c tells two findings with one label apart only
by their order, and `--defer <head>:F<n>` lifts every finding of that
label at once. BlueTeam-OU/InterWeave#752 had six partial reviews of
one head, briefed side by side, every one numbering from F1: the PR's
F1 was six findings, and one deferral would have lifted them all
(REQUEST 01a25f46-ca20-7297-bb59-013f729c1659, 2026-12-10).

The brief already numbered a full review past every label the PR's
reviews used (A 2026-10-31), but nothing held a report to it, and a
re-review was told no number at all. `post-review` now refuses a report
whose `Finding:` line raises a label any review of the PR carrying a
marker already raised, whoever posted it, and fails closed on a review
GitHub returns without a body, since a posted review cannot be withdrawn
(python-dev, 79c567c7a and 6485f722b, BlueTeam-OU/agent-fabric#855). A
marked review whose machine lines do not parse is skipped, so it holds
no label: narrower than the full review's brief, which refuses on one
(#902 round 1 F4); the rule states what the tool does.
`Judgement:` lines are not held: naming an earlier label is what they
are for. The Codex re-review numbers past the used labels in the same
merge; the Claude re-review brief does so in the pull request of this
amendment (j1075).

A brief cannot prevent the parallel case: briefs rendered before any
report posts all read the same labels. The refusal catches it, and
the rule says what follows it, so no blind review is thrown away for
its numbering: the session posts reviews of one head one at a time, and
renumbers a refused report's finding labels, and nothing else in it,
past the highest posted before it posts again. Disjoint label starts
handed to each parallel brief were considered and left out: they need
a request field every session would have to set right, where the
refusal is already the one place every report passes.

### Amendment 2026-12-19 — a marked review whose machine lines do not parse is refused on

The 2026-12-16 note above said such a review "holds no label" for `post-review`: skipped, narrower than the full review's brief, which refuses on one. The tool now refuses the post as well, since the labels the review took are unknown and a new report could reuse one of them (#902 round 1 F4, j1540). A later trusted review that supersedes it with a `Supersedes:` line lifts the refusal, as `fabric-pr arm`'s gate 4c lifts it (#909 round 1 F1). The 2026-12-16 note is left as it was written; this one says what changed.

### Amendment 2026-12-23 — A drain writers file counts when its shape checks

A drain's report carried `section_writers`, who last wrote each slice section (ADR-050 §5 rule 3): 72% of the lines a drain added, thousands of keys no reviewer pages and every drain review marked `not read`, so no drain review was coverage of its head (j360). The map now sits in its own file, `drain-writers.json`, beside the report (python-dev-04, BlueTeam-OU/agent-fabric#925), and its grammar is closed: keys `<slice path>#<heading>`, values exactly `agent`, `host` and `observed`. What a reader would check there, a machine can: that each key names a section the head holds, and each value is a login, a host and a date.

`review_coverage.judge_review` therefore counts a writers file left `not read` as read when `writers_problem` passes on its blob at the head, beside the imported-history case of A 2026-12-07, in the one place every reader asks. The paths it checks come from the control plane, `writers_files_for` from the registry and `layout`, never from the tree under review, which would let a pull request choose what a machine reads for it. Any doubt is not covered, and the reader says which key failed. The brief's coverage rule (`review_brief.COVERAGE_RULE`) and the Codex prompt tell the reviewer it may leave that one file unread, with the reason `machine-checked`.

The check stays closed, and the writer is held to it (fabric-coordinator, j446). Every value in the drain reports of every corpus read on 2026-12-23 carries all three fields, so the writer's optional `host` and `observed` were never exercised; a value without them now records no writer, and the section goes to its role's running holder as ADR-050 §5 rule 3 already routes a section with none. A placeholder host or date was refused: it would pass the check while naming no one. A corpus held in the operator repository (ADR-075) keeps its writers file there, at `projects/<id>/memory/drain-writers.json`, its keys spelled as paths of the operator repository (each file holds paths of the repository it is committed in, as the operator's own file already does), and `writers_files_for` names that file for each such project when the repository under review is the operator's. Until both are built, the two cases fail closed: the review stays partial, never counted on less.

### Amendment 2026-12-27 — A change to the review machinery is reviewed by main's

alibaba/open-code-review's PR review skill (`skills/open-code-review/scripts/review_pr.py`, read 2026-12-07) stops, and asks for an independent review, when a PR changes the files that shape its own review. A read-back in a session standing in a job copy on 2026-12-27 (the live check `2026-12-27-develop-qzapp-review-machinery-provenance.md` in the operator repository) showed that agent-fabric already avoids that threat by construction. The brief, the lenses, the reviewer's agent file, the review server and the arm all run from the control-plane root (`roots.engine_root()`). The card is read at a base the default branch contains (A 2026-10-14). The read tools disable git attributes and excludes, so a PR's `.gitattributes`, `.gitignore` or `.gitmodules` changes nothing the reviewer sees.

One gap was left, and nothing recorded or checked it: that root's own state. A session whose `AGENT_FABRIC_ROOT` names a job copy, or whose control plane has a supplied branch checked out or an edited lens, renders the review of a change to the review machinery with that change's own code. The posted review then counts. The config fingerprint (§2 C) hashes the agent file, the card and two version strings. It does not hash the lenses, the server or the commit.

The owner chose, on 2026-12-26 in the session, a provenance check over a second engine. Codex renders the same brief (ADR-053 §5 rules 1-2), so it is no more independent of a changed brief builder. The owner's word of 2026-10-13 keeps it additional, not blocking. The check follows the card's rule: what governs a review comes from a commit the default branch contains.

The machinery is one path set, so the brief, `post-review` and gate 4d cannot disagree about it. A test holds the set against the files that decide a review. `.gitattributes`, `.gitignore` and `.gitmodules` are left out of it, because the read tools already ignore them; the test that holds that neutralisation is what keeps them out. The enforcing points are `post-review` and the arm, which run from the control plane. A CI job would run the PR's own code, and what a PR changes cannot judge that PR. The commit hook has nothing to refuse, since no commit is wrong for touching the machinery.

The pull request that brings this rule touches the set itself. Its review is rendered from the control plane at main, so it passes the rule it adds. The arm that judges it is main's, which has no gate 4d yet.

### Amendment 2026-12-27 — A finding cites the tool results it stands on

alibaba/open-code-review's analysis mode (`--analysis`, read 2026-12-07) gives every tool result an observation id, makes the report cite the ids, and has a program refuse a citation that is missing, malformed or names a failed call. python-dev-03 built the two halves this fabric can check (REQUEST 01a250dc-e5d4, BlueTeam-OU/agent-fabric#818): the review server stamps each `review_*` result `OBS: obs-<n>` and appends the call to an observation log under the agent's state directory, and `github/review_observations.py` checks a report's `Evidence:` lines against that log, scoped to the review's range by the commits each call resolved. Nothing told a reviewer to cite and nothing ran the check. Read on 2026-12-27 against #948's three posted reviews and this account's 55 logs, the check found rows inside each range and named every one of the eight findings "no Evidence line"; an empty log directory gave the one "no observation log" instead, so the first answer was a reading.

The citation is a machine line, not `[[obs-<n>]]` in prose as `ocr` writes it: a review of this feature quotes ids, and a reader of prose would count the quotes. Its shape is one constant beside the `Finding:` shape (`review_lines.EVIDENCE_SHAPE`), so the brief's Report lines, the agent file's example and the reader cannot drift; a test passes the agent file's example through the validator, with a control that strips its `Evidence:` lines and is caught. A citation must include a call that showed the finding's path, because the built-in Read, Glob and Grep carry no id: a finding read only through them cannot be cited, and the rule says so rather than leave the reviewer to discover it.

It gates nothing, for three reasons. An id proves the reviewer looked, never that it read correctly, and a patch `review_diff` of the whole range covers every path at once. No live review has cited yet, so nobody knows how often a sound finding would be warned on. And ids count per server process: two sessions reviewing one range give two calls the same id, which the reader reports as ambiguous rather than resolve. `post-review` therefore prints the problems as warnings for a Claude report that has findings (a report of `Finding: none` and a Codex report, which has no ids, are not checked) and posts as before; that wiring is devex-tooling's, whose entry `github/` is, by REQUEST. Making it refuse or uncount is a later amendment, argued from a record of the warnings on real reviews.

The agent file is part of the config fingerprint (§2 C), so once this is distributed the first review of each open PR after it is a full review, not a checkpoint round.

### Amendment 2026-12-31 — Three review ideas declined until a measure asks

Three ideas taken over from develop-qzapp/user's ideas list (REQUEST 01a25610-7eb1, jobs j1339-j1341, now the coordinator's j151) were each asked for a decision before any code. None names an observed failure; each answers a problem a measure this fabric already defines would show first.

The fact-check pass (j1340, from `ocr`) would flag a finding the diff contradicts and act on nothing above P3. That is a precision problem. ADR-066's adjudication agreement and per-level precision measure it, and neither has a label yet (`docs/review-calibration/` does not exist on main). A second dispatch per review to fix a rate nobody has read is cost without evidence (ADR-036); it is taken up when a held-out rate shows false findings.

Per-path lenses (j1341) would bind a lens to a path so the dispatcher cannot forget it. That answers a missed lens, and no miss has been traced to one: lenses today are named in the brief and the card, and `general` is always on. ADR-066 seeded recall is the measure; a lens bound by path changes the reviewer's configuration, which rule 9 of that record asks to be compared.

The `excluded` coverage set (j1339) would let the dispatcher seal, before dispatch, paths outside the coverage denominator. The request asked first whether `default` `not read` covers it. It does for honesty: a skipped path is said, with its reason. What it does not do is count — and that is deliberate (§5 rule 4): the author does not choose what the review may skip (ADR-000, P3). Where a kind of path needs no reading, code decides it, as imported history (A 2026-12-07) and drain writers files (A 2026-12-23) are decided, each by its own amendment.

ADR-066's Future Evolution carries the one idea of the six that is taken as a measure (harvested defects, j1338); ADR-020 §3 carries the declined severity shape (j1337).

### Amendment 2026-12-31 — Judged out-of-range paths declined

The sixth idea (j1342, now the coordinator's j151) would let a judging review vouch, in a `judged` set of its coverage block, for out-of-range paths it read, so that `not_reviewed` could cover a finding judged `fixed` elsewhere or `not-real` on a path the fix range never touched. Its evidence was python-dev-01's REPLY 01a250de-7a6a, asked for again. The answer (REPLY 01a2ccdd) is that the point was structural, read from `post_review` refusing a coverage block that names a path outside its range, and that no PR or review was seen where an out-of-range judgement closed a finding wrongly or unread; no survey was made.

That structure is what the amendment of 2026-12-07 already settled: a judgement is held absent only when the finding's path is in the judging range and marked `not read`, and an out-of-range path closes as before, because a fix range cannot mark an untouched path read. A `judged` set would add a field every reader parses and a reviewer's claim nothing checks, to cure a failure nobody has seen (ADR-001). It is declined; a case of a wrong out-of-range closing reopens it.

### Amendment 2027-01-02 — A path-bound lens is not yet in ADR-066's configuration

The 2026-12-31 decline of per-path lenses said a lens bound to a path "is a change to the reviewer's configuration" ADR-066 rule 9 compares. The review of #973 at d9734bfb found that it is not: ADR-066 §2's configuration is the engine, the resolved model id, the effort and the rendered instructions' sha256, and the lenses and the project card are separate files the brief renderer reads, so changing one starts no new configuration and no rule 9 comparison (F4). The decline stands on its other ground, that no miss has been traced to a lens; §7 now says what a path-bound lens would need first.
