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
