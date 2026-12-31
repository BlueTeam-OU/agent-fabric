# ADR-075 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-21 — Every project of the operator's own client, not only a public one

§5 rule 2 required the operator form of a project whose repository is public. It now requires it of
every project of the operator's own client, public or private, the operator repository itself excepted,
and lint warns on one still on the default form; a customer's project never declares it, as before.
The title, the Scope line, §1, §2, §3, §4, §6, §7 and §8 read accordingly (§3 keeps "public repositories
only" as a rejected alternative, §8 no longer narrates the widening): a drain's project halves become commits on the operator's
one drain pull request, the public repositories move first and the private ones after, and the way
back to the default is a project passing to another client. The owner's word, 2026-12-21, before
acceptance: only the operator is an operator, a customer is not, and a customer's memory keeps the
organisation ADR-045 §5 rule 6 already gives it. Visibility is a setting a repository can change, and
the guard already ignored it.

### Amendment 2026-12-25 — The undo guard reads a moved slice's history in the project's checkout too

§5 rule 7 is new. The drain drops a claim whose text is one a section held in an earlier commit, reading
that history with git in the repository it writes. For a project in the operator form that repository is the
operator, where the corpus begins at the commit that copied it; every curation made to a slice before then
(a review's fix in place, a de-identification) is in the project's own history only, so the first drain after
a move wrote the curated sections back to the text their authors' memories still held, and nothing reported it.
The guard now reads both homes. Which checkout is the drain's word, as it is for every project half; one that
holds no pointer may end before the move, and a shallow one before the curation, so either is refused rather
than read as a history with nothing in it, which is the rule the guard already keeps for a history git cannot
read. Carrying a list of earlier texts into the operator at the copy was the alternative: it is one more file
to keep in step, and the history it would copy is already where the drain looks for the project's tree.

### Amendment 2026-12-30 — The undo guard compares by the sentence, not only the whole text

§5 rule 7 gains its second paragraph. The whole-text guard misses an update that carries a curated-out line
inside otherwise new text: a same-agent memory re-harvested after a review took one sentence out of its
section wrote that sentence back (gzapp #1424, F1 and F2, the drain of 2026-12-28), and the regression check,
comparing whole files, did not see it either. The guard now compares units, the sentences of a paragraph or of
a list item, and each table row and code line, against what every section the claim would replace holds now
and held before, in both homes, and holds a claim that brings any one back. The unit is chosen so a re-wrap
moves none: whitespace collapses inside a paragraph, and a list marker splits only where a line-by-line
reading splits too. A retitle is judged only where its agent alone wrote the topic's file, and never by the
one memory's section in a file a correction was applied into, because neither holds one memory's claim.
`merge_target` stays the way to mean the older text. Built in #963 (merge a10bab1a0), its rule paragraph taken
from that pull request's description as its seven review rounds left it. Two gaps are named rather than
closed: a text re-applied from a sibling slice's history, which only that slice's history would show, and,
inside an open list, a re-wrap that puts a marker of the list's own kind at a line start, which the list's items,
carrying no closing stop, do not tell from the next item (#966, merge c6e3a07e0, left only this case and a sublist
of another kind under an unpunctuated parent, read as a line break inside the parent and merged into it).
