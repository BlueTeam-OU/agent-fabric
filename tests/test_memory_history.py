#!/usr/bin/env python3
"""tools/fabric/memory_history.py and memory_read's opt-in `history` (agent-fabric ADR-049): a section's earlier versions from the
corpus's own git history, dated, with the replacing commit; a retitle followed through the drain's record or said not followed;
nothing from the working tree or from a branch HEAD does not hold; a version today's hygiene refuses withheld. Plain script:
prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
sys.path.insert(0, os.path.join(HERE, "runtime"))
import layout  # noqa: E402
import memory_index  # noqa: E402
from memory_mcp import tools  # noqa: E402

CORPUS = ".agent-fabric/memory"
FILE = f"{CORPUS}/python-dev/workflow/hist.md"


def git(repo: str, *args: str, when: str = "2026-01-01T10:00:00") -> str:
    env = {"PATH": os.environ.get("PATH", ""), "HOME": repo, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e",
           "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    done = subprocess.run(["git", "-C", repo, *args], env=env, check=True, capture_output=True, text=True, timeout=60)
    return done.stdout.strip()


def write(repo: str, rel: str, text: str) -> None:
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def slice_file(sections: dict[str, str]) -> str:
    front = ('---\nrole: "python-dev"\nclass: workflow\ntopic: "hist"\ndescription: "history fixture"\ntier: 2\nknowledge_scope: full\n'
             'distilled_at: "2026-10-05"\norigin:\n  - agent: "a-agent"\n    host: "h"\n    project: "agent-fabric"\n---\n\n')
    return front + "".join(f"## {h}\n\n{t}\n\n" for h, t in sections.items())


def commit(repo: str, when: str, message: str = "drain") -> str:
    git(repo, "add", "-A")
    git(repo, "-c", "commit.gpgsign=false", "commit", "-q", "-m", message, "--allow-empty", when=when)
    return git(repo, "rev-parse", "--short=7", "HEAD")


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    with tempfile.TemporaryDirectory() as t:
        wc = f"{t}/wc"
        os.makedirs(wc)
        git(wc, "init", "-q", "-b", "main")
        write(wc, FILE, slice_file({"rule A": "A one", "rule B": "B only"}))
        c1 = commit(wc, "2026-10-01T10:00:00")
        write(wc, FILE, slice_file({"rule A": "A one", "rule B": "B only", "rule C": "C new"}))
        commit(wc, "2026-10-15T10:00:00")                      # touches the file, not rule A: no new version of A
        write(wc, FILE, slice_file({"rule A": "A two", "rule B": "B only", "rule C": "C new"}))
        c3 = commit(wc, "2026-11-01T10:00:00")
        write(wc, FILE, slice_file({"rule A": "A three", "rule B": "B only", "rule C": "C new"}))
        c4 = commit(wc, "2026-12-01T10:00:00")

        def load() -> tuple[memory_index.Index, tools.Session]:
            return memory_index.build(f"{t}/none", wc), tools.Session(role="python-dev", working_copy=wc)

        def ident(corpus: memory_index.Index, heading: str) -> str:
            return memory_index.section_id(next(s for s in corpus.sections if s.heading == heading))

        def read(corpus: memory_index.Index, sess: tools.Session, i: str, **kw) -> str:
            return tools.read(corpus, sess, {"ids": [i], "max_tokens": 8000, **kw})[0]

        corpus, sess = load()
        a = ident(corpus, "rule A")
        plain = read(corpus, sess, a)
        got = read(corpus, sess, a, history=True)
        print("versions, dates and the replacing commit")
        check("without history the reply is byte for byte the same whether the argument is absent or false",
              plain == read(corpus, sess, a, history=False) and "history of" not in plain, plain)
        check("with history the reply starts with exactly the reply without it", got.startswith(plain), got)
        check("the earlier versions come newest first", 0 <= got.find("A two") < got.find("A one"), got)
        check("the newer earlier version: held 2026-11-01 until 2026-12-01, replaced by the December commit",
              f"held 2026-11-01 until 2026-12-01, replaced by {c4}" in got, got)
        check("the older one: held from the first commit (2026-10-01, not the unrelated 2026-10-15 one) until 2026-11-01, replaced by the November commit",
              f"held 2026-10-01 until 2026-11-01, replaced by {c3}" in got, got)
        check("the current version is dated, not listed as earlier", "current version held from 2026-12-01" in got and got.count("earlier version") == 2, got)
        check("an unrelated commit of the file makes no version of rule A", "A three" not in got.split("history of", 1)[1], got)
        b = read(corpus, sess, ident(corpus, "rule B"), history=True)
        check("a section never replaced says so in one line, with when it was first written",
              "never replaced: first written 2026-10-01 in " + c1 in b and "earlier version" not in b, b)

        print("what is not history")
        with open(os.path.join(wc, FILE), "a", encoding="utf-8") as fh:
            fh.write("\n## rule A\n\nUNCOMMITTED-EDIT\n")
        write(wc, FILE, slice_file({"rule A": "UNCOMMITTED-EDIT", "rule B": "B only", "rule C": "C new"}))
        git(wc, "checkout", "-q", "-b", "side")
        write(wc, FILE, slice_file({"rule A": "SIDE-BRANCH-TEXT", "rule B": "B only", "rule C": "C new"}))
        commit(wc, "2026-12-10T10:00:00")
        git(wc, "checkout", "-q", "main")
        write(wc, FILE, slice_file({"rule A": "UNCOMMITTED-EDIT", "rule B": "B only", "rule C": "C new"}))
        corpus, sess = load()
        again = read(corpus, sess, a, history=True)
        check("an edit nobody committed and a commit on a branch HEAD does not hold are in no version",
              "UNCOMMITTED-EDIT" not in again and "SIDE-BRANCH-TEXT" not in again and again == got, again)
        git(wc, "checkout", "-q", "--", FILE)

        print("a retitle")
        write(wc, FILE, slice_file({"rule A": "A three", "rule B": "B only", "rule D": "C new, retitled"}))
        write(wc, f"{CORPUS}/last-drain-report.json", json.dumps({"retitles": [
            {"key": "k", "old_heading": "rule C", "new_heading": "rule D", "agent": "a-agent", "decided_by": "same-agent"}]}))
        commit(wc, "2026-12-20T10:00:00")
        corpus, sess = load()
        d = read(corpus, sess, ident(corpus, "rule D"), history=True)
        check("a retitled section is followed to its old heading through the drain's record",
              "C new\n" in d.split("history of", 1)[1], d)
        check("…and the old text is dated by the commit that retitled it", "held 2026-10-15 until 2026-12-20" in d, d)
        check("…and where the walk meets a commit with no drain report it says that, not that the section was created there",
              "no readable drain report" in d and "never replaced" not in d, d)
        write(wc, FILE, slice_file({"rule A": "A three", "rule B": "B only", "rule E": "C new, by hand"}))
        commit(wc, "2026-12-21T10:00:00")          # a hand retitle: the report in the tree is the 2026-12-20 drain's, untouched
        corpus, sess = load()
        e = read(corpus, sess, ident(corpus, "rule E"), history=True)
        check("a heading changed by a commit that left the drain report as it was is not called created: the walk says it cannot tell",
              "not followed further back" in e and "never replaced" not in e and "wrote no readable drain report" in e, e)
        import committed_tree  # noqa: E402
        real_git = committed_tree.git

        def failing_parent_lookup(directory, args, timeout, stdin=None):
            if any(str(a).endswith("^1") for a in args):
                raise committed_tree.CommittedTreeError("git did not run (test)")
            return real_git(directory, args, timeout, stdin)
        committed_tree.git = failing_parent_lookup
        try:
            broken = read(corpus, sess, ident(corpus, "rule E"), history=True)
        finally:
            committed_tree.git = real_git
        check("a git failure reading the parent's report is not read as 'no report there': the reply says history is not available, never 'first written'",
              "not available" in broken and "never replaced" not in broken and "first written" not in broken, broken)
        write(wc, FILE, slice_file({"rule A": "A three", "rule B": "B only", "rule E": "C new, by hand", "rule H": "added by a drain"}))
        write(wc, f"{CORPUS}/last-drain-report.json", json.dumps({"retitles": []}))
        commit(wc, "2026-12-21T12:00:00")
        corpus, sess = load()
        hh = read(corpus, sess, ident(corpus, "rule H"), history=True)
        check("a section a drain added, in a commit whose own report names no retitle of it, is never replaced: first written there",
              "never replaced: first written 2026-12-21" in hh, hh)
        write(wc, FILE, slice_file({"rule A": "A three", "rule B": "B only", "rule F": "C new, third"}))
        write(wc, f"{CORPUS}/last-drain-report.json", json.dumps({"retitles": [
            {"old_heading": "rule E", "new_heading": "rule F"}, {"old_heading": "rule B", "new_heading": "rule F"}]}))
        commit(wc, "2026-12-22T10:00:00")
        corpus, sess = load()
        f = read(corpus, sess, ident(corpus, "rule F"), history=True)
        check("a record that names two old headings is not guessed between",
              "not followed further back" in f and "names no single older heading" in f, f)

        print("the budget, and the commit the index was read at")
        big = "BIG " * 150
        write(wc, FILE, slice_file({"rule A": "A three", "rule B": "B only", "rule F": "C new, third", "rule G": big + "one"}))
        commit(wc, "2026-12-23T10:00:00")
        write(wc, FILE, slice_file({"rule A": "A three", "rule B": "B only", "rule F": "C new, third", "rule G": big + "two"}))
        commit(wc, "2026-12-24T10:00:00")
        corpus, sess = load()
        g = ident(corpus, "rule G")
        cut_text, served = tools.read(corpus, sess, {"ids": [g], "history": True, "max_tokens": 250})
        check("a history the budget cuts leaves the section it follows served and markable",
              "[cut at max_tokens" in cut_text and served == [g] and g in sess.shown, cut_text[-300:])
        write(wc, FILE, slice_file({"rule A": "A FOUR", "rule B": "B only", "rule F": "C new, third", "rule G": big + "two"}))
        commit(wc, "2026-12-25T10:00:00")
        moved = read(corpus, sess, a, history=True)
        check("a commit made after the index was read is not in the history of what the index served",
              "A FOUR" not in moved and "current version held from 2026-12-01" in moved and moved == got, moved)

        print("a merge")
        mw = f"{t}/merge"
        os.makedirs(mw)
        git(mw, "init", "-q", "-b", "main")
        write(mw, FILE, slice_file({"rule A": "A old", "rule B": "B old"}))
        commit(mw, "2026-10-01T10:00:00")
        git(mw, "checkout", "-q", "-b", "side")
        write(mw, FILE, slice_file({"rule A": "A NEW", "rule B": "B old"}))
        commit(mw, "2026-10-05T10:00:00")
        git(mw, "checkout", "-q", "main")
        write(mw, FILE, slice_file({"rule A": "A old", "rule B": "B changed"}))
        commit(mw, "2026-10-10T10:00:00")
        git(mw, "-c", "commit.gpgsign=false", "merge", "-q", "--no-ff", "-m", "merge side", "side", when="2026-10-12T10:00:00")
        merge = git(mw, "rev-parse", "--short=7", "HEAD")
        mcorpus, msess = memory_index.build(f"{t}/none", mw), tools.Session(role="python-dev", working_copy=mw)
        m = read(mcorpus, msess, ident(mcorpus, "rule A"), history=True)
        check("a merge brings in no version the corpus's line never held: one earlier version, replaced by the merge",
              m.count("earlier version") == 1 and f"held 2026-10-01 until 2026-10-12, replaced by {merge}" in m
              and m.split("-- earlier version 1", 1)[1].count("A old") == 1, m)

        print("hygiene, and the argument")
        hw = f"{t}/hyg"
        os.makedirs(hw)
        git(hw, "init", "-q", "-b", "main")
        write(hw, FILE, slice_file({"rule Z": "stripes ZEBRA once"}))
        commit(hw, "2026-11-01T10:00:00")
        write(hw, FILE, slice_file({"rule Z": "plain text"}))
        commit(hw, "2026-11-02T10:00:00")
        hcorpus, hsess = memory_index.build(f"{t}/none", hw), tools.Session(role="python-dev", working_copy=hw)
        (prefix, root), = hcorpus.roots.items()
        hcorpus.roots[prefix] = memory_index.Root(root.directory, root.sha, "hist-proj")
        z = ident(hcorpus, "rule Z")
        before = read(hcorpus, hsess, z, history=True)
        write(hw, ".agent-fabric/hygiene.json", json.dumps({"patterns": [{"pattern": "\\bzebra\\b", "flags": "i", "label": "animal"}]}))
        hsess = tools.Session(role="python-dev", project="hist-proj", working_copy=hw)      # as the server's own session, no set_working_copy by hand
        try:
            after = read(hcorpus, hsess, z, history=True)
        finally:
            layout.set_working_copy("hist-proj", None)
        fabric_before = memory_index.Root(root.directory, root.sha, "")
        hcorpus.roots[prefix] = fabric_before
        fabric_after = read(hcorpus, hsess, z, history=True)
        layout.set_working_copy("hist-proj", None)
        check("positive control: before the project's list bans the word, the past version is shown", "ZEBRA" in before, before)
        check("the fabric's own root, held to every project's list, withholds it too on the first read: it does not wait on an earlier project-root read",
              "ZEBRA" not in fabric_after and "[withheld" in fabric_after, fabric_after)
        hcorpus.roots[prefix] = memory_index.Root(root.directory, root.sha, "hist-proj")
        check("a past version a project's own hygiene list now bans is returned without its text, still dated, by the lists lint loads",
              "ZEBRA" not in after and "[withheld: this text no longer passes the hygiene lists]" in after
              and "held 2026-11-01 until 2026-11-02" in after, after)
        original = tools.hygiene_refuses
        tools.hygiene_refuses = lambda project: (lambda text: "A two" in text)
        try:
            corpus, sess = load()
            h = read(corpus, sess, a, history=True)
        finally:
            tools.hygiene_refuses = original
        check("the refusal is applied per version, and only to an earlier one",
              "[withheld: this text no longer passes the hygiene lists]" in h and "A two" not in h.split("history of", 1)[1]
              and "A one" in h and "A three" in h, h)
        check("positive control: the same version is shown when hygiene admits it", "A two" in got)
        def unreadable(project):
            raise tools.ToolError("history not served: the hygiene lists cannot be read (test)")
        tools.hygiene_refuses = unreadable
        try:
            corpus, sess = load()
            lone = read(corpus, sess, ident(corpus, "rule B"), history=True)
            withpast = read(corpus, sess, a, history=True)
        finally:
            tools.hygiene_refuses = original
        check("the hygiene lists are read only when a section has a past version: one without any is still never replaced when they are unreadable",
              "never replaced" in lone and "not available" not in lone, lone)
        check("…and one with a past version says history is not available, naming why, and still serves the section",
              "not available (history not served" in withpast and "A FOUR" in withpast, withpast)
        try:
            tools.read(corpus, sess, {"ids": [a], "history": "yes"})
            check("a history that is not true or false is refused", False)
        except tools.ToolError as err:
            check("a history that is not true or false is refused", "history must be true or false" in str(err), str(err))
        listing = tools.read(corpus, sess, {"ids": ["p:python-dev/workflow/hist"], "history": True})[0]
        check("a slice id alone still lists its sections, history or not",
              listing == tools.read(corpus, sess, {"ids": ["p:python-dev/workflow/hist"]})[0])

    print("FAILED" if fails else "ok")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
