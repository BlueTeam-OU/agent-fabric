# ADR-075 — The operator's projects keep their memory in the operator repository

**Date:** 2026-12-20
**Status:** Proposed
**Decision Makers:** the owner; drafted by fabric-coordinator
**Scope:** where the drained memory corpus of a project of the operator's own client lives, its repository public or private: the registry's `memory` field, `tools/fabric/layout.py` `project_memory_root` and every reader of the corpus path, the in-tree pointer, the drain, lint and the commit hooks that refuse a corpus in a tree whose corpus is in the operator
**Pillar:** P1
**Class:** engine

## 1. Context and Problem

ADR-013 keeps a project's knowledge in the project's own repository,
under `<working copy>/.agent-fabric/memory/`, so a `solution` slice is
versioned with the tree it describes. That holds while the repository is
private. Three managed repositories are public, the engine itself among
them, and an agent writes its memory from the working copy it stands in:
a company matter learned while working in the engine's checkout drains
into the engine's public corpus.

A blind review of a drain can hold such a slice back, but only once a
reviewer recognises it, and a branch pushed for that review is already
public. A name pattern cannot tell a company matter from method: the operator's own names appear in about one slice in seven of
that corpus, almost all of them method. A rule that depends on an author
or a reviewer recognising every such fact fails once.

The operator's private repositories hold the same matter in a weaker
form. Each keeps the corpus of whatever was learned while working in it,
readable by whoever reads that one repository and by none of the
operator's others, and a repository that turns public carries its corpus
out with it. Visibility is a setting a repository can change; where the
operator's knowledge lives should not follow it.

## 2. Decision

A project of the operator's own client, public or private, keeps its
project memory corpus in the operator repository, at
`projects/<id>/memory/`, never in its own tree; the operator repository
itself, whose tree is the operator, keeps the default. A project of any other
client keeps its corpus in that client's own repositories (ADR-045 §5
rule 6): a customer is no operator. The operator's registry declares the
operator form in the project's `memory` field, which the engine now
honours; the project's tree carries a one-line
pointer file at `.agent-fabric/memory` naming that location, so git
cannot hold a slice there without removing the pointer in the same
commit. A slice keeps its logical name, `.agent-fabric/memory/<role>/…`,
in every drain report key, id and ledger, wherever its file is. Git
history of a project's repository is not rewritten; only its tip moves.

## 3. Alternatives Considered

- **A hygiene class for private facts.** Rejected: no pattern separates
  a company's matter from the method that names the company; at best it
  is a review cue.
- **A drain refusal gate on a blind review of every public half.**
  Rejected as the fix, kept as practice: it is as strong as the
  reviewer's recognition, and a pushed branch is public before the
  review ends.
- **Rewriting a public repository's history.** Not taken: every clone
  on every account breaks; the move changes the tip only.
- **Public repositories only.** Rejected: visibility can change and the
  guard already ignores it, and the operator's private projects would keep a
  corpus each, a drain pull request each, and a corpus that leaves with
  its repository.
- **Every client's corpus in a private repository of the client.** Not
  taken: a customer has no operator repository and runs no engine; its
  corpus stays in its own repositories, as ADR-045 §5 rule 6 already
  says.
- **The registry alone, without a pointer in the tree.** Rejected: the
  registry is private and unreadable in a public repository's CI or on
  another operator's host, where the reader would fall back to the
  in-tree default and write a corpus there.

## 4. Rationale

Moving the corpus does not depend on recognising its content, which is
the one property the alternatives lack. ADR-013's two reasons for the
in-tree location do not need it: a
`solution` slice still verifies against the tree it describes, since its
anchors name paths and the engine resolves them in the working copy; and
the project's confidential knowledge now sits under the access it
needs. The cost is a corpus one repository away from the code it
describes, which ADR-045 already accepts for the domain corpus.

## 5. Binding Rules

1. A project's `memory` field in the operator's registry is either
   `.agent-fabric/memory` (the default, in the working copy) or
   `projects/<id>/memory` (in the operator repository). Every engine
   reader of a project corpus resolves it through
   `layout.project_memory_root`; no reader joins the working copy with
   the subdirectory itself.
2. Every project of the operator's own client declares the operator
   form, public or private, except the operator repository itself, whose
   tree is the operator and keeps the default. Lint reports, as a
   warning, a project of the operator's own client still on the default
   form, so a move not yet made stays visible. A project of a client
   other than the operator's own never declares it (ADR-045 §5 rule 6):
   such a project's corpus stays in that client's private repositories,
   and lint refuses the operator form for it.
3. A tree whose corpus is in the operator carries at `.agent-fabric/memory`
   a file whose one line is `operator:projects/<id>/memory`. The reader
   prefers the registry, and refuses to write a corpus in the working
   copy when either the registry or the pointer names the operator form.
4. A slice's logical name stays `.agent-fabric/memory/<role>/…` in every
   key the drain writes (report, ids, section writers, horizons); two
   functions in the engine map a logical name to its file and back.
5. The guard is three parts: the commit hooks refuse, in a repository
   whose registry entry or pointer names the operator form, a commit
   that adds a file under `.agent-fabric/memory/`, or removes the pointer
   unless the operator's registry, as the judging hook reads it from the
   operator clone (pre-commit when the commit is made, pre-push when it
   is pushed), already returns the project to the default (§7: the way
   back is the registry first, the pointer after); lint reports an operator-form project whose named working copy still
   holds slice files, and a pointer that disagrees with the registry; the
   suite has a case for each, run offline against fixtures. Live
   repository visibility is no input to the guard.
6. A project's remit, taxonomy and hygiene files stay in its tree: they
   are authored control-plane text, reviewed in a pull request, not
   drained memory.
7. A slice's history is its history in both homes. The drain's undo
   guard, which does not write again a text a section held in an earlier
   commit, reads a slice of an operator-form project in the operator
   repository and also, at its logical name, in the history of the
   project's own checkout, where it was committed until the pointer
   replaced the directory: the operator's copy begins at the copy
   commit, and a curation made before it is otherwise unseen and undone
   by the next harvest of its author's memory. The checkout is the one
   the drain names for the project; with none named, or one that holds
   no pointer for the project (its history may stop before the move) or
   is shallow, the drain writes nothing for that project and says why,
   since a history not read is never an empty one.
   (A 2026-12-30) The guard compares by the sentence as well as by the
   whole text, in both homes. Before a claim without `merge_target` is
   written over a section, its units are compared: the sentences of a
   paragraph or of a list item, with whitespace collapsed, so that a
   re-wrap moves no unit; a table row and a line of a code block each
   one unit. A table row is one only at the start of a block or inside a
   table already open, and a list marker opens a unit only at the start
   of a block, after a lead-in or a finished sentence, or as a marker of
   a kind the open list already uses (its bullet, or a number with its
   delimiter), and a fenced code line keeps its marker. A unit
   under 24 characters, a bold label alone and the References, Anchors
   and Observed footers never count. A unit of the claim that is absent
   from every section the claim would replace as it stands now, and
   present in an earlier committed text of one of them (twins and budget
   parts included), is a reinstated unit. The sections it would replace
   are those of its heading with their `(n)` siblings; for a retitle,
   and only when the claim's agent is the sole author of the topic's own
   file, the sections the collision pass would retire: those sharing a
   cue, or, in a file no earlier correction was applied into, the one
   memory's section the drain rewrites. A claim with a reinstated unit
   is not written: the report holds it as a superseded harvest naming up
   to three such units, records its memory as obsolete, and tells the
   author to update the memory from the section as it stands, or to name
   the section in `merge_target` to mean the older text. What it does
   not cover: a text re-applied from a sibling slice's history (only the
   sections the claim would replace are read), and inside an open list
   a re-wrap that puts a marker of the list's own kind at a line start,
   which nothing tells from the next item, or a sublist of another kind
   under an unpunctuated parent item, which is read as a line break
   inside the parent and merges into it.

## 6. Consequences

A drain of an operator's project commits into the operator repository
and nothing into the project's own: its project halves become commits
on the operator's one drain pull request, not a pull request each, and a
customer's projects keep theirs in their own repositories. The re-home pass that files
fabric-coordinator's claims into the engine's corpus now writes into the
operator too. The operator repository's commit fence widens to
`projects/<id>/memory/`. A session in an operator project's working copy reads its
corpus from the operator clone beside it; an account whose operator
clone is behind answers `memory_find` from the old tip until it pulls,
so the deletion in the project trees waits on every account's read-back.
Another operator running the engine gets the same pointer in the
engine's tree and keeps the engine's project corpus in its own operator
repository.

## 7. Future Evolution

A project that passes to another client returns to the default by
changing its `memory` field first, then removing the pointer in one commit of its
tree and adding the corpus in the next (the hooks refuse a corpus file
beside the pointer). If a
public project ever needs a public corpus of method only, that is a
second, reviewed corpus, never the drain's output.

## 8. Decision Status

Proposed. The owner chose the move for the three public
repositories (agent-fabric, InterWeave, agent-fabric-fleetdeck) and every
other project of the
operator's own client, the operator repository itself and a customer's
projects excepted; the record waits
on the owner's acceptance of these rules. The public repositories move
first and the private ones after them, each project's copy and registry
change in the operator before the pointer in its tree. Until a public
repository's move lands, a drain runs no project half for it.

## References

- ADR-013 (the corpus model; §3's rejected control-plane location, §5
  rules 1 and 8), ADR-045 (§5 rules 2, 6 and 9: operator data, a
  client's knowledge, the operator's CI), ADR-050 (corrections and
  retires)
- `tools/fabric/corpus_place.py` (the two declarations, read alike by
  the layout, lint and the hooks), `tools/fabric/layout.py`
  (`project_memory_root`, `corpus_key`, `corpus_file`, `link_rel`),
  `tools/fabric/assembler/`, `tools/fabric/workingcopy.py`,
  `tools/fabric/memory_index.py`, `tools/fabric/memory_mcp/server.py`
- `tools/fabric/guards/corpus_guard.py` (the refusal, for
  `tools/fabric/guards/commit_hooks.py` and
  `tools/fabric/githooks_prepush.py`), `tools/fabric/guards/commit_hooks.py`
  (the fence), `tools/fabric/lint_rules/corpus.py` (lint's part)

## Amendments

The body above reads current; each change's full note is in [history/ADR-075-amendments.md](history/ADR-075-amendments.md).

| Date | Amendment | Effect |
|---|---|---|
| 2026-12-21 | Every project of the operator's own client, not only a public one | title, Scope, §1, §2, §3, §4, §6, §7, §8 and §5 rule 2: the operator form for every project of the operator's own client, the operator repository excepted; lint warns on one still on the default; a customer's projects never; a drain's project halves are commits on the operator's one drain pull request |
| 2026-12-25 | The undo guard reads a moved slice's history in the project's checkout too | §5 rule 7: an operator-form project's slice has its earlier texts in the checkout's history before the pointer as well as in the operator's; the drain names a checkout holding the pointer, not shallow, or writes nothing for that project |
| 2026-12-30 | The undo guard compares by the sentence, not only the whole text | §5 rule 7: a claim that brings back any sentence (a list item's included), table row or code line a section held earlier and no longer holds is not written, but held, with its memory recorded obsolete; `merge_target` stays the escape; a sibling slice's history and a re-wrap that puts the open list's own marker at a line start or a sublist of another kind under an unpunctuated parent are named as not covered |
