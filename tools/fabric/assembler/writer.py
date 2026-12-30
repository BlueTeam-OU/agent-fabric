"""tools/fabric/assembler/writer.py — the slices written: merge mode, the budget split, part one, carried copies.
A part of tools/fabric/assemble.py, whose docstring is the contract."""
from __future__ import annotations

import functools
import json
import os
import re
from collections import defaultdict
from typing import Callable, Any
from corrections import section_key
from assembler.core import oversized_note, one_line, layout, TIER1, CHARS_PER_TOKEN, UNKNOWN_ORIGIN, UNKNOWN_HOST, CLASS_FILES, origin_key, render_frontmatter, hygiene_check, hygiene_substitute, patterns_for, write_unless_stamp_only, DESCRIPTION_MAX, Run, base_for, in_report
from assembler.slices import retire_in_siblings, sibling_parts, remove_sections, restamp, read_existing_slice, OBSERVED_RE, undated, claim_heading, absorbed, claim_block, is_retire
from assembler.shapes import report_home
from assembler.targets import existing_sections, is_budget_part, slice_candidates, is_carried, topics_on_disk


def claim_source_file(claim: dict[str, Any], topic: str) -> str:
    """The memory file a claim was drawn from. A claim that names it (schema `source_file`) is believed; one that does not
    falls back to its memory's topic, which is a guess a renamed frontmatter name makes wrong. A blank or non-string value
    is no name, never a file called "None"."""
    named = claim.get("source_file")
    if isinstance(named, str) and named.strip():
        return named
    return f"{claim.get('topic') or topic}.md"


def clip_description(run: Run, description: str, where: str) -> str:
    """The description is the retrieval cue an index shows; the schema
    caps it. A cue that runs on is clipped at a word boundary and the
    clip reported, rather than failing the whole drain on lint."""
    if len(description) <= DESCRIPTION_MAX:
        return description
    cut = description[: DESCRIPTION_MAX - 1].rsplit(" ", 1)[0].rstrip(" ,;:—-")
    if os.path.isabs(where):
        where = in_report(run, where)
    run.clipped_descriptions.append(f"{where}: description clipped from {len(description)} to {len(cut) + 1} characters")
    return cut + "…"


def write_slice(
    run: Run, directory: str, filename: str, role: str, klass: str, claims: list[dict[str, Any]],
    description: str, shared_with: list[str] | None = None, topic: str | None = None,
    flat_topic: str | None = None, cue: str | None = None,
) -> str | None:
    """`topic` is recorded in the frontmatter of every file that is one
    topic's (is_budget_part reads it); the flat class file records its one
    topic as `flat_topic` (an older one, which may hold several memories,
    has none and is written without). Returns the description the
    file was written with, or None when it was not written: every section
    it held was retired (ADR-050 rule 7) and the file is gone."""
    os.makedirs(directory, exist_ok=True)
    description = clip_description(run, description, os.path.join(directory, filename))
    evidence = sorted({h for c in claims for h in c.get("evidence", [])})
    origin_set = {
        origin_key(run.origins.get(h) or {"agent": "unresolved", "host": "unknown"})
        for h in evidence
    }
    scope = "domain-only" if all(
        c.get("knowledge_scope") == "domain-only" for c in claims
    ) else "full"
    meta = {
        "role": role,
        "class": klass,
        "description": description,
        "tier": 1 if klass in TIER1 else 2,
        "knowledge_scope": scope,
        "distilled_at": run.args.stamp,
        "origin": [dict(k) for k in sorted(origin_set)],
        "derived_from": evidence,
    }
    if shared_with:
        meta["shared_with"] = sorted(shared_with)
    if topic is not None:
        meta["topic"] = topic
    elif flat_topic is not None:
        # The flat file holds one topic's sections and says whose: a later drain that moves it into its directory (a
        # second topic, or the crossref left empty by a drain without references) names it by this, not by a stamp.
        meta["topic"] = flat_topic
    path = os.path.join(directory, filename)

    # MERGE MODE. A drain renders only what it admitted this cycle, so
    # writing that alone would delete everything earlier cycles learned.
    # Sections already on disk are carried forward; a claim naming an
    # existing heading in `merge_target` replaces that section (the rubric
    # prefers strengthening a claim over adding beside it); anything else
    # is appended. Provenance unions, so a merged claim keeps the evidence
    # both drains found for it.
    previous_meta, previous_sections = read_existing_slice(path)
    collided: list[str] = []
    resolved: list[str] = []
    blocks: dict[str, str] = dict(previous_sections)
    order: list[str] = list(previous_sections)
    elsewhere_text: dict[str, str] = {}      # the text of a section retire_elsewhere removed from another part (rule 10)

    def held_in_sibling(heading: str, rendered: str) -> bool:
        """Whether another part of this topic already holds `heading` with this very text. A second pass groups the claims
        afresh (a replayed memory drops out, the budget groups shift), so a claim the first pass wrote into one part came to
        be written into another as well, and its text stood twice in the topic."""
        owner = None if role == "shared" else role
        stem = None if topic is None else (f"{klass}-{topic}" if owner is None else topic)
        is_part = None if topic is None else (lambda p: is_budget_part(run, owner, klass, p, topic))
        for sibling in sibling_parts(directory, filename, stem, is_part):
            text = read_existing_slice(sibling)[1].get(heading)
            if text is not None and undated(text) == undated(rendered):
                return True
        return False

    def retire_elsewhere(target: str) -> bool:
        """THE SECTION LIVES IN ANOTHER PART of this topic (a slice
        split by budget): the owner's supersede retires it there and
        the superseding text lands here. Authorising only a target in
        the part being written exited 0 with both texts standing in
        two files (connected reviewer, 2026-09-20). Every sibling
        touched is written and reported."""
        victims: dict[str, list[str]] = {}
        if topic is None:
            touched = retire_in_siblings(directory, filename, target, clip=functools.partial(clip_description, run),
                                         removed=elsewhere_text, victims_by_path=victims)
        else:
            owner = None if role == "shared" else role
            touched = retire_in_siblings(
                directory, filename, target, clip=functools.partial(clip_description, run),
                stem=f"{klass}-{topic}" if owner is None else topic,
                is_part=lambda p: is_budget_part(run, owner, klass, p, topic), removed=elsewhere_text,
                victims_by_path=victims)
        for tpath, what in touched:
            # The section left a file that stays (or goes): its recorded writer goes with it, whichever part the correction
            # replaced it from. write_slice's own diff only sees the part being written.
            retire_writers(run, [f"{in_report(run, tpath)}#{h}" for h in victims[tpath]])
            run.retired_in.append(f"{in_report(run, tpath)}: '{target}' {what}")
            # `written` counts files on disk once: a rewritten
            # sibling joins it, a removed one leaves it.
            if what == "rewritten":
                run.unchanged.discard(tpath)
                if tpath not in run.written:
                    run.written.append(tpath)
            if what == "removed":
                run.unchanged.discard(tpath)
                if tpath in run.written:
                    run.written.remove(tpath)
            # A sibling this run already indexed keeps a stale
            # line otherwise — a link to a removed file, or the
            # old cue: drop it, and the on-disk sweep re-lists a
            # rewritten part by its frontmatter.
            rel = layout.link_rel(tpath, run.project)
            if role == "shared":
                for owner in list(run.shared_index):
                    run.shared_index[owner] = [e for e in run.shared_index[owner] if e["path"] != rel]
            else:
                run.index_entries[role] = [e for e in run.index_entries[role] if e["path"] != rel]
        return bool(touched)

    retired_here = False
    already_elsewhere: list[dict[str, Any]] = []
    for claim in claims:
        if is_retire(claim):
            # A claim with a merge_target and no body retires that section and renders nothing: the section
            # leaves the corpus, its text stays in git. Only the heading it names: a kept-both sibling "X (2)" may be
            # another agent's, and is retired by naming it.
            target = claim["merge_target"].strip()
            if target in blocks:
                del blocks[target]
                order.remove(target)
                resolved.append(target)
                retired_here = True
                run.retired_in.append(f"{in_report(run, path)}: '{target}' retired by its owner")
            # Not in this part: the claim is filed with the part that holds its section (resolve_targets moves it
            # there, a split topic's parts included), which retires it; a target no part holds was said there.
            continue
        heading = claim_heading(claim)
        legacy = absorbed(blocks, claim)
        if legacy:
            # The claim as a pre-demotion slice split it: put it back
            # together, keeping a date only the old text recorded.
            whole = claim_block(claim).split("\n", 1)[1].strip()
            old_date = OBSERVED_RE.search(blocks[legacy[-1]])
            if old_date and not OBSERVED_RE.search(whole):
                whole += "\n\n" + old_date.group(0).strip()
            for stale in legacy[1:]:
                del blocks[stale]
                order.remove(stale)
            blocks[heading] = whole
        retire = claim.get("_retire") or []
        if retire:
            # A retitle the owner superseded: the old sections go
            # wherever they sit, and the new heading takes the place of
            # the first one this part holds, so the slice keeps its order.
            slot = next((h for h in retire if h in blocks), None)
            for old in retire:
                if old in blocks:
                    del blocks[old]
                    if old != slot:
                        order.remove(old)
                else:
                    retire_elsewhere(old)
            if slot is not None:
                order[order.index(slot)] = heading
            resolved.extend(retire)
        target = (claim.get("merge_target") or "").strip()
        authorised = bool(target and target in blocks)
        if target and not authorised and retire_elsewhere(target):
            authorised = True
            resolved.append(target)
        replaced_text = (blocks.get(target) or elsewhere_text.get(target)) if authorised else None
        if authorised:
            # Replacement is opt-in, and this is the opt-in. The claim's
            # own heading takes the target's place: keeping the target's
            # left a corrected section under its stale cue ("#851 is
            # merged" over "Released."), disagreeing with the slice's own
            # description (a drain's review, 2026-09-26).
            # A target retired from another part leaves nothing here to
            # rename: the claim's heading is appended under its own
            # name (writing it as the target put the stale cue back,
            # a drain's blind review, 2026-09-26). The target's name
            # is kept only where the claim's own heading already holds
            # another section of this part, which it must not overwrite.
            if heading != target and heading not in blocks:
                if target in blocks:
                    blocks[heading] = blocks.pop(target)
                    order[order.index(target)] = heading
            else:
                heading = target
            # CONSOLIDATION RETIRES THE SUFFIXED SIBLINGS.
            #
            # A collision leaves "X" and "X (2)" side by side and
            # records "X" so the drain report can ask for a
            # merge_target. Naming it rewrote "X" alone: "X (2)"
            # stayed in the body forever and the recorded collision
            # was unioned forward on every later drain, so the
            # remedy the report prescribes could never clear the
            # report. An explicit merge_target, an owner's supersede or
            # the same-agent rule reaches here — each an instruction to
            # replace the heading, and the rule only for text no older
            # than any sibling it retires.
            sibling = 2
            while f"{target} ({sibling})" in blocks:
                stale = f"{target} ({sibling})"
                del blocks[stale]
                if stale in order:
                    order.remove(stale)
                sibling += 1
            resolved.append(target)
            if heading != target:
                evidence_head = (claim.get("evidence") or ["?"])[0][:12]
                run.replacements.append((f"{role}/{klass}:{topic or flat_topic or claim['topic']}#{heading}@{evidence_head}", path, target))
            if replaced_text is not None and section_key(replaced_text) != section_key(claim_block(claim).split("\n", 1)[1].strip()):
                # Substituted like applied_corrections' headings: the report is committed, and a carried heading may predate a pattern.
                run.replaced_sections.append({"home": report_home(run, None if role == "shared" else role, klass),
                                              "heading": hygiene_substitute(target, "replaced section heading", patterns_for(klass))[0],
                                              "key": section_key(replaced_text)})
        base_heading = heading
        rendered = claim_block(claim).split("\n", 1)[1].strip()
        if not authorised and heading not in blocks and held_in_sibling(heading, rendered):
            already_elsewhere.append(claim)    # its provenance belongs to the part that holds it
            continue
        if not authorised and heading in blocks and undated(blocks[heading]) != undated(rendered):
            # A heading that already holds DIFFERENT text is a second
            # claim, not this one again. Overwriting on a bare title match
            # made replacement implicit and silent — a drain deleting a
            # finding nobody asked it to touch. Keep both and report it.
            # (Identical text is simply the same claim re-rendered, which
            # must stay a no-op or re-assembly would duplicate everything;
            # identical text under a new or moved date is the same claim
            # and takes the date.)
            suffix = 2
            while f"{heading} ({suffix})" in blocks and undated(blocks[f"{heading} ({suffix})"]) != undated(rendered):
                suffix += 1
            collided.append(base_heading)
            heading = f"{heading} ({suffix})"
        if heading not in order:   # a retitle already put it in its predecessor's place
            order.append(heading)
        # Equal text arriving WITHOUT a date (a bundle from before sections
        # were dated) keeps the date the corpus already recorded; a
        # recorded value is never dropped silently.
        if heading in blocks and not OBSERVED_RE.search(rendered) and OBSERVED_RE.search(blocks[heading]) \
           and undated(blocks[heading]) == undated(rendered):
            rendered = blocks[heading]
        text_before = blocks.get(heading)
        blocks[heading] = rendered
        origin = next((run.origins[h] for h in claim.get("evidence", []) if h in run.origins), None)
        if authorised and target and not claim.get("_inferred_target") and replaced_text is not None \
           and section_key(replaced_text) != section_key(rendered):
            # The slice's own set (patterns_for(klass)), not the strictest: the slice body is substituted with it, so the heading
            # written here must be the heading the file keeps, or holds() (report.py) cannot find the section again.
            # ADR-050 rule 10: the author's own merge_target replaced a section with other words (a rewrap or a new date is not
            # other words: its key would equal the original's, and the original would be named superseded while live). Listed
            # with the keys the harvest recognises both texts by (corrections.py): the original memory is named to its author,
            # and this correction is not harvested again once applied. Drain-inferred supersedes (an owner's decision, the
            # same-agent rule) are not the author's and are not listed.
            memory_name, notes = hygiene_substitute(claim["topic"], "applied correction memory name", patterns_for(klass))
            run.redactions.extend(notes)         # names an agent chose, and carried headings, go into a committed report
            heading_out, notes = hygiene_substitute(heading, "applied correction heading", patterns_for(klass))
            run.redactions.extend(notes)
            replaced_out, notes = hygiene_substitute(target, "applied correction replaced heading", patterns_for(klass))
            run.redactions.extend(notes)
            who = origin if origin and origin.get("agent") and origin["agent"] != "unresolved" else {}
            run.applied_corrections.append({
                "slice": in_report(run, path), "heading": heading_out, "replaced": replaced_out, "memory": memory_name,
                **({"agent": who["agent"]} if who else {}), **({"host": who["host"]} if who.get("host") else {}),
                "replaced_key": section_key(replaced_text), "applied_key": section_key(rendered), "stamp": run.args.stamp})
        # A writer is recorded with all three fields or not at all: the gate checks the file by a closed shape (agent, host, observed),
        # and a section with no entry is routed to the running holder (ADR-050 rule 3). A placeholder host or date would be a forged writer.
        writer_key = f"{in_report(run, path)}#{heading}"
        if origin and origin.get("agent") and origin["agent"] != "unresolved" and origin.get("host") not in (None, "", UNKNOWN_HOST) \
           and claim.get("observed_at"):
            run.section_writers[writer_key] = {"agent": origin["agent"], "host": origin["host"], "observed": claim["observed_at"]}
        elif text_before is None or undated(text_before) != undated(rendered):
            # The section now says what this claim says, and no entry can name its writer: the earlier text's writer is struck, or
            # the merge would carry it and a flag on the section would go to someone who did not write it (and the gate, which checks
            # the shape, would accept the entry). Not when the text is the one already there: that writer did write it, and the same
            # claim arriving again is no new writing (merge_reports: a section keeps its writer until it is written again).
            retire_writers(run, [writer_key])

    if already_elsewhere:
        kept = [c for c in claims if not any(c is e for e in already_elsewhere)]
        evidence = sorted({h for c in kept for h in c.get("evidence", [])})
        origin_set = {origin_key(run.origins.get(h) or {"agent": "unresolved", "host": "unknown"}) for h in evidence}
        # The scope labels what this part holds; a claim written in a sibling part must not widen it.
        meta["knowledge_scope"] = "domain-only" if all(c.get("knowledge_scope") == "domain-only" for c in kept) else "full"

    if not blocks and retired_here:
        # Every section of the file was retired: the file goes, and its callers list nothing for it.
        if os.path.exists(path):
            os.remove(path)
        run.unchanged.discard(path)
        if path in run.written:
            run.written.remove(path)
        return None
    if retired_here:
        # The cue of a file is its first section's heading (remove_sections does the same): the retired claim's
        # own description named a section that is gone.
        description = clip_description(run, order[0], path)
        meta["description"] = description
    elif cue is not None and order and cue not in order:
        # THE CUE FOLLOWS THE SECTION THAT STANDS. The description is the heading of the first claim of the group, and
        # a merge can leave that heading nowhere in the file: in a project's drain of 2026-10-28 (j481) a later claim
        # overwrote the first one's section, and the description and the INDEX cue still named a heading the file did
        # not hold. Only a description taken from a heading is tested; a slice whose heading stands keeps its cue.
        description = clip_description(run, order[0], path)
        meta["description"] = description

    # SCOPE UNIONS WITH WHAT IS CARRIED, and `full` wins.
    #
    # `scope` above is computed from THIS drain's claims alone, because
    # the file on disk had not been read yet. A cycle contributing only
    # domain-only claims to a slice that already holds a full-scope
    # section therefore relabelled the whole file `domain-only` while
    # the system-specific text was still sitting in it — defeating the
    # cross-project boundary the field exists to draw.
    #
    # Erring toward `full` is the safe direction: it over-restricts what
    # may cross a project boundary, where the opposite leaks.
    if previous_sections and previous_meta.get("knowledge_scope") == "full":
        meta["knowledge_scope"] = "full"

    carried = [h for h in previous_meta.get("derived_from", []) or []
               if isinstance(h, str)]
    # A REPLAY MOVES NOTHING. Two agents' bundles hold the same memory under their own titles; a description taken from
    # whichever bundle was drained last made every drain rewrite the file (j216: 2026-11-29, one file flipped between the
    # two titles run after run, and the last flip left only the stamp changed). When every section this drain brings is
    # already held as it is and its evidence is already recorded, the cue on disk stays.
    if (previous_sections and list(blocks) == list(previous_sections) and blocks == previous_sections
            and set(evidence) <= set(carried) and isinstance(previous_meta.get("description"), str)
            and previous_meta["description"] and one_line(previous_meta["description"]) == previous_meta["description"]):
        description = meta["description"] = previous_meta["description"]
    meta["derived_from"] = sorted(set(evidence) | set(carried))
    # Origins must union with the carried evidence they belong to,
    # otherwise a preserved hash lists no clone or host and the trail it
    # exists to provide is broken exactly when the store has been cleared.
    prior_origin = {
        origin_key(o) for o in previous_meta.get("origin", []) or [] if isinstance(o, dict)
    }
    meta["origin"] = [dict(k) for k in sorted(origin_set | prior_origin)]
    # An unresolved collision is recorded in the slice that has it, so the
    # warning is a fact the file states rather than a shape inferred from
    # its headings — an authored document may legitimately carry "X" and
    # "X (2)" without anything having collided.
    carried_collisions = [c for c in previous_meta.get("collisions", []) or []
                          if isinstance(c, str)]
    # A resolved title stops being reported. Without this the record
    # was write-only: unioned forward every drain, with no path that
    # ever removed one, so `title_collisions` in the drain report
    # named pairs that no longer existed.
    outstanding = (set(collided) | set(carried_collisions)) - set(resolved)
    if outstanding:
        meta["collisions"] = sorted(outstanding)

    # A heading the slice had and no longer has (retired, retitled, replaced) takes its recorded writer with it.
    retire_writers(run, [f"{in_report(run, path)}#{h}" for h in previous_sections if h not in blocks])
    body = "\n\n".join(f"## {h}\n\n{blocks[h]}" for h in order) + "\n"
    # Carried text (a slice written before a pattern existed) is
    # substituted the same way, and named.
    body, notes = hygiene_substitute(body, in_report(run, path), patterns_for(klass))
    run.redactions.extend(notes)
    if isinstance(meta.get("description"), str):
        meta["description"], notes = hygiene_substitute(meta["description"], in_report(run, path) + " description",
                                                        patterns_for(klass))
        run.redactions.extend(notes)
        description = meta["description"]   # the cue the INDEX lists is the one the file carries, redactions included
    text = render_frontmatter(meta) + "\n\n" + body
    write_unless_stamp_only(run, path, text.rstrip() + "\n")
    if path not in run.written:   # a retire may have rewritten this part earlier in the run
        run.written.append(path)
    run.problems.extend(hygiene_check(body, in_report(run, path), patterns_for(klass)))
    return description


def carried_chars(claims: list[dict[str, Any]], *candidates: str) -> int:
    """How much text merge mode will carry into the FIRST part, BEYOND
    what this drain's claims already are.

    Sized from whichever candidate path actually exists: the layout of a
    slice depends on whether it ever split, so the same topic can live at
    `<class>.md` or `<class>/<topic>.md` and only the tree knows which.

    A section that IS one of this drain's claims re-rendered — same
    heading, same text, the rule write_slice applies — costs nothing:
    write_slice writes it once. Counting it here as well counted every
    re-assembled claim twice, so a slice past half its budget split on
    the second run of the same drain, and the second part received the
    same claims as new sections — the `-2` copies of 2026-09-17. Text
    alone is not identity: two claims with the same body under
    different titles are two sections, and both are carried.

    A section a claim REPLACES — its merge_target (the owner's
    supersede included), or a retitle's old heading — is not carried
    either. Counted, it pushed its own replacement into part two,
    whose supersede then retired part one's only section and removed
    `<topic>.md` (a drain of 2026-09-25).
    """
    incoming = {(claim_heading(c), undated(claim_block(c).split("\n", 1)[1])) for c in claims}
    replaced = {(c.get("merge_target") or "").strip() for c in claims} | \
        {h for c in claims for h in c.get("_retire") or []}
    for path in candidates:
        _meta, sections = read_existing_slice(path)
        if sections:
            itself = {h for c in claims for h in absorbed(sections, c)}
            return sum(len(h) + len(t) + 8 for h, t in sections.items()
                       if (h, undated(t)) not in incoming and h not in replaced and h not in itself)
    return 0


def holds_one_of(claims: list[dict[str, Any]]) -> Callable[[str], bool]:
    """Before writing, a numbered part is this topic's when it holds
    a section one of the topic's incoming claims names — its heading,
    its merge_target or a retitle's old heading."""
    names = {claim_heading(c) for c in claims} | {(c.get("merge_target") or "").strip() for c in claims} \
        | {h for c in claims for h in c.get("_retire") or []}
    return lambda path: bool(names & set(read_existing_slice(path)[1]))


def restore_part_one(run: Run, directory: str, stem: str, topic: str, role: str,
                     eligible: Callable[[str], bool]) -> None:
    """PART ONE IS ALWAYS `<stem>.md` while the topic has any section:
    it is the name every `[[topic]]` link and cue points at. A part
    one removed by a retire (or lost by an earlier drain) is restored
    by moving the lowest remaining part into its place, reported.
    Only a part `eligible` says is this topic's moves: `<stem>-<n>.md`
    may as well be another memory whose name ends in a number, and
    renaming it would take that topic's file away; a part whose
    frontmatter names another topic is that topic's, whatever it says."""
    first = os.path.join(directory, f"{stem}.md")
    if os.path.exists(first) or not os.path.isdir(directory):
        return
    parts = sorted((int(m.group(1)), n) for n in os.listdir(directory)
                   if (m := re.fullmatch(re.escape(stem) + r"-(\d+)\.md", n))
                   and read_existing_slice(os.path.join(directory, n))[0].get("topic") in (None, topic)
                   and eligible(os.path.join(directory, n)))
    if not parts:
        return
    lowest = os.path.join(directory, parts[0][1])
    os.replace(lowest, first)
    run.unchanged.discard(lowest)
    run.migrated.append(f"{role}: {parts[0][1]} -> {stem}.md (part one restored)")
    run.unchanged.discard(first)
    if lowest in run.written:
        run.written[run.written.index(lowest)] = first
    elif first not in run.written:
        # A moved part is a changed file: listed, and the write that follows stamps it (it was always written).
        run.written.append(first)
    old, new = layout.link_rel(lowest, run.project), layout.link_rel(first, run.project)
    for entries in list(run.index_entries.values()) + list(run.shared_index.values()):
        for entry in entries:
            if entry["path"] == old:
                entry["path"] = new


def claim_origin_logins(run: Run, claim: dict[str, Any]) -> list[str]:
    """The logins whose observations the claim rests on, the only agents who may split its memory. A claim whose
    evidence names no login (an old clone-bound row, an unresolved agent, a hash with no observation) is "unknown",
    never dropped: the report must still say a claim is oversized."""
    logins = {o["agent"] for h in claim.get("evidence", []) if (o := run.origins.get(h)) and o.get("agent") not in (None, "unresolved")}
    return sorted(logins) or [UNKNOWN_ORIGIN]


def split_by_budget(
    run: Run, claims: list[dict[str, Any]], carried: int = 0
) -> list[list[dict[str, Any]]]:
    """Keep a slice inside its budget; a file nobody can afford to read is
    the same as a file nobody reads.

    `carried` is what merge mode will re-emit from the file on disk.
    Sizing this drain's claims ALONE is what let a slice grow without
    bound: each cycle split its own contribution correctly, then
    write_slice added every earlier section back underneath, so the file
    crept past the budget across drains while no single run looked wrong
    — until the mandatory lint budget check failed on a tree nobody had
    touched.
    """
    limit = run.args.budget * CHARS_PER_TOKEN
    groups: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    size = carried
    for claim in claims:
        claim_size = len(claim["body"]) + len(claim.get("title") or "") + 40
        # `carried` counts toward the first group, so a file already at
        # its limit pushes the next claim into a new part instead of
        # overflowing — which is why an EMPTY first group is a legitimate
        # outcome here, meaning "part one is full of carried text".
        if size + claim_size > limit and (current or carried):
            groups.append(current)
            current, size = [], 0
        current.append(claim)
        size += claim_size
    if current or not groups:
        groups.append(current)
    return groups


def described(path: str, fallback: str) -> str:
    with open(path, encoding="utf-8") as fh:
        head = fh.read(2000)
    match = re.search(r"^description:\s*(.+)$", head, re.M)
    description = match.group(1).strip() if match else fallback
    if description.startswith('"'):
        try:
            description = json.loads(description)
        except json.JSONDecodeError:
            description = description.strip('"')
    # A slice written before titles were made one line may hold a decoded break; an INDEX entry is one line.
    return one_line(description)


def retire_writers(run: Run, keys: list[str]) -> None:
    """The recorded writers of sections that left a slice. `section_writers_gone` strikes the previous report's keys only,
    so a key this run recorded itself (the section was written into a part, then retired from it by a correction later in
    the same drain) is dropped here, or the report merge would bring it back."""
    run.section_writers_gone.extend(keys)
    for key in keys:
        run.section_writers.pop(key, None)


def drop_carried_copies(run: Run, role: str, klass: str, directory: str, topic: str) -> None:
    """A section standing both in the topic's own file and, word for
    word, in a carried file — or in the flat class file this run moved in
    under another topic's name — is one claim written twice: what a drain
    before that file was visible to the pre-pass left behind. The copy
    goes; a file left with no section goes too, and both are reported in
    `migrated`. Matched by text, not heading: a copy an earlier collision
    left as "X (2)" is the same claim as "X"."""
    mine = existing_sections(slice_candidates(run, role, klass, topic))
    if not mine or not os.path.isdir(directory):
        return
    texts = {undated(t) for t in mine.values()}
    moved = run.moved_flat.get((role, klass))
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".md") or name[:-3] == topic:
            continue
        if not is_carried(klass, name[:-3]) and name != moved:
            continue
        path = os.path.join(directory, name)
        _meta, sections = read_existing_slice(path)
        copies = [h for h, t in sections.items() if undated(t) in texts]
        if not copies:
            continue
        what = remove_sections(path, copies, copies, functools.partial(clip_description, run))
        rel = f"{CLASS_FILES[klass]}/{name}"
        for h in copies:
            retire_writers(run, [f"{in_report(run, path)}#{h}"])
            run.migrated.append(f"{role}/{klass}: {h!r} dropped from {rel}, it stands in {CLASS_FILES[klass]}/{topic}.md")
        if what == "removed":
            run.migrated.append(f"{role}/{klass}: {rel} removed, no section left")
            run.unchanged.discard(path)
            if path in run.written:
                run.written.remove(path)
            run.index_entries[role] = [e for e in run.index_entries[role]
                                   if e["path"] != layout.link_rel(path, run.project)]
        else:
            run.unchanged.discard(path)
            if path not in run.written:
                run.written.append(path)


def write_shared(run: Run) -> None:
    # Shared slices first, so role indexes can point at them. A shared slice
    # lives with its class: field knowledge under memory/shared/, project
    # knowledge under the project's shared/.
    for (klass, topic), claims in sorted(run.shared.items()):
        if not claims:
            continue   # every claim dropped by the owner: the slice stays as it was
        owners = sorted(run.shared_owners[(klass, topic)])
        shared_dir = layout.shared_home(klass, run.project)
        restore_part_one(run, shared_dir, f"{klass}-{topic}", topic, "shared", holds_one_of(claims))
        prior = carried_chars(claims, os.path.join(shared_dir, f"{klass}-{topic}.md"))
        for part, group in enumerate(split_by_budget(run, claims, prior), start=1):
            suffix = "" if part == 1 else f"-{part}"
            filename = f"{klass}-{topic}{suffix}.md"
            description = clip_description(run,
                (group[0].get("title") if group else None)
                or f"{topic.replace('-', ' ')} ({klass})",
                os.path.join(shared_dir, filename))
            written = write_slice(run, shared_dir, filename, "shared", klass, group, description, owners, topic=topic,
                                  cue=claim_heading(group[0]) if group and group[0].get("title") else None)
            if written is None:
                continue          # every section of it was retired: nothing to list
            for owner in owners:
                # Project classes only: a domain slice is the fabric's, never judged by a project's taxonomy (rehome_unbound).
                if klass in layout.PROJECT_CLASSES and owner in run.unindexed_owners:
                    continue
                run.shared_index[owner].append(
                    {"path": layout.link_rel(os.path.join(shared_dir, filename), run.project),
                     "description": written, "class": klass}
                )
        restore_part_one(run, shared_dir, f"{klass}-{topic}", topic, "shared", lambda p: p in run.written)


def remove_rewritten_across_topics(run: Run, role: str, klass: str) -> None:
    """The files another topic's claim replaces (collisions.rewrite_across_topics). Found again here, by topic, because the pre-pass
    may have read the flat class file this run's layout migration has since moved to `<class>/<topic>.md`; a file whose sections or
    evidence are no longer what the pre-pass read is left alone."""
    for rec in [r for r in run.cross_rewrites if (r["role"], r["klass"]) == (role, klass)]:
        for path in topics_on_disk(run, role, klass).get(rec["topic"], []):
            meta, sections = read_existing_slice(path)
            if list(sections) != rec["headings"] or sorted(meta.get("derived_from") or []) != rec["evidence"]:
                continue
            what = remove_sections(path, list(sections), list(sections), functools.partial(clip_description, run))
            retire_writers(run, [f"{in_report(run, path)}#{h}" for h in rec["headings"]])
            run.cross_notes.append(f"{in_report(run, path)}: {', '.join(map(repr, rec['headings']))} {what}")
            if what == "removed":
                run.emptied_slices.add((role, f"{klass}:{rec['topic']}"))
            run.unchanged.discard(path)
            if path in run.written:
                run.written.remove(path)


def write_role(run: Run, role: str) -> None:
    buckets = run.per_role.get(role, {})
    proj_dir = layout.project_dir(run.project, role)
    os.makedirs(proj_dir, exist_ok=True)
    by_class: dict[str, list[tuple[str, list[dict[str, Any]]]]] = defaultdict(list)
    for (klass, topic), claims in sorted(buckets.items()):
        by_class[klass].append((topic, claims))

    for klass, topics in sorted(by_class.items()):
        base = base_for(run, role, klass)
        # The layout is a property of the TREE, not of this drain. Deciding
        # it from `len(topics)` means a class that already has a `<class>/`
        # directory gains a flat `<class>.md` the moment a later drain
        # touches exactly one topic in it — and the activator takes the
        # directory branch and skips the flat file, so a tier-1 workflow
        # slice written that way is never loaded at activation. That is the
        # defect 08dd4164 fixed in code and this reintroduced through
        # content: two roles shipped workflow.md files no session would read.
        plan = run.class_plan[(role, klass)]
        multi = plan["split"]
        # SWITCHING TO THE DIRECTORY SHAPE MOVES THE FLAT FILE IN. The
        # activator loads only the directory once it exists, so a flat
        # `<class>.md` left beside `<class>/` is unreachable knowledge,
        # and its size was being counted as carried text for whatever
        # topic came first — which produced an empty "part one" with no
        # provenance. An older flat file may hold several topics'
        # sections (the crossref says which), so it is not split: it moves whole,
        # named for the one topic when there is one, else as the carried
        # file of its class, and its description keeps it findable.
        flat = os.path.join(base, f"{CLASS_FILES[klass]}.md")
        if multi and os.path.exists(flat):
            name = f"{plan['flat_topic']}.md"
            os.makedirs(os.path.join(base, CLASS_FILES[klass]), exist_ok=True)
            os.replace(flat, os.path.join(base, CLASS_FILES[klass], name))
            run.migrated.append(f"{role}/{klass}: {CLASS_FILES[klass]}.md -> {CLASS_FILES[klass]}/{name}")
            # The writers recorded under the old path would otherwise be dropped by the report merge (it keeps a writer
            # only while its path exists), and a stale-hard flag on an untouched section would route to no one.
            run.section_moves[in_report(run, flat)] = in_report(run, os.path.join(base, CLASS_FILES[klass], name))
            # Moved now, so stamped now; named for one topic, it is that
            # topic's file and says so.
            run.unchanged.discard(os.path.join(base, CLASS_FILES[klass], name))
            restamp(os.path.join(base, CLASS_FILES[klass], name), run.args.stamp,
                    None if is_carried(klass, plan["flat_topic"]) else plan["flat_topic"])
            if os.path.join(base, CLASS_FILES[klass], name) not in run.written:
                run.written.append(os.path.join(base, CLASS_FILES[klass], name))   # rewritten, so this drain's
            run.moved_flat[(role, klass)] = name
        remove_rewritten_across_topics(run, role, klass)
        for topic, claims in topics:
            if not claims:
                continue   # every claim dropped by the owner: the slice stays as it was
            if multi:
                restore_part_one(run, os.path.join(base, CLASS_FILES[klass]), topic, topic, role, holds_one_of(claims))
            # Both candidate layouts, because only the tree knows whether
            # this topic has split before.
            prior = carried_chars(
                claims,
                os.path.join(base, f"{CLASS_FILES[klass]}.md"),
                os.path.join(base, CLASS_FILES[klass], f"{topic}.md"),
            )
            groups = split_by_budget(run, claims, prior)
            # An empty group means "part one is full of carried text":
            # legitimate when the file on disk exists, a phantom header
            # otherwise. A claim larger than the budget cannot be split
            # (claims are atomic); it is written whole and REPORTED, so
            # the author splits the memory — lint says the same thing.
            limit = run.args.budget * CHARS_PER_TOKEN
            for claim in claims:
                # Identity recorded now, at the write: a section's file does not say which claim wrote it (keep-both pairs share
                # slice, memory and heading; the file's text is longer than the body), so it is never re-derived from the tree.
                ident = {"slice": f"{role}/{klass}:{topic}", "memory": claim.get("topic") or topic,
                         "heading": claim_heading(claim), "origins": claim_origin_logins(run, claim)}
                run.claims_assembled.append(ident)
                if len(claim["body"]) > limit:
                    run.oversized_details.append({
                        **ident,
                        # The distiller's own file name when the claim carries one (claims.schema.json source_file); else the
                        # harvest names a claim's topic after the memory (its frontmatter name, else the file's stem), which
                        # is the file's name only when the two agree.
                        "source_file": claim_source_file(claim, topic),
                        "tokens": len(claim["body"]) // CHARS_PER_TOKEN,
                        "budget": run.args.budget,
                    })
                    run.oversized.append(oversized_note(run.oversized_details[-1]))
            for part, group in enumerate(groups, start=1):
                suffix = "" if part == 1 else f"-{part}"
                if not group:
                    exists = (os.path.exists(os.path.join(base, CLASS_FILES[klass], f"{topic}{suffix}.md"))
                              or os.path.exists(os.path.join(base, f"{CLASS_FILES[klass]}.md")))
                    if not exists:
                        continue
                if multi or len(groups) > 1:
                    directory = os.path.join(base, CLASS_FILES[klass])
                    filename = f"{topic}{suffix}.md"
                else:
                    directory = base
                    filename = f"{CLASS_FILES[klass]}.md"
                description = clip_description(run,
                    (group[0].get("title") if group else None)
                    or f"{topic.replace('-', ' ')} ({klass})",
                    os.path.join(directory, filename))
                cue = claim_heading(group[0]) if group and group[0].get("title") else None
                if is_carried(klass, topic) and os.path.exists(os.path.join(directory, filename)):
                    cue = None   # the carried file's cue is not a claim's heading
                    # The carried file's cue is the one it moved with:
                    # it names several topics, never one claim's title —
                    # unless a correction retitles its only section, when
                    # the cue that named that section names the new one.
                    _meta, sections = read_existing_slice(os.path.join(directory, filename))
                    retitle = [c for c in group if len(sections) == 1
                               and (c.get("merge_target") or "").strip() in sections]
                    description = clip_description(run, claim_heading(retitle[0]), os.path.join(directory, filename)) \
                        if retitle else described(os.path.join(directory, filename), description)
                flat_path = os.path.join(directory, filename)
                # Recorded in a flat file this run creates or that already records it; an older flat file may hold
                # several topics and is not claimed for one.
                records = directory == base and not is_carried(klass, topic) and (
                    not os.path.exists(flat_path) or read_existing_slice(flat_path)[0].get("topic") == topic)
                written = write_slice(run, directory, filename, role, klass, group, description,
                                      topic=topic if directory != base else None,
                                      flat_topic=topic if records else None,
                                      cue=cue)
                if written is None:
                    continue      # every section of it was retired: nothing to list
                run.index_entries[role].append(
                    {"path": layout.link_rel(os.path.join(directory, filename), run.project),
                     "description": written, "class": klass}
                )
            restore_part_one(run, os.path.join(base, CLASS_FILES[klass]), topic, topic, role, lambda p: p in run.written)
            if multi and not is_carried(klass, topic):
                drop_carried_copies(run, role, klass, os.path.join(base, CLASS_FILES[klass]), topic)
