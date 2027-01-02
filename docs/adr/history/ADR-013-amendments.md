# ADR-013 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-09-28 — What a session is given at start

§7 recorded a known gap: every generated `INDEX.md` said the
session-start hook gives every `workflow` slice at start, and no hook
did; the record left the choice between loading them and correcting the
banner. The comparison of an external skill-layer plugin with the drain
raised it again, and the owner asked for it in the next PR. Measured on
2026-09-28 across the managed projects: a role's workflow slices are
45–140 KB (architect-cto in gzapp, the largest, about 35k tokens), and
even their index lines reach 23 KB. Loading either at every session
start, on every login, costs more than a missed cue; the banner now says
what the hook gives, and tells the reader to open the matching workflow
slices before the work they govern. The `tier: 1` mark stays as the
larger budget for procedures. Existing indexes carry the old banner
until their next drain regenerates them.

### Amendment 2026-09-28 — A correction replaces a section only at its source or with merge_target

Rule 12 said a wrong slice is corrected by a memory of the same class,
drained like any other. The assembler replaces a stale section only when
the correcting memory carries `merge_target` (ADR-014 rule 7); without it
the correction is filed as a topic of its own beside the stale text.
Measured on 2026-09-28: five correction memories written from that
wording would have landed as five new slices in a gzapp drain, two stale
citations kept; the authors corrected their source memories instead, and
agent-fabric #58 corrected the prompt, CLAUDE.md and memory/README.md.
#58's review found this rule still teaching the old flow.

### Amendment 2026-09-28 — A memory is judged when it is written

The owner chose the external skill-layer plugin comparison's idea 3 for
the fabric: tell an agent about a memory the drain will reject when it
writes it, not weeks later at the drain. The same day's gzapp drain showed
the cost of finding out late: a 16.8 KB thread memory over the slice
budget, and correction memories that would have landed beside their
targets. A PostToolUse hook was read back first
(`docs/live-checks/2026-09-28-posttooluse-memory-feedback.md`): it gets
the written path, and the model reads its `additionalContext`. It runs at
user scope, from the settings writer, because a memory belongs to the
account wherever its session started; a workspace-template hook would ask
every managed project to mirror it. The rules are imported from the
harvester and lint, not copied. A usage measurement of slices and skills,
the comparison's idea 1, is kept for later.

### Amendment 2026-10-10 — Truth is judged where it lives: anchors, flags, horizons

ADR-050 makes the holder of a role the judge of whether its slices are
still true. Four rules here change to carry it: rule 11's drain report
lists flags, helpful marks, applied corrections, same-agent retitles and
the sections past a review horizon; rule 12 asks a correction into a
`shared/` slice to name `shared_with` and its author to retire the memory
it replaces and the applied correction; rule 14's write-time check gains
the event-shaped description warning and the anchors hint; rule 15 is the
routing itself. Evidence: on 2026-10-10, 32 of agent-fabric's 69 slices
were stale (17 citing a gone path, 19 records of an event) and 325
sessions in 24 hours read no slice; the same day's drain also left applied
corrections standing beside the text they replaced. The owner chose
distributed judgement with a central assist over central evaluation.
None of the four rules' new behaviour is built yet; each says so in its
text and what happens until it is, and ADR-050 section 6 names the
builder of each.

### Amendment 2026-11-21 — A hygiene entry may hold in its own project only

The owner ruled on 2026-11-19, in the gzapi.brand half of the drain of
2026-11-17: gzapp is the app and must be valid wherever it runs, so its
corpus names no city or country; another project's memory may be about
a situation in a real place. The one scope there was, `"others"`, does
the reverse (the name is the listing project's to say, withheld
everywhere else), and an unscoped entry in gzapp's list redacted a
gzapi.brand rationale slice that cites that project's own decision
record, which names the city. `"scope": "own"` is the new value: the
entry holds in the listing project's slices and is left out of every
other project's set and of agent-fabric's. Without a project the set is
the strictest, which is what the fabric's domain slices are held to:
they are read in every project, so an own name stays out of them. Built
by python-dev-02 (j173); the scope goes on gzapp's entries only after
the fleet runs the code, since older code refuses an unknown scope.

### Amendment 2026-11-21 — fabric-coordinator's domain slices in agent-fabric's index only

What changed: §2 (Two tiers) and §5 rule 8 said a project's generated index lists every slice its role can reach. Since #621 (python-dev-01's, merged 8ae9cc43), the assembler leaves fabric-coordinator's `domain` slices out of every index but agent-fabric's own, and lint does not ask a project's index for them (`tools/fabric/assembler/index.py`, `_unlisted_here`). Another role's domain slices and every project-scoped class are listed as before.

Why: those slices are reviews of external tools and lessons learned anywhere, and in another project's index their cues name projects that repository has nothing to do with (the owner, 2026-11-14, on agent-fabric-gateway's review F4). The filter sits where an index is rendered, since three producers add domain entries (written claims, the on-disk sweep, shared rows) and one filter cannot disagree with itself. The record lagged the build; #621's round-3 review (F5) asked for this amendment. j894.


### Amendment 2026-12-20 — A public project's corpus lives in the operator

§3's rejected alternative, project knowledge outside the project's tree, now holds for one kind of project: one whose
repository is public. Its registry entry's `memory` is `projects/<id>/memory`, the corpus lives in the operator
repository there, and its tree carries a one-line pointer file at `.agent-fabric/memory`. §5 rule 1 says so, and that
a slice keeps its logical name `.agent-fabric/memory/<role>/…` wherever its file is. The reason is agent-fabric
ADR-075 §1: an agent's memory drains into the corpus of the tree it was written from, and no pattern tells a company
matter from method, so a public tree must hold no corpus at all. The engine change: `layout.project_memory_root`
honours the registry and the pointer; the hooks and lint guard the two (ADR-075 §5 rule 5). The cost the record
accepts: such a project's `solution` slices are no longer versioned with the tree they describe, though they are
still judged against its working copy.

### Amendment 2026-12-21 — Every project of the operator's own client keeps its corpus in the operator

§3 and §5 rule 1 said the operator form was for a project whose repository is public. It is now for
every project of the operator's own client, public or private, the operator repository itself excepted;
a customer's project keeps its corpus in its own tree, as ADR-045 §5 rule 6 already required. The
owner widened the move on 2026-12-21, before ADR-075 was accepted: only the operator is an operator,
a customer is not, and visibility is a setting a repository can change, so where the operator's
knowledge lives should not follow it. The engine needs nothing new to hold the corpus there; lint
gains a warning for an operator's project still on the default form (ADR-075 §5 rule 2).

### Amendment 2026-12-30 — A project may withhold every other project's name

What changed: §2 (Hygiene) and §5 rule 10. A project's `.agent-fabric/hygiene.json` may carry `"other_projects": {"allow": [...], "label": ..., "refer_as": ...}`. The loader (`tools/fabric/layout.py`, `load_hygiene_patterns`) expands it from `projects/registry.json` each time it reads the list: every project's id, `renamed_from` ids and repository names (`remotes`, `moved_from`), less the listing project's own, agent-fabric's, the operator's, its own client's settings project's and every id in `allow`, longest name first so a longer name is substituted whole. The entries hold in the listing project's own slices only. A `"scope": "own"` entry also holds in the strictest set the fabric's domain slices are held to; these do not, because a domain slice is the fabric's text, about the whole fleet, and may name a project. Nor do they follow a claim re-homed out of the project, which may name a project in the control plane. A list asking for them with no readable registry, or allowing an id the registry does not know, is refused: a list that cannot be expanded must not withhold nothing silently. The settings project of the listing project's own client (its `client` in the registry, that client's `settings_repo` in `projects/clients.json`, matched to the registry project whose remote it is) is exempt like the control plane: it holds that project's own arming policy, so a slice that says where the policy lives describes its own governance, not a neighbour; another client's settings project is withheld, and a repository name both share stays allowed (the gateway's architect-cto, 2026-12-15). A program's name is not exempt, unlike in the engine's generic-file check: a program can share its project's id, and a project that really uses another names it in `allow`.

Why: two managed projects' instruction files forbid citing an unrelated project by name in any project file, and their drained slices kept naming sibling projects; a drain review found it (P2) and its owner armed over it. A hand list in each project's file would go stale with every project the registry gains, and which projects are integrations, and so allowed, is that project's own decision. The key is opt-in: a project without it is held to what it was. Older code ignores the key, so it withholds nothing on an account that has not upgraded; lint at the new code refuses what such a drain lets through. Each project's list, and the source rewrites of the slices that already name a project, come after the code, project by project (j147).

### Amendment 2027-01-02 — A memory the drain never reads is said at write time

What changed: §5 rule 14. `runtime/claude-code/hooks/memory-write-check.py` also warns, never refuses, when a memory with a `roles_class` is written in a memory directory whose slug resolves to no working copy, and names the directory the drain reads: the main checkout's under `~/projects` for the session's project when that one resolves, else the fabric checkout's. The slug rule is `ops.resolves_to_working_copy`, imported from the drain's own code, so the two cannot disagree; a rule that cannot be loaded makes the hook silent, never a guess.

Why: memories written in the drain's scratch clones were never drained (ADR-034 §7 step 3, amendment of this date, has the count), and the writer learnt of it only at the next drain, after the clone was gone. The harness keys a standalone clone's memory on its own slug correctly; the fix is to say so when it happens, not to resolve the slug by the clone's remote, which files the fabric's lesson in the clone project's corpus (j598).
