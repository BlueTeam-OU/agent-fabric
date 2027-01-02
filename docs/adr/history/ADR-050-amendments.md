# ADR-050 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-20 — An anchor may name its project

language-culture-en reported (REPLY 369884) that memories drained in
agent-fabric cite paths in blueteam.ee and gzapp, and memory_check judged
every anchor in the slice's origin project: each such anchor read
stale-hard although its file stood in the other repository. Decided by
fabric-coordinator (job j307): an anchor may name its project by its
registry id, `<project>:<path>`, and is judged in that project's checkout;
when that checkout is absent the section is unchecked, never stale. An
unnamed path is the origin project's, as before, so no anchor already
written changes meaning. The single colon cannot be confused with `::`,
and a path segment never held a colon before (the schema refused one).

### Amendment 2026-12-04 — A memory rewritten under a new heading replaces its own claim

The interweave drain of 2026-12-04 (interweave 4f7eea0f8) landed
language-culture-en's split topics. In five of them
(en-edits-move-nearby-meaning, en-lists-and-cases,
en-only-and-quantifiers, interweave-test-step-prose,
supply-branches-and-commits) the agent had rewritten its own memory under
a new top heading ("how a list of cases or items is written…" became
"lists in my English: …"). The headings shared no cue, so rule 11 read
each as a new claim of the topic: the old text stayed, and the new one
was filed beside it as `<topic>-2`, repeating the same `###` sections.
The drain undid it by hand.

Rule 11's cue test was written against a measured defect: a same-agent
claim retiring sections of a topic that other memories of that agent
had written. That defect needs a topic holding several claims. A topic
whose files hold one claim, written by one agent, is that agent's one
memory: a claim of the same agent, class and topic is its rewrite, and
the heading it chose is the new heading, not a second subject. Decided
by fabric-coordinator (job j21): in that case the new claim replaces
the old one whatever its heading, and takes its file. A topic of more
than one claim keeps the cue test, ADR-014 rule 5 (an older claim
never supersedes) and an owner's decision stand unchanged. The build
is python-dev's, contracted by REQUEST; until it lands the drain
resolves the case by hand, as it did on 2026-12-04.

### Amendment 2026-12-05 — The single-claim rewrite is built, with its two exceptions

A 2026-12-04 decided that a same-agent claim of a single-claim topic
replaces it with no shared cue, and marked it not yet built.
python-dev-04's j184 (agent-fabric #780) builds it in
`tools/fabric/assembler/collisions.py`, with two exceptions the rule did
not name, which the review of #780 (round 4) asked to be written: a
topic file an earlier correction was applied into
(`shapes.corrected_here`) is no single memory's claim any more, and a
rewrite there would undo the correction; and a drain that brings the
topic more than one claim is not one memory rewritten. Both keep the cue
test. The rule drops "not yet built" and names them, at python-dev-04's
request (REQUEST 01a2432b). Written by fabric-coordinator as job j40.

### Amendment 2026-12-11 — The same evidence under a new topic replaces its own section

The 2026-12-07 drain of kutaisi-shop-transit (gzapi-org/kutaisi-shop-transit#8)
landed one memory twice: `domain-transit/solution/redacted-outputs-reproduce-from-cache.md`
and `kutaisi-outputs-reproduce-from-cache.md`, both `derived_from:
[ba0a60f212bb9c25]`, one agent's. The 2026-10-31 drain had written the
memory with the deployment's name substituted in its topic; the
2026-12-07 drain no longer substituted it, so the same memory, with the
same evidence id, arrived under a new topic. The flat `solution.md`
recorded the old topic, the layout rule moved it to that topic's file,
and nothing compared the two: rule 11's rewrite looks inside one topic
only. Measured over every corpus on fabric-h2 (2,689 slices), one
identical `derived_from` set within a role and class occurs exactly
once, this pair; partial overlaps (8 pairs) are a topic's budget parts
and multi-claim topics and stay legitimate.

Decided by fabric-coordinator (job j197): a claim whose evidence ids
are the whole `derived_from` of a single-agent section of its role and
class in another topic replaces that section as the same-agent
rewrite, in the directory shape and through the flat file's migration
alike, and lint refuses two slices with one `derived_from` set. The
assembler's build is python-dev's, contracted by REQUEST; the lint is
fabric-coordinator's; both are built, the assembler in #866 (j214) and
the lint in #863. The landed kutaisi-shop-transit copy is retired by
hand, since no later drain brings its memory again.

### Amendment 2026-12-12 — `/home/runner` is no login's home

Rule 12's `/home/<login>` patterns took `/home/runner`, the home of
GitHub's hosted-runner account, and the drain rewrote it to `~`. That
changed a measured fact: devex-tooling's memory of an apt stall on CI
(InterWeave #735, finding F6) cited the runner's path, and after the
substitution the slice read as a path on one of our accounts. The
pattern exists because a login's home names one account on one host
and a slice travels into every repository; `runner` is neither ours
nor one host's, it is the same on every hosted runner.

Decided by fabric-coordinator (job j77, from develop-qzapp/user j1002):
both `/home/<login>` patterns skip `runner` exactly, so `runner-02`,
`runners` and `runner_ci` are still redacted, and a session scratchpad
under `/home/runner/agent-fabric-tmp/` is still refused by its own
pattern. No general service-account exemption: a list of guessed
service names would let a login of the same name through, and no
other one has been observed. The next one is added when a slice shows
it redacted. No fabric login is named `runner`
(`tests/test_hygiene_private_network.py` holds both sides).

### Amendment 2026-12-12 — The generic patterns are the engine's, and its hashes judge the operator's literals

After move-plan step D the fleet's hygiene list and the projects
registry live only in the private operator repository, and
agent-fabric's CI sets aside the lint rules that read them (ADR-045
rule 9). A name, a handle, a host path, an address or a project's
name in an engine pull request would then merge into the public
repository before blueteam-fabric's CI saw it.

The owner approved the design on 2026-12-12. Of the list's eighteen
patterns, sixteen are shapes that mean the same whoever runs the
fabric: the three private ranges and their dashed form, outside IPv4
and IPv6, the two home-path forms, the host, account and session
scratch paths, claude.ai links, and the four GitHub-owner patterns
with their organisations' list. They move, unchanged and in order,
to `tools/fabric/hygiene-generic.json`, beside the code, not under
`policies/`, which ADR-045 rule 2 makes the operator's. The loader
applies them after the operator's list, the order the drain had. Two
patterns are literals, a person's name and the handles built from
it. They stay in the operator's list, and their entries name the
words in `literals`.

`tools/fabric/hygiene-hashes.json` carries a sha256 of the scheme and
the normalised token of each literal, each project id and
repository name, and each program. An old id is not hashed as one:
upstream's name for a fork stays writable, as the literal rule leaves
it. An old id the registry also lists as a repository name, current
or moved from, is hashed as that name and stays refused: the hashes
judge a spelling, not which field it came from. A program is hashed as spelled. A
normalised one named like its project would exempt the id in every
spelling. Lint runs the rule with the operator present too: a rule
run only without one would meet its first false positive as a red
public CI. It judges the engine's generic files and prompt sections, and
where the operator's list is absent it stands in for that list's
names in every text the list judges: agent-fabric's own slices stay
in the public repository after step D.

Words join across one `-`, `_` or `.`, and a name's across spaces too,
never across a slash or a quote. That keeps legal, as before, a
runtime path whose two directories spell a project's id, and a module
that builds a binary's name from two strings. One engine variable reads as a repository name and is exempt
as exactly that string (`HASHED_SELF`).

A name of two or more words, which the operator's pattern refuses
with any tail of letters and digits (a CamelCase or run-together
handle), is hashed again under `name_prefixes`. A run of words whose
token starts with such a hash is refused. A one-word name keeps its
digit tail only, as the operator's patterns give it, so the prefixes
add no match those patterns would not make (PR #876 review, F1).

The trade-off is the owner's: an unkeyed hash confirms a guess and
lists nothing. A keyed one would put a secret into a CI that runs a
pull request's code. Built in j1453, from fabric-coordinator's brief.

### Amendment 2026-12-23 — Who wrote each section moves to its own file

Rule 3's per-section writer was a key of the drain report, `section_writers`, and was 72% of the lines a drain added: a reviewer could not read it, so no drain review was coverage of its head (j360). The assembler now writes it to `drain-writers.json` beside the report, and `drain_writers.py` is its one reader and writer, joining the files back into the one map the flag run and the merge have always read (python-dev-04, BlueTeam-OU/agent-fabric#925). A file holds only paths of the repository it is committed in: the operator repository's sections (the report's `operator/<path>`) go to that repository's own file at the root of its field corpus, and a corpus the operator holds for a project (ADR-075) spells its keys as the operator repository's paths. A report written before the split is read as the previous writers, so the first drain after it loses none.

Because the file's grammar is closed, a review gate checks its shape against the head instead of a reader (ADR-065 A 2026-12-23), and the writer is held to that grammar: a section whose author is known without a host or a date observed gets no record and is routed as rule 3 routes a section with none, never a placeholder that would name no one. Every recorded value read on 2026-12-23 already had all three (fabric-coordinator, j446).

### Amendment 2027-01-01 — check-hashes compares with the pinned engine's hashes

Rule 12 said `fabric-hygiene check-hashes` is for blueteam-fabric's CI and not which engine's `hygiene-hashes.json` it compares the operator's literals with. It is the engine at the operator's `engine-ref`, as for the operator's other checks (ADR-045 §5 rule 9, amended the same day, which gives the reasons and the order a new literal lands in): those are the hashes a host lints with. Recorded from what rule 8 of ADR-045 (A 2026-12-30) and the operator's workflow already do; the first workflow compared with agent-fabric's `main` only because no pin existed yet (j1459).

Written by fabric-coordinator as job j1465.
