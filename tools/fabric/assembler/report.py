"""tools/fabric/assembler/report.py — the drain report written and said.
A part of tools/fabric/assemble.py, whose docstring is the contract."""
from __future__ import annotations

import functools
import importlib.util
import json
import os
import subprocess
import sys
from typing import Any
import roots
import memory_horizons
import drain_writers
from assembler.core import report_candidates, report_files, CARRIED_DROP, dropped_rows, files_changed, layout, Run, UNKNOWN_ORIGIN, in_report, hygiene_substitute, patterns_for
from assembler.slices import merge_reports, scan_collisions, drop_held, read_existing_slice
from corrections import section_key
from assembler.shapes import still_replaced
from assembler.links import unresolved_links, unresolved_sections, NO_SUCH_RECORD, THIS_FILE


def store_of(hr: dict) -> str:
    """The store a harvest read: its own key when it names one, else
    agent@host. Also the source its harvest and telemetry are kept under."""
    store = hr.get("store")
    if isinstance(store, str) and store:
        return store
    return f"{hr.get('agent') or 'unattributed'}@{hr.get('host') or 'unknown'}"


def held_mark(run: Run, next_mark: int) -> int | None:
    """The store's mark when claims were held: below the oldest memory a
    held claim stands on, as the harvest keeps it below an unrendered one,
    so the next harvest reads it again and a hold is never a drop (#100's
    review, P2). The harvest's mtime_ms is at least created_at_epoch * 1000,
    so one millisecond below that is below the memory. A held claim whose
    memory has no time recorded leaves the mark where it was (None): no
    bound is known that keeps it in the next harvest."""
    if not run.held_evidence:
        return next_mark
    epochs = [run.evidence_epoch.get(h) for h in run.held_evidence]
    if not all(isinstance(e, int) and not isinstance(e, bool) for e in epochs):
        return None
    return min(next_mark, min(epochs) * 1000 - 1)


def memory_use_of(run: Run, hr: dict, source: str) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """({section id: [mark rows]}, {source: counts}) from the drain's marks.jsonl and harvest-report.json. A note is
    committed text and goes through the same hygiene as any other; a row that is not a mark is not carried."""
    marks: dict[str, list[dict[str, Any]]] = {}
    path = os.path.join(run.args.drain, "marks.jsonl")
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        lines = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not (isinstance(row, dict) and isinstance(row.get("id"), str) and row.get("verdict") in memory_use_verdicts
                and isinstance(row.get("t"), str)):
            continue
        note = row.get("note") if isinstance(row.get("note"), str) else ""
        # A project section (p:) is held to the project's own list, a fabric one (f:) to the fabric's.
        note, notes = hygiene_substitute(note, "memory mark note", patterns_for("solution" if row["id"].startswith("p:") else "domain"))
        run.redactions.extend(notes)
        marks.setdefault(row["id"], []).append({"agent": hr.get("agent"), "t": row["t"], "verdict": row["verdict"], "note": note})
    use = hr.get("memory_use")
    return marks, ({source: use} if isinstance(use, dict) else {})


memory_use_verdicts = ("helpful", "wrong", "stale")


def reads_state_path(run: Run) -> str:
    """Where this drain keeps its per-section last-read dates: the agent state directory of the login that drains, never the
    tree (a clone reads the tree; the dates are this drain's own memory, ADR-050 rule 8)."""
    if run.args.reads_state:
        return os.path.abspath(run.args.reads_state)
    spec = importlib.util.spec_from_file_location("fabric_identity", os.path.join(roots.code_root(), "runtime", "identity.py"))
    assert spec and spec.loader
    identity = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(identity)
    return os.path.join(identity.agent_state_dir(), memory_horizons.STATE_FILE)


def review_horizons(run: Run, memory_use: dict[str, Any]) -> dict[str, Any]:
    """The drain report's `review_horizons` (ADR-050 rule 8): sections older than their class's horizon and sections no
    memory_read returned in 8 weeks, listed and never expired. The reads this drain carried are recorded first, the state
    is written on every drain; a state that cannot be read or written leaves the unread list empty and says so."""
    corpora = {"f": roots.memory_dir(), "p": layout.project_memory_root(run.project)}
    key_of = {p: (lambda rel, root=root: in_report(run, os.path.join(root, rel))) for p, root in corpora.items()}
    path = reads_state_path(run)
    state, status = memory_horizons.load_state(path)
    ids_read: dict[str, Any] = {}
    for use in memory_use.values():
        ids = use.get("ids_read") if isinstance(use, dict) else None
        if isinstance(ids, dict):          # harvest content is untrusted: a list or a string is no counts
            ids_read.update(ids)
    rows = memory_horizons.rows_of(corpora, key_of)
    memory_horizons.rekey_moved(state, run.project, run.section_moves)
    memory_horizons.observe(state, run.project, rows, run.args.stamp)
    memory_horizons.record_reads(state, run.project, ids_read, corpora, run.args.stamp, key_of)
    out = memory_horizons.horizons(rows, state, run.project, run.args.stamp)
    live = {p: {r["key"] for r in rows if r["scope"] == p} for p in corpora}
    try:
        memory_horizons.save_reads(path, state, run.project, live)
    except OSError as e:
        status = "unwritable"
        print(f"memory-drain-reads.json could not be written ({e.strerror or e}); the unread list is not trusted this drain", file=sys.stderr)
    if status in ("unreadable", "unwritable"):
        out["unread"], out["unread_from"] = [], None
    return {**out, "reads_state": status}


def rekey_rehomed(run: Run, moves: dict[str, str]) -> None:
    """The horizon state follows a slice the re-home pass moved in the control plane's corpus, at once: that pass has written
    when the project's own pass may still refuse, and its rerun finds the slice already moved and records no move, so a re-key
    left to the report would be lost for good. A state that cannot be read has no dates to carry; one that cannot be written
    is said, as the drain's own is."""
    if not moves:
        return
    path = reads_state_path(run)
    state, status = memory_horizons.load_state(path)
    if status != "ok":
        return
    memory_horizons.rekey_moved(state, layout.FABRIC_PROJECT_ID, moves)
    try:
        memory_horizons.save_state(path, state)
    except OSError as e:
        print(f"memory-drain-reads.json could not be written ({e.strerror or e}); the moved slices of agent-fabric restart their review clocks", file=sys.stderr)


def helpful_counts(memory_marks: dict[str, list[dict[str, Any]]]) -> dict[str, int]:
    """Per section id, how many readers marked it helpful (ADR-050 rule 5). Counted from the merged marks, which a re-run of
    a bundle does not grow, so a mark is counted once; an id with none is absent, not 0, and stale/wrong are routed, not counted."""
    out: dict[str, int] = {}
    for ident, rows in memory_marks.items():
        n = sum(1 for row in rows if isinstance(row, dict) and row.get("verdict") == "helpful")
        if n:
            out[ident] = n
    return dict(sorted(out.items()))


def retrieval_summary(memory_use: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Per login, what the owner reads to see whether memory_find is used (ADR-049 rule 7): from the counts of the harvest
    bundles (memory_use, keyed agent@host[#store], one window each), summed over a login's hosts. Counts and shares only: no
    query text is in the harvest to carry, and no section id (that is memory_use.ids_read). A share is None, not 0, when there
    was no find to share over: unknown stays unknown."""
    out: dict[str, dict[str, Any]] = {}
    for source, use in memory_use.items():
        if not isinstance(use, dict) or not isinstance(use.get("calls"), dict):
            continue
        login, _, host = source.partition("@")
        row = out.setdefault(login, {"finds": 0, "zero_hit_finds": 0, "finds_followed_by_read": 0, "reads": 0, "indexes": 0,
                                     "marks": 0, "refused": 0, "hosts": [], "since_ms": None, "until_ms": None})
        calls = use["calls"]
        row["finds"] += int(calls.get("memory_find") or 0)
        row["reads"] += int(calls.get("memory_read") or 0)
        row["indexes"] += int(calls.get("memory_index") or 0)
        row["zero_hit_finds"] += int(use.get("zero_hit_finds") or 0)
        row["finds_followed_by_read"] += int(use.get("finds_followed_by_read") or 0)
        row["marks"] += int(use.get("marks") or 0)
        row["refused"] += int(use.get("errors") or 0)
        hostname = host.partition("#")[0]
        if hostname and hostname not in row["hosts"]:
            row["hosts"] = sorted([*row["hosts"], hostname])
        for key, pick in (("since_ms", min), ("until_ms", max)):
            value = use.get(key)
            if isinstance(value, int) and not isinstance(value, bool):
                row[key] = value if row[key] is None else pick(row[key], value)
    for row in out.values():
        finds = row["finds"]
        row["zero_hit_share"] = round(row["zero_hit_finds"] / finds, 3) if finds else None
        row["read_through"] = round(row["finds_followed_by_read"] / finds, 3) if finds else None
    return dict(sorted(out.items()))


def fabric_commit() -> str | None:
    """The agent-fabric commit the indexes were built against, or None when it cannot be asked: a message that said
    a plausible commit would be worse than one that says unknown."""
    try:
        done = subprocess.run(["git", "-C", layout.FABRIC_ROOT, "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    sha = done.stdout.strip()
    return sha if done.returncode == 0 and sha else None


def oversized_by_origin(details: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The oversized claims grouped by the login who may split the memory (a claim resting on several logins' observations
    is listed under each), each group with the one split request to send that login. The assembler only emits it: sending
    is the drain operator's."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in details:
        for login in item.get("origins") or [UNKNOWN_ORIGIN]:
            groups.setdefault(login, []).append({k: v for k, v in item.items() if k != "origins"})
    return {login: {"claims": claims, "split_request": split_request(login, claims)}
            for login, claims in sorted(groups.items())}


# What lint does with an oversized slice (tools/fabric/lint_rules/slices.py): a warning only where the author can be asked.
LINT_ON_OVERSIZED = ("lint warns naming the author where the slice is that one section and its origin names a login "
                     "and host, else it is a finding")


def split_request(login: str, claims: list[dict[str, Any]]) -> str:
    lines = [f"Your memories below were drained as one claim each, larger than the slice budget of {claims[0]['budget']} tokens. "
             "A claim is atomic and cannot be split by the drain, so the slice is written whole ("
             f"{LINT_ON_OVERSIZED}) until you split each memory into smaller ones (one fact each, each with its own "
             "roles_class):"]
    lines += [f"- {c['source_file']}: ~{c['tokens']} tokens against {c['budget']} (slice {c['slice']})" for c in claims]
    if login == UNKNOWN_ORIGIN:
        lines.append("(No readable origin login: the drain operator finds the author before sending.)")
    return "\n".join(lines)


def commit_message(report: dict[str, Any], built_against: str | None) -> str:
    """The commit body for a project's drain, from the report alone: a line the report gives no reason for is not
    written, so a drain with no collisions and nothing held back names neither (a review of 2026-10-18: one hand-written
    message was said of seven different drains). A collision decision carrying the rule `same-agent` was that
    rule's, not the owner's; `carried-drop` is the owner's drop of an earlier drain, carried; only a decision with no rule is
    said to be the owner's file's."""
    files = report.get("files") or []
    slices = [f for f in files if f.endswith(".md") and os.path.basename(f) != "INDEX.md"]
    roles = report.get("roles") or []
    lines = [f"{report.get('project')}: memory drain {report.get('stamp')}", "",
             f"Files written: {len(files)}, of which {len(slices)} are slices.",
             f"Roles indexed: {len(roles)}" + (f" ({', '.join(roles)})" if roles else "") + "."]
    decisions = report.get("collision_decisions") or []
    if decisions:
        rules = [d.get("rule") if isinstance(d, dict) else "same-agent" for d in decisions]
        owner, carried = rules.count(None), rules.count(CARRIED_DROP)
        lines.append(f"Collision decisions: {len(decisions)}, {owner} decided by the owner (--collision-decisions), "
                     f"{len(decisions) - owner - carried} by the same-agent rule"
                     + (f", {carried} owner drops of an earlier drain carried." if carried else "."))
    rehomed = report.get("rehomed") or []
    if rehomed:
        lines.append(f"Re-homed to the control plane's corpus: {len(rehomed)} ({', '.join(r['slice'] for r in rehomed)}).")
    retired = report.get("retired_copies") or []
    if retired:
        lines.append(f"Retired (re-homed role, earlier project copy removed): {len(retired)} ({'; '.join(retired)}).")
    held = report.get("held_back") or []
    if held:
        lines.append(f"Held back: {len(held)} ({', '.join(held)}).")
    oversized = report.get("oversized_claims") or []
    if oversized:
        lines.append(f"Oversized claims: {len(oversized)}, written whole ({LINT_ON_OVERSIZED}) until the memory is split.")
    lines.append(f"Indexes built against agent-fabric {built_against or 'unknown (its commit could not be read)'}.")
    return "\n".join(lines) + "\n"


def report_path_exists(project: str, rel: str) -> bool:
    """Whether a path the drain report names exists, looked up where `report_rel` keyed it: a `.agent-fabric/` path is the
    project's own file, in its working copy alone; asked of the fabric root too, another project's deleted slice answered
    yes from the fabric's file at the same relative path and its writer key was never pruned. Any other path is a fabric
    file (or a working-copy one) and is looked for in both, as before."""
    return report_path_found(project, rel) is not None


def report_path_found(project: str, rel: str) -> str | None:
    found = report_place_found(project, rel)
    return None if found is None else found[0]


def report_place_found(project: str, rel: str) -> tuple[str, str, str] | None:
    """(the file a report path names, the root it is relative to, that root's key prefix), the first that exists."""
    return next((p for p in report_candidates(project, rel) if os.path.exists(p[0])), None)


def report_canonical(project: str, rel: str) -> str:
    """The path a report path lives at once symlinks are followed, keyed as `report_rel` keys it. A slice that moved leaves
    its old directory as a compatibility symlink (memory/domains -> operator/memory/domains): the old key resolved, passed
    the existence check and stayed beside the new one; with the operator's tree outside the fabric root the old key resolves
    into it the same way, and keys as `operator/...`. A path nothing resolves, or one whose target lies outside the root it
    was found under, is returned as it is: unknown stays unknown. A path that does not exist itself (a replaced section's
    home is a stem, `memory/shared/domain`) is resolved through its parent and keeps its last component."""
    place = report_place_found(project, rel)
    if place is None:
        parent, name = os.path.split(rel)
        return os.path.join(report_canonical(project, parent), name) if parent else rel
    full, root, prefix = place
    real_root, real = os.path.realpath(root or "/"), os.path.realpath(full)
    # An absolute key joins to itself under any root: it names no place relative to one, and stays as written.
    if not root or os.path.isabs(rel) or os.path.commonpath([real, real_root]) != real_root:
        return rel
    return os.path.normpath(os.path.join(prefix, os.path.relpath(real, real_root))) if prefix else os.path.relpath(real, real_root)


def report_section_held(project: str, rel: str, heading: str) -> bool:
    """Whether the file the report names still holds a section under `heading`."""
    full = report_path_found(project, rel)
    if full is None:
        return False
    try:
        return heading in read_existing_slice(full)[1]
    except (OSError, UnicodeDecodeError):
        return True   # unknown stays unknown: a file that cannot be read keeps its writers, a visible failure elsewhere says why


def correction_holds(project: str, entry: dict[str, Any]) -> bool:
    """Whether the slice an applied correction names still holds the text it applied."""
    for path in report_files(project, entry["slice"]):
        if os.path.isfile(path):
            try:
                _meta, sections = read_existing_slice(path)
            except (OSError, UnicodeDecodeError):
                return False
            return entry.get("heading") in sections and section_key(sections[entry["heading"]]) == entry.get("applied_key")
    return False


# What a re-home pass writes into agent-fabric's report: the ledger of its own decisions, nothing of a drain's reading.
REHOME_RECORD_KEYS = ("section_writers", "applied_corrections", "replaced_sections", "collision_decisions", "retitles", "dropped_collisions")


def read_rehome_report(project: str = layout.FABRIC_PROJECT_ID) -> tuple[dict[str, Any] | None, str | None]:
    """A project's last report (agent-fabric's by default, the re-home pass's): (report, None), its `section_writers` joined in from the
    writers files (drain_writers.read) as the key once held them, so the merge reads one map whichever drain wrote it; (None, None) when there is
    none; (None, why) when there is a file (a writers file too) that is no JSON object or cannot be read, which a writer must neither take for
    absent nor overwrite. A corpus whose place this run cannot say (a pointer the registry does not back: ADR-075 §5 rule 3)
    is such a why too: the re-home pass refuses before it writes a slice where the project's corpus is not."""
    try:
        path = layout.project_report_path(project)
    except LookupError as exc:
        return None, f"{project}'s corpus has no place this run can write to ({exc})"
    try:
        with open(path, encoding="utf-8") as fh:
            previous = json.load(fh)
    except FileNotFoundError:
        previous = None
    except (OSError, ValueError) as exc:
        return None, f"{path} cannot be read ({type(exc).__name__}: {exc})"
    if previous is not None and not isinstance(previous, dict):
        return None, f"{path} is not a JSON object"
    writers, why = drain_writers.read(project, previous, layout)
    if why:
        return None, why
    if previous is None and not writers:
        return None, None
    return dict(previous or {}, section_writers=writers), None


def record_rehomed(other: Run) -> int:
    """What the control plane's pass of a re-home decided, into agent-fabric's own last-drain-report.json, in REHOME_RECORD_KEYS
    only: its replacements, applied corrections, section writers, collision decisions and retitles lived nowhere, so a replay of
    the bundle wrote the replaced text back into the corpus (ADR-050 rules 3 and 10; j82) and a collision decision the owner gave
    was forgotten by the next run. The pass is no harvest and no drain of agent-fabric's: every other key of the report is left
    as it is, the stamp and telemetry included (an other-stamp merge_reports would replace them with the drained project's;
    j227 review rounds 2 and 3).

    The three ledgers are merge_reports' (writers per section, corrections and replacements kept while their slice exists);
    decisions are kept by key and retitles appended, as a same-stamp merge does, because a pass that decided nothing must not
    wipe the earlier ones. No report yet: one holding the record keys and `project` is written. A report that cannot be read, or
    is no object, is refused (1, said on stderr) and left as it is; the caller has asked before the pass wrote anything."""
    previous, why = read_rehome_report()
    if why:
        print(f"agent-fabric's own drain report is not replaced: {why}. Its record of this re-home pass is not written.", file=sys.stderr)
        return 1
    files = [in_report(other, p) for p in files_changed(other)]
    current = {
        "stamp": other.args.stamp, "project": other.project, "roles": other.owning_roles, "files": files, "files_written": len(files),
        "shared_topics": sorted(f"{k}:{t}" for (k, t) in other.shared), "shared_slices": len(other.shared),
        "telemetry": other.telemetry, "telemetry_sources": {}, "retired_in_siblings": other.retired_in,
        "section_writers": other.section_writers, "section_writers_gone": other.section_writers_gone,
        "section_moves": other.section_moves, "applied_corrections": other.applied_corrections,
        "replaced_sections": other.replaced_sections, "collision_decisions": other.applied_decisions, "retitles": other.retitles,
        "anchors_kept": other.anchors_kept, "anchors_lost": other.anchors_lost, "titles_one_lined": other.titles_one_lined,
    }
    merged = merge_reports(previous or {}, current, lambda rel: report_path_exists(other.project, rel),
                           lambda rel, heading: report_section_held(other.project, rel, heading),
                           lambda rel: report_canonical(other.project, rel))
    decisions = {d.get("key"): d for d in (previous or {}).get("collision_decisions") or [] if isinstance(d, dict)}
    for d in current["collision_decisions"]:
        decisions[d["key"]] = d
    record = {k: merged[k] for k in ("section_writers", "applied_corrections", "replaced_sections")}
    record["collision_decisions"] = list(decisions.values())
    record["retitles"] = [*((previous or {}).get("retitles") or []), *current["retitles"]]
    record["dropped_collisions"] = carry_dropped((previous or {}).get("dropped_collisions"), other)
    assert set(record) == set(REHOME_RECORD_KEYS)
    written = {**(previous or {"project": other.project}), **record}
    written["applied_corrections"] = [e for e in written["applied_corrections"] if correction_holds(other.project, e)]
    written["replaced_sections"] = still_replaced(other, written["replaced_sections"])
    path = layout.project_report_path(other.project)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    drain_writers.write(other.project, written.pop("section_writers"), layout)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(written, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    return 0


OBSOLETE_KEYS = ("memory", "agent", "host", "content_hash", "slice", "heading")
# The stamp of the earliest drain that named the memory (a renewal keeps it): what lets a re-run of one stamp under --hold drop its own rows and
# keep those carried from an earlier stamp. A row of an older report has none and is never taken for this stamp's.
STAMP_KEY = "stamp"
# The merge_target the claim named when the row was written (absent: none). Read again under another one, the author has acted on the
# notice, e.g. restored the text by naming the replacing section; the hash cannot show it, it covers name and body only.
TARGET_KEY = "merge_target"
OPTIONAL_KEYS = (STAMP_KEY, TARGET_KEY)


def carry_obsolete(earlier: Any, run: Run) -> list[dict[str, str]]:
    """`obsolete_memories` for the report this run writes: this run's rows, and the earlier report's rows still true.

    A report holds only its last drain, and the harvest reads a memory again only when the author wrote it since the
    store's watermark, so a memory nobody touches is never named by a later drain. Dropping its row then would end the
    notice while the file still sits in the author's home (and a full harvest brings its text back as a collision). A carried
    row ends when this run read that memory (agent, host, name) under another content hash (the author has updated it) or
    under another merge_target (the author restored its text; the hash covers name and body only). Read
    again unchanged it stays, flagged again or not (the ledger that replaced its text may have been pruned since). The drain cannot see a
    deleted file, so such a row stays until fabric-status finds no file to match; it is a few lines, not a leak.
    Rows that are not the record's shape (an older report has none; a hand edit) are dropped, never guessed at."""
    kept: dict[tuple[str, str, str], dict[str, str]] = {}
    for row in earlier if isinstance(earlier, list) else []:
        if not (isinstance(row, dict) and all(isinstance(row.get(k), str) and row[k] for k in OBSOLETE_KEYS)):
            continue
        if any(k in row and not isinstance(row[k], str) for k in OPTIONAL_KEYS):
            continue   # present but not a string: not the record's shape; reading it as "none" would be a guess
        # Ended only by another hash or another merge_target of the same memory: read again unchanged and not flagged this run
        # (the ledger that replaced its text may have been pruned) the file is still the obsolete text, so its row stays.
        read = run.seen_memories.get((row["agent"], row["host"], row["memory"]))
        targets = run.seen_targets.get(row["content_hash"])
        # Only when the row's own memory was read: seen_targets is keyed by hash, which two owners of one text share.
        retargeted = read is not None and bool(targets) and row.get(TARGET_KEY, "") not in targets
        if (read is None or row["content_hash"] in read) and not retargeted:
            kept[(row["agent"], row["host"], row["content_hash"])] = {k: row[k] for k in (*OBSOLETE_KEYS, *(k for k in OPTIONAL_KEYS if isinstance(row.get(k), str)))}
    for row in run.obsolete_memories:
        key = (row["agent"], row["host"], row["content_hash"])
        # Renewed, not new: the stamp stays the earliest that named it, so a held re-run of this stamp cannot take a row
        # an earlier drain named for one of its own.
        if STAMP_KEY in kept.get(key, {}):
            row = {**row, STAMP_KEY: kept[key][STAMP_KEY]}
        kept[key] = row
    return list(kept.values())


def carry_dropped(earlier: Any, run: Run) -> list[dict[str, str]]:
    """`dropped_collisions` for the report this run writes: the drops of every earlier drain still in force, and this run's.

    A report holds only its last drain, and a full harvest reads an older memory again, so a drop is carried until it is
    undone. Only an owner's decision (supersede, keep-both) applied to that very claim undoes it (`run.decided_claims`): the
    heading key and the same-agent rule never reach a carried claim of an earlier drain, and a decision on another claim of the
    heading never ends this one, so a row ends by no prefix of its key. A changed evidence hash is another key and is asked
    about. Rows that are not the record's shape are dropped, never guessed at (`dropped_rows`). Keyed by claim key, one row each,
    the first drop's place and stamp kept."""
    kept: dict[str, dict[str, str]] = {row["key"]: row for row in dropped_rows(earlier)}
    for key in run.decided_claims:
        kept.pop(key, None)
    for row in run.dropped_collisions:
        kept.setdefault(row["key"], row)
    return list(kept.values())


def report(run: Run) -> int:
    # An unresolved collision is a property of the corpus, not of the drain
    # that happened to create it. Deriving it from the tree is what makes the
    # warning survive a drain with an empty delta for that slice — a valid and
    # expected outcome — instead of going quiet while both sections sit there.
    collisions = scan_collisions([
        # Where layout.py writes the domain slices (its FABRIC_ROOT, --fabric): a collision
        # is looked for where the drain puts them. layout.py is not yet on roots.
        roots.memory_dir("domains"),
        layout.project_memory_root(run.project),
        layout.shared_dir(),
    ], functools.partial(in_report, run))

    # The harvest's own provenance has to survive into the COMMITTED record,
    # because the drain directory it lives in is temporary. Two things were
    # being lost with it:
    #
    #   * the watermark. Without it the next drain cannot answer "since when",
    #     and the only anchor left is the stamp date — which has to be turned
    #     back into an epoch by hand, per store, every cycle.
    #   * the provisional-binding tally. A row whose (host, label, timestamp)
    #     resolves to no clone is reported provisional and never guessed, but
    #     nothing downstream read that number, so a drain in which EVERY row
    #     was unattributable landed looking exactly like a clean one.
    #
    # `database` is deliberately not carried: it is an absolute path into
    # somebody's home directory, and committing it would pin an environment
    # literal into a file every clone reads.
    harvest_meta: dict[str, Any] | None = None
    watermarks: dict[str, int] = {}
    harvest_report = os.path.join(run.args.drain, "harvest-report.json")
    if os.path.exists(harvest_report):
        with open(harvest_report, encoding="utf-8") as fh:
            hr = json.load(fh)
        counts = hr.get("counts") or {}
        harvest_meta = {
            "host": hr.get("host"),
            "since_watermark": hr.get("since_watermark"),
            "next_watermark": hr.get("next_watermark"),
            "provisional_agent": counts.get("provisional_agent", counts.get("provisional_clone")),
            "in_scope": counts.get("in_scope"),
            # Memories drained as claims with origin: reflection (ADR-058 rule 5); absent in a report an older harvest wrote.
            "reflection": counts.get("reflection"),
            # The memories the harvest left out for want of a roles_class:
            # in the committed record, so the owner sees them after the
            # drain directory is gone. Names an agent chose, held to the
            # same hygiene as any committed text.
            "skipped_no_roles_class": [],
        }
        for name in hr.get("skipped_no_roles_class") or []:
            if isinstance(name, str):
                kept, notes = hygiene_substitute(name, "harvest skipped_no_roles_class")
                run.redactions.extend(notes)
                harvest_meta["skipped_no_roles_class"].append(kept)
        harvest_meta["skipped_no_roles_class"].sort()
        # Keyed by store: agent@host for a working copy's own memory, with
        # #<store> (--store, e.g. projects-root) for another (harvest_memory.
        # store_key, checked as the account's own by core.store_error), so two stores of
        # one account never share a mark; the harvest reads it back
        # (harvest_memory.previous_watermark). A report without "store" is
        # an older harvest's, keyed agent@host as it always was.
        if hr.get("host") is not None and hr.get("next_watermark") is not None:
            mark = held_mark(run, hr["next_watermark"])
            if mark is not None:
                watermarks[store_of(hr)] = mark

    source = store_of(hr) if harvest_meta is not None else "unattributed"
    memory_marks, memory_use = memory_use_of(run, hr if harvest_meta is not None else {}, source)
    files = [in_report(run, p) for p in files_changed(run)]
    report = {
        "stamp": run.args.stamp,
        "project": run.project,
        "roles": run.owning_roles,
        "files": files,
        "files_written": len(files),
        "shared_topics": sorted(f"{k}:{t}" for (k, t) in run.shared),
        "shared_slices": len(run.shared),
        "telemetry": run.telemetry,
        "telemetry_sources": {source: run.telemetry},
        "hygiene_problems": run.problems,
        "assembled_without_hygiene": run.args.without_hygiene,
        "rejected_hygiene": run.rejected_hygiene,
        "redactions": run.redactions,
        "retired_in_siblings": run.retired_in,
        "section_writers": run.section_writers,
        "section_writers_gone": run.section_writers_gone,
        "section_moves": run.section_moves,
        "applied_corrections": run.applied_corrections,
        "replaced_sections": run.replaced_sections,
        "oversized_claims": run.oversized,
        "oversized_claim_details": run.oversized_details,
        "claims_assembled": run.claims_assembled,
        "clipped_descriptions": run.clipped_descriptions,
        "migrated": run.migrated,
        "title_collisions": collisions,
        "collision_decisions": run.applied_decisions,
        "retitles": run.retitles,
        "merge_target_unresolved": run.unresolved_targets,
        "superseded_harvests": run.superseded_harvests,
        "obsolete_memories": run.obsolete_memories,
        "reharvested_replaced": run.reharvested_replaced,
        "harvest": harvest_meta,
        "harvest_sources": {source: harvest_meta} if harvest_meta is not None else {},
        "watermarks": watermarks,
        "held_back": sorted(run.held_back),
        "rehomed": run.rehomed,
        "rehomed_files": run.rehomed_files,
        "retired_copies": run.retired_copies,
        "anchors_kept": run.anchors_kept,
        "anchors_lost": run.anchors_lost,
        "titles_one_lined": run.titles_one_lined,
        # What the memory server recorded in the account's state (harvest_memory.py carries it): the marks by section
        # id, and the counts of calls per source. Read, not routed: no slice changes by them yet.
        "memory_marks": memory_marks,
        "memory_use": memory_use,
    }
    report_path = layout.project_report_path(run.project)
    # An unreadable earlier report holds the ledgers (writers, corrections, decisions) the merge carries; taking it for absent
    # and overwriting it loses them, as the re-home pass refuses to (read_rehome_report).
    previous, why = read_rehome_report(run.project)
    if why:
        print(f"{run.project}'s own drain report is not replaced: {why}. This run's report is not written.", file=sys.stderr)
        return 1
    previous = previous or {}
    report = merge_reports(previous, report, lambda rel: report_path_exists(run.project, rel),
                           lambda rel, heading: report_section_held(run.project, rel, heading),
                           lambda rel: report_canonical(run.project, rel))
    report["obsolete_memories"] = carry_obsolete(previous.get("obsolete_memories"), run)
    report["dropped_collisions"] = carry_dropped(previous.get("dropped_collisions"), run)
    # Derived from the corpus and the drain's reads each time, like the collisions: never carried from an earlier report.
    report["review_horizons"] = review_horizons(run, memory_use)
    # After the merge: the sources of earlier runs of this stamp are in memory_use by now.
    report["memory_retrieval"] = retrieval_summary(report.get("memory_use") or {})
    report["memory_helpful"] = helpful_counts(report.get("memory_marks") or {})
    if run.held_files or run.held_back:
        drop_held(report, run.held_back, run.held_files - set(files))
        # Not in REPORT_LISTS: drop_held ends what an earlier run of this stamp said of a held slice, but this list is the one
        # that carries rows across stamps, and a row of an earlier drain is still true while its memory is unchanged: only
        # a row this stamp itself named goes.
        report["obsolete_memories"] = [r for r in report["obsolete_memories"]
                                       if not (r["slice"] in run.held_back and r.get(STAMP_KEY) == run.args.stamp)]
        report["dropped_collisions"] = [r for r in report["dropped_collisions"]
                                        if not (r["slice"] in run.held_back and r["stamp"] == run.args.stamp)]
    # After drop_held: a held slice's claim is not this drain's to report.
    report["oversized_by_origin"] = oversized_by_origin(report.get("oversized_claim_details") or [])
    # A correction stays listed only while its slice still holds the text it applied: a later correction, a revert or a hand
    # edit ends it (else the harvest would name a live memory superseded, or skip a correction asserting live text again).
    report["applied_corrections"] = [e for e in report.get("applied_corrections") or [] if correction_holds(run.project, e)]
    report["replaced_sections"] = still_replaced(run, report.get("replaced_sections") or [])
    # A key an earlier run of the stamp held stays held only while no run
    # has written its slice since: this run writing it ends the hold.
    def written_now(key: str) -> bool:
        label, _, rest = key.partition("/")
        klass, _, topic = rest.partition(":")
        return bool(run.shared.get((klass, topic)) if label == "shared" else run.per_role.get(label, {}).get((klass, topic)))
    report["held_back"] = sorted(k for k in report.get("held_back") or [] if k in run.held_back or not written_now(k))
    # Derived from the corpus as it stands, like the collisions: a link a later drain made good leaves the list. Reported, never
    # rewritten, and never a failure: lint (lint_rules/slices.link_warnings) names what the whole committed corpus carries.
    undrained = {n.removesuffix(".md") for src in [*(report.get("harvest_sources") or {}).values(), harvest_meta]
                 for n in (src or {}).get("skipped_no_roles_class") or []}
    report["unresolved_links"] = unresolved_links(
        report["files"], [b for b in (layout.working_copy_for(run.project), layout.FABRIC_ROOT) if b], layout.FABRIC_ROOT,
        layout.project_memory_root(run.project),
        [layout.project_memory_root(p) for p in layout.list_projects() if p != run.project], undrained)
    # The re-homed files are the control plane's corpus: their links are read as that project's, not the drained project's.
    # Asked only when the run re-homed something: the control plane's corpus may have no place this run can say (its tree's
    # pointer with an operator that does not back it, ADR-075), and a drain that wrote nothing there must not fail on it.
    rehomed_files = report.get("rehomed_files") or []
    if rehomed_files:
        fabric_corpus = layout.project_memory_root(layout.FABRIC_PROJECT_ID)
        report["unresolved_links"] += unresolved_links(
            rehomed_files, [layout.FABRIC_ROOT], layout.FABRIC_ROOT, fabric_corpus,
            [layout.project_memory_root(p) for p in layout.list_projects() if p != layout.FABRIC_PROJECT_ID], undrained)
    # A section named in prose that its slice lacks (j209): reported beside the links, with the same readers and never a failure.
    report["unresolved_sections"] = unresolved_sections(
        report["files"], [b for b in (layout.working_copy_for(run.project), layout.FABRIC_ROOT) if b],
        layout.project_memory_root(run.project))
    if rehomed_files:
        report["unresolved_sections"] += unresolved_sections(rehomed_files, [layout.FABRIC_ROOT], fabric_corpus)
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    drain_writers.write(run.project, report.pop("section_writers"), layout)
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")

    for role in run.owning_roles:
        counts = run.telemetry.get(role, {})
        print(
            f"{role:16} claims={sum(len(v) for v in run.per_role.get(role, {}).values()):>3} "
            f"slices={sum(1 for p in files_changed(run) if f'/{role}/' in p):>3} "
            f"admitted={counts.get('admitted', '?')} rejected={counts.get('rejected', '?')}"
        )
    print(f"\n{len(files_changed(run))} files, {len(run.shared)} shared slices")
    for login, row in report["memory_retrieval"].items():
        share = lambda v: "n/a" if v is None else f"{v:.0%}"  # noqa: E731 - a label for a line
        print(f"memory: {login} {row['finds']} finds, zero-hit {share(row['zero_hit_share'])}, read-through {share(row['read_through'])}, "
              f"{row['reads']} reads, {row['marks']} marks")
    if run.args.without_hygiene:
        print("\nNO HYGIENE LIST (--allow-missing-hygiene: these projects' banned names were not applied):", file=sys.stderr)
        for pid in run.args.without_hygiene:
            print(f"  {pid}", file=sys.stderr)
    if run.redactions:
        print("\nREDACTED (hygiene — the slice carries the substitute; fix the memory so the next drain needs none):", file=sys.stderr)
        for note in run.redactions:
            print(f"  {note}", file=sys.stderr)
    if run.rejected_hygiene:
        print("\nREJECTED (hygiene — fix the memory, the corpus did not receive it; this run exits 1):", file=sys.stderr)
        for note in run.rejected_hygiene:
            print(f"  {note}", file=sys.stderr)
    if run.cross_notes:
        print("\nREPLACED across topics (one memory's evidence, now under another topic):", file=sys.stderr)
        for note in run.cross_notes:
            print(f"  {note}", file=sys.stderr)
    if run.retired_in:
        print("\nRETIRED in another part of the topic (a supersede reached the section where it lived):", file=sys.stderr)
        for note in run.retired_in:
            print(f"  {note}", file=sys.stderr)
    if run.oversized:
        print(f"\nOVER BUDGET (written whole; {LINT_ON_OVERSIZED}, until the memory is split):", file=sys.stderr)
        for note in run.oversized:
            print(f"  {note}", file=sys.stderr)
        for login, group in report["oversized_by_origin"].items():
            print(f"  split request for {login}:", file=sys.stderr)
            for line in group["split_request"].splitlines():
                print(f"    {line}", file=sys.stderr)
    if run.clipped_descriptions:
        print("\nDESCRIPTIONS CLIPPED to the schema limit (shorten the memory's description to choose the cue):", file=sys.stderr)
        for note in run.clipped_descriptions:
            print(f"  {note}", file=sys.stderr)
    if run.migrated:
        print("\nLAYOUT: flat class file moved into its directory:", file=sys.stderr)
        for note in run.migrated:
            print(f"  {note}", file=sys.stderr)
    if run.unresolved_targets:
        # Loud because the author meant to replace something: the stale
        # section it named, if it exists under another heading, still
        # stands beside the correction until someone retargets the memory.
        print("\nMERGE TARGET UNRESOLVED (the correction names no section of its class; the claim stands as "
              "it is — retarget the memory if a stale section remains, drop the target if it was applied):",
              file=sys.stderr)
        for note in run.unresolved_targets:
            print(f"  {note}", file=sys.stderr)
    if run.retired_copies:
        print(f"\nRETIRED ({len(run.retired_copies)}: the role is re-homed to {layout.FABRIC_PROJECT_ID}, which {run.project}'s taxonomy does not bind; "
              "its earlier copy here is removed):", file=sys.stderr)
        for row in run.retired_copies:
            print(f"  {row}", file=sys.stderr)
    if run.rehomed:
        print(f"\nRE-HOMED ({len(run.rehomed)}: the role is not bound by {run.project}'s taxonomy, so the claim went to agent-fabric's "
              "own corpus, which that role's remit covers):", file=sys.stderr)
        for row in run.rehomed:
            print(f"  {row['slice']} (role {row['role']}, from project {row['from_project']} to {row['to_project']}, "
                  f"from {', '.join(row['source']) or 'unknown'})", file=sys.stderr)
    lined = [row for row in run.titles_one_lined if row["slice"] not in run.held_back]
    if lined:
        # Refused, not told: a decoded break is text the title stood for, and the one-line title reaches the drain commit
        # mangled (a drain of another project, F3 of its review). The source memory is where it is fixed. A re-homed claim is
        # the control plane's pass's, which --hold cannot name, so its row says it cannot be held.
        rehomed = {r["slice"] for r in run.rehomed}
        print("\nTITLES WITH A LINE BREAK (refused: fix the memory's description; a slice of this project may instead be "
              "--hold-ed; this run exits 1):", file=sys.stderr)
        for row in lined:
            print(f"  {row['slice']}: memory {row['memory']!r} (agent {row['agent']}): {row['breaks']} break(s) in {row['title']!r}"
                  + (" [re-homed: not holdable]" if row["slice"] in rehomed else ""), file=sys.stderr)
    if run.superseded_harvests:
        print("\nSUPERSEDED HARVESTS (a memory whose text is, or carries a sentence of, an earlier text of a section: a "
              "correction replaced it, or a later commit edited or removed it; not written — update or delete the memory):", file=sys.stderr)
        for note in run.superseded_harvests:
            print(f"  {note}", file=sys.stderr)
    if run.reharvested_replaced:
        print("\nREHARVESTED UNDER A REPLACED HEADING (each note says why the text was no replay of the one a "
              "correction replaced, and whether the run wrote it):", file=sys.stderr)
        for note in run.reharvested_replaced:
            print(f"  {note}", file=sys.stderr)
    if run.empty_crossrefs:
        print("\nCROSSREF EMPTY (written with no entry: no observation behind the role's slices "
              "cites an artifact in this drain's references.json, and none was carried; "
              "fabric-query answers nothing from it):", file=sys.stderr)
        for note in run.empty_crossrefs:
            print(f"  {note}", file=sys.stderr)
    if report["unresolved_links"]:
        print("\nUNRESOLVED LINKS (written as they are; fix the memory, or draft the memory they name; 'no such record' is a decision record the repository lacks):", file=sys.stderr)
        for row in report["unresolved_links"]:
            # A record is no memory: the advice above is for a memory link, so a record is named bare.
            shown = row["target"] if row["why"] == NO_SUCH_RECORD else f"[[{row['target']}]]"
            print(f"  {row['slice']}#{row['heading']}: {shown} ({row['in']}): {row['why']}", file=sys.stderr)
    if report["unresolved_sections"]:
        print("\nUNRESOLVED SECTIONS (written as they are; the slice names a `### section` its target lacks: fix the name, or the target):", file=sys.stderr)
        for row in report["unresolved_sections"]:
            print(f"  {row['slice']}#{row['heading']}: the section {row['section']} in "
                  f"{row['target'] if row['target'] == THIS_FILE else '[[' + row['target'] + ']]'}: {row['why']}", file=sys.stderr)
    if collisions:
        print("\nTITLE COLLISIONS (both claims kept):", file=sys.stderr)
        for note in collisions:
            print(f"  {note}", file=sys.stderr)
    # A WARNING, not a failure: an unattributable row is still knowledge, and
    # the harvest reports it provisional rather than guessing. But the tally
    # used to exist only in the transient harvest report, so a drain of a
    # clone that had never registered — every row provisional — landed
    # looking exactly like a clean one. Loud here, and never a gate: gating
    # would refuse valid knowledge for a registry gap it cannot itself fix.
    provisional = (harvest_meta or {}).get("provisional_agent") or 0
    if provisional:
        in_scope = (harvest_meta or {}).get("in_scope") or 0
        share = f" of {in_scope}" if in_scope else ""
        print(
            f"\nPROVISIONAL BINDINGS: {provisional}{share} observation(s) resolved "
            f"to no agent.\n"
            "  Their knowledge is kept; only the agent attribution is missing.\n"
            "  harvest_memory.py stamps the agent at source; a drain built from\n"
            "  anything else must carry the agent in each observation.",
            file=sys.stderr,
        )
    if run.problems:
        # Carried text can still trip hygiene (a slice written before the
        # check existed): reported the same way, and the run is not clean.
        print("\nHYGIENE PROBLEMS in carried text:", file=sys.stderr)
        for problem in run.problems:
            print(f"  {problem}", file=sys.stderr)
    if run.problems or run.rejected_hygiene or lined:
        return 1
    if run.args.commit_message:
        with open(run.args.commit_message, "w", encoding="utf-8") as fh:
            fh.write(commit_message(report, fabric_commit()))
    return 0
