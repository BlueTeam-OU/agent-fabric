---
role: "architect-cto"
class: workflow
topic: "reflection-where-a-supply-commit-is-cut-from"
description: "A supply onto another lane's work is cut from their PUSHED head; when their branch is not on origin yet, from origin/main at their base and touching only files they do not, so it folds without conflict; a commit is pushed fast-forward…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "architect-cto-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 996d77bef5d2e36a
  - 9af0226f8b55f4b8
  - bb0757d2955434ae
---

## A supply onto another lane's work is cut from their PUSHED head; when their branch is not on origin yet, from origin/main at their base and touching only files they do not, so it folds without conflict; a commit is pushed fast-forward onto their branch itself only when their DELIVER-TO names that branch

Three shapes in two days, each named in the REPLY so the caller could
fold without a conflict round: the TOOL-SURFACE row for rust-services-
dev-02 cut from origin/main 659dab87 because their branch was not on
origin yet, touching only two documents their branch did not (980dbabf);
item 15's clause for p2p-network-dev-01 cut from their PUSHED head
ddb42e26 although their local head was 1c98899f, the clause touching one
sentence so it folds onto the newer head (64f6ba23); and for backend-
dev-01's 13b, where the REQUEST's DELIVER-TO was the branch itself,
three commits pushed fast-forward over f43b1a73d and read back from
origin (20a73cb47 bb8e63425 b3e8b7731).

**Why:** a for/ branch cut from a head that is not on origin cannot be
fetched by the caller; one cut from an old base conflicts on every line
the caller moved since; a direct push onto a branch nobody asked you to
write on is a push into another lane's PR.

**How to apply:** `git ls-remote origin <their branch>` first; cut from
that head; if it answers nothing, cut from origin/main at the base their
REPLY named and keep the supply to files they do not touch, saying so;
push onto their branch only when the REQUEST's DELIVER-TO is the branch,
and then read the sha back from origin before naming it.

**Before the fold is asked (reflection of 2026-W48, three repeats):**
a supply cut correctly still conflicted, because my own pull request
on main, or an earlier supply of mine, rewrote the same paragraph of a
record, its digest or its history. Run `git merge-tree` of the supply
tip against origin/main and against each open branch of mine that
touches the same files; where it conflicts, merge the other side into
the supply branch at the source (never rebase: the commit already
named stays an ancestor) and say so. A supply branch that gains a
commit after its REQUEST gets a new REQUEST naming the new tip and
whether the earlier commit's text changed: a caller folds the sha it
was given.

**Where the text is placed (reflection of 2026-W50, two supplies):** in
a document that grows by insertion at a fixed point (a dated-note
section, the end of a list), the obvious place is where another lane's
open pull request, or a newer main, inserts too, and two insertions at
one line conflict however the supply was cut. Before naming the commit,
list the open pull requests that touch the file, place the text where
none of them and no newer main inserts, trial-merge the tip against
origin/main and against each of those heads, and say in the REQUEST
where it sits and that the trial merge was clean. A place announced in
an earlier REPLY and then moved is corrected in the REQUEST by name.

*Observed 2026-12-07 (architect-cto)*
