#!/usr/bin/env python3
"""tools/fabric/memory_tidy.py (bin/fabric-memory) — `fabric-memory tidy`: delete this login's own memories that a drain
has applied or replaced, once the corpus on origin/main shows it.

    fabric-memory tidy [--apply] [--json]

CONTRACT
  Scope    the caller's own Claude memory directory for its working copy (harvest_memory.default_memory_dir), the one
           fabric-status reads. Never another login's, never a path outside it: a candidate is a regular file directly
           in it (a symlink is skipped).
  Deleted  a file only when BOTH halves hold, read from origin/main (what is committed, not the working tree):
             retired     a drain report row in `obsolete_memories` names this memory (status.obsolete_memories, the
                         reading fabric-status prints as `obsolete`), and no section of the slice it names still has
                         the memory's text;
             correction  the memory names a `merge_target`, a report's `applied_corrections` row names it (agent, host,
                         memory name), the slice holds the section that row applied, and the file is no newer than the
                         report's watermark (an edit after the drain is a text no drain has read).
           Never on age. An ordinary memory (no merge_target, no report row) is never touched; the 14-day drain bound
           (memory/README.md) stays the backstop.
  Unknown  a report, a slice or a ref git cannot read keeps the file and says so (exit 1): absent is not "gone".
  Default  a dry run: one line per file, why, report path and slice#heading. --apply deletes; the file's MEMORY.md index
           line goes first, so an interruption leaves a file the next run finds again, never a dangling index line.
  Exit     0 done (or nothing to do), 1 something could not be read (what was readable still applied), 2 usage.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import roots  # noqa: E402

MAIN_REF = "origin/main"
GIT_TIMEOUT_S = 30
MAX_PARTS = 99   # a bound on the `topic-N.md` walk, so a reader that answers every path cannot loop


def _git(top: str, *args: str) -> subprocess.CompletedProcess:
    # GIT_* from the session (GIT_DIR, GIT_INDEX_FILE ...) would point git at another repository than `top`.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", top, *args], capture_output=True, timeout=GIT_TIMEOUT_S, env=env, check=False)


def main_reader(ref: str = MAIN_REF):
    """read(path) -> the text `path` has at `ref` in the repository that holds it. FileNotFoundError: committed there
    nowhere (the file or its directory is absent at `ref`); OSError: git could not say (no such ref, not a repository,
    timeout), which a caller must keep apart from absent."""
    def read(path: str) -> str:
        real = os.path.realpath(path)
        near = os.path.dirname(real)
        while not os.path.isdir(near):
            near = os.path.dirname(near)
        top = _git(near, "rev-parse", "--show-toplevel")
        if top.returncode:
            raise OSError(f"{near} is in no git repository")
        toplevel = os.path.realpath(top.stdout.decode("utf-8", "replace").strip())
        rel = os.path.relpath(real, toplevel)
        if rel.startswith(".."):
            raise OSError(f"{path} lies outside its repository")
        listed = _git(toplevel, "ls-tree", "--name-only", ref, "--", rel)
        if listed.returncode:
            raise OSError(f"git cannot read {ref}: {listed.stderr.decode('utf-8', 'replace').strip()}")
        if not listed.stdout.strip():
            raise FileNotFoundError(f"{rel} is not on {ref}")
        shown = _git(toplevel, "show", f"{ref}:{rel}")
        if shown.returncode:
            raise OSError(f"git show {ref}:{rel} failed: {shown.stderr.decode('utf-8', 'replace').strip()}")
        try:
            return shown.stdout.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise OSError(f"{rel} at {ref} is not UTF-8") from exc
    return read


def slice_on_main(project: str, rel: str, read, core, slices):
    """{heading: text} of the slice file a report path names, as committed on main; None when it is there nowhere.
    OSError: git could not say."""
    for path in core.report_files(project, rel):
        try:
            return slices.parse_slice(read(path))[1]
        except FileNotFoundError:
            continue
    return None


def topic_texts_on_main(project: str, key: str, read, core, slices):
    """The section texts of a `label/class:topic` slice (the key `obsolete_memories` rows carry) on main: the topic's file
    and the budget parts `topic-2.md`, `topic-3.md` … beside it, any of which may hold a text. None when no part is there."""
    label_class, _, topic = key.partition(":")
    stem = f".agent-fabric/memory/{label_class}/{topic}"
    texts: list[str] = []
    part = 1
    while part <= MAX_PARTS and (sections := slice_on_main(project, f"{stem}.md" if part == 1 else f"{stem}-{part}.md", read, core, slices)) is not None:
        texts += sections.values()
        part += 1
    return texts or None


def plan(ctx, root, read=None):
    """(candidates, unknown): what tidy would delete, each {file, memory, kind, report, slice, heading, why, mtime_ns},
    and the reasons something could not be judged."""
    import status
    import corrections
    from assembler import core, slices
    read = read or main_reader()
    harvest = status.load("fabric_harvest", os.path.join(root, "tools", "fabric", "harvest_memory.py"))
    mem_dir = harvest.default_memory_dir(ctx["working_copy"])
    if not (ctx["working_copy"] and ctx["project"]) or not os.path.isdir(mem_dir):
        return [], []
    unknown: list[str] = []
    files: dict[str, dict] = {}
    for name in sorted(os.listdir(mem_dir)):
        path = os.path.join(mem_dir, name)
        if not name.endswith(".md") or name == "MEMORY.md" or os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            rec = harvest.parse_memory(path)
        except (OSError, UnicodeDecodeError, harvest.ChangedWhileRead):
            continue
        if rec:
            files[path] = rec
    found: dict[str, dict] = {}

    retired = status.obsolete_memories(ctx, root, read_report=read)
    if retired is None:
        unknown.append("the drain reports on origin/main could not be read for obsolete memories")
    for row in retired or []:
        rec = files.get(row["file"])
        if rec is None:
            continue
        try:
            texts = topic_texts_on_main(ctx["project"], row["slice"], read, core, slices)
        except OSError as exc:
            unknown.append(f"{row['memory']}: slice {row['slice']} unreadable on {MAIN_REF}: {exc}")
            continue
        if texts is None:
            unknown.append(f"{row['memory']}: slice {row['slice']} is not on {MAIN_REF}")
            continue
        key = corrections.memory_key(rec["body"])
        if any(corrections.section_key(text) == key for text in texts):
            continue
        found[row["file"]] = {"file": row["file"], "memory": row["memory"], "kind": "retired", "report": row["report"],
                              "slice": row["slice"], "heading": row["heading"],
                              "why": f"the report names it replaced and {MAIN_REF} no longer has its text in {row['slice']}"}

    mark = harvest.store_key(ctx["agent"], ctx["host"])
    for report_path in status.drain_reports(ctx, root, harvest):
        try:
            report = json.loads(read(report_path))
            applied = report.get("applied_corrections") or []
            watermark = int((report.get("watermarks") or {}).get(mark) or 0)
        except FileNotFoundError:
            continue
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            unknown.append(f"{report_path} on {MAIN_REF} unreadable for applied corrections: {exc}")
            continue
        for entry in applied:
            if not (isinstance(entry, dict) and entry.get("agent") == ctx["agent"] and entry.get("host") == ctx["host"]
                    and all(isinstance(entry.get(k), str) and entry[k] for k in ("memory", "slice", "heading", "applied_key"))):
                continue
            for path, rec in files.items():
                if path in found or rec["name"] != entry["memory"] or not rec["merge_target"]:
                    continue
                if rec["mtime_ms"] > watermark:
                    continue    # written after the drain that applied a text of that name: not what the report applied
                try:
                    sections = slice_on_main(ctx["project"], entry["slice"], read, core, slices)
                except OSError as exc:
                    unknown.append(f"{rec['name']}: slice {entry['slice']} unreadable on {MAIN_REF}: {exc}")
                    continue
                if sections is None or entry["heading"] not in sections \
                        or corrections.section_key(sections[entry["heading"]]) != entry["applied_key"]:
                    continue
                found[path] = {"file": path, "memory": rec["name"], "kind": "correction", "report": report_path,
                               "slice": entry["slice"], "heading": entry["heading"],
                               "why": f"the report lists the correction applied and {MAIN_REF} shows its text in {entry['slice']}"}
    for path, row in found.items():
        row["mtime_ns"] = os.stat(path).st_mtime_ns
    return sorted(found.values(), key=lambda r: r["file"]), unknown


def drop_index_line(mem_dir: str, filename: str) -> None:
    """Remove the MEMORY.md lines that point at `filename`, replacing the index atomically."""
    index = os.path.join(mem_dir, "MEMORY.md")
    try:
        with open(index, encoding="utf-8") as fh:
            lines = fh.read().splitlines(keepends=True)
    except FileNotFoundError:
        return
    kept = [ln for ln in lines if f"]({filename})" not in ln]
    if len(kept) == len(lines):
        return
    tmp = f"{index}.tidy.{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write("".join(kept))
        os.chmod(tmp, os.stat(index).st_mode & 0o777)
        os.replace(tmp, index)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def apply(candidates: list[dict], mem_dir: str) -> list[str]:
    """Delete the candidates; returns the files that changed since the plan and were kept."""
    changed = []
    for row in candidates:
        path = row["file"]
        if os.path.dirname(path) != mem_dir:
            raise AssertionError(f"{path} is outside {mem_dir}")   # plan() lists only mem_dir's own files
        try:
            if os.stat(path).st_mtime_ns != row["mtime_ns"]:
                changed.append(path)
                continue
        except FileNotFoundError:
            continue
        drop_index_line(mem_dir, os.path.basename(path))
        os.unlink(path)
    return changed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="fabric-memory", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    tidy = sub.add_parser("tidy", help="delete own memories a drain applied or replaced, once origin/main shows it")
    tidy.add_argument("--apply", action="store_true", help="delete (default: a dry run)")
    tidy.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    import status
    root = roots.engine_root()
    os.environ["AGENT_FABRIC_ROOT"] = root
    ctx = status.load("fabric_identity", os.path.join(root, "runtime", "identity.py")).resolve_context()
    try:
        candidates, unknown = plan(ctx, root)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"fabric-memory tidy: {exc}", file=sys.stderr)
        return 1
    skipped: list[str] = []
    if args.apply and candidates:
        skipped = apply(candidates, os.path.dirname(candidates[0]["file"]))
    if args.json:
        print(json.dumps({"candidates": candidates, "unknown": unknown, "applied": args.apply, "changed_since_plan": skipped}, indent=2))
    else:
        verb = "deleted" if args.apply else "would delete"
        for row in candidates:
            state = "kept (changed since read)" if row["file"] in skipped else verb
            print(f"{state} {row['file']}: {row['kind']} — {row['why']} (report {row['report']}; {row['slice']}#{row['heading']})")
        if not candidates:
            print("nothing to tidy")
        for why in unknown:
            print(f"unknown {why}", file=sys.stderr)
        if candidates and not args.apply:
            print("dry run: --apply deletes these")
    return 1 if unknown else 0


if __name__ == "__main__":
    sys.exit(main())
