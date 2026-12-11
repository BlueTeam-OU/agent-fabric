"""tools/fabric/assembler/collisions.py — the pre-pass: a claim that disagrees with the corpus stops the drain.
A part of tools/fabric/assemble.py, whose docstring is the contract."""
from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from typing import Any
from assembler.core import layout, CLASS_FILES, Run, in_report, memory_ref, note_superseded, dropped_rows, CARRIED_DROP
from assembler.slices import read_existing_slice, OBSERVED_RE, undated, claim_heading, absorbed, claim_block, shares_cue, is_retire
from assembler.shapes import corrected_here
from assembler.targets import existing_sections, slice_candidates, is_carried, pointed, topics_on_disk


def observed_of(text: str) -> str:
    m = OBSERVED_RE.search(text)
    return m.group(1) if m else "undated"


def excerpt(text: str) -> str:
    line = " ".join(OBSERVED_RE.sub("", text).split())
    return line if len(line) <= 160 else line[:157] + "..."


def sole_author(run: Run, role: str | None, klass: str, topic: str, paths: list[str], own_only: bool = True) -> str | None:
    """The one agent every section of the topic came from, or None.

    Only the topic's OWN files answer: `<class>/<topic>.md` and its
    budget parts (or the shared `<class>-<topic>.md` and its parts),
    which no other memory is ever written into. The flat class file
    is shared by every memory of its class until the class splits,
    and a carried file by every memory it moved with; one agent
    having written all of either says nothing about which memory a
    section was. Reading the flat file as the topic's — guarded by
    the crossref, which names only slices whose evidence had
    references — made a second memory of one agent a "retitle" of
    the first, and the same-agent rule deleted the first (a drain's
    blind review, 2026-09-26). An origin with no agent (a clone
    record, an unresolved row) cannot be the same author as anyone.

    `own_only=False` answers for a file shared by several memories: it
    serves the same-HEADING supersede, which replaces one section and
    cannot touch another memory's — only the retitle inference, which
    retires every section it reads, needs the topic's own files (the
    re-review of #41, 2026-09-26)."""
    if not paths:
        return None
    if own_only and role is not None and is_carried(klass, topic):
        return None
    if role is None:
        own_dir, stem = layout.shared_home(klass, run.project), f"{klass}-{topic}"
    else:
        own_dir, stem = os.path.join(layout.class_home(klass, role, run.project), CLASS_FILES[klass]), topic
    own = re.compile(re.escape(stem) + r"(-\d+)?\.md")
    if own_only and any(os.path.dirname(p) != own_dir or not own.fullmatch(os.path.basename(p)) for p in paths):
        return None
    agents: set[str] = set()
    for path in paths:
        meta, _sections = read_existing_slice(path)
        for item in meta.get("origin") or []:
            agent = item.get("agent") if isinstance(item, dict) else None
            if not agent or agent == "unresolved":
                return None
            agents.add(agent)
    return agents.pop() if len(agents) == 1 else None


def _target(claim: dict[str, Any]) -> str:
    return (claim.get("merge_target") or "").strip()


def _text(claim: dict[str, Any]) -> str:
    return undated(claim_block(claim).split("\n", 1)[1])


def _agent(run: Run, claim: dict[str, Any]) -> str:
    return (run.origins.get((claim.get("evidence") or [""])[0]) or {}).get("agent", "unresolved")


def _siblings(present: dict[str, str], heading: str) -> list[str]:
    """The heading and its kept-both siblings "X (n)" the corpus holds."""
    return [k for k in present if k == heading or re.fullmatch(re.escape(heading) + r" \(\d+\)", k)]


def earlier_drops(run: Run) -> dict[str, str]:
    """The claim keys the owner dropped at an earlier drain, with the stamp of the drop (the report's `dropped_collisions`). An absent or unreadable report
    has none (assemble.main has already refused one that exists and cannot be read); a `dropped_collisions` that is no list
    raises ValueError, which check_collisions turns into a refusal: carrying nothing would ask the owner again about claims
    they dropped, and the report written next would lose the rows."""
    try:
        with open(layout.project_report_path(run.project), encoding="utf-8") as fh:
            value = json.load(fh).get("dropped_collisions")
    except (OSError, ValueError, AttributeError):
        return {}
    # A row of this very stamp is the drain's own word, and the rerun of its bundles carries it too (a second pass raises
    # nothing) unless the rerun's decisions speak to the claim, by its key or its heading's: that is the owner's changed mind
    # under one stamp. A stamp is one drain of several bundles, so a decision on a claim that is not in the run never ends it.
    # The decisions file is the drain's word, one file for its bundles (assemble.rehome), so a heading-key entry in it reaches
    # such a claim whichever bundle brings it: "for every pair under the heading", as the refusal says. A refusal that stops a
    # bundle lists the same-stamp drops of the run under its heading (check_collisions, `same_stamp_carried`); one that does not
    # bring the claim cannot show it, and the entry reaches it when a later bundle does.
    return {r["key"]: r["stamp"] for r in dropped_rows(value)
            if r["stamp"] != run.args.stamp or not {r["key"], r["key"].rpartition("@")[0]} & run.decisions.keys()}


def note_dropped(run: Run, label: str, klass: str, topic: str, claim: dict[str, Any], claim_key: str) -> None:
    """Record the owner's drop of one claim, keyed by its first evidence hash: the same memory read again carries the same
    hash, an updated one another. A claim with no evidence has no key to carry, and unknown stays unknown."""
    if not (claim.get("evidence") or [None])[0]:
        return
    run.dropped_collisions.append({"key": claim_key, "slice": f"{label}/{klass}:{topic}", "stamp": run.args.stamp,
                                   "agent": _agent(run, claim), "memory": claim["topic"]})


def settle_same_run(run: Run, label: str, klass: str, topic: str, group: list[dict[str, Any]],
                    present: dict[str, str], refused: list[str], dropped: dict[str, str],
                    same_stamp_carried: list[tuple[str, str]]) -> None:
    """Two claims of ONE drain that meet in one topic, judged against each other as well as against the corpus.

    The rest of the pre-pass judges a claim against the corpus as it stood before the run, and an authorised
    merge_target is waved through ("the author's own supersession"). Both lost knowledge in a project's drain of
    2026-10-28 (j481, review 5716071440, F1 and F2):

    - A MEMORY'S TEXT THE RUN'S OWN CORRECTION REPLACES is the correction's predecessor, harvested again. Read as
      "standing" it passed as a no-op, and the writer then put it in another budget part, where it came back as the
      corrected text. It is not written, and the report names it and its corrector (`superseded_harvests`).
    - TWO CLAIMS THAT BOTH WRITE ONE HEADING — one under its own heading (which the same-agent rule turns into a
      replacement of the corpus's section), one naming it in merge_target — were applied one over the other, and
      the first one's text left the run with no trace but a correction row for a text that never stood. That is a
      contested heading like the in-drain pair, asked on the claim that names the heading (its key; the other
      claim's key is printed so each is identifiable).
    A retire renders nothing and is not a writer here: it takes part only as the correction that replaces."""
    named = [c for c in group if _target(c) in present]   # the author's own supersession, or a retire
    replaced: dict[str, dict[str, Any]] = {}              # section heading in the corpus -> the claim that removes it
    for c in named:
        for k in ([_target(c)] if is_retire(c) else _siblings(present, _target(c))):   # a retire takes only its heading
            replaced.setdefault(k, c)
    named_ids = {id(c) for c in named}
    for claim in list(group):
        if id(claim) in named_ids:
            continue
        copies = [k for k in _siblings(present, claim_heading(claim)) if undated(present[k]) == _text(claim)]
        if copies and all(k in replaced for k in copies):
            corrector = replaced[copies[0]]
            group.remove(claim)
            note_superseded(
                run, claim, f"{label}/{klass}:{topic}", claim_heading(claim),
                f"{label}/{klass}:{topic}#{claim_heading(claim)}: memory {memory_ref(run, claim)} is the text of the section "
                f"memory {corrector['topic']!r} {'retires' if is_retire(corrector) else 'corrects'} "
                f"({_target(corrector)!r}) in this drain; not written — update or delete {claim['topic']!r}")
    writers: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for claim in group:
        if is_retire(claim):
            continue
        if _target(claim) in present:
            writers[_target(claim)].append(claim)
        elif not _target(claim) and claim_heading(claim) in present \
                and _text(claim) not in {undated(present[k]) for k in _siblings(present, claim_heading(claim))}:
            writers[claim_heading(claim)].append(claim)
    for heading, claimants in writers.items():
        pivot = next((c for c in reversed(claimants) if _target(c)), None)
        rivals = [c for c in claimants if c is not pivot and _text(c) != _text(pivot)] if pivot else []
        if not rivals:
            continue
        key_id = f"{label}/{klass}:{topic}#{heading}"
        key_of = lambda c: f"{key_id}@{(c.get('evidence') or ['?'])[0][:12]}"   # noqa: E731 — the claim's key, as below
        pivot_key = key_of(pivot)
        # A carried drop yields only to a decision on the claim's own key: the heading key's is given for the pairs the
        # refusal listed, and a carried claim was not listed.
        decision = run.decisions.get(pivot_key)
        carried = decision is None and pivot_key in dropped
        if carried:
            decision = "drop"
            if dropped[pivot_key] == run.args.stamp:
                same_stamp_carried.append((key_id, pivot_key))
        elif decision is None:
            decision = run.decisions.get(key_id)
        if decision is None:
            refused.append(
                f"{pivot_key}   (or {key_id} for every pair under the heading; decide on this key)\n"
                f"    two claims of this drain both write {heading!r}; the corpus holds it as: {excerpt(present[heading])}\n"
                + "".join(f"    {key_of(r)}  (observed {r.get('observed_at') or 'undated'}, {_agent(run, r)}, memory {r['topic']!r}"
                          f"{', merge_target' if _target(r) else ', under its own heading'}): {excerpt(_text(r))}\n"
                          for r in rivals)
                + f"    incoming      (observed {pivot.get('observed_at') or 'undated'}, {_agent(run, pivot)}, memory "
                  f"{pivot['topic']!r}, merge_target): {excerpt(_text(pivot))}")
            continue
        row = {"key": pivot_key if pivot_key in run.decisions else key_id, "decision": decision, "agent": _agent(run, pivot),
               "observed_at": pivot.get("observed_at") or "", "memory": pivot["topic"]}
        if carried:
            row.update(key=pivot_key, rule=CARRIED_DROP)
        if decision == "supersede":
            # The pivot stands; each rival's text leaves the run, and the report says so by memory (a rival never
            # reaches the writer, which would have laid the pivot over it with no trace).
            for r in rivals:
                group.remove(r)
                run.applied_decisions.append({"key": key_of(r), "decision": "superseded", "by": pivot_key,
                                              "agent": _agent(run, r), "observed_at": r.get("observed_at") or "",
                                              "memory": r["topic"]})
        elif decision == "drop":
            group.remove(pivot)
            if not carried:
                note_dropped(run, label, klass, topic, pivot, pivot_key)
        elif decision == "keep-both":
            pivot.pop("merge_target", None)   # a correction written beside the claim, not over it
        if decision in ("supersede", "keep-both") and not carried:
            run.decided_claims.add(pivot_key)
        run.applied_decisions.append(row)


def rewrite_across_topics(run: Run, groups: list[tuple[str | None, str, tuple[str, str], list[dict[str, Any]]]],
                          notes: list[str]) -> None:
    """ADR-050 rule 11 (A 2026-12-11): ONE MEMORY'S EVIDENCE UNDER A NEW TOPIC REPLACES ITS OWN SECTION.

    A topic is the memory's name as the drain's hygiene substitution leaves it; the evidence id hashes the name before
    substitution, so a substitution that changed between two drains brought the same memory again under another topic
    (a project's drains of 2026-10-31 and 2026-12-07), and nothing compared the two: the same-agent rewrite looks inside one
    topic. A claim whose evidence ids are the WHOLE `derived_from` of a file of its role and class in another topic, written
    by the claim's agent alone and holding that one claim, is that file's claim rewritten. Not a partial overlap: budget parts
    and multi-claim topics share ids, and a file's `derived_from` is the union of its claims', so only a file of one claim says
    which memory it came from. The old file is found wherever it lives (its topic's file, the flat class file, the file the
    layout migration moves the flat file to); the writer removes it, and the INDEX row follows from the disk.

    Not applied where the old text is NEWER than the claim (ADR-014 rule 5), where a correction was applied into the file, where
    the drain brings the old topic too (that file is being rewritten, not stale), or where the owner decided this claim's key.
    The shared slices are not read: their origin is every co-owner's, never one agent's."""
    taken: set[str] = set()
    on_disk = {(r, k): topics_on_disk(run, r, k) for r, _l, (k, _t), _g in groups if r is not None}
    for role, _label, (klass, topic), group in groups:
        if role is None:
            continue
        for claim in group:
            evidence = frozenset(claim.get("evidence") or [])
            agent = _agent(run, claim)
            if is_retire(claim) or _target(claim) or not evidence or agent == "unresolved":
                continue
            heading = claim_heading(claim)
            key_id = f"{role}/{klass}:{topic}#{heading}"
            if key_id in run.decisions or f"{key_id}@{claim['evidence'][0][:12]}" in run.decisions:
                continue
            incoming_date = claim.get("observed_at") or ""
            for old_topic, paths in on_disk[(role, klass)].items():
                # A held topic is not in `arrived` (hold_back removed it before the plan) and nothing of it is written or decided.
                if old_topic == topic or old_topic in run.arrived[(role, klass)] or f"{role}/{klass}:{old_topic}" in run.held_back:
                    continue
                for path in paths:
                    meta, sections = read_existing_slice(path)
                    # One file only: a topic's other budget parts would be left without their part one.
                    if len(paths) != 1 or path in taken or frozenset(meta.get("derived_from") or []) != evidence or not sections:
                        continue
                    if len({re.sub(r" \(\d+\)$", "", h) for h in sections}) != 1 or corrected_here(run, [path]):
                        continue
                    origins = meta.get("origin") or []
                    if not origins or any((o.get("agent") if isinstance(o, dict) else None) != agent for o in origins):
                        continue
                    if incoming_date and any(observed_of(t) != "undated" and incoming_date < observed_of(t) for t in sections.values()):
                        continue
                    taken.add(path)
                    run.cross_rewrites.append({"role": role, "klass": klass, "topic": old_topic, "headings": list(sections),
                                               "evidence": sorted(evidence), "agent": agent, "slice": in_report(run, path)})
                    notes.append(f"{key_id}  ({agent}; the same evidence stood under {old_topic!r})")
                    run.applied_decisions.append({"key": key_id, "decision": "supersede", "agent": agent,
                                                  "observed_at": incoming_date, "rule": "same-agent"})
                    run.retitles.extend({"key": key_id, "old_heading": h, "new_heading": heading, "agent": agent,
                                         "project": run.project, "slice": in_report(run, path), "decided_by": "same-agent"}
                                        for h in sections)


def check_collisions(run: Run) -> int | None:
    refused_collisions: list[str] = []
    groups_to_check: list[tuple[str | None, str, tuple[str, str], list[dict[str, Any]]]] = []
    for role, topics in run.per_role.items():
        for key, group in topics.items():
            groups_to_check.append((role, role, key, group))
    for key, group in run.shared.items():
        groups_to_check.append((None, "shared", key, group))
    same_agent_supersedes: list[str] = []
    same_stamp_carried: list[tuple[str, str]] = []   # (heading key, claim key) of a drop of this stamp, carried
    try:
        dropped = earlier_drops(run)
    except ValueError as exc:
        print(f"{run.project}'s drain report cannot be read for the owner's drops: {exc}. Nothing is written.", file=sys.stderr)
        return 1
    for role, label, (klass, topic), group in groups_to_check:
        candidates = slice_candidates(run, role, klass, topic)
        present = {h: pointed(run, role, t) for h, t in existing_sections(candidates).items()}
        author = sole_author(run, role, klass, topic, candidates) if present else None
        author_any = sole_author(run, role, klass, topic, candidates, own_only=False) if present else None
        settle_same_run(run, label, klass, topic, group, present, refused_collisions, dropped, same_stamp_carried)
        # A HEADING TWO CLAIMS OF THIS DRAIN DISAGREE UNDER is contested
        # whichever comes first: judged claim by claim, a pair whose second
        # claim equalled the corpus passed as a no-op after the first had
        # superseded it, and the old text came back as "X (2)" (the
        # re-review of #41, 2026-09-26).
        texts_by_heading: dict[str, list[str]] = defaultdict(list)
        for c in group:
            t = undated(claim_block(c).split("\n", 1)[1])
            if t not in texts_by_heading[claim_heading(c)]:
                texts_by_heading[claim_heading(c)].append(t)
        contested = {h for h, ts in texts_by_heading.items() if len(ts) > 1}
        claims_of_topic = len(group)   # before an owner's drop below removes one: the rewrite rule is about what the drain brought
        for claim in list(group):
            heading = claim_heading(claim)
            rendered = undated(claim_block(claim).split("\n", 1)[1])
            target = (claim.get("merge_target") or "").strip()
            if target and target in present:
                continue   # the author's own supersession: authorised
            # TWO CLAIMS OF THIS DRAIN UNDER ONE HEADING are asked about
            # whether or not the corpus holds the heading too. Looked for
            # only where the corpus did not, a pair under a heading the
            # corpus held was superseded twice by the same-agent rule and
            # the later claim won silently (a drain's blind review,
            # 2026-09-26). The pair is found over the whole group
            # (`contested`, above), so its order does not matter; a pair
            # whose texts all stand already (kept both, re-emitted) is no
            # question.
            # Present already — under its heading or as a kept-both
            # sibling "X (n)" — is the same claim again, whatever its date.
            siblings = [heading] + [k for k in present if re.fullmatch(re.escape(heading) + r" \(\d+\)", k)]
            standing = {undated(present[k]) for k in siblings if k in present}
            # A pair whose every text already stands (kept both, re-emitted)
            # is no question; otherwise the first claim under the heading is
            # judged against the corpus WITHOUT the same-agent shortcut, and
            # every later one against the first.
            open_pair = heading in contested and not set(texts_by_heading[heading]) <= standing
            first_of_pair = open_pair and next(c for c in group if claim_heading(c) == heading) is claim
            in_drain = open_pair and not first_of_pair
            if not in_drain and rendered in standing:
                continue
            if not in_drain and absorbed(present, claim):
                continue   # itself, as a slice written before body headings were demoted split it
            if in_drain:
                other = next(c for c in group if claim_heading(c) == heading)
                rival = undated(claim_block(other).split("\n", 1)[1])
                rival_date = other.get("observed_at") or "undated"
                if rival == rendered:
                    # The first claim's text again: nothing to decide, and
                    # nothing to write — that claim carries it and the
                    # owner's decision on it governs. Left in the group,
                    # it escaped the decision and came back as "X (2)"
                    # (the re-review of #41, 2026-09-26). Its EVIDENCE is
                    # not a repeat: folded into the first claim's (after
                    # its first hash, which keys it), so the slice still
                    # records every agent that asserted the text and a
                    # later drain does not read a two-agent topic as one's.
                    other["evidence"] = list(other.get("evidence") or []) + [
                        e for e in (claim.get("evidence") or []) if e not in (other.get("evidence") or [])]
                    group.remove(claim)
                    continue
            else:
                rival = present.get(heading)
                rival_date = observed_of(rival) if rival is not None else None
            agent = (run.origins.get((claim.get("evidence") or [""])[0]) or {}).get("agent", "unresolved")
            # A RETITLED MEMORY IS THE SAME MEMORY. A topic is a memory's
            # file name and its heading the memory's description; an agent
            # that rewrites a tracker ("#851 OPEN" -> "#851 MERGED") brings
            # a new heading into a topic whose every section it wrote
            # itself, and appending left the stale section standing with
            # both cues in the index (a drain's blind review, 2026-09-25).
            # Which one is true is the owner's call, asked like any other
            # collision; a claim whose merge_target named a section was
            # authorised above, and a topic several agents wrote is several
            # memories, where a new heading is simply new.
            # ADR-050 rule 11: only the sections that share a cue with the new heading are the retitle's; a claim
            # that shares none is a new section of the topic, however sole the author, unless the topic holds one claim (below).
            cue_mates = [h for h in present if shares_cue(heading, h)] if rival is None and heading not in present else []
            # ADR-050 rule 11, the rewritten memory: a topic whose own files hold ONE claim (a `##` section and its
            # kept-both "X (n)" siblings), written by this claim's agent alone, and that this drain gives one claim,
            # is the same memory under a new heading, whether or not the two headings share a cue. Only the agent
            # check below makes it a retitle: `author` is None for the flat class file and a carried file, which many
            # memories share, so they never match an agent, and another agent's claim stays a new section.
            # The claim replaces the whole claim, siblings included, and takes its place and file. Not in a file an earlier
            # correction was applied into: that is not one memory's claim, and the rewrite would undo the correction.
            one_claim = len({re.sub(r" \(\d+\)$", "", h) for h in present}) == 1
            if rival is None and heading not in present and not cue_mates and one_claim and claims_of_topic == 1 \
                    and not corrected_here(run, candidates):
                cue_mates = list(present)
            retitled = rival is None and heading not in present and author is not None and agent == author and bool(cue_mates)
            if rival is None and not retitled:
                continue
            key_id = f"{label}/{klass}:{topic}#{heading}"
            # A key per incoming claim as well as per heading: with three
            # claims under one heading the owner may supersede with one
            # and drop another, which one key for the pair cannot say.
            # The claim's key is its first evidence hash; the heading key
            # is the default for every pair under it.
            claim_key = f"{key_id}@{(claim.get('evidence') or ['?'])[0][:12]}"
            decision = run.decisions.get(claim_key)
            # A DROP THE OWNER GAVE AT AN EARLIER DRAIN, for this claim's evidence, stands: a full harvest reads the older memory
            # again and it would collide again, unchanged (the drain of 2026-11-29 raised the five keys dropped on 2026-11-17).
            # Any decision of this run is newer and wins; a changed evidence hash is another key and is asked about.
            carried = decision is None and claim_key in dropped
            if carried:
                decision = "drop"      # the heading key's decision does not reach it unless the refusal lists it
                if dropped[claim_key] == run.args.stamp:
                    same_stamp_carried.append((key_id, claim_key))
            elif decision is None:
                decision = run.decisions.get(key_id)
            # AN AGENT'S NEWER TEXT REPLACES ITS OWN OLDER TEXT (the owner,
            # 2026-09-26). Every same-agent pair the owner was asked about
            # was the author's later version — a tracker closed, a count
            # updated — and was superseded, 34 times out of 34. So a
            # collision whose every corpus section the incoming claim's own
            # agent wrote supersedes without asking; it is printed and
            # recorded like any decision. Two agents' texts still stop the
            # drain, and so do two claims of this drain under one heading,
            # where which is newer is not the corpus's to say.
            # NEWER, as the rule says: a replayed or delayed bundle whose
            # claim is dated before the section it would replace is asked
            # about, not applied (the review of #41, 2026-09-26). An undated
            # side cannot be compared and does not block the rule.
            incoming_date = claim.get("observed_at") or ""
            # Every section the supersede would remove: the heading and its
            # kept-both siblings "X (n)", which the replace retires too; a
            # retitle retires the whole topic (the re-review of #41).
            replaced = [k for k in siblings if k in present] if heading in present else cue_mates
            corpus_dates = [observed_of(present[h]) for h in replaced]
            older = bool(incoming_date) and any(d != "undated" and incoming_date < d for d in corpus_dates)
            same_agent = not open_pair and not older and ((retitled and author is not None and agent == author)
                                           or (heading in present and author_any is not None and agent == author_any))
            rule = None
            if decision is None and same_agent:
                decision, rule = "supersede", "same-agent"
                same_agent_supersedes.append(f"{key_id}  ({agent})")
            if decision == "supersede" and retitled:
                # The new title wins: the sections that share its cue are retired
                # and the claim takes the first one's place.
                claim["_retire"] = list(cue_mates)
                for old in cue_mates:
                    home = next((p for p in candidates if old in read_existing_slice(p)[1]), None)
                    run.retitles.append({"key": key_id, "old_heading": old, "new_heading": heading, "agent": agent,
                                         "project": run.project, "slice": in_report(run, home) if home else "",
                                         "decided_by": rule or "owner"})
            elif decision == "supersede":
                claim["merge_target"] = heading
                claim["_inferred_target"] = True      # the owner's or the same-agent rule's, not the author's: no rule 10 record
            elif decision == "drop":
                group.remove(claim)
                if not carried:
                    note_dropped(run, label, klass, topic, claim, claim_key)
            elif decision == "keep-both":
                pass
            elif retitled:
                refused_collisions.append(
                    f"{claim_key}   (retitled? it shares a cue with, or is the rewrite of, {agent}'s {', '.join(map(repr, cue_mates))})\n"
                    + "".join(f"    in the corpus (observed {observed_of(present[h])}) as {h!r}: {excerpt(present[h])}\n"
                              for h in cue_mates)
                    + f"    incoming      (observed {claim.get('observed_at') or 'undated'}, {agent}) "
                      f"as {heading!r}: {excerpt(rendered)}"
                )
                continue
            else:
                refused_collisions.append(
                    f"{claim_key}   (or {key_id} for every pair under the heading)\n"
                    f"    {'in this drain ' if in_drain else 'in the corpus '}(observed {rival_date}): {excerpt(rival)}\n"
                    f"    incoming      (observed {claim.get('observed_at') or 'undated'}, {agent}): {excerpt(rendered)}"
                )
                continue
            if carried:
                rule = CARRIED_DROP
            elif decision in ("supersede", "keep-both") and rule is None:
                run.decided_claims.add(claim_key)
            run.applied_decisions.append({"key": claim_key if claim_key in run.decisions or carried else key_id, "decision": decision,
                                      "agent": agent, "observed_at": claim.get("observed_at") or "",
                                      **({"rule": rule} if rule else {})})
    rewrite_across_topics(run, groups_to_check, same_agent_supersedes)
    if same_agent_supersedes and not refused_collisions:
        print("SUPERSEDED, same agent (an agent's newer text replaces its own older text; the owner, 2026-09-26):",
              file=sys.stderr)
        for note in same_agent_supersedes:
            print(f"  {note}", file=sys.stderr)
    if refused_collisions:
        print("SUPERSEDING? — a claim disagrees with a section already in the corpus; the owner decides "
              "which is true. This run wrote NOTHING and exits 1.", file=sys.stderr)
        for note in refused_collisions:
            print(f"  {note}", file=sys.stderr)
        # A drop of this very stamp under a refused heading is listed: the heading key reaches it on the rerun, and the owner
        # who answers by the heading key must have been shown it.
        # The first line of a note is `<claim key>   (...`, and the heading it refuses is that key without its `@<evidence>`.
        refused_headings = {note.split("   (", 1)[0].rpartition("@")[0] for note in refused_collisions}
        for key_id, claim_key in same_stamp_carried:
            if key_id in refused_headings:
                print(f"  {claim_key}   (dropped earlier under this stamp and carried; the heading key decides it too, "
                      "its own key decides it alone)", file=sys.stderr)
        print("\nRe-run with --collision-decisions FILE, one entry per line above (the claim's own key,\n"
              "or the heading's key for every pair under it):\n"
              "  {\"<role>/<class>:<topic>#<heading>[@<evidence>]\": \"supersede\" | \"keep-both\" | \"drop\"}\n"
              "  supersede: the incoming text replaces the section and retires its siblings;\n"
              "  keep-both: both stand, side by side, dated;  drop: the incoming claim is wrong.", file=sys.stderr)
        return 1
