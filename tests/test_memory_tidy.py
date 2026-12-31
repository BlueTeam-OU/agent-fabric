#!/usr/bin/env python3
"""`fabric-memory tidy` (tools/fabric/memory_tidy.py): a login's own correction or replaced memory is deleted only when a
drain report on origin/main lists it AND the slice on origin/main shows it. Each case builds a working copy that is a git
repository whose origin/main is a ref set by hand, so "on main" is what was committed, never what lies in the tree.

Stdlib only; runnable as `python3 test_memory_tidy.py`.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "fabric"))
import test_obsolete_memories as base  # noqa: E402 — its world(): a working copy, a home, a root that loads harvest
import memory_tidy as tidy  # noqa: E402
import status as status_mod  # noqa: E402
from assembler import slices  # noqa: E402
import corrections  # noqa: E402

SLICE_REL = ".agent-fabric/memory/alpha/solution/t.md"
HEADING = "Status v2 of the thing"
NEW_TEXT = "Text of the correction."
CORRECTION_BODY = "Text of the correction memory."   # what correction_world writes into fix-a and the slice alike
OLD_TEXT = "Original text of the finding."


def slice_text(sections: dict[str, str]) -> str:
    return "---\nclass: solution\ntopic: t\n---\n" + "".join(f"## {h}\n{t}\n\n" for h, t in sections.items())


def section_text_of(text: str, heading: str) -> str:
    return slices.parse_slice(text)[1][heading]


def git(wc: str, *args: str) -> None:
    env = {"PATH": os.environ["PATH"], "HOME": wc, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    subprocess.run(["git", "-C", wc, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                    "-c", "core.hooksPath=/dev/null", *args], check=True, capture_output=True, env=env)


def commit_as_main(wc: str) -> None:
    """Commit the tree and point origin/main at it: nothing written after this is on main."""
    if not os.path.isdir(os.path.join(wc, ".git")):
        git(wc, "init", "-q", "-b", "main")
    git(wc, "add", "-A")
    git(wc, "commit", "-q", "--allow-empty", "-m", "c")
    git(wc, "update-ref", "refs/remotes/origin/main", "HEAD")


def correction_world(tmp: str, on_main: bool = True, slice_sections: dict[str, str] | None = None, **entry_over) -> tuple:
    ctx, mem, root, home = base.world(tmp)
    wc = ctx["working_copy"]
    sections = {HEADING: CORRECTION_BODY} if slice_sections is None else slice_sections
    text = slice_text(sections)
    os.makedirs(os.path.dirname(os.path.join(wc, SLICE_REL)), exist_ok=True)
    with open(os.path.join(wc, SLICE_REL), "w", encoding="utf-8") as fh:
        fh.write(text)
    path = base.memory_file(mem, "fix-a", "Text of the correction memory.")
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(raw.replace("  roles_class: solution", f'  roles_class: solution\n  merge_target: "Status v1 of the thing"'))
    entry = {"slice": SLICE_REL, "heading": HEADING, "replaced": "Status v1 of the thing", "memory": "fix-a", "agent": "me", "host": "hostA",
             "replaced_key": "x", "applied_key": corrections.section_key(slices.parse_slice(text)[1].get(HEADING, "k")),
             "stamp": "2026-01-01"}
    entry.update(entry_over)
    mtime_ms = int(os.stat(path).st_mtime * 1000)
    report = os.path.join(wc, ".agent-fabric", "memory", "last-drain-report.json")
    with open(report, "w", encoding="utf-8") as fh:
        json.dump({"applied_corrections": [entry], "watermarks": {"me@hostA": mtime_ms + 1000}}, fh)
    with open(os.path.join(mem, "MEMORY.md"), "w", encoding="utf-8") as fh:
        fh.write("- [Other](other.md) — keep\n- [Fix a](fix-a.md) — go\n")
    base.memory_file(mem, "other", "An ordinary memory.")
    if on_main:
        commit_as_main(wc)
    else:
        git_init_only(wc)
    return ctx, mem, root, home, path


def git_init_only(wc: str) -> None:
    commit_as_main(wc)
    # a tree with an empty main: whatever was written is in the tree only
    git(wc, "update-ref", "refs/remotes/origin/main", git_empty_commit(wc))


def git_empty_commit(wc: str) -> str:
    env = {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    tree = subprocess.run(["git", "-C", wc, "hash-object", "-t", "tree", "-w", "--stdin"], input=b"", capture_output=True, check=True, env=env).stdout.decode().strip()
    return subprocess.run(["git", "-C", wc, "-c", "user.name=t", "-c", "user.email=t@t", "commit-tree", tree, "-m", "empty"],
                          capture_output=True, check=True, env=env).stdout.decode().strip()


def planned(ctx: dict, root: str, home: str) -> tuple[list[dict], list[str]]:
    wc = ctx["working_copy"]

    def files(project, rel):
        return [os.path.join(wc, rel)]

    def stem(project, key, core):
        return os.path.join(wc, ".agent-fabric", "memory", "alpha", "solution", "t")   # where base.row's key `alpha/solution:t` is kept
    if not os.path.isdir(os.path.join(root, ".git")):
        empty_main(root)   # the control plane's own report is read from main too: hermetic means it has a main, empty
    with mock.patch.dict(os.environ, {"HOME": home}), mock.patch("assembler.core.report_files", files), mock.patch.object(tidy, "topic_stem", stem):
        return tidy.plan(ctx, root)


def empty_main(directory: str) -> None:
    os.makedirs(directory, exist_ok=True)
    git(directory, "init", "-q", "-b", "main")
    git(directory, "update-ref", "refs/remotes/origin/main", git_empty_commit(directory))


def names(rows: list[dict]) -> list[str]:
    return [r["memory"] for r in rows]


def test_applied_and_on_main_is_deleted_and_its_index_line_goes(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    rows, unknown = planned(ctx, root, home)
    assert names(rows) == ["fix-a"] and rows[0]["kind"] == "correction" and not unknown, (rows, unknown)
    assert rows[0]["slice"] == SLICE_REL and rows[0]["heading"] == HEADING and rows[0]["report"].endswith("last-drain-report.json"), rows
    assert os.path.exists(path), "a plan deletes nothing"
    assert tidy.apply(rows, mem) == []
    assert not os.path.exists(path) and os.path.exists(os.path.join(mem, "other.md"))
    assert open(os.path.join(mem, "MEMORY.md"), encoding="utf-8").read() == "- [Other](other.md) — keep\n"


def test_applied_but_not_on_main_is_kept(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp, on_main=False)
    rows, unknown = planned(ctx, root, home)
    assert rows == [], rows


def test_a_slice_on_main_without_the_applied_text_keeps_the_memory(tmp: str) -> None:
    # The memory's text IS the applied one (key from CORRECTION_BODY), only main's section has moved on: the slice comparison decides.
    ctx, mem, root, home, path = correction_world(tmp, slice_sections={HEADING: "Someone wrote other words since."},
                                                  applied_key=corrections.memory_key(CORRECTION_BODY))
    assert planned(ctx, root, home)[0] == []


def test_a_memory_whose_text_is_not_the_applied_one_is_kept_though_main_holds_the_applied_text(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp, applied_key="a-key-of-some-other-text")
    assert planned(ctx, root, home)[0] == []


def test_a_correction_rewritten_after_the_applied_text_but_under_the_watermark_is_kept(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    assert names(planned(ctx, root, home)[0]) == ["fix-a"]   # positive control: the applied text is a candidate
    st = os.stat(path)
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(raw.replace(CORRECTION_BODY, "A newer text the author wrote that no drain applied."))
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))   # still older than the report's watermark
    assert planned(ctx, root, home)[0] == []


def test_on_main_but_no_report_row_is_kept(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp, memory="another-name")
    assert planned(ctx, root, home)[0] == []


def test_another_logins_row_is_kept(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp, agent="someone-else")
    assert planned(ctx, root, home)[0] == []


def test_a_correction_edited_after_the_drain_is_kept(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    future = os.stat(path).st_mtime + 3600
    os.utime(path, (future, future))
    assert planned(ctx, root, home)[0] == []


def test_an_ordinary_memory_with_no_merge_target_is_kept_even_when_named(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    base.memory_file(mem, "fix-a", "Same name, no merge_target.")
    assert planned(ctx, root, home)[0] == []


def retired_world(tmp: str, slice_sections: dict[str, str] | None, on_main: bool = True) -> tuple:
    ctx, mem, root, home = base.world(tmp)
    wc = ctx["working_copy"]
    path = base.memory_file(mem, "t", OLD_TEXT)
    with open(path, encoding="utf-8") as fh:
        body = tidy_body(fh.read())
    base.put_report(wc, [dict(base.row("t", OLD_TEXT), slice="alpha/solution:t")])
    if slice_sections is not None:
        os.makedirs(os.path.dirname(os.path.join(wc, SLICE_REL)), exist_ok=True)
        with open(os.path.join(wc, SLICE_REL), "w", encoding="utf-8") as fh:
            fh.write(slice_text({h: (body if t == "<old>" else t) for h, t in slice_sections.items()}))
    with open(os.path.join(mem, "MEMORY.md"), "w", encoding="utf-8") as fh:
        fh.write("- [T](t.md) — old\n")
    if on_main:
        commit_as_main(wc)
    return ctx, mem, root, home, path


def tidy_body(raw: str) -> str:
    return raw.split("---\n", 2)[2].strip()


def test_retired_whose_text_is_gone_from_main_is_deleted(tmp: str) -> None:
    ctx, mem, root, home, path = retired_world(tmp, {HEADING: NEW_TEXT})
    rows, unknown = planned(ctx, root, home)
    assert names(rows) == ["t"] and rows[0]["kind"] == "retired" and not unknown, (rows, unknown)
    tidy.apply(rows, mem)
    assert not os.path.exists(path) and open(os.path.join(mem, "MEMORY.md"), encoding="utf-8").read() == ""


def test_retired_whose_text_still_stands_on_main_is_kept(tmp: str) -> None:
    ctx, mem, root, home, path = retired_world(tmp, {"Status v1 of the thing": "<old>"})
    assert planned(ctx, root, home) == ([], [])


def test_retired_with_no_slice_on_main_is_kept_and_reported_unknown(tmp: str) -> None:
    ctx, mem, root, home, path = retired_world(tmp, None)
    rows, unknown = planned(ctx, root, home)
    assert rows == [] and len(unknown) == 1 and "t" in unknown[0], (rows, unknown)


def test_retired_row_in_an_uncommitted_report_is_kept(tmp: str) -> None:
    ctx, mem, root, home, path = retired_world(tmp, {HEADING: NEW_TEXT}, on_main=False)
    commit_as_main(ctx["working_copy"])    # the repository exists; the report and slice were never committed, so main is empty
    git(ctx["working_copy"], "update-ref", "refs/remotes/origin/main", git_empty_commit(ctx["working_copy"]))
    assert planned(ctx, root, home)[0] == []


def test_a_symlink_in_the_memory_dir_is_never_a_candidate(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    outside = os.path.join(tmp, "elsewhere.md")
    os.rename(path, outside)
    os.symlink(outside, path)
    assert planned(ctx, root, home)[0] == []
    assert os.path.exists(outside)


def test_a_file_changed_after_the_plan_is_not_deleted(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    rows, _ = planned(ctx, root, home)
    future = os.stat(path).st_mtime + 5
    os.utime(path, (future, future))
    assert tidy.apply(rows, mem) == [path] and os.path.exists(path)


def test_an_unreadable_ref_is_unknown_not_absent(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    git(ctx["working_copy"], "update-ref", "-d", "refs/remotes/origin/main")
    rows, unknown = planned(ctx, root, home)
    assert rows == [] and unknown, (rows, unknown)


def test_one_unreadable_report_does_not_drop_the_rows_of_a_readable_one_and_is_named(tmp: str) -> None:
    ctx, mem, root, home, path = retired_world(tmp, {HEADING: NEW_TEXT})
    bad = os.path.join(root, "garbled-report.json")
    with open(bad, "w", encoding="utf-8") as fh:
        fh.write("{not json")
    empty_main(root)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "c")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    real = status_mod.drain_reports
    with mock.patch.object(status_mod, "drain_reports", lambda c, r, h: [*real(c, r, h), os.path.realpath(bad)]):
        rows, unknown = planned(ctx, root, home)
    assert names(rows) == ["t"], rows
    assert unknown and all(os.path.realpath(bad) in u for u in unknown), unknown


def test_a_shared_slice_key_names_the_flat_file_in_the_shared_home(tmp: str) -> None:
    from assembler import core
    with mock.patch.object(core.layout, "shared_home", lambda klass, project: f"/h/shared"), \
            mock.patch.object(core.layout, "class_home", lambda klass, role, project: f"/h/{role}"):
        assert tidy.topic_stem("p", "shared/solution:t", core) == "/h/shared/solution-t"
        assert tidy.topic_stem("p", "alpha/solution:t", core) == f"/h/alpha/{core.CLASS_FILES['solution']}/t"


def test_no_working_copy_or_project_is_refused_not_an_empty_plan(tmp: str) -> None:
    ctx, mem, root, home = base.world(tmp)
    for missing in ("working_copy", "project"):
        try:
            planned(dict(ctx, **{missing: None}), root, home)
        except tidy.NoContext as exc:
            assert missing.replace("_", " ") in str(exc)
        else:
            raise AssertionError(f"no {missing}: answered instead of refused")


def test_an_interrupted_delete_leaves_no_index_line_and_a_rerun_finishes(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    rows, _ = planned(ctx, root, home)
    with mock.patch.object(tidy.os, "unlink", side_effect=KeyboardInterrupt):
        try:
            tidy.apply(rows, mem)
        except KeyboardInterrupt:
            pass
    assert os.path.exists(path) and "fix-a.md" not in open(os.path.join(mem, "MEMORY.md"), encoding="utf-8").read()
    rows, _ = planned(ctx, root, home)
    assert names(rows) == ["fix-a"] and tidy.apply(rows, mem) == [] and not os.path.exists(path)


def test_apply_refuses_a_file_outside_the_memory_dir_it_is_given(tmp: str) -> None:
    ctx, mem, root, home, path = correction_world(tmp)
    rows, _ = planned(ctx, root, home)
    try:
        tidy.apply(rows, os.path.join(tmp, "another-dir"))
    except AssertionError:
        assert os.path.exists(path)
    else:
        raise AssertionError("deleted outside the directory it was given")


def test_a_row_the_layout_cannot_place_is_unknown_not_a_traceback(tmp: str) -> None:
    ctx, mem, root, home, path = retired_world(tmp, {HEADING: NEW_TEXT})
    wc = ctx["working_copy"]
    if not os.path.isdir(os.path.join(root, ".git")):
        empty_main(root)
    from assembler import core
    with mock.patch.dict(os.environ, {"HOME": home}), mock.patch.object(core.layout, "class_home", side_effect=LookupError("no working copy known")), \
            mock.patch("assembler.core.report_files", lambda project, rel: [os.path.join(wc, rel)]):
        rows, unknown = tidy.plan(ctx, root)
    assert rows == [] and len(unknown) == 1 and "t" in unknown[0] and "LookupError" in unknown[0], (rows, unknown)


def test_text_still_standing_in_the_roles_flat_class_file_keeps_the_memory(tmp: str) -> None:
    ctx, mem, root, home, path = retired_world(tmp, {HEADING: NEW_TEXT})
    wc = ctx["working_copy"]
    flat = os.path.join(wc, ".agent-fabric", "memory", "alpha", "solution.md")   # next to the topic dir the patched stem names
    with open(path, encoding="utf-8") as fh:
        old_body = tidy_body(fh.read())
    with open(flat, "w", encoding="utf-8") as fh:
        fh.write(slice_text({"Status v1 of the thing": old_body}))
    commit_as_main(wc)
    assert planned(ctx, root, home) == ([], [])


def test_the_parser_takes_exactly_the_verbs_lint_reads(tmp: str) -> None:
    parser = tidy.build_parser()
    action = next(a for a in parser._actions if a.dest == "verb")
    assert set(action.choices) == set(tidy.VERBS) and tidy.VERBS, (set(action.choices), set(tidy.VERBS))
    assert parser.parse_args(["tidy", "--apply"]).apply is True


def main() -> int:
    cases = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v) and v.__module__ == __name__]
    failures = 0
    for case in cases:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                case(tmp)
                print(f"  ok   {case.__name__}")
            except Exception as exc:  # noqa: BLE001 — a case's failure is its result
                failures += 1
                print(f"  FAIL {case.__name__}: {exc!r}")
    print(f"\n{len(cases) - failures}/{len(cases)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
