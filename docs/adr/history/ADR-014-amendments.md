# ADR-014 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-10-10 — A retitle replaces only the section it names; a section can be retired

Two rules move with ADR-050. Rule 4(a): the same-agent retitle replaced
every section of a topic, so a new claim that shared nothing with a topic
deleted sections it never named, measured in the 2026-10-10 drain. It now
replaces only the section the claim names by `merge_target` or shares its
cue with; a claim sharing nothing is a new topic. The assembler change is
not yet made; until it is, ADR-050 rule 11 has the drain report list every
same-agent retitle. Rule 7: a `merge_target` memory with no body retires
the named section, the route by which a record that is not a lesson leaves
the corpus (`slices.remove_sections` already exists). The retire path is
not built: the claims schema requires a non-empty body and `writer.py`
replaces the section with an empty heading, so ADR-050 rule 7 names the
three changes it needs.

### Amendment 2026-12-03 — A References entry is resolved by its kind

The dead-link report (the drain's `unresolved_links`, lint's warning on
the committed corpus) came with j565 without a record; rule 11 writes it
down and fixes how a *References* line is read. The line is rendered from
every kind of citation a claim carries (`slices.claim_block` flattens the
claims schema's free-keyed `citations`), and the resolver read each entry
as a slice topic. Measured on gzapp's corpus at 5c2d3e024: 195 dead rows,
of which 71 were `ADR-NNN`, 11 paths and 10 pull requests, all from
*References* lines, and 103 real memory links. Every one of the 71 is a
record in gzapp's own `docs/adr/` (ADR-024 its localization contract,
ADR-066 its status page), and five of the numbers are also agent-fabric
records on other subjects. Rewriting the slices to cite "agent-fabric
ADR-NNN" was the alternative the job proposed and is rejected: it would
point them at the wrong records. A bare number is its own repository's,
as `adr.CITE_RE` already reads one inside `docs/adr`. A path's staleness
stays `memory_check`'s; a pull request is not checked.

### Amendment 2026-12-06 — A section named in prose is resolved like a link

Holders cite a section of another slice in prose ("the section X in
[[Z]]") and rely on it after a merge or a split moves Z's headings; the
drain resolved only the `[[Z]]`, so a section that left Z went unseen
(InterWeave #829's re-review; one holder's hand check of 305 links was
the only one). #799 (python-dev-02, j209) adds `unresolved_sections` to
the drain report and its warning to lint, with the readers of
`unresolved_links`: X must be a `### X` heading of Z as the reader has
it. The phrasings read are the owner's scope, "the section X" and "the
sections X and Y" (with commas), each "in [[Z]]" or "in this file", X a
single slug-shaped token; "see X" and `[[Z#X]]` are not read. Like a dead
link, a missing section is reported, never a failure and never a
rewrite. Measured on InterWeave's corpus at 1b6b34bd0 with agent-fabric
at e9a45251c: the check reads 150 references and finds 0 missing; the
control, one reference renamed to an absent slug in a scratch copy, is
warned. A reference to a heading of several words is not matched at all,
and is not checked.

### Amendment 2026-12-27 — A memory the drain applied is deleted by its author

A correction or a retired memory stayed in its author's Claude memory
after the drain had applied it: fabric-status listed it as `obsolete`,
and nothing removed it but the author's hand or the 14-day drain bound,
so every later drain read it again and every session's index carried it.
The owner agreed on 2026-12-13 that the author deletes such a memory
once both halves are on origin/main: the committed drain report names it,
and the slice shows what the report says. #952 (python-dev-02, j1473)
adds `fabric-memory tidy`, which reuses fabric-status's reading of the
reports (`status.obsolete_memories`, given a reader of origin/main)
rather than a second one, and adds the correction half from the report's
`applied_corrections`: the memory's text must be the one the row
applied, the file no newer than the report's watermark, and the section
it wrote must stand in the slice. Reading from origin/main, not the
working tree, is the point: a report or slice only on a local branch is
not yet the corpus. Unreadable is kept apart from absent and keeps the
file. Deleting on age alone, the alternative, is rejected: a memory a
drain has not taken is lost. The command is a dry run by default, and
the `MEMORY.md` line goes before the file, so an interrupted run leaves
a file the next one finds, never a dangling index line.
