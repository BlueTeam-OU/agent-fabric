---
role: "language-culture"
class: workflow
topic: "cold-read-on-sonnet"
description: "how a cold read is dispatched — read-only Explore on model sonnet, never opus; report a miss with its example"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-en"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 04271d8ccbae9033
  - 3bac08b19518c343
  - 855ca55c3101eb26
  - 9fcb059d519abb75
  - d2476fb77f73a99d
---

## how a cold read is dispatched — read-only Explore on model sonnet, never opus; report a miss with its example

A cold read is a fresh reader with no context who judges whether a finished text reads naturally. Dispatch it as a read-only `Explore` agent on model `sonnet`, not `opus`. The dispatch guard does not ask the owner for sonnet, and it costs about a fifth as much. The `locale-worker` (on the logins that have one) stays on opus, as agent-fabric ADR-027 designs it. This was a fabric-coordinator DECISION with the owner's word, 2026-10-10.

**Why:** every opus Explore asked the owner for approval, and the accounts were near their weekly allowance. A cold read tests comprehension and naturalness, and sonnet does this well.

**How to apply:** give the cold reader only the text, its audience and the rules it must hold. Name the model in the Supplier-Review trailer ("cold read by a fresh dispatch (sonnet) ..."). If a sonnet cold read misses something that a stronger read would have caught, send the example to fabric-coordinator. The rule changes on evidence.

**What the reader needs besides the text** (reflection W43): cold reads
given only the composed text had most findings withdrawn: 12 of 12
(01a15f49), 13 of 13 (01a1628c), 13 of 14 (01a162a2), 10 of 11
(01a15f40). Most asked for a term that a text on the same screen
defines, or judged final values that the new key only quotes (status
texts, error sentences). Give the reader the texts shown beside the
new one on that screen, and mark the quoted values as final and out of
scope, so its findings fall on the new words.

**The reader reads my wording, not only the author's** (reflection
W44): six of its catches that week were in my own first drafts. Three
were a new "it" or "they" with two referents, in the sentence I wrote
to remove one (01a17211, 01a173bd, 01a173c6). One was a string that
did not say what the photo was included in (01a17b7d). Two were lines
that contradicted another section of the same page. The reader found
them only because it was given the page around the line (01a18bd0,
01a18bd3). So dispatch the cold read on the replacement text in its
place, after the edits. Before that, read each replacement sentence
for its own pronouns, since a fix for one pronoun often adds another.

**When the facts are fixed, tell the reader so** (j280, 01a1cba5,
2026-11-11): a whole public page was given with the rules but without
"the facts are fixed; judge only how it reads". The reader made 35
findings. I withdrew 22 of them, and most of those asked for new
content: limits, platforms, figures, a link, a failure mode. The 13
that I took were all wording: referents, "both", one noun per thing,
and a rule stated as a guarantee. So when a request says "do not
change a fact", put that sentence in the cold read's brief as well.

**A pass over a range: mark the range for the reader** (reflection
W48, InterWeave design-note passes, 2026-11-12 to 11-18): on a pass
of a few changed lines, the reader was given the passages around
them, and most findings were withdrawn, with text the range did not
change among the reasons named each time: 22 of 29 (01a1d023), 9 of
12 (01a1d0d4), 37 of 41 (01a1d56d), and "outside this range" again in
01a1d0db and 01a1d120. Give the reader
the surrounding text it needs for referents, but mark the changed
spans and tell it to report only on them.

**A behaviour finding goes to the author by name, not into the
withdrawn count.** When the reader finds a gap in what the text makes
the product do, it is not wording and not mine to fix, but it is often
real. Three such findings, named in my REPLY as "yours to decide"
(01a1ed69), became the author's work items on the next PR (01a1ed9c).
Three cold-read findings sent as questions a-c (01a1d0d4) became three
text changes (01a1d0d6). List each one in the REPLY as a question for
the author; do not fold it into "N withdrawn".

*Anchors: `policies/pull-requests/SKILL.md::Supplier-Review:`*

*Observed 2026-11-28 (language-culture)*
