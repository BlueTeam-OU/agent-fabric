#!/usr/bin/env python3
"""Tests for tools/fabric/review_harvest.py (ADR-066 §5 rule 7, harvested defects): one test per proof step, each
with its control (a fix that must prove, beside the fix that must be refused), the pin, the replay clone, the report's
stratum and the real entry point. Every repository is built here under a private temporary directory with git's own
configuration switched off; gh is a planted function; nothing is read from the session's environment."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import review_calibration as rc  # noqa: E402
import review_harvest as rh  # noqa: E402

SHIM = os.path.join(ROOT, "bin", "fabric-review-harvest")
GIT_ENV = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
           "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z", "LC_ALL": "C"}
TEST_CMD = ["python3", "{test_files}"]
CONF = {"engine": "code-review", "model": "m-1", "effort": "high", "config": hashlib.sha256(b"x").hexdigest()}


def git(repo: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", repo, *args], env=GIT_ENV, capture_output=True, text=True, check=False)
    assert done.returncode == 0, (args, done.stderr)
    return done.stdout.strip()


def write(repo: str, path: str, text: str) -> None:
    full = os.path.join(repo, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write(text)


def commit(repo: str, message: str, **files: str) -> str:
    for path, text in files.items():
        write(repo, path.replace("__", "/").replace("_py", ".py"), text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


H_OK = "\n\ndef h(x):\n    a = x\n    b = a\n    return b\n"
H_BAD = "\n\ndef h(x):\n    a = x + 1\n    b = a + 1\n    return b\n"        # two contiguous lines: a run of 2
LIB0 = "def f(x):\n    return x * 2\n\n\ndef g(x):\n    return x + 1\n" + H_OK
LIB_BUG = "def f(x):\n    return x * 3\n\n\ndef g(x):\n    return x + 1\n" + H_BAD     # head: f and h are wrong
LIB_FIX = LIB0
TEST_F = ("import sys\nsys.path.insert(0, '.')\nimport lib\nsys.exit(0 if lib.f(2) == 4 else 1)\n")
TEST_ALWAYS = "import sys\nsys.exit(0)\n"
TEST_NEVER = "import sys\nsys.exit(1)\n"


class World:
    """base (c0) <- head (c1, breaks f) <- fix (c2, repairs f and adds tests/test_f.py), plus the side branches the
    controls need, all in one repository."""

    def __init__(self, root: str):
        self.dir = os.path.join(root, "src")
        os.makedirs(self.dir)
        git(self.dir, "init", "-q", "-b", "main")
        self.base = commit(self.dir, "base", lib_py=LIB0, README="r\n")
        self.head = commit(self.dir, "range: break f", lib_py=LIB_BUG)
        self.fix = commit(self.dir, "fix f\n\nAnswers: F1", lib_py=LIB_FIX, tests__test_f_py=TEST_F)
        # Controls branch from the head, so each has the same parent (the head) and the same range.
        git(self.dir, "checkout", "-q", "-b", "side", self.head)
        self.passing = commit(self.dir, "fix f, test that passes anyway", lib_py=LIB_FIX, tests__test_f_py=TEST_ALWAYS)
        git(self.dir, "checkout", "-q", "-b", "side2", self.head)
        # Also repairs g's line, which the range never touched: blame puts that line before base.
        self.outside = commit(self.dir, "fix f and g", lib_py=LIB_FIX.replace("return x + 1", "return x + 2"), tests__test_f_py=TEST_F)
        git(self.dir, "checkout", "-q", "-b", "side3", self.head)
        self.added = commit(self.dir, "add a line only", lib_py=LIB_BUG + "\nEXTRA = 1\n", tests__test_f_py=TEST_F)
        git(self.dir, "checkout", "-q", "-b", "side4", self.head)
        self.notest = commit(self.dir, "fix f, no test", lib_py=LIB_FIX)
        git(self.dir, "checkout", "-q", "-b", "side5", self.head)
        self.nocode = commit(self.dir, "test only", tests__test_f_py=TEST_NEVER)
        git(self.dir, "checkout", "-q", "-b", "side6", self.head)
        self.failsfix = commit(self.dir, "fix f, test that never passes", lib_py=LIB_FIX, tests__test_f_py=TEST_NEVER)
        git(self.dir, "checkout", "-q", "main")

    def cand(self, fix: str, origin: str = "fixed-after") -> rh.Candidate:
        return rh.Candidate("o/r", self.base, self.head, fix, origin)


def dropped(world: World, fix: str, cmd=TEST_CMD, timeout: float = 30) -> str | None:
    try:
        rh.prove(world.dir, world.cand(fix), cmd, timeout)
    except rh.Dropped as e:
        return e.reason
    return None


def main() -> int:
    fails = 0

    def check(label, good, detail=""):
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    holder = tempfile.TemporaryDirectory(prefix="rh-")
    tmp = holder.name
    w = World(tmp)

    # --- step: the proof. The control first: a fix that proves.
    proof = rh.prove(w.dir, w.cand(w.fix), TEST_CMD, 30)
    check("a fix whose test fails on head and passes on the fix, blamed into the range, proves",
          proof.head_exit != 0 and proof.fix_exit == 0 and proof.test_files == ("tests/test_f.py",)
          and set(proof.blamed) == {w.head} and proof.blamed[w.head] == 3, proof)   # f's line and h's run of two

    # --- step: the test fails on head and passes on the fix.
    check("a fix whose test passes on head is refused", dropped(w, w.passing) == "test-passes-on-head", dropped(w, w.passing))
    check("a fix whose test fails on the fix is refused", dropped(w, w.failsfix) == "test-fails-on-fix", dropped(w, w.failsfix))
    check("a test that outlives its bound is dropped as unknown, not as a failure",
          dropped(w, w.fix, ["python3", "-c", "import time; time.sleep(30)", "{test_files}"], 0.5) == "test-timeout")
    check("a test command that does not exist is dropped as such, not as a failing test",
          dropped(w, w.fix, ["/nonexistent/prover", "{test_files}"]) == "test-command-missing")
    nonexec = os.path.join(tempfile.mkdtemp(prefix="nx-"), "prover.sh")
    with open(nonexec, "w") as f:
        f.write("#!/bin/sh\nexit 0\n")
    os.chmod(nonexec, 0o644)
    try:
        dropped(w, w.fix, [nonexec, "{test_files}"])
        outcome = "no refusal"
    except rc.Refused as e:
        outcome = str(e)
    check("a test command that exists but cannot run is a refusal naming it, not a traceback or a drop",
          "cannot be run" in outcome and nonexec in outcome, outcome)
    shutil.rmtree(os.path.dirname(nonexec), ignore_errors=True)
    # A test the fix adds with its exec bit runs on the head tree too, and fails there: a defect, not a refusal.
    xs = os.path.join(tmp, "xsrc")
    os.makedirs(xs)
    git(xs, "init", "-q", "-b", "main")
    xb = commit(xs, "base", lib_py=LIB0)
    xh = commit(xs, "break", lib_py=LIB_BUG)
    write(xs, "tests/run.sh", "#!/bin/sh\nexec python3 -c \"import sys; sys.path.insert(0, '.'); import lib; sys.exit(0 if lib.f(2) == 4 else 1)\"\n")
    os.chmod(os.path.join(xs, "tests/run.sh"), 0o755)
    write(xs, "lib.py", LIB_FIX)
    xf = commit(xs, "fix lib and add an executable test")
    check("a fix's executable test runs on head too, and the defect proves",
          rh.prove(xs, rh.Candidate("o/r", xb, xh, xf, "fixed-after"), ["{test_files}"], 30).head_exit != 0)

    # --- step: blame attributes every line the fix changes to a commit of the range.
    check("a fix touching a line blamed outside the range is refused",
          dropped(w, w.outside) == "line-outside-range", dropped(w, w.outside))
    check("a fix that only adds lines has nothing to blame and is refused",
          dropped(w, w.added) == "no-blamable-line", dropped(w, w.added))
    narrow = rh.Candidate("o/r", w.head, w.head, w.fix, "fixed-after")        # an empty range: the line is outside it
    try:
        rh.prove(w.dir, narrow, TEST_CMD, 30)
        reason = None
    except rh.Dropped as e:
        reason = e.reason
    check("the same fix with a range that does not hold the breaking commit is refused", reason == "line-outside-range", reason)

    # --- step: the fix's shape.
    check("a fix with no test is refused", dropped(w, w.notest) == "fix-has-no-test")
    check("a fix that changes no code outside its tests is refused", dropped(w, w.nocode) == "fix-no-code-change")
    git(w.dir, "checkout", "-q", "-b", "mergeside", w.base)
    commit(w.dir, "other", other_py="x = 1\n")
    git(w.dir, "checkout", "-q", "main")
    git(w.dir, "merge", "-q", "--no-ff", "-m", "merge", "mergeside")
    merge = git(w.dir, "rev-parse", "HEAD")
    check("a merge commit is no fix", dropped(w, merge) == "fix-is-merge")
    check("a fix that is part of the range is no later fix", dropped(w, w.head) == "fix-not-after-head")
    swapped = rh.Candidate("o/r", w.head, w.base, w.fix, "fixed-after")
    try:
        rh.prove(w.dir, swapped, TEST_CMD, 30)
        reason = None
    except rh.Dropped as e:
        reason = e.reason
    check("a base that is not an ancestor of head is refused", reason == "base-not-ancestor", reason)
    try:
        rh.prove(w.dir, rh.Candidate("o/r", "abc", w.head, w.fix, "raised"), TEST_CMD, 30)
        refused = False
    except rh.rc.Refused:
        refused = True
    check("a base that is no full sha is refused, not resolved", refused)

    # --- the clone it proves in is left as found.
    check("proving leaves the source clone's tree, index and refs as they were",
          git(w.dir, "status", "--porcelain") == "" and git(w.dir, "rev-parse", "main") == merge)

    # --- pin.
    defects = os.path.join(tmp, "defects")
    rec = rh.pin_record(w.cand(w.fix, "raised"), proof, TEST_CMD)
    path = rh.write_pin(defects, rec)
    pins = rc.read_pins(defects)
    pin = pins[rec["id"]]
    check("a pin is h- and the fix's first twelve, and carries no half of its own",
          rec["id"] == "h-" + w.fix[:12] and "half" not in rec and set(json.load(open(path))) == rc.PIN_KEYS["harvested"])
    check("its half is rule 4's hash over repository, base, head and id",
          pin.half() == rc.half_of("\n".join(("o/r", w.base, w.head, rec["id"]))) == rc.defect_half("o/r", w.base, w.head, rec["id"]))
    # One agreeing case proves a half only when the coordinates matter: over sixteen, a hash of the id alone disagrees.
    ids = [f"p{i}" for i in range(16)]
    check("the half depends on repository, base and head, not on the id alone",
          all(rc.defect_half("o/r", w.base, w.head, i) == rc.half_of(f"o/r\n{w.base}\n{w.head}\n{i}") for i in ids)
          and any(rc.defect_half("o/r", w.base, w.head, i) != rc.half_of(i) for i in ids))
    try:
        rh.write_pin(defects, rec)
        again = False
    except rc.Refused:
        again = True
    check("a pinned defect is never overwritten", again)
    bad = json.load(open(path))
    bad["fix_exit"] = 1
    with open(path, "w") as f:
        json.dump(bad, f)
    try:
        rc.read_pins(defects)
        refused = False
    except rc.Refused:
        refused = True
    check("a pin whose test did not pass on the fix is refused by the reader", refused)
    with open(path, "w") as f:
        json.dump(rec, f)
    extra = dict(rec, half="held-out")
    with open(path, "w") as f:
        json.dump(extra, f)
    try:
        rc.read_pins(defects)
        refused = False
    except rc.Refused:
        refused = True
    check("a stored half is an unknown key: it cannot drift from its coordinates", refused)
    wrong = dict(rec, fix="e" * 40)                      # the id no longer names the fix it carries
    with open(path, "w") as f:
        json.dump(wrong, f)
    try:
        rc.read_pins(defects)
        refused = False
    except rc.Refused:
        refused = True
    check("a harvested pin whose id is not h- and the first twelve of its fix is refused", refused)
    with open(path, "w") as f:
        json.dump(rec, f)

    opdir = os.path.join(tmp, "op")
    write(opdir, "projects/registry.json", json.dumps({"projects": {"p": {"remotes": ["git@github.com:Mixed-Org/Mixed-Repo.git"]}}}))
    saved_op = os.environ.get("AGENT_FABRIC_OPERATOR")
    os.environ["AGENT_FABRIC_OPERATOR"] = opdir
    try:
        check("the registry's repositories are read lowercased, as --repo is", rh.managed_repos() == ["mixed-org/mixed-repo"],
              rh.managed_repos())
        os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(tmp, "no-such-operator")
        try:
            rh.managed_repos()
            msg = "no refusal"
        except rc.Refused as e:
            msg = str(e)
        check("an unreadable registry is a refusal that names the file and the reason",
              "registry.json" in msg and "No such file" in msg, msg)
    finally:
        if saved_op is None:
            os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        else:
            os.environ["AGENT_FABRIC_OPERATOR"] = saved_op
    real_api = rh.gh.api
    real_managed = rh.managed_repos
    rh.managed_repos = lambda: ["o/r"]
    rh.gh.api = lambda p, **kw: {"private": True}
    try:
        rh.require_public("o/r")
        refused = False
    except rc.Refused:
        refused = True
    check("a private repository is not pinned", refused)
    rh.gh.api = lambda p, **kw: {"private": False}
    rh.require_public("o/r")
    rh.gh.api = lambda p, **kw: {}
    try:
        rh.require_public("o/r")
        refused = False
    except rc.Refused:
        refused = True
    check("a visibility that cannot be read is not read as public", refused)
    rh.gh.api = real_api

    # --- replay: a clone with no object past head, and a brief that names no PR.
    out = os.path.join(tmp, "replay")
    request = rh.make_replay(w.dir, pin, out)
    clone = os.path.join(out, "clone")
    check("the replay clone holds head and not the fix", git(clone, "rev-parse", "HEAD") == w.head
          and subprocess.run(["git", "-C", clone, "cat-file", "-e", w.fix], env=GIT_ENV, capture_output=True).returncode != 0)
    check("the replay clone holds one branch, no remote and no commit past head",
          git(clone, "for-each-ref", "--format=%(refname)") == "refs/heads/main" and git(clone, "remote") == "")
    # A commit past head with no ref left to name it: only the scan of every commit object finds it.
    stray = os.path.join(tmp, "stray")
    shutil.copytree(clone, stray)
    git(stray, "fetch", "-q", "--no-tags", w.dir, w.passing)
    try:
        rh.verify_replay(stray, w.head, w.fix)
        refused = None
    except rc.Refused as e:
        refused = str(e)
    check("a replay clone holding an unreferenced commit past head is refused", refused is not None and "not an ancestor" in refused, refused)
    for label, setup, needle in (("an extra ref", ("tag", "extra", w.base), "refs"),
                                 ("a remote", ("remote", "add", "origin", w.dir), "remote")):
        extra = os.path.join(tmp, "extra-" + needle)
        shutil.copytree(clone, extra)
        git(extra, *setup)
        try:
            rh.verify_replay(extra, w.head, w.fix)
            refused = None
        except rc.Refused as e:
            refused = str(e)
        check(f"a replay clone with {label} (nothing past head) is refused", refused is not None and needle in refused, refused)
    full = os.path.join(tmp, "full")
    subprocess.run(["git", "clone", "-q", "--no-local", w.dir, full], env=GIT_ENV, check=True, capture_output=True)
    try:
        rh.verify_replay(full, w.head, w.fix)
        refused = None
    except rc.Refused as e:
        refused = str(e)
    check("a replay clone holding the fix commit is refused", refused is not None and "fix commit" in refused, refused)
    # Control: take the fix out of a clone that still holds later commits: the other check must refuse it too.
    later = os.path.join(tmp, "later")
    subprocess.run(["git", "clone", "-q", "--no-local", "--branch", "side", w.dir, later], env=GIT_ENV, check=True,
                   capture_output=True)
    try:
        rh.verify_replay(later, w.head, w.fix)
        refused = None
    except rc.Refused as e:
        refused = str(e)
    check("a replay clone holding a commit that is not head's ancestor is refused, the fix absent",
          refused is not None, refused)
    sharing = os.path.join(tmp, "sharing")
    os.makedirs(sharing)
    git(sharing, "init", "-q", "-b", "main")
    with open(os.path.join(sharing, ".git", "objects", "info", "alternates"), "w") as f:
        f.write(os.path.join(w.dir, ".git", "objects") + "\n")
    try:
        rh.verify_replay(sharing, w.head, w.fix)
        refused = None
    except rc.Refused as e:
        refused = str(e)
    check("a replay clone that borrows the source's objects is refused", refused is not None and "alternates" in refused, refused)
    here = os.getcwd()
    os.chdir(tmp)
    try:
        rel_out = rh.make_replay(os.path.relpath(w.dir, tmp), pin, os.path.join("rel-out"))
        relative_ok = git(os.path.join(os.path.dirname(rel_out), "clone"), "rev-parse", "HEAD") == w.head
    finally:
        os.chdir(here)
    check("a replay from a relative source path builds the same clone", relative_ok)
    broken = os.path.join(tmp, "broken")
    try:
        rh.make_replay(os.path.join(tmp, "no-such-source"), pin, broken)
    except rc.Refused:
        pass
    check("a failed replay leaves no directory behind", not os.path.exists(broken))
    try:
        rh.make_replay(w.dir, pin, out)
        refused = False
    except rc.Refused:
        refused = True
    check("a replay never goes into a directory that is not empty", refused)

    import review_brief
    text = open(request).read()
    os.environ[review_brief.SESSION_CLONE_ENV] = ""          # the clone is the session of the review to come
    brief = review_brief.render(review_brief.parse_request(text), dispatch_id="d", started_at="2026-01-01T00:00:00Z")
    needles = (w.fix, w.fix[:12], "Answers", "raised", "fixed-after", "F1", "harvest", "defect.json", "#")
    leaks = [n for n in needles if n in text or (n in brief and n not in ("#",))]
    check("the request and the brief name no fix, origin, label, or PR",
          not leaks and "pr:" not in text and "Earlier reviews of" not in brief, leaks)

    # --- report: the harvested stratum is its own, split by origin, never summed into planted recall.
    planted_ids = [d for d in (f"p{i}" for i in range(80)) if rc.defect_half("o/r", w.base, w.head, d) == "held-out"][:2]
    for d in planted_ids:
        os.makedirs(os.path.join(defects, d))
        with open(os.path.join(defects, d, "defect.json"), "w") as f:
            json.dump({"id": d, "kind": "planted", "repo": "o/r", "base": w.base, "head": w.head,
                       "patch": "p.diff", "test": "t.sh"}, f)
    # Synthetic fix shas, chosen so that each origin has a held-out harvested defect: the half is the id's hash.
    held_h, n = [], 1
    for origin in ("raised", "fixed-after"):
        while True:
            fix = f"{n:x}".ljust(40, "0")
            ident = "h-" + fix[:12]
            if rc.defect_half("o/r", w.base, w.head, ident) == "held-out":
                break
            n += 1
        rh.write_pin(defects, dict(rec, id=ident, fix=fix, origin=origin))
        held_h.append(ident)
        n += 1
    runs = os.path.join(tmp, "runs.jsonl")

    def write_runs(rows):
        with open(runs, "w") as f:
            for defect, outcomes in rows:
                for n, found in enumerate(outcomes, 1):
                    f.write(json.dumps({"kind": "seeded", "configuration": CONF, "defect": defect, "run": n, "found": found}) + "\n")

    def report(rows):
        write_runs(rows)
        pins_ = rc.read_pins(defects)
        runs_ = rc.read_runs(runs)
        return rc.build_report([], runs_, rc.Levels(), 10, pins_)["configurations"][0]

    planted_only = report([(planted_ids[0], (True, True, True)), (planted_ids[1], (False, False, False))])
    both = report([(planted_ids[0], (True, True, True)), (planted_ids[1], (False, False, False))]
                  + [(i, (False, False, False)) for i in held_h])
    check("planted recall is the same with harvested runs added: the strata are never summed",
          planted_only["seeded"] == both["seeded"] and planted_only["seeded"]["pass_at_1"]["k"] == 3
          and planted_only["seeded"]["pass_at_1"]["n"] == 6 and "harvested" not in planted_only, both)
    origins_seen = {rc.read_pins(defects)[i].origin for i in held_h}
    check("harvested defects appear apart, one section per origin",
          set(both.get("harvested", {})) == origins_seen and all(s["pass_at_1"]["k"] == 0 for s in both["harvested"].values()),
          both.get("harvested"))
    harvested_only = report([(i, (True, True, True)) for i in held_h])
    check("a report of harvested runs alone has no planted stratum", "seeded" not in harvested_only, harvested_only)
    text_out = rc.render({"labels": {"total": 0, "dev": 0, "held_out": 0, "unsure": 0}, "level_reviews_unreadable": 0,
                          "configurations": [dict(both, engine="e", model="m", effort="x", config="c")]})
    check("the rendered report names the stratum and says it is never pooled", "harvested, origin" in text_out
          and "never pooled" in text_out, text_out)
    try:
        report([("h-000000000000", (True, True, True))])
        refused = False
    except rc.Refused:
        refused = True
    check("a run of a harvested-looking defect nobody pinned is refused, not counted as planted", refused)
    check("a planted pin may not take the reserved prefix",
          _refuses(lambda: _planted_with_prefix(tmp, w)))

    # --- discovery from a PR and the whole run: planted gh, real git.
    src2 = os.path.join(tmp, "src2")
    os.makedirs(src2)
    git(src2, "init", "-q", "-b", "main")
    m0 = commit(src2, "base", lib_py=LIB0)
    git(src2, "checkout", "-q", "-b", "pr")
    round_head = commit(src2, "break f and g", lib_py=LIB_BUG.replace("return x + 1", "return x + 5"))
    answers = commit(src2, "answer F1\n\nAnswers: F1", lib_py=LIB_BUG.replace("x * 3", "x * 2").replace("return x + 1", "return x + 5"),
                     tests__test_f_py=TEST_F)
    git(src2, "checkout", "-q", "main")
    git(src2, "merge", "-q", "--no-ff", "-m", "Merge pull request #5", "pr")
    merged = git(src2, "rev-parse", "HEAD")
    later = commit(src2, "fix g after the merge", lib_py=LIB_FIX,
                   tests__test_g_py="import sys\nsys.path.insert(0, '.')\nimport lib\nsys.exit(0 if lib.g(1) == 2 else 1)\n")
    marker = f"<!-- agent-fabric-review v2 base={m0} head={round_head} card={'0'*40} config={'0'*64} -->\nx"
    views = {"state": "MERGED", "mergeCommit": {"oid": merged}, "headRefOid": answers,
             "reviews": [{"body": marker}, {"body": "no marker here"}],
             "commits": [{"oid": answers, "messageHeadline": "answer F1", "messageBody": "Answers: F1"},
                         {"oid": round_head, "messageHeadline": "break f and g", "messageBody": ""}]}
    real_view, real_api = rh.gh.pr_view, rh.gh.api
    rh.gh.pr_view = lambda n, fields, repo=None, timeout=0: views
    rh.gh.api = lambda path, **kw: {"private": False}
    try:
        got, unmatched = rh.scan("o/r", src2, 5, "main")
        check("scan: the Answers: commit is raised at the round's head, the later commit fixed-after at the merged head",
              [(c.origin, c.base, c.head, c.fix) for c in got] ==
              [("raised", m0, round_head, answers), ("fixed-after", m0, answers, later)], got)
        check("scan counts no Answers: commit as unmatched when its round is found", unmatched == 0)
        views["reviews"] = [{"body": "no marker here"}]
        _, unmatched = rh.scan("o/r", src2, 5, "main")
        check("an Answers: commit with no review round is counted, not silently skipped", unmatched == 1, unmatched)
        views["reviews"] = [{"body": marker}, {"body": "no marker here"}]
        views["state"] = "OPEN"
        try:
            rh.scan("o/r", src2, 5, "main")
            refused = False
        except rc.Refused:
            refused = True
        check("scan refuses a PR that is not merged", refused)
        views["state"] = "MERGED"
        pins2 = os.path.join(tmp, "defects2")
        buf = io.StringIO()
        code = rh.main(["run", "--repo", "o/r", "--clone", src2, "--pr", "5", "--tip", "main", "--test-cmd",
                        json.dumps(TEST_CMD), "--defects", pins2], out=buf)
        result = json.loads(buf.getvalue())
        check("run pins every candidate that proves and counts what it drops",
              code == 0 and result["pinned"] == ["h-" + answers[:12], "h-" + later[:12]] and result["dropped"] == {},
              (code, result))
        pinned = rc.read_pins(pins2)
        check("the pins carry their origin and read back", {p.origin for p in pinned.values()} == {"raised", "fixed-after"})
        buf = io.StringIO()
        code = rh.main(["run", "--repo", "o/r", "--clone", src2, "--pr", "5", "--tip", "main", "--test-cmd",
                        json.dumps(TEST_CMD), "--defects", pins2], out=buf)
        again = json.loads(buf.getvalue())
        check("a repeated run meets its own pins: none written, each named as already pinned",
              code == 0 and again["pinned"] == [] and sorted(again["already-pinned"]) == sorted(result["pinned"]), again)
        stored = os.path.join(pins2, "h-" + later[:12], "defect.json")
        with open(stored) as f:
            rec_later = json.load(f)
        with open(stored, "w") as f:
            json.dump(dict(rec_later, head_exit=2), f)
        buf = io.StringIO()
        with contextlib.redirect_stderr(io.StringIO()):
            code = rh.main(["run", "--repo", "o/r", "--clone", src2, "--pr", "5", "--tip", "main", "--test-cmd",
                            json.dumps(TEST_CMD), "--defects", pins2], out=buf)
        check("a pin that differs from this proof is refused, never overwritten, and the run names what it did first",
              code == 1 and json.loads(buf.getvalue())["already-pinned"] == ["h-" + answers[:12]], (code, buf.getvalue()))
        with open(stored, "w") as f:
            json.dump(rec_later, f)
        # F12: a public repository the registry does not name is not pinned.
        rh.managed_repos = lambda: ["other/repo"]
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = rh.main(["run", "--repo", "o/r", "--clone", src2, "--pr", "5", "--tip", "main", "--test-cmd",
                            json.dumps(TEST_CMD), "--defects", os.path.join(tmp, "defects5")], out=io.StringIO())
        check("a repository the registry does not name is not pinned", code == 1 and "not a managed repository" in err.getvalue()
              and not os.path.exists(os.path.join(tmp, "defects5")), err.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = rh.main(["pin", "--repo", "o/r", "--clone", src2, "--base", m0, "--head", answers, "--fix", later,
                            "--origin", "fixed-after", "--test-cmd", json.dumps(TEST_CMD),
                            "--defects", os.path.join(tmp, "defects6")], out=io.StringIO())
        check("pin refuses a repository the registry does not name and writes nothing",
              code == 1 and "not a managed repository" in err.getvalue() and not os.path.exists(os.path.join(tmp, "defects6")),
              err.getvalue())
        rh.managed_repos = lambda: ["o/r"]
        views["reviews"] = [{"body": "no marker here"}]
        buf = io.StringIO()
        code = rh.main(["run", "--repo", "o/r", "--clone", src2, "--pr", "5", "--tip", "main", "--test-cmd",
                        json.dumps(TEST_CMD), "--defects", os.path.join(tmp, "defects4")], out=buf)
        check("run counts an Answers: commit with no review round as a drop", code == 0
              and json.loads(buf.getvalue())["dropped"].get("no-review-round") == 1, buf.getvalue())
        views["reviews"] = [{"body": marker}]
        rh.gh.api = lambda path, **kw: {"private": True}
        with contextlib.redirect_stderr(io.StringIO()):
            code = rh.main(["run", "--repo", "o/r", "--clone", src2, "--pr", "5", "--tip", "main", "--test-cmd",
                            json.dumps(TEST_CMD), "--defects", os.path.join(tmp, "defects3")], out=io.StringIO())
        check("run on a private repository pins nothing", code == 1 and not os.path.exists(os.path.join(tmp, "defects3")))
    finally:
        rh.gh.pr_view, rh.gh.api, rh.managed_repos = real_view, real_api, real_managed


    # --- F1: a changed file git would diff as binary, or the clone's attributes mark -diff, is still blamed.
    src3 = os.path.join(tmp, "src3")
    os.makedirs(src3)
    git(src3, "init", "-q", "-b", "main")
    b3 = commit(src3, "base", lib_py=LIB0, cfg_json='{"a": 1}\n')
    write(src3, ".gitattributes", "cfg.json -diff\n")
    with open(os.path.join(src3, "data.bin"), "wb") as f:
        f.write(b"\0\1\2\n\0\3\n")
    b3 = commit(src3, "base files")
    h3 = commit(src3, "break", lib_py=LIB_BUG)
    ok3 = commit(src3, "fix lib", lib_py=LIB_FIX, tests__test_f_py=TEST_F)
    git(src3, "checkout", "-q", "-b", "hidden", h3)
    with open(os.path.join(src3, "data.bin"), "wb") as f:
        f.write(b"\0\x09\2\n\0\3\n")
    hid_bin = commit(src3, "fix lib and rewrite a binary", lib_py=LIB_FIX, tests__test_f_py=TEST_F)
    git(src3, "checkout", "-q", "-b", "hidden2", h3)
    hid_cfg = commit(src3, "fix lib and rewrite a -diff file", lib_py=LIB_FIX, cfg_json='{"a": 2}\n', tests__test_f_py=TEST_F)
    def reason3(fix):
        try:
            rh.prove(src3, rh.Candidate("o/r", b3, h3, fix, "fixed-after"), TEST_CMD, 30)
        except rh.Dropped as e:
            return e.reason
        return None
    check("a fix touching only blamed text lines proves (control for the next two)", reason3(ok3) is None)
    check("a fix that rewrites a binary file last changed before base is refused", reason3(hid_bin) == "line-outside-range", reason3(hid_bin))
    check("a fix that rewrites a -diff file last changed before base is refused", reason3(hid_cfg) == "line-outside-range", reason3(hid_cfg))

    cfgd = os.path.join(tmp, "cfgd")
    shutil.copytree(src3, cfgd)
    ignore = os.path.join(tmp, "ignore-revs")
    with open(ignore, "w") as f:
        f.write(h3 + "\n")
    git(cfgd, "config", "blame.ignoreRevsFile", ignore)
    check("the clone's own blame.ignoreRevsFile does not change what blame attributes",
          rh.prove(cfgd, rh.Candidate("o/r", b3, h3, ok3, "fixed-after"), TEST_CMD, 30).blamed == {h3: 3})

    txt = os.path.join(tmp, "textconv")
    shutil.copytree(src3, txt)
    write(txt, ".git/info/attributes", "lib.py diff=drop1\n")
    git(txt, "config", "diff.drop1.textconv", "sed 1d")
    check("the clone's own textconv filter does not change what blame attributes",
          rh.prove(txt, rh.Candidate("o/r", b3, h3, ok3, "fixed-after"), TEST_CMD, 30).blamed == {h3: 3})

    # patience and myers attribute a repeated line differently: a clone's own setting must not move the blame.
    algo = os.path.join(tmp, "algo")
    os.makedirs(algo)
    git(algo, "init", "-q", "-b", "main")
    # Found by search: a pair of versions of one file whose lines myers and patience attribute differently.
    a0 = commit(algo, "base", f_py="b\n;\nb\nb\n;\nc\nb\n}\na\n{\n{\n")
    a1 = commit(algo, "head", f_py="b\n}\na\n;\nb\n;\na\n")
    seen = {}
    for name in ("myers", "patience"):
        git(algo, "config", "diff.algorithm", name)
        seen[name] = rh.blame_commits(algo, a1, "f.py", 1, 7)
    def raw_blame(name):
        out = git(algo, "-c", f"diff.algorithm={name}", "blame", "--porcelain", "HEAD", "--", "f.py")
        return [x.split()[0] for x in out.split("\n") if len(x) > 41 and x[40] == " " and x[:40].isalnum()]
    # Older gits blame with myers whatever diff.algorithm says: there the check has nothing to guard, and said so.
    if raw_blame("myers") == raw_blame("patience"):
        print("  skip the blame-algorithm checks: this git's blame does not read diff.algorithm")
    else:
        check("a clone's diff.algorithm does not change what blame attributes", seen["myers"] == seen["patience"], seen)
    ranges = {}
    for name in ("myers", "patience"):
        git(algo, "config", "diff.algorithm", name)
        ranges[name] = rh.old_ranges(algo, a0, a1, "f.py")
    raw_diffs = {n: git(algo, "-c", f"diff.algorithm={n}", "diff", "-U0", a0, a1) for n in ("myers", "patience")}
    check("a clone's diff.algorithm does not change which old lines a fix rewrites",
          ranges["myers"] == ranges["patience"] and raw_diffs["myers"] != raw_diffs["patience"], (ranges, raw_diffs))

    try:
        rh.blame_commits(w.dir, w.head, "lib.py", 500, 3)
        said = ""
    except rc.Refused as e:
        said = str(e)
    check("a failing pinned blame is refused under its own name, not as git -c", said.startswith("git blame failed"), said)
    bound0 = rh.GIT_TIMEOUT_S
    rh.GIT_TIMEOUT_S = 0.0001
    try:
        rh.blame_commits(w.dir, w.head, "lib.py", 1, 1)
        said = ""
    except rc.Refused as e:
        said = str(e)
    finally:
        rh.GIT_TIMEOUT_S = bound0
    check("a timed-out pinned blame names blame", said.startswith("git blame did not finish"), said)

    # --- F2: a pin's recorded proof is read strictly.
    for label, change in (("a boolean fix exit", {"fix_exit": False}), ("a string head exit", {"head_exit": "no"}),
                          ("no test files", {"test_files": []}), ("no test command", {"test_cmd": []}),
                          ("a test command without {test_files}", {"test_cmd": ["python3", "x.py"]}),
                          ("a non-sha blamed key", {"blamed": {"nota-sha": 3}}), ("a negative blamed count", {"blamed": {w.head: -3}})):
        bad_dir = os.path.join(tmp, "badpin")
        shutil.rmtree(bad_dir, ignore_errors=True)
        os.makedirs(os.path.join(bad_dir, rec["id"]))
        with open(os.path.join(bad_dir, rec["id"], "defect.json"), "w") as f:
            json.dump(dict(rec, **change), f)
        check(f"a pin with {label} is refused", _refuses(lambda: rc.read_pins(bad_dir)))

    # --- F3: a planted pin cannot be replayed, and a bound that runs out is a refusal.
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err):
        code = rh.main(["replay", planted_ids[0], "--clone", w.dir, "--out", os.path.join(tmp, "pl-out"), "--defects", defects], out=buf)
    check("replay of a planted pin is a one-line refusal", code == 1 and err.getvalue().count("\n") == 1 and "Traceback" not in err.getvalue(), err.getvalue())
    real_bound = rh.GIT_TIMEOUT_S
    rh.GIT_TIMEOUT_S = 0.0001
    try:
        rh.is_ancestor(w.dir, w.base, w.head)
        timed = False
    except rc.Refused:
        timed = True
    finally:
        rh.GIT_TIMEOUT_S = real_bound
    check("a git call that outlives its bound is a refusal, not a TimeoutExpired", timed)
    leak = os.path.join(tmp, "h-" + w.fix[:12])
    check("a replay directory named after the pin is refused: its path reaches the brief", _refuses(lambda: rh.make_replay(w.dir, pin, leak)))

    # --- F4: the shipped pins read, and re-prove from the repository's own history when it holds them.
    shipped = rc.read_pins(rc.DEFECTS)
    check("every pin shipped under tests/review-calibration/defects reads", all(p_.id.startswith("h-") or p_.kind == "planted" for p_ in shipped.values()))
    for ident, p_ in sorted(shipped.items()):
        if p_.kind != "harvested":
            continue
        have = all(subprocess.run(["git", "-C", ROOT, "cat-file", "-e", x], env=GIT_ENV, capture_output=True).returncode == 0
                   for x in (p_.base, p_.head, p_.fix))
        if not have:
            print(f"  skip {ident}: this checkout holds none of its commits")
            continue
        stored = json.load(open(os.path.join(rc.DEFECTS, ident, "defect.json")))
        again = rh.prove(ROOT, rh.Candidate(p_.repo, p_.base, p_.head, p_.fix, p_.origin), stored["test_cmd"], 300)
        check(f"the shipped pin {ident} proves again", again.test_files == tuple(stored["test_files"])
              and dict(again.blamed) == stored["blamed"] and (again.head_exit != 0) and again.fix_exit == 0, again)

    # --- the command line and the real entry point.
    with tempfile.TemporaryDirectory(prefix="rh-cli-") as t2:
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err):
            code = rh.main(["prove", "--repo", "o/r", "--clone", w.dir, "--base", w.base, "--head", w.head,
                            "--fix", w.fix, "--origin", "raised", "--test-cmd", json.dumps(TEST_CMD)], out=buf)
        check("prove prints the proof as JSON", code == 0 and json.loads(buf.getvalue())["fix"] == w.fix, err.getvalue())
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err):
            code = rh.main(["prove", "--repo", "o/r", "--clone", w.dir, "--base", w.base, "--head", w.head,
                            "--fix", w.passing, "--origin", "raised", "--test-cmd", json.dumps(TEST_CMD)], out=buf)
        check("a dropped candidate is one line on stderr, exit 1, no traceback",
              code == 1 and err.getvalue().count("\n") == 1 and "test-passes-on-head" in err.getvalue() and "Traceback" not in err.getvalue(),
              err.getvalue())
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.suppress(SystemExit):
            code = rh.main(["prove", "--repo", "o/r", "--clone", w.dir, "--base", w.base, "--head", w.head, "--fix", w.fix,
                            "--origin", "raised", "--test-cmd", '["python3","x.py"]'])
        check("a test command without {test_files} is a usage error", "test_files" in err.getvalue(), err.getvalue())
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": t2, "LC_ALL": "C.UTF-8"}
        done = subprocess.run([sys.executable, "-I", SHIM, "prove", "--repo", "o/r", "--clone", w.dir, "--base", w.base,
                               "--head", w.head, "--fix", w.fix, "--origin", "fixed-after", "--test-cmd", json.dumps(TEST_CMD)],
                              env=env, capture_output=True, text=True, timeout=120, check=False)
        check("the installed shim runs the same proof", done.returncode == 0 and json.loads(done.stdout)["origin"] == "fixed-after",
              done.stderr[-300:])
        done = subprocess.run([sys.executable, "-I", SHIM, "replay", rec["id"], "--clone", w.dir, "--out", os.path.join(t2, "o"),
                               "--defects", defects], env=env, capture_output=True, text=True, timeout=120, check=False)
        check("the shim builds a replay from a pin", done.returncode == 0 and os.path.isdir(os.path.join(t2, "o", "clone")), done.stderr[-300:])

    holder.cleanup()
    print("\nall passed" if not fails else f"\n{fails} FAILED")
    return 1 if fails else 0


def _refuses(call) -> bool:
    try:
        call()
    except rc.Refused:
        return True
    return False


def _planted_with_prefix(tmp: str, w: World) -> None:
    d = os.path.join(tmp, "defects-prefix", "h-planted")
    os.makedirs(d)
    with open(os.path.join(d, "defect.json"), "w") as f:
        json.dump({"id": "h-planted", "kind": "planted", "repo": "o/r", "base": w.base, "head": w.head,
                   "patch": "p", "test": "t"}, f)
    rc.read_pins(os.path.dirname(d))


if __name__ == "__main__":
    sys.exit(main())
