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
           Never on age. An ordinary memory (no merge_target, no report row) is never touched.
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


class NoContext(Exception):
    """The session names no working copy or project: refused, never answered as an empty plan."""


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


def topic_stem(project: str, key: str, core) -> str:
    """The file stem (no `.md`) of a `label/class:topic` slice key, where the assembler writes it (targets.topic_stem): a
    shared slice is the flat `<class>-<topic>` in the shared home, a role's the topic file under its class home."""
    label, _, rest = key.partition("/")
    klass, _, topic = rest.partition(":")
    if label == "shared":
        return os.path.join(core.layout.shared_home(klass, project), f"{klass}-{topic}")
    return os.path.join(core.layout.class_home(klass, label, project), core.CLASS_FILES[klass], topic)


def topic_texts_on_main(project: str, key: str, read, core, slices):
    """The section texts of a `label/class:topic` slice (the key `obsolete_memories` rows carry) on main: the topic's file,
    the budget parts `topic-2.md`, `topic-3.md` … beside it (written in sequence, so the walk ends at the first missing one)
    and the role's flat class file, any of which may hold a text. None when none is there; OSError: unknown."""
    stem = topic_stem(project, key, core)
    label_class = key.partition(":")[0]
    paths = [f"{stem}.md"]
    if not label_class.startswith("shared/"):
        paths.append(os.path.join(os.path.dirname(os.path.dirname(stem)), f"{core.CLASS_FILES[label_class.partition('/')[2]]}.md"))
    texts: list[str] | None = None
    for path in paths:
        sections = slice_text_on_main(path, read, slices)
        if sections is not None:
            texts = (texts or []) + list(sections.values())
    part = 2
    while part <= MAX_PARTS and (sections := slice_text_on_main(f"{stem}-{part}.md", read, slices)) is not None:
        texts = (texts or []) + list(sections.values())
        part += 1
    return texts


def slice_text_on_main(path: str, read, slices):
    """{heading: text} of one slice file as committed on main; None when it is there nowhere; OSError: unknown."""
    try:
        return slices.parse_slice(read(path))[1]
    except FileNotFoundError:
        return None


def plan(ctx, root, read=None):
    """(candidates, unknown): what tidy would delete, each {file, memory, kind, report, slice, heading, why, mtime_ns},
    and the reasons something could not be judged."""
    import status
    import corrections
    from assembler import core, slices
    read = read or main_reader()
    if ctx["working_copy"] and ctx["project"]:
        core.layout.set_working_copy(ctx["project"], ctx["working_copy"])   # else the layout guesses from a binding, perhaps another checkout
    harvest = status.load("fabric_harvest", os.path.join(root, "tools", "fabric", "harvest_memory.py"))
    # Silence would read as "nothing to tidy": a session with no working copy or project has no memory directory to speak of.
    for missing in ("working_copy", "project"):
        if not ctx[missing]:
            raise NoContext(f"no {missing.replace('_', ' ')} is known for this session")
    mem_dir = harvest.default_memory_dir(ctx["working_copy"])
    if not os.path.isdir(mem_dir):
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

    # One report at a time: status.obsolete_memories answers None when any one report is unreadable, which would drop the
    # rows of the readable ones and name no culprit.
    retired: list[dict] = []
    for report_path in status.drain_reports(ctx, root, harvest):
        why: list[Exception] = []   # obsolete_memories folds every failure into None; the reader keeps the cause

        def only_this(path, _own=report_path, _why=why):
            if os.path.realpath(path) != _own:
                raise FileNotFoundError(path)
            try:
                return read(path)
            except OSError as exc:
                _why.append(exc)
                raise
        rows = status.obsolete_memories(ctx, root, read_report=only_this)
        if rows is None:
            unknown.append(f"{report_path} on {MAIN_REF} could not be read for obsolete memories"
                           + (f": {why[0]}" if why else " (not valid JSON, or not a report)"))
        retired += rows or []
    for row in retired:
        rec = files.get(row["file"])
        if rec is None:
            continue
        try:
            texts = topic_texts_on_main(ctx["project"], row["slice"], read, core, slices)
        except (OSError, LookupError, ValueError) as exc:   # LookupError covers KeyError and a layout that cannot place the slice
            unknown.append(f"{row['memory']}: slice {row['slice']} unreadable on {MAIN_REF}: {exc!r}")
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
                # The row is carried by later drains, whose watermark passes a rewrite no drain applied: the text itself must be
                # the applied one. The memory as written only: a body whose links the assembler pointed elsewhere is kept.
                judged = harvest.judge_memory(rec)
                if judged.get("verdict") != "taken" or corrections.memory_key(judged["text"]) != entry["applied_key"] \
                        or rec["merge_target"] != entry.get("replaced"):
                    continue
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
        # Index line first: an interruption between the two leaves a file the next run finds again, never an index line
        # pointing at nothing.
        drop_index_line(mem_dir, os.path.basename(path))
        os.unlink(path)
    return changed


# The verbs this command takes, in a module-level dict because lint reads them from here (OWN_VERB_SOURCES in
# lint_rules/command_names.py) to judge the command table's rule 3 against them.
VERBS = {"tidy": "delete own memories a drain applied or replaced, once origin/main shows it"}


def _tidy_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--apply", action="store_true", help="delete (default: a dry run)")
    parser.add_argument("--json", action="store_true")


# Each verb's options, keyed like VERBS: the parser is built from VERBS, so a verb added there cannot be missing from the
# parser lint's own-verb check judges against, and the assert makes a verb without options fail at import.
_OPTIONS = {"tidy": _tidy_options}
assert _OPTIONS.keys() == VERBS.keys(), "every verb in VERBS has its options, and no other"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="fabric-memory", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    for verb, text in VERBS.items():
        _OPTIONS[verb](sub.add_parser(verb, help=text))
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    import status
    root = roots.engine_root()
    os.environ["AGENT_FABRIC_ROOT"] = root
    ctx = status.load("fabric_identity", os.path.join(root, "runtime", "identity.py")).resolve_context()
    harvest = status.load("fabric_harvest", os.path.join(root, "tools", "fabric", "harvest_memory.py"))
    try:
        candidates, unknown = plan(ctx, root)
    except (OSError, subprocess.SubprocessError, NoContext) as exc:
        print(f"fabric-memory tidy: {exc}", file=sys.stderr)
        return 1
    skipped: list[str] = []
    if args.apply and candidates:
        skipped = apply(candidates, harvest.default_memory_dir(ctx["working_copy"]))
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
