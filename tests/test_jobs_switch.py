#!/usr/bin/env python3
"""fabric-jobs switch and the paused state (agent-fabric ADR-037 rules 2 and 10, amended 2026-10-14): the old job is settled
with its evidence, the next starts fresh, its branch is chosen before any work. Run in process (jobs.main) so the pull-request
reading of the arming count, which a fake gh cannot answer, is replaced at its one seam; gh, git and the journal are real
(a fake gh on PATH, bare origins, a journal seeded through episodic.py). Every refusal has its positive control: the same
job, fixed, switches."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import sqlite3
import shutil
import subprocess
import sys
import tempfile
import time
from unittest import mock
import jobs_world  # noqa: E402 — tests/, the script's own directory
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree, write_registry  # noqa: E402 — tests/, the script's own directory
scrub_process_env()
own_instance_tree()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RID = "01a12bae-9f03-7d83-8795-bcac9d940240"
RID2 = "01a12bae-9f03-7d83-8795-bcac9d940241"
GH = """#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
doc = json.load(open(os.path.join(os.environ["FAKE_DIR"], "gh.json")))
if a[:2] == ["pr", "view"] and "--repo" in a:
    key = a[a.index("--repo") + 1] + "#" + a[2]
    if key in doc["states"] and a[a.index("--json") + 1] == "headRefOid" and key in doc.get("head_fails", []):
        sys.stderr.write("GraphQL: head unavailable (HTTP 502)\\n")
        sys.exit(1)
    if key in doc["states"]:
        print(json.dumps({"state": doc["states"][key], **doc["heads"].get(key, {})}))
        sys.exit(0)
    sys.stderr.write("GraphQL: Could not resolve to a PullRequest (HTTP 404)\\n")
    sys.exit(1)
if a[:2] == ["pr", "list"]:
    if "merged" in a:
        search = a[a.index("--search") + 1] if "--search" in a else ""
        print(json.dumps([{"number": 9}] if any(search == "head:" + h for h in doc["merged_heads"]) else []))
    else:
        print(json.dumps(doc["open_prs"]))
    sys.exit(0)
sys.stderr.write("fake gh: unsupported: " + " ".join(a) + "\\n")
sys.exit(2)
"""


def load_jobs():
    spec = importlib.util.spec_from_file_location("jobs_under_test", os.path.join(ROOT, "tools", "fabric", "jobs.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:700]}"))
        fails += not good

    with tempfile.TemporaryDirectory(prefix="jobs-switch-") as tmp:
        fake = os.path.join(tmp, "fake")
        os.makedirs(os.path.join(fake, "bin"))
        with open(os.path.join(fake, "bin", "gh"), "w", encoding="utf-8") as fh:
            fh.write(GH)
        os.chmod(os.path.join(fake, "bin", "gh"), 0o755)
        home = os.path.join(tmp, "home")
        os.makedirs(home)
        origins = os.path.join(tmp, "origins")
        login = subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()
        os.environ.update(jobs_world.identity_env(), HOME=home, AGENT_FABRIC_ROOT=ROOT, FAKE_DIR=fake, GH_REPO=jobs_world.GH_REPO,
                          PATH=os.path.join(fake, "bin") + os.pathsep + os.environ.get("PATH", ""), CLAUDE_CODE_SESSION_ID="sess-A",
                          CLAUDE_BRIDGE_URL="http://127.0.0.1:9", CLAUDE_BRIDGE_AUTH_TOKEN="tok",
                          AGENT_FABRIC_HOSTS_REGISTRY=os.path.join(tmp, "none.json"))
        store = os.path.join(tmp, "store")
        os.makedirs(store)
        with open(os.path.join(store, ".agent-id"), "w") as fh:
            fh.write("01a0f782-7e06-7dee-811f-0a860ed93bf3\n")
        os.environ["AGENT_FABRIC_SECRET_STORE"] = store
        jobs = load_jobs()
        # Every switch runs `fabric-branches --sweep --worktrees` as a command of its own (~0.85 s, 187 times in this suite, of
        # the ~160 s it ran in). Only the cases that ask what the sweep removed or said need the real one; the rest get a
        # command that starts and exits 0, so the switch still runs a sweep and reads its (empty) report.
        quiet_sweep = os.path.join(tmp, "quiet-branches.py")
        with open(quiet_sweep, "w", encoding="utf-8") as fh:
            fh.write("")
        leave_sweep = sys.modules["fabric_jobs"].leave_sweep
        real_sweep = leave_sweep.BRANCHES
        leave_sweep.BRANCHES = quiet_sweep

        # The journal writers run as episodic.main in this process: the same verbs on the same stdin and environment, without
        # the interpreter start each of the ~55 calls paid. The file's own command-line entry is episodic's suite's.
        spec = importlib.util.spec_from_file_location("episodic_under_test", os.path.join(ROOT, "tools", "fabric", "episodic.py"))
        episodic = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(episodic)

        def episodic_cli(argv: list[str], stdin: str = "") -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch.object(sys, "stdin", io.StringIO(stdin)):
                rc = episodic.main(argv)
            return rc, out.getvalue(), err.getvalue()

        def next_second() -> None:
            """Wait until the clock's whole second has changed: every stamp the cases compare is whole seconds, so a fixed 1.1 s wait
            is the worst case of this (0.52 s on average)."""
            time.sleep(1.0 - time.time() % 1.0 + 0.02)

        host = jobs.identity.current_host()
        me = f"{host}/{login}"
        mine = f"{host}/{login}/feat/earlier"      # a branch of this login with an open pull request, where a case has one
        n_worlds = 0

        def gh_says(states=None, open_prs=None, merged_heads=None, heads=None, head_fails=None) -> None:
            with open(os.path.join(fake, "gh.json"), "w", encoding="utf-8") as fh:
                json.dump({"states": states or {}, "open_prs": open_prs or [], "merged_heads": merged_heads or [], "heads": heads or {}, "head_fails": head_fails or []}, fh)

        class World:
            """A fresh state directory and a fresh checkout with its origin."""

            def __init__(self, under: str | None = None) -> None:
                nonlocal n_worlds
                n_worlds += 1
                self.n = n_worlds
                self.state = os.path.join(tmp, f"state{self.n}")
                os.environ["AGENT_FABRIC_STATE_DIR"] = self.state
                self.repo = jobs_world.seeded(os.path.join(under or tmp, f"wc{self.n}"), origins)
                self.memory_of = self.repo      # the launch directory whose memory each switch refreshes
                self.memory()
                gh_says()

            def memory(self) -> None:
                jobs_world.touch_memory(home, self.memory_of)

            def sw(self, *argv: str, cwd: str | None = None) -> tuple[int, str, str]:
                """The command in process. This suite is about what `switch` asks of the job it leaves (rule 10 step 1), and most of its
                cases need a job in a state its row would not have let it into: done on no evidence, delivered on a reference that names
                nothing, blocked on words. The verbs that enter those states ask their rows' needs since rule 14's owner (work/); here
                they are run with the needs not asked, as another writer of the list could leave the job, and `strict` is the command as
                it is (tests/test_work_lifecycle.py pins each verb's needs)."""
                if argv[:1] and argv[0] in ("done", "deliver", "block", "pause"):
                    needs = sys.modules["fabric_jobs"].needs
                    with mock.patch.dict(needs.NEEDS, {name: (lambda job, fields, who: ["not asked: a setup"]) for name in needs.NEEDS}):
                        return self.strict(*argv, cwd=cwd)
                return self.strict(*argv, cwd=cwd)

            def strict(self, *argv: str, cwd: str | None = None) -> tuple[int, str, str]:
                os.chdir(cwd or self.repo)
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    try:
                        rc = jobs.main(list(argv))
                    except SystemExit as e:
                        rc = e.code if isinstance(e.code, int) else 1
                return rc, out.getvalue(), err.getvalue()

            def add(self, title: str, *extra: str) -> str:
                rc, out, err = self.sw("add", title, "--working-copy", self.repo, *extra)
                assert rc == 0, err
                return out.split()[1]

            def working(self, title: str, *extra: str) -> str:
                job = self.add(title, *extra)
                assert self.sw("start", job)[0] == 0
                return job

            def started(self, job_id: str) -> str:
                return [e["at"] for e in self.job(job_id)["log"] if e.get("state") == "active"][-1]

            def job(self, job_id: str) -> dict:
                return next(j for j in json.load(open(os.path.join(self.state, "agents", login, "jobs.json")))["jobs"] if j["id"] == job_id)

            def switch(self, *argv: str, cwd: str | None = None) -> tuple[int, str, str]:
                self.memory()
                time.sleep(0.01)
                return self.sw("switch", *argv, cwd=cwd)

            def journal(self, *messages: tuple[str, str], ts: str | None = None) -> None:
                for direction, text in messages:
                    verb = ["gzcoord-in"] if direction == "in" else ["gzcoord-out-pending"]
                    rc, _, err = episodic_cli(verb, json.dumps({"content": text, "seq": 1, **({"ts": ts} if ts else {})}) + "\n" if direction == "in" else text)
                    assert rc == 0, err
                    if direction in ("out", "out-failed"):
                        mid = re.search(r"^MESSAGE-ID: (\S+)$", text, re.M).group(1)
                        rc, _, err = episodic_cli(["gzcoord-out-final", mid, "--state", "failed" if direction == "out-failed" else "accepted"], "")
                        assert rc == 0, err

        def request(mid: str, expect: str = "yes") -> str:
            return (f"[GZCOORD/1] REQUEST\nFROM: peer/sender\nROLE: x\nPROJECT: p\nTO: {me}\nREPLY-EXPECTED: {expect}\n"
                    f"MESSAGE-ID: {mid}\nSUBJECT: please do\n\nREQUEST:\nx\n")

        def answer(mid: str, to: str) -> str:
            return (f"[GZCOORD/1] REPLY\nFROM: {me}\nROLE: x\nPROJECT: p\nTO: peer/sender\nIN-REPLY-TO: {to}\n"
                    f"MESSAGE-ID: {mid}\nSUBJECT: re\n\nREPLY:\nok\n")

        def settles(w: World, old: str, label: str, why: str | None = None) -> None:
            """`old` refuses to be left for `why`'s reason (or, with none, is left)."""
            w.add("the next job")
            rc, out, err = w.switch()
            if why is None:
                check(label, rc == 0 and "fabric-fresh --job" in out, out + err)
            else:
                check(label, rc == 1 and "cannot leave" in err and why in err and w.job(old)["state"] != "active"
                      and w.job("j2")["state"] == "queued", err)

        print("paused: pause, the evidence it needs, its place in the queue")
        w = World()
        j1 = w.working("the paused work")
        rc, out, err = w.sw("pause", j1, "  waiting for\nthe owner's ordering ")
        check("pause on a checkout on the default branch records no branch", rc == 0 and w.job(j1)["state"] == "paused"
              and "branch" not in w.job(j1) and w.job(j1)["reason"] == "waiting for the owner's ordering", err + repr(w.job(j1)))
        rc, out, err = w.sw("pause", j1, "again")
        check("only the active job is paused", rc == 1 and "pause takes a job that is active" in err, err)
        j2 = w.add("next in line", "--priority", "high")
        rc, out, err = w.switch()
        check("a paused job with no branch is not settled: the refusal names how to pause it", rc == 1 and "names the branch holding its work" in err
              and "pause" in err, err)
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", "side/work"], check=True, env=git_env())
        w.sw("start", j1)
        check("a paused job is started again by name", w.job(j1)["state"] == "active" and "reason" not in w.job(j1), repr(w.job(j1)))
        rc, out, err = w.sw("pause", j1, "set aside for the urgent one")
        check("pause on a feature branch records the branch and its checkout", rc == 0 and w.job(j1)["branch"] == "side/work"
              and w.job(j1)["worktree"] == w.repo, repr(w.job(j1)))
        # A branch with no commit of its own is on the default branch already, and settled (j178); this one carries work.
        subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "work"], check=True, env=git_env())
        rc, out, err = w.switch()
        check("a branch that is not on origin is refused", rc == 1 and "branch side/work is not on origin" in err, err)
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", "side/work"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "more"], check=True, env=git_env())
        rc, out, err = w.switch()
        check("commits origin lacks are refused", rc == 1 and "has commits origin does not" in err, err)
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", "side/work"], check=True, env=git_env())
        rc, out, err = w.switch()
        check("pushed: the paused job is left, and says so in both logs", rc == 0 and "paused: branch side/work pushed" in out
              and w.job(j1)["log"][-1]["note"].startswith(f"switch to {j2}: paused: branch side/work pushed")
              and w.job(j2)["log"][-1]["note"].startswith(f"switch from {j1} (paused: branch side/work pushed"), out + err)

        # #402 F1: the local branch is read before origin's tracking ref. Once the pushed tip is folded into main, the tracking ref
        # is on the default branch; a commit made after it and never pushed is on neither, and reading the ref first would
        # settle the job and lose that commit.
        w = World()
        git_ = lambda *a: subprocess.run(["git", "-C", w.repo, *a], check=True, env=git_env())
        git_("checkout", "-q", "-b", "side/work")
        git_("commit", "-q", "--allow-empty", "-m", "work")
        git_("push", "-q", "origin", "side/work")
        j1 = w.working("work set aside, folded, then one more local commit")
        w.sw("pause", j1, "urgent one first")
        git_("checkout", "-q", "main")
        git_("merge", "-q", "--no-ff", "-m", "folded", "side/work")
        git_("push", "-q", "origin", "main")
        git_("checkout", "-q", "side/work")
        git_("commit", "-q", "--allow-empty", "-m", "after the fold, never pushed")
        w.add("the next job", "--priority", "high")
        rc, out, err = w.switch()
        check("a folded branch with an unpushed local commit is not settled by origin's tracking ref",
              rc == 1 and "has commits origin does not" in err, out + err)

        print("paused: offered before queued jobs of the same priority, never ahead of a higher one")
        w = World()
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", "side/work"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "work"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", "side/work"], check=True, env=git_env())
        queued_first = w.add("queued, older than the paused job")
        old = w.working("work set aside")
        w.sw("pause", old, "urgent one first")
        high = w.add("a high one", "--priority", "high")
        os.chdir(tmp)
        rc, out, err = w.switch(cwd=w.repo)
        check("a high queued job still goes before a paused normal one", rc == 0 and out.startswith(high), out + err)
        w.sw("deliver", high, f"{jobs_world.GH_REPO}#2")
        gh_says({f"{jobs_world.GH_REPO}#2": "OPEN"})
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
        rc, out, err = w.switch()
        check("at equal priority the paused job goes before the older queued one, and the resume is said",
              rc == 0 and out.startswith(old) and "resumes paused work: urgent one first" in out and w.job(queued_first)["state"] == "queued",
              out + err)
        check("it keeps its own branch", w.job(old)["branch"] == "side/work" and "side/work (the job's own branch" in out, out)

        print("settling the old job: a reflection job is done on the fabric-reflect cursor (ADR-058)")
        agent_id = "01a0f782-7e06-7dee-811f-0a860ed93bf3"

        def cursor(w: World, done_at: str | None, owner: str = agent_id) -> None:
            body = {"agent_id": owner, "row": 7, "episode": "e", **({"done_at": done_at} if done_at else {})}
            with open(os.path.join(w.state, "agents", login, "reflect-cursor.json"), "w", encoding="utf-8") as fh:
                json.dump(body, fh)

        later, earlier = "2999-01-01T00:00:00Z", "2000-01-01T00:00:00Z"
        for label, put, why in (("a cursor closed after the job started", lambda w: cursor(w, later), None),
                                ("no cursor", lambda w: None, "no fabric-reflect pass has been closed"),
                                ("a cursor older than the job", lambda w: cursor(w, earlier), "predates"),
                                ("a cursor of another agent", lambda w: cursor(w, later, "01a0f782-0000-7dee-811f-0a860ed93bf3"), "remove it to read this journal"),
                                ("a cursor closed in the second the job started", lambda w: cursor(w, w.started(j1)), "predates"),
                                ("a cursor with no done_at", lambda w: cursor(w, None), "no readable done_at")):
            w = World()
            j1 = w.working("weekly reflection pass", "--topic", "reflection")
            w.sw("done", j1)
            put(w)
            w.add("the next job")
            rc, out, err = w.switch()
            if why is None:
                check(f"reflection: {label} settles done and names the row",
                      rc == 0 and "fabric-reflect cursor at row 7, " + later in out, out + err)
            else:
                check(f"reflection: {label} is refused", rc == 1 and why in err and w.job(j1)["state"] != "active", err)
        w = World()
        j1 = w.working("weekly reflection pass", "--topic", "reflection")
        w.sw("done", j1)
        with open(os.path.join(w.state, "agents", login, "reflect-cursor.json"), "w", encoding="utf-8") as fh:
            fh.write("{not json")
        w.add("the next job")
        rc, out, err = w.switch()
        check("reflection: an unreadable cursor is refused, not passed", rc == 1 and "cursor could not be read" in err and "is unreadable" in err, out + err)
        w = World()
        j1 = w.working("weekly reflection pass", "--topic", "other")
        w.sw("done", j1)
        cursor(w, later)
        settles(w, j1, "a job of another topic gets no evidence from a fresh cursor", "done needs evidence")
        w = World()
        j1 = w.working("weekly reflection pass, titled so", "--topic", "reflection")
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2")
        w.sw("done", j1)
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"})
        cursor(w, later)
        w.add("the next job")
        rc, out, err = w.switch()
        check("reflection: another evidence form counts beside the cursor", rc == 0 and "#2 merged" in out and "fabric-reflect cursor" in out, out + err)

        print("settling the old job: done")
        w = World()
        j1 = w.working("done without evidence")
        w.sw("done", j1)
        settles(w, j1, "done with no artifact is refused, naming the forms", "done needs evidence it landed")
        w = World()
        j1 = w.working("done on a reference that names nothing")
        w.sw("deliver", j1, "not-a-reference")
        w.sw("done", j1)
        settles(w, j1, "an artifact that names nothing checkable is not evidence", "done needs evidence")
        w = World()
        j1 = w.working("done on an open pull request")
        gh_says({f"{jobs_world.GH_REPO}#2": "OPEN"})
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2")
        w.sw("done", j1)
        settles(w, j1, "a still-open pull request means delivered, not done", "still open")
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"})
        rc, out, err = w.switch()
        check("merged: done is settled (the positive control)", rc == 0 and "done: " + jobs_world.GH_REPO + "#2 merged" in out, out + err)

        print("settling the old job: done with a reason and no artifact")
        w = World()
        j1 = w.working("disk cleanup")
        rc, out, err = w.sw("done", j1, "--no-artifact", "   ")
        check("an empty reason is refused and the job stays active", rc == 1 and "--no-artifact needs a reason" in err
              and w.job(j1)["state"] == "active", out + err)
        rc, out, err = w.sw("done", j1, "--no-artifact", "removed  old\nbuild caches")
        check("done --no-artifact closes the job, recording the reason squeezed", rc == 0 and w.job(j1)["state"] == "done"
              and w.job(j1).get("no_artifact") == "removed old build caches", out + err)
        check("list --all and show carry the reason", "no artifact: removed old build caches" in w.sw("list", "--all")[1]
              and "removed old build caches" in w.sw("show", j1)[1])
        settles(w, j1, "a done job with a reason and no evidence is settled")
        w = World()
        j1 = w.working("done after the fact")
        w.sw("done", j1)
        settles(w, j1, "without the reason the same job still refuses, naming --no-artifact", "--no-artifact")
        w = World()
        j1 = w.working("done, reason added later")
        w.sw("done", j1)
        rc, out, err = w.sw("done", j1, "--no-artifact", "tidied the scratch disk")
        check("a job already done gains the reason and stays done", rc == 0 and w.job(j1)["state"] == "done"
              and w.job(j1).get("no_artifact") == "tidied the scratch disk", out + err)
        rc, out, err = w.sw("done", j1)
        check("done again without a reason is still refused (closed job)", rc == 1 and "closed job is not reopened" in err, out + err)
        settles(w, j1, "the reason added after done settles it")
        w = World()
        j1 = w.working("a dropped job takes no reason")
        w.sw("drop", j1, "not needed")
        rc, out, err = w.sw("done", j1, "--no-artifact", "x")
        check("a dropped job is not given a done reason", rc == 1 and w.job(j1)["state"] == "dropped"
              and "no_artifact" not in w.job(j1), out + err)
        w = World()
        j1 = w.working("a reason does not stand in for an artifact that did not land")
        gh_says({f"{jobs_world.GH_REPO}#2": "CLOSED"})
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2")
        w.sw("done", j1, "--no-artifact", "housekeeping")
        settles(w, j1, "a closed unmerged pull request plus a reason is refused", "did not land")
        w = World()
        j1 = w.working("an unlanded sha plus a reason")
        w.sw("deliver", j1, "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef")
        w.sw("done", j1, "--no-artifact", "housekeeping")
        settles(w, j1, "a sha off the default branch plus a reason is refused", "did not land")
        w.sw("retract", j1, "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef")
        settles(w, j1, "…and settled once the artifact is retracted (the positive control)")
        w = World()
        j1 = w.working("a reason does not outweigh an open pull request")
        gh_says({f"{jobs_world.GH_REPO}#2": "OPEN"})
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2")
        w.sw("done", j1, "--no-artifact", "housekeeping")
        settles(w, j1, "an open pull request still means delivered, not done", "still open")

        w = World()
        j1 = w.working("done by a commit")
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", "side/x"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "unlanded"], check=True, env=git_env())
        sha = subprocess.run(["git", "-C", w.repo, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
        w.sw("deliver", j1, sha[:10])
        w.sw("done", j1)
        settles(w, j1, "a commit that is not on the default branch is no evidence", "done needs evidence")
        subprocess.run(["git", "-C", w.repo, "merge", "-q", "--ff-only", "side/x"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", "main"], check=True, env=git_env())
        rc, out, err = w.switch()
        check("once on origin's default branch it is (positive control)", rc == 0 and f"{sha[:10]} on origin/main" in out, out + err)

        def git(w: World, *a: str) -> None:
            subprocess.run(["git", "-C", w.repo, *a], check=True, env=git_env())
        contrib = "host/agent/for/user/the-thing"
        w = World()
        j1 = w.working("done as a contributor branch")
        git(w, "checkout", "-q", "-b", contrib)
        git(w, "commit", "-q", "--allow-empty", "-m", "supplied")
        git(w, "push", "-q", "origin", contrib)
        git(w, "checkout", "-q", "main")
        w.sw("deliver", j1, contrib)
        w.sw("done", j1)
        settles(w, j1, "a branch whose head is not on the default branch is no evidence, and the refusal names it",
                f"branch {contrib} is not on origin/main")
        git(w, "merge", "-q", "--no-ff", "-m", "folded", contrib)
        git(w, "push", "-q", "origin", "main")
        rc, out, err = w.switch()
        check("a branch whose head is on origin's default branch settles done (the positive control)",
              rc == 0 and f"branch {contrib} on origin/main" in out, out + err)

        w = World()
        j1 = w.working("a done job with the wrong artifact")
        git(w, "checkout", "-q", "-b", contrib)
        git(w, "commit", "-q", "--allow-empty", "-m", "supplied")
        git(w, "push", "-q", "origin", contrib)
        git(w, "checkout", "-q", "main")
        git(w, "merge", "-q", "--no-ff", "-m", "folded", contrib)
        git(w, "push", "-q", "origin", "main")
        w.sw("done", j1)
        settles(w, j1, "a done job with no artifact cannot be left", "done needs evidence")
        before = w.job(j1)["updated"]
        next_second()
        rc, out, err = w.sw("deliver", j1, f"origin/{contrib}")
        check("deliver on a done job appends evidence and does not reopen it",
              rc == 0 and w.job(j1)["state"] == "done" and w.job(j1)["artifacts"] == [f"origin/{contrib}"], out + err)
        check("…and stamps the job as updated", w.job(j1)["updated"] > before, w.job(j1))
        rc, out, err = w.switch()
        check("…and the appended evidence settles it (a branch named as origin/<ref>)", rc == 0 and f"branch {contrib} on origin/main" in out, out + err)

        w = World()
        j1 = w.working("dropped stays closed")
        w.sw("drop", j1, "no longer wanted")
        rc, out, err = w.sw("deliver", j1, contrib)
        check("a dropped job takes no evidence: a closed job is not reopened", rc == 1 and "not reopened" in err, out + err)

        w = World()
        j1 = w.working("delivered as a branch")
        git(w, "checkout", "-q", "-b", contrib)
        git(w, "commit", "-q", "--allow-empty", "-m", "supplied")
        git(w, "checkout", "-q", "main")
        w.sw("deliver", j1, contrib, "tools/fabric/x.py")
        settles(w, j1, "a branch that is not on origin is no delivery (a path beside it is no failure)", "delivered needs an artifact")
        git(w, "push", "-q", "origin", contrib)
        rc, out, err = w.switch()
        check("once on origin, the branch is the delivery (the positive control)", rc == 0 and f"branch {contrib} on origin" in out, out + err)

        def pushed_branch(w: World, fold: bool = False) -> None:
            git(w, "checkout", "-q", "-b", contrib)
            git(w, "commit", "-q", "--allow-empty", "-m", "supplied")
            git(w, "push", "-q", "origin", contrib)
            git(w, "checkout", "-q", "main")
            if fold:
                git(w, "merge", "-q", "--no-ff", "-m", "folded", contrib)
                git(w, "push", "-q", "origin", "main")
        w = World()
        j1 = w.working("a note that names the default branch")
        w.sw("deliver", j1, "merged into origin/main", "origin/HEAD")
        w.sw("done", j1)
        settles(w, j1, "the default branch named in an artifact is no contributor branch, so no evidence", "done needs evidence")
        w = World()
        j1 = w.working("delivered, naming the default branch")
        w.sw("deliver", j1, "origin/main")
        settles(w, j1, "…nor is it a delivery", "delivered needs an artifact")

        w = World()
        j1 = w.working("done as a contributor branch the default branch fast-forwarded to")
        git(w, "checkout", "-q", "-b", contrib)
        git(w, "commit", "-q", "--allow-empty", "-m", "supplied")
        git(w, "push", "-q", "origin", contrib)
        git(w, "checkout", "-q", "main")
        git(w, "merge", "-q", "--ff-only", contrib)
        git(w, "push", "-q", "origin", "main")
        w.sw("deliver", j1, contrib)
        w.sw("done", j1)
        w.add("the next job")
        rc, out, err = w.switch()
        check("a branch the default branch was fast-forwarded to shares its tip and still settles done", rc == 0 and f"branch {contrib} on origin/main" in out, out + err)

        w = World()
        j1 = w.working("squash-merged, its branch left un-folded")
        pushed_branch(w)
        tip = subprocess.run(["git", "-C", w.repo, "rev-parse", f"origin/{contrib}"], capture_output=True, text=True, check=True).stdout.strip()
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"}, heads={f"{jobs_world.GH_REPO}#2": {"headRefName": contrib, "headRefOid": tip}})
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2", contrib)
        w.sw("done", j1)
        w.add("the next job")
        rc, out, err = w.switch()
        check("a merged pull request whose head is the branch's tip settles a done job although the branch was squashed, not folded", rc == 0 and "#2 merged" in out, out + err)

        # F03: the exception holds for the branch the merged pull request carried, not for any branch beside it.
        other = "host/agent/for/user/unmerged-work"
        w = World()
        j1 = w.working("one branch folded, one with work absent from main")
        pushed_branch(w, fold=True)
        git(w, "checkout", "-q", "-b", other)
        git(w, "commit", "-q", "--allow-empty", "-m", "work that is on no merged pull request")
        git(w, "push", "-q", "origin", other)
        git(w, "checkout", "-q", "main")
        w.sw("deliver", j1, contrib, other)
        w.sw("done", j1)
        settles(w, j1, "a folded branch does not settle a sibling branch whose work is absent from main", f"branch {other} is not on origin/main")
        w = World()
        j1 = w.working("positive control: the sibling branch is on a merged pull request")
        pushed_branch(w, fold=True)
        git(w, "checkout", "-q", "-b", other)
        git(w, "commit", "-q", "--allow-empty", "-m", "squashed elsewhere")
        git(w, "push", "-q", "origin", other)
        git(w, "checkout", "-q", "main")
        tip = subprocess.run(["git", "-C", w.repo, "rev-parse", f"origin/{other}"], capture_output=True, text=True, check=True).stdout.strip()
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"}, heads={f"{jobs_world.GH_REPO}#2": {"headRefName": other, "headRefOid": tip}})
        w.sw("deliver", j1, contrib, other, f"{jobs_world.GH_REPO}#2")
        w.sw("done", j1)
        w.add("the next job")
        rc, out, err = w.switch()
        check("…while the same pair with a merged pull request ending at that sibling's tip settles", rc == 0, out + err)

        w = World()
        j1 = w.working("a merged pull request whose head gh cannot tell")
        pushed_branch(w)
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"}, head_fails=[f"{jobs_world.GH_REPO}#2"])
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2", contrib)
        w.sw("done", j1)
        settles(w, j1, "a head gh cannot read is could not tell, never settled", "could not tell where")

        w = World()
        j1 = w.working("a merged pull request, then more work pushed on its branch")
        pushed_branch(w)
        old_tip = subprocess.run(["git", "-C", w.repo, "rev-parse", f"origin/{contrib}"], capture_output=True, text=True, check=True).stdout.strip()
        git(w, "checkout", "-q", contrib)
        git(w, "commit", "-q", "--allow-empty", "-m", "after the merge")
        git(w, "push", "-q", "origin", contrib)
        git(w, "checkout", "-q", "main")
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"}, heads={f"{jobs_world.GH_REPO}#2": {"headRefName": contrib, "headRefOid": old_tip}})
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2", contrib)
        w.sw("done", j1)
        settles(w, j1, "a merged pull request that ended at an older head does not settle the branch pushed past it", f"branch {contrib} is not on origin/main")

        w = World()
        j1 = w.working("delivered, then the branch was deleted on origin")
        pushed_branch(w)
        w.sw("deliver", j1, contrib)
        origin = subprocess.run(["git", "-C", w.repo, "remote", "get-url", "origin"], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["git", "-C", origin, "branch", "-q", "-D", contrib], check=True, env=git_env())
        settles(w, j1, "a branch deleted on origin is no delivery although its tracking ref lingers", "delivered needs an artifact")

        w = World()
        j1 = w.working("delivered, and already folded")
        pushed_branch(w, fold=True)
        w.sw("deliver", j1, contrib)
        settles(w, j1, "a delivered job whose branch is already on the default branch is done, not delivered", "done, not delivered")

        w = World()
        j1 = w.working("a branch artifact with origin unreachable")
        pushed_branch(w)
        w.sw("deliver", j1, contrib)
        git(w, "remote", "set-url", "origin", os.path.join(w.repo, "no-such-origin"))
        settles(w, j1, "origin unreachable: a branch artifact is unknown, never evidence", "could not tell")

        arts = sys.modules["fabric_jobs"].settle.artifacts_of({"artifacts": ["1234567", "abcdefa", "o/r#3", "reply:" + RID]}, "o/r")
        check("an abbreviated sha of seven digits, or of seven letters, is read as one; a pull request and a reply are read beside it",
              arts == {"prs": [("o/r", "3")], "shas": ["1234567", "abcdefa"], "replies": [RID]}, arts)

        print("settling the old job: delivered")
        w = World()
        j1 = w.working("delivered")
        gh_says({f"{jobs_world.GH_REPO}#3": "MERGED"})
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#3")
        settles(w, j1, "delivered with a merged pull request is refused: it is done", "is merged: the job is done, not delivered")
        gh_says({f"{jobs_world.GH_REPO}#3": "OPEN"})
        rc, out, err = w.switch()
        check("open: delivered is settled (the positive control)", rc == 0 and "delivered: " + jobs_world.GH_REPO + "#3 open" in out, out + err)
        w = World()
        j1 = w.working("merged before deliver ran")
        gh_says({f"{jobs_world.GH_REPO}#4": "MERGED"})
        rc, out, err = w.strict("done", j1, f"{jobs_world.GH_REPO}#4")
        # Kills: dropping `artifacts` from the fields of the done verb (the PR is not recorded, done refuses for evidence);
        # the positive control is the line above it, deliver of the same merged PR still refused.
        check("done names the merged pull request itself: the job is done and the pull request is its artifact",
              rc == 0 and w.job(j1)["state"] == "done" and w.job(j1)["artifacts"] == [f"{jobs_world.GH_REPO}#4"], out + err + repr(w.job(j1)))
        w = World()
        j3 = w.working("one landed, one closed")
        gh_says({f"{jobs_world.GH_REPO}#4": "MERGED", f"{jobs_world.GH_REPO}#7": "CLOSED"})
        rc, out, err = w.strict("done", j3, f"{jobs_world.GH_REPO}#4", f"{jobs_world.GH_REPO}#7")
        # Kills: dropping the per-artifact loop in move (the closed pull request rides in beside the merged one).
        check("…and done naming a merged pull request beside a closed one is refused, naming the closed one; the job is unchanged",
              rc == 1 and "#7 did not land" in err and "done needs evidence it landed" in err and w.job(j3)["state"] == "active" and not w.job(j3).get("artifacts"), out + err + repr(w.job(j3)))
        rc, out, err = w.strict("done", j3, f"{jobs_world.GH_REPO}#4")
        assert rc == 0, out + err
        rc, out, err = w.strict("done", j3, f"{jobs_world.GH_REPO}#4", "--no-artifact", "x")
        # Kills: dropping the already-done refusal in change (the names would be dropped and the exit 0).
        check("…and done on a job already done refuses artifacts it would drop, pointing at deliver",
              rc == 1 and "deliver" in err and w.job(j3)["artifacts"] == [f"{jobs_world.GH_REPO}#4"], out + err + repr(w.job(j3)))
        w = World()
        j2 = w.working("named artifact open")
        gh_says({f"{jobs_world.GH_REPO}#6": "OPEN"})
        rc, out, err = w.strict("done", j2, f"{jobs_world.GH_REPO}#6")
        check("…and done naming an open pull request is refused, the job not changed",
              rc == 1 and "still open" in err and w.job(j2)["state"] == "active" and not w.job(j2).get("artifacts"), out + err + repr(w.job(j2)))
        # A squash-merged branch is excused by the merged pull request that ended at its tip, also when both are named on done.
        for ended, label in (("tip", "ends at the branch's tip"), ("old", "ended at an older head")):
            w = World()
            j1 = w.working(f"squash-merged, named with its pull request ({label})")
            pushed_branch(w)
            tip = subprocess.run(["git", "-C", w.repo, "rev-parse", f"origin/{contrib}"], capture_output=True, text=True, check=True).stdout.strip()
            gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"}, heads={f"{jobs_world.GH_REPO}#2": {"headRefName": contrib, "headRefOid": tip if ended == "tip" else "0" * 40}})
            rc, out, err = w.strict("done", j1, contrib, f"{jobs_world.GH_REPO}#2")
            # Kills: judging each name alone (the branch is refused for want of the pull request beside it); the "old" case is
            # the negative control that the retry does not excuse a branch the pull request did not end at.
            check(f"done names a squash-merged branch beside the merged pull request that {label}",
                  (rc == 0 and w.job(j1)["state"] == "done") if ended == "tip" else (rc == 1 and f"{contrib} with the names beside it is not recorded" in err and w.job(j1)["state"] == "active"),
                  out + err + repr(w.job(j1)))
        w = World()
        j1 = w.working("squash-merged branch and its merged pull request in one argument")
        pushed_branch(w)
        tip = subprocess.run(["git", "-C", w.repo, "rev-parse", f"origin/{contrib}"], capture_output=True, text=True, check=True).stdout.strip()
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"}, heads={f"{jobs_world.GH_REPO}#2": {"headRefName": contrib, "headRefOid": tip}})
        rc, out, err = w.strict("done", j1, f"{contrib} {jobs_world.GH_REPO}#2")
        # Kills: dropping the one-reference-per-argument check in move (the string is judged whole and the branch is excused).
        # Its positive control is the loop above: the same two names as separate arguments are accepted.
        check("done refuses one argument that names a branch and a pull request together: each is its own argument (#542 F1)",
              rc == 1 and "reads as 2 artifacts" in err and w.job(j1)["state"] == "active", out + err + repr(w.job(j1)))
        # A branch whose name holds a date or a hex segment is one artifact, not a branch and a commit (review of #914, F1); it is judged
        # as before and refused for not having landed, never for naming two: one word is one artifact. Its positive control is the refusal just above.
        w = World()
        j1 = w.working("a branch with a hex-looking segment")
        rc, out, err = w.strict("done", j1, "feat/release-20261220")
        check("done judges a branch whose name holds an eight-digit segment as one artifact, and it did not land",
              rc == 1 and "reads as" not in err and "did not land" in err and w.job(j1)["state"] == "active", out + err)
        w = World()
        j1 = w.working("squash-merged branch and its merged pull request, beside an open one")
        pushed_branch(w)
        tip = subprocess.run(["git", "-C", w.repo, "rev-parse", f"origin/{contrib}"], capture_output=True, text=True, check=True).stdout.strip()
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED", f"{jobs_world.GH_REPO}#7": "OPEN"}, heads={f"{jobs_world.GH_REPO}#2": {"headRefName": contrib, "headRefOid": tip}})
        rc, out, err = w.strict("done", j1, contrib, f"{jobs_world.GH_REPO}#2", f"{jobs_world.GH_REPO}#7")
        # Kills: raising the retry's leftover problems under the branch's name (the open pull request is the one that failed).
        check("…and when a sibling fails, the refusal does not blame the branch the merged pull request excused",
              rc == 1 and "still open" in err and f"{contrib} did not land" not in err and "would land" not in err and w.job(j1)["state"] == "active", out + err + repr(w.job(j1)))
        w = World()
        j1 = w.working("delivered by a reply")
        w.sw("deliver", j1, f"reply:{RID}")
        settles(w, j1, "a reply that is not in the journal is not evidence", f"reply:{RID} names no answer this login sent")
        OWN = "01a12bae-0000-7000-8000-000000000001"
        w.journal(("out", answer(OWN, RID)))
        rc, out, err = w.switch()
        check("sent: a reply-only job is settled by the id it answers (the positive control)", rc == 0 and "delivered: reply 01a12bae sent" in out, out + err)
        w = World()
        j1 = w.working("delivered by a reply's own id")
        w.journal(("out", answer(OWN, RID)))
        w.sw("deliver", j1, f"reply:{OWN}")
        w.add("the next job")
        rc, out, err = w.switch()
        check("the reply's own id, the one gzcoord-send prints, settles", rc == 0 and f"reply {OWN[:8]} sent" in out, out + err)
        w = World()
        j1 = w.working("delivered by an inbound reply's id")
        w.journal(("in", answer(OWN, RID)))
        w.sw("deliver", j1, f"reply:{OWN}")
        settles(w, j1, "an inbound REPLY's id is no evidence", f"reply:{OWN} names no answer this login sent")
        w = World()
        j1 = w.working("delivered by an outbound request's id")
        w.journal(("out", request(OWN).replace("FROM: peer/sender", f"FROM: {me}")))
        w.sw("deliver", j1, f"reply:{OWN}")
        settles(w, j1, "an outbound message with no IN-REPLY-TO is no evidence", f"reply:{OWN} names no answer this login sent")

        print("retract: a mistaken artifact is removed, exactly as recorded, under the list lock")
        w = World()
        j1 = w.working("delivered by a wrong reply")
        w.sw("deliver", j1, f"reply:{RID}", f"{jobs_world.GH_REPO}#2")
        w.sw("done", j1)
        w.add("the next job")
        gh_says({f"{jobs_world.GH_REPO}#2": "OPEN"})
        rc, out, err = w.switch()
        check("a done job with a wrong reply: entry cannot be left", rc == 1 and f"reply:{RID} names no answer" in err, out + err)
        rc, out, err = w.sw("retract", j1, f"reply:{RID[:-1]}")
        check("retract of an absent string refuses and lists the artifacts", rc == 1 and f"reply:{RID}" in err and f"{jobs_world.GH_REPO}#2" in err
              and len(w.job(j1)["artifacts"]) == 2, err)
        before = {k: v for k, v in w.job(j1).items() if k not in ("artifacts", "log", "updated")}
        held = jobs.identity.agent_lock(login)      # re-entrant within a process, so the competing retract is a process of its own
        held.__enter__()
        proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "tools", "fabric", "jobs.py"), "retract", j1, f"reply:{RID}"],
                                env=os.environ, cwd=w.repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(1)
        waited = proc.poll() is None and len(w.job(j1)["artifacts"]) == 2
        held.__exit__(None, None, None)
        try:
            pout, perr = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            pout, perr = proc.communicate()
        check("with the list lock held elsewhere, retract waits for it", waited)
        check("…and goes on once it is let go", proc.returncode == 0, pout + perr)
        job = w.job(j1)
        check("retract removes that artifact only, notes it in the log with no state, and changes no other field",
              job["artifacts"] == [f"{jobs_world.GH_REPO}#2"] and job["log"][-1].get("kind") == "retract" and "state" not in job["log"][-1]
              and f"reply:{RID}" in job["log"][-1]["note"] and {k: v for k, v in job.items() if k not in ("artifacts", "log", "updated")} == before, repr(job))
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"})
        rc, out, err = w.switch()
        check("then the job is left (the positive control)", rc == 0 and "#2 merged" in out, out + err)

        w = World()
        j1 = w.working("a delivered job with a mistaken artifact")
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2", "not-a-reference")
        rc, out, err = w.sw("retract", j1, "not-a-reference")
        check("retract works in a state other than done and leaves the state alone", rc == 0 and w.job(j1)["state"] == "delivered"
              and w.job(j1)["artifacts"] == [f"{jobs_world.GH_REPO}#2"], out + err)
        w = World()
        j1 = w.working("a reflection job whose start cannot be read", "--topic", "reflection")
        w.sw("done", j1)
        cursor(w, later)
        jobs_path = os.path.join(w.state, "agents", login, "jobs.json")
        doc = json.load(open(jobs_path))
        for jb in doc["jobs"]:
            jb["created"] = "unreadable"
            for e in jb["log"]:
                e["at"] = "unreadable"
        json.dump(doc, open(jobs_path, "w"))
        w.add("the next job")
        rc, out, err = w.switch()
        check("reflection: a job with no readable start time says the cursor cannot be dated", rc == 1 and "so the fabric-reflect cursor cannot be dated" in err, out + err)

        print("settling the old job: blocked, dropped")
        w = World()
        j1 = w.working("blocked on words")
        w.sw("block", j1, "waiting for somebody")
        settles(w, j1, "free-text blocked is refused, naming the checkable forms and the owner's decision", "blocked on free text")
        w.sw("start", j1)
        w.sw("block", j1, "owner: which of the two designs")
        rc, out, err = w.switch()
        check("an owner's decision named as text is a blocker", rc == 0 and "blocked: blocked on owner: which of the two designs" in out, out + err)
        w = World()
        j1 = w.working("blocked on a merged pull request")
        gh_says({"o/r#5": "MERGED"})
        w.sw("block", j1, "--on", "pr:o/r#5")
        w.add("the next job")
        rc, out, err = w.switch("j2")
        check("a blocker that already cleared means the job is not blocked: leaving it for another by name is refused", rc == 1 and "has cleared" in err
              and w.job("j2")["state"] == "queued", err)
        rc, out, err = w.switch()
        check("…and a plain switch takes the job whose wait is over, before anything queued", rc == 0 and out.startswith(j1), out + err)
        gh_says({"o/r#5": "OPEN"})
        w.sw("start", j1)
        gh_says({"o/r#6": "OPEN"})
        w.sw("block", j1, "--on", "pr:o/r#6")
        rc, out, err = w.switch()
        check("a blocker still waiting settles it (the positive control)", rc == 0 and "blocked on pr:o/r#6" in out, out + err)
        print("a clock blocker: waits, then reads the clock alone")
        w = World()
        j1 = w.working("blocked on a time")
        rc, out, err = w.sw("block", j1, "--on", "clock:2020-01-01T00:00Z")
        check("block refuses a time that has passed, naming the form's rule", rc == 1 and "already passed" in err and w.job(j1)["state"] == "active", out + err)
        rc, out, err = w.sw("block", j1, "--on", "clock:2099-01-01T00:00+02:00")
        check("…and an offset, naming the form", rc == 1 and "trailing Z" in err, out + err)
        rc, out, err = w.sw("block", j1, "--on", "clock:2099-01-01T00:00Z")
        check("a future clock blocks, stored with seconds", rc == 0 and w.job(j1)["blockers"] == ["clock:2099-01-01T00:00:00Z"], out + err)
        w.add("the next job")
        rc, out, err = w.switch()
        check("switch accepts a job blocked on a clock still ahead", rc == 0 and "blocked on clock:2099-01-01T00:00:00Z" in out, out + err)
        w = World()
        j1 = w.working("clock gone by")
        gh_says({"o/r#5": "OPEN"})
        w.sw("block", j1, "--on", "clock:2099-01-01T00:00Z", "--on", "pr:o/r#5")
        jpath = os.path.join(w.state, "agents", login, "jobs.json")
        doc = json.load(open(jpath))
        doc["jobs"][0]["blockers"][0] = "clock:2020-01-01T00:00:00Z"        # the time came: the stored spec is what a later look reads
        json.dump(doc, open(jpath, "w"))
        rc, out, err = w.sw("list", "--all", "--json", "--stored")
        states = {b["spec"]: b["state"] for b in json.loads(out)[0]["blockers"]}
        check("a --stored listing clears the clock with no check run; the waiting pr keeps the job blocked",
              states.get("clock:2020-01-01T00:00:00Z") == "cleared" and json.loads(out)[0]["cleared"] is not True, out + err)
        w = World()
        j1 = w.working("only a clock")
        w.sw("block", j1, "--on", "clock:2099-01-01T00:00Z")
        w.add("the next job")
        jpath = os.path.join(w.state, "agents", login, "jobs.json")
        doc = json.load(open(jpath))
        doc["jobs"][0]["blockers"] = ["clock:2020-01-01T00:00:00Z"]
        json.dump(doc, open(jpath, "w"))
        rc, out, err = w.sw("list", "--all", "--json", "--stored")
        check("a lone clock gone by is cleared with no check", json.loads(out)[0]["cleared"] is True, out + err)
        rc, out, err = w.switch()
        check("…and switch takes the job whose clock passed before anything queued", rc == 0 and out.startswith(j1), out + err)
        w = World()
        j1 = w.working("dropped")
        w.sw("drop", j1, "no longer needed")
        settles(w, j1, "a dropped job with its reason is settled", None)
        w = World()
        j1 = w.working("dropped with no reason")
        w.sw("drop", j1, "x")
        path = os.path.join(w.state, "agents", login, "jobs.json")
        doc = json.load(open(path))
        doc["jobs"][0]["reason"] = ""
        json.dump(doc, open(path, "w"))
        settles(w, j1, "a dropped job with no reason is refused", "needs a reason")

        print("settling the old job: the duties that hold whatever the outcome")
        w = World()
        j1 = w.working("duties")
        w.sw("drop", j1, "done with it")
        with open(os.path.join(w.repo, "scratch.txt"), "w") as fh:
            fh.write("x")
        settles(w, j1, "an uncommitted file is refused, with the file", "has uncommitted changes (?? scratch.txt)")
        os.unlink(os.path.join(w.repo, "scratch.txt"))
        rc, out, err = w.switch()
        check("clean again: switched (the positive control)", rc == 0, err)

        w = World()
        j1 = w.working("an owed reply")
        w.sw("drop", j1, "done with it")
        w.journal(("in", request(RID)))
        settles(w, j1, "a REPLY-EXPECTED: yes message addressed to this login with no reply is refused, named", f"({RID})")
        w.journal(("out", answer("01a12bae-0000-7000-8000-000000000002", RID)))
        rc, out, err = w.switch()
        check("answered: switched (the positive control)", rc == 0, err)
        w = World()
        j1 = w.working("an owed reply answered by a DECISION")
        w.sw("drop", j1, "done with it")
        w.journal(("in", request(RID)))
        settles(w, j1, "the request is owed before any answer", f"({RID})")
        w.journal(("out", answer("01a12bae-0000-7000-8000-000000000003", RID).replace("] REPLY", "] DECISION").replace("REPLY:\nok", "DECISION:\nok")))
        rc, out, err = w.switch()
        check("a DECISION with IN-REPLY-TO answers the request (the positive control)", rc == 0, err)
        w = World()
        j1 = w.working("an owed reply answered by an INFO with no IN-REPLY-TO")
        w.sw("drop", j1, "done with it")
        w.journal(("in", request(RID)))
        w.journal(("out", answer("01a12bae-0000-7000-8000-000000000004", RID).replace("] REPLY", "] INFO").replace("IN-REPLY-TO: " + RID + "\n", "")))
        settles(w, j1, "an outbound message with no IN-REPLY-TO answers nothing", f"({RID})")
        for label, kind, state in (("an empty IN-REPLY-TO", "empty", "out"), ("a failed send", "reply", "out-failed"), ("a send still pending", "reply", "out-pending")):
            w = World()
            j1 = w.working(f"an owed reply 'answered' by {label}")
            w.sw("drop", j1, "done with it")
            w.journal(("in", request(RID)))
            text = answer("01a12bae-0000-7000-8000-000000000007", RID)
            if kind == "empty":
                text = text.replace("] REPLY", "] INFO").replace("IN-REPLY-TO: " + RID, "IN-REPLY-TO: ")
            w.journal((state, text))
            settles(w, j1, f"{label} answers nothing", f"({RID})")
            D2 = "01a12bae-0000-7000-8000-000000000008"
            w = World()
            j1 = w.working(f"delivered by the id of {label}")
            w.journal((state, text.replace("000000000007", "000000000008")))
            w.sw("deliver", j1, f"reply:{D2}")
            settles(w, j1, f"reply:<id> of {label} is no evidence", f"reply:{D2} names no answer this login sent")
        w = World()
        j1 = w.working("an owed reply 'answered' by an inbound message")
        w.sw("drop", j1, "done with it")
        w.journal(("in", request(RID)), ("in", answer("01a12bae-0000-7000-8000-000000000005", RID).replace("] REPLY", "] DECISION")))
        settles(w, j1, "an inbound message with IN-REPLY-TO answers nothing", f"({RID})")
        w = World()
        j1 = w.working("delivered by a DECISION's own id")
        D = "01a12bae-0000-7000-8000-000000000006"
        w.journal(("out", answer(D, RID).replace("] REPLY", "] DECISION").replace("REPLY:\nok", "DECISION:\nok")))
        w.sw("deliver", j1, f"reply:{D}")
        w.add("the next job")
        rc, out, err = w.switch()
        check("reply:<id> accepts the id of a DECISION with IN-REPLY-TO", rc == 0 and f"reply {D[:8]} sent" in out, out + err)

        w = World()
        j1 = w.working("a message that expects nothing")
        w.sw("drop", j1, "done with it")
        w.journal(("in", request(RID2, "no")), ("in", request(RID).replace(f"TO: {me}", "TO: peer/someone")))
        settles(w, j1, "REPLY-EXPECTED: no, and a message to someone else, owe nothing", None)

        w = World()
        j1 = w.working("memory")
        w.sw("drop", j1, "done with it")
        w.add("next")
        os.utime(os.path.join(home, ".claude", "projects", jobs_world.re.sub(r"[^A-Za-z0-9]", "-", w.repo), "memory", "fact.md"), (1, 1))
        rc, out, err = w.sw("switch")
        check("a memory directory that did not change during the job is refused", rc == 1 and "has not changed during" in err, err)
        rc, out, err = w.switch()
        check("…and written, it switches (the positive control)", rc == 0, err)

        # A reflection that found nothing to write says so (j194): the reason stands for the memory change, and is in the log.
        w = World()
        j1 = w.working("nothing to write")
        w.sw("drop", j1, "done with it")
        w.add("next")
        os.utime(os.path.join(home, ".claude", "projects", jobs_world.re.sub(r"[^A-Za-z0-9]", "-", w.repo), "memory", "fact.md"), (1, 1))
        rc, out, err = w.sw("switch", "--no-memory", "  ")
        check("--no-memory with an empty reason is refused", rc == 1 and "--no-memory needs the reason" in err, err)
        rc, out, err = w.sw("switch", "--no-memory", "the reflection found no fact the repository did not hold")
        check("an unchanged memory with a recorded reason switches, and the log says why",
              rc == 0 and "memory: nothing to write (the reflection found no fact" in out + err
              and "nothing to write (the reflection" in json.dumps(w.job(j1).get("log")), out + err)

        # The clock pinned, not raced: `started_at` is whole seconds, memory mtimes are fractions. A write after the start but in
        # the same second must count; one from the second before must not (that is the held-next flake's setup, made certain).
        start = 1_800_000_005
        job = {"id": "jX", "created": "2000-01-01T00:00:00Z",
               "log": [{"state": "active", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(start))}]}
        mem = os.path.join(home, ".claude", "projects", jobs_world.re.sub(r"[^A-Za-z0-9]", "-", w.repo), "memory", "fact.md")
        for label, mtime, expect_changed in (("the second before the start", start - 0.1, False),
                                             ("the start's exact second boundary", start, False),
                                             ("the start's own second, after it", start + 0.1, True),
                                             ("the next second", start + 1.2, True)):
            os.utime(mem, (mtime, mtime))
            why = sys.modules["fabric_jobs.settle"].memory_changed(job, [w.repo])
            check(f"a memory written in {label} reads as {'changed' if expect_changed else 'unchanged'}",
                  (why is None) == expect_changed, str(why))
        os.utime(mem, (1, 1))     # a later reflection case globs every memory directory: no 2027 mtime left to count as its write

        print("memory of a session launched above the working copy")
        workspace = os.path.join(home, "projects")
        os.makedirs(workspace)
        key = lambda d: os.path.join(home, ".claude", "projects", jobs_world.re.sub(r"[^A-Za-z0-9]", "-", d), "memory")
        w = World(under=workspace)
        j1 = w.working("launched in ~/projects")
        w.sw("drop", j1, "done with it")
        w.add("next")
        os.utime(key(w.repo), (1, 1)); os.utime(os.path.join(key(w.repo), "fact.md"), (1, 1))
        w.memory_of = workspace
        rc, out, err = w.switch()
        check("a session dir above the working copy settles once a file there changes", rc == 0, err)
        w = World(under=workspace)
        j1 = w.working("sibling and home keys")
        w.sw("drop", j1, "done with it")
        w.add("next")
        for d in (w.repo, workspace):      # the workspace's key still holds the previous case's fresh file
            os.utime(os.path.join(key(d), "fact.md"), (1, 1))
        sibling = os.path.join(workspace, "other-checkout")
        for d in (sibling, home):
            w.memory_of = d
            rc, out, err = w.switch()
            check(f"a memory written for {os.path.relpath(d, tmp)} is not read", rc == 1 and "has not changed during" in err, err)
        w.memory_of = workspace
        rc, out, err = w.switch()
        check("…the ancestor below the home is (the positive control)", rc == 0, err)
        w = World()
        j1 = w.working("no memory anywhere")
        w.sw("drop", j1, "done with it")
        w.add("next")
        shutil.rmtree(key(w.repo))
        rc, out, err = w.sw("switch")
        check("with none existing, the refusal lists the paths tried", rc == 1 and "no memory directory" in err and key(w.repo) in err, err)
        rc, out, err = w.sw("switch", "--no-memory", "nothing to write")
        check("…and a stated reason does not pass an unknown memory state (j194)", rc == 1 and "no memory directory" in err, err)

        w = World(under=workspace)
        wt = w.repo + "-wt"
        subprocess.run(["git", "-C", w.repo, "worktree", "add", "-q", "-b", "wt-branch", wt], check=True, env=jobs_world.git_env())
        j1 = w.add("job in a linked worktree", "--working-copy", wt)
        w.sw("start", j1)
        w.sw("drop", j1, "done with it")
        w.add("next")
        for d in (w.repo, workspace):
            os.utime(os.path.join(key(d), "fact.md"), (1, 1))
        w.memory_of = os.path.join(workspace, "other-checkout")
        rc, out, err = w.switch(cwd=wt)
        check("a memory written for a sibling is not read for a worktree job", rc == 1 and "has not changed during" in err, err)
        w.memory_of = w.repo
        rc, out, err = w.switch(cwd=wt)
        check("a session launched in the main checkout settles a job in its linked worktree", rc == 0, err)

        # j317: the harness names the MAIN checkout's memory directory to a session in a worktree, yet sessions built the path
        # from their cwd slug; a file there is read by neither the check nor the drain.
        def worktree_world(label: str):
            ww = World()
            wwt = ww.repo + "-wt"
            subprocess.run(["git", "-C", ww.repo, "worktree", "add", "-q", "-b", f"wt-{label}", wwt], check=True, env=jobs_world.git_env())
            jj = ww.add(f"job in a linked worktree ({label})", "--working-copy", wwt)
            ww.sw("start", jj)
            ww.sw("drop", jj, "done with it")
            ww.add("next")
            os.utime(os.path.join(key(ww.repo), "fact.md"), (1, 1))
            return ww, wwt
        w, wt = worktree_world("stranded")
        w.memory_of = wt
        rc, out, err = w.switch(cwd=wt)
        stray = key(wt)
        check("(a) memory written only under the worktree's own slug is refused, naming the file, that directory and the main checkout's",
              rc == 1 and "under the worktree's own slug" in err and "fact.md" in err and stray in err and key(w.repo) in err, err)
        rc, out, err = w.sw("switch", "--no-memory", "the reflection found nothing to write", cwd=wt)
        check("(a) …and --no-memory does not lift it", rc == 1 and "under the worktree's own slug" in err, err)
        os.utime(os.path.join(stray, "fact.md"), (1, 1))
        w.memory_of = w.repo
        rc, out, err = w.switch(cwd=wt)
        check("(c) old files under the worktree's slug and a new one under the main checkout's pass", rc == 0, err)
        # A dangling link beside a fresh file must not hide it (the review's F1): one unstattable entry read as an empty directory.
        w, wt = worktree_world("dangling")
        os.makedirs(key(wt), exist_ok=True)
        os.symlink(os.path.join(tmp, "no-such-file"), os.path.join(key(wt), "zz-dangling.md"))
        w.memory_of = wt
        w.switch(cwd=wt)
        rc, out, err = w.sw("switch", "--no-memory", "nothing to write", cwd=wt)
        check("a dangling link beside a fresh file in the worktree's slug does not hide it, and --no-memory does not lift it",
              rc == 1 and "under the worktree's own slug" in err and "fact.md" in err, err)
        # j317 F3: a slug directory or an entry the check cannot read is unknown, never "nothing stranded"; --no-memory must not lift it.
        # Permission bits do nothing for root, so the control proves the bits bite before the refusals are asserted.
        for label, mode, named in (("dir", 0o000, None), ("entry", 0o600, "fact.md")):
            w, wt = worktree_world(f"unreadable-{label}")
            want = key(wt) if named is None else os.path.join(key(wt), named)
            os.makedirs(key(wt), exist_ok=True)
            with open(os.path.join(key(wt), "fact.md"), "w", encoding="utf-8") as fh:
                fh.write("x")
            os.chmod(key(wt), mode)
            try:
                try:
                    os.stat(os.path.join(key(wt), "fact.md"))
                    bites = False
                except PermissionError:
                    bites = True
                check(f"(control) mode {mode:o} on the slug directory makes its {label} unreadable here", bites)
                rc, out, err = w.sw("switch", "--no-memory", "nothing to write", cwd=wt)
            finally:
                os.chmod(key(wt), 0o700)
            check(f"an unreadable {label} under the worktree's slug is refused as unknown, and --no-memory does not lift it",
                  rc == 1 and want in err and "could not be read" in err and "has not changed" not in err, err)
        w, wt = worktree_world("main")
        w.memory_of = w.repo
        rc, out, err = w.switch(cwd=wt)
        check("(b) memory written under the main checkout's slug passes", rc == 0 and not os.path.exists(key(wt)), err)
        settle_mod = sys.modules["fabric_jobs.settle"]
        real_text = settle_mod.vcs.text
        def failing(repo, *a, **k):
            if "--git-common-dir" in a:
                raise settle_mod.vcs.VcsError("git rev-parse: exit 128: boom")
            return real_text(repo, *a, **k)
        settle_mod.vcs.text = failing
        try:
            why = settle_mod.memory_changed({"id": "jX", "created": "2000-01-01T00:00:00Z", "log": []}, [wt])
        finally:
            settle_mod.vcs.text = real_text
        # layout.default_memory_dir reads .git and commondir itself (2.1.332: a worktree session's memory is its main
        # checkout's), so the main checkout's fresh memory is found even when git cannot name it.
        check("with git failing, a worktree job's memory written in the main checkout is still found", why is None, why)
        for name in os.listdir(key(w.repo)):
            os.utime(os.path.join(key(w.repo), name), (1, 1))
        settle_mod.vcs.text = failing
        try:
            why = settle_mod.memory_changed({"id": "jX", "created": "2000-01-01T00:00:00Z", "log": []}, [wt])
        finally:
            settle_mod.vcs.text = real_text
        check("a git failure naming the main checkout is said in the refusal, not read as an unwritten memory",
              why is not None and "git could not name the main checkout" in why and "boom" in why and "has not changed" not in why, why)
        cfg = os.path.join(w.repo, ".git", "config")
        with open(cfg, "a", encoding="utf-8") as fh:
            fh.write("[broken\n")
        try:
            why = settle_mod.memory_changed({"id": "jX", "created": "2000-01-01T00:00:00Z", "log": []}, [wt])
        finally:
            with open(cfg, encoding="utf-8") as fh:
                text = fh.read()
            with open(cfg, "w", encoding="utf-8") as fh:
                fh.write(text.replace("[broken\n", ""))
        check("a repository git cannot read is a failure said as such, not 'no repository'",
              why is not None and "could not tell whether jX wrote a memory" in why and "has not changed" not in why, why)
        lone = World()
        shutil.rmtree(key(lone.repo))
        settle_mod.vcs.text = failing
        try:
            why = settle_mod.memory_changed({"id": "jX", "created": "2000-01-01T00:00:00Z", "log": []}, [lone.repo])
        finally:
            settle_mod.vcs.text = real_text
        check("…and with no memory directory at all, the refusal still carries the git failure",
              why is not None and "no memory directory" in why and "boom" in why, why)
        subprocess.run(["git", "-C", home, "init", "-q"], check=True, env=jobs_world.git_env())
        os.makedirs(os.path.join(home, "sub"))
        try:
            gone = [os.path.join(home, "swept-worktree")]
            check("a working copy that no longer exists is not blamed on git, even under a repository",
                  settle_mod.memory_changed({"id": "jX", "created": "2000-01-01T00:00:00Z", "log": []}, gone) is not None
                  and "git could not" not in settle_mod.memory_changed({"id": "jX", "created": "2000-01-01T00:00:00Z", "log": []}, gone), gone)
            got = settle_mod.memory_candidates([os.path.join(home, "sub")])
            check("the home is never a candidate, even when it is itself a repository", home not in got and os.path.join(home, "sub") in got, got)
        finally:
            shutil.rmtree(os.path.join(home, ".git"))
            os.rmdir(os.path.join(home, "sub"))

        w = World(under=workspace)
        w.memory_of = workspace
        j1 = w.add("reflect on it", "--topic", "reflection")
        w.sw("start", j1)
        w.sw("drop", j1, "done with it")
        w.add("next")
        os.utime(os.path.join(key(w.repo), "fact.md"), (1, 1))
        os.utime(os.path.join(key(workspace), "fact.md"), (1, 1))
        elsewhere = os.path.join(home, "herdr")
        w.memory_of = elsewhere
        rc, out, err = w.switch()
        check("a reflection job counts every memory directory of the login", rc == 0, err)
        w = World(under=workspace)
        j1 = w.working("not a reflection")
        w.sw("drop", j1, "done with it")
        w.add("next")
        os.utime(os.path.join(key(w.repo), "fact.md"), (1, 1))
        os.utime(os.path.join(key(workspace), "fact.md"), (1, 1))
        w.memory_of = elsewhere
        rc, out, err = w.switch()
        check("…and another job does not (the positive control)", rc == 1 and "has not changed during" in err, err)

        w = World()
        j1 = w.working("several things wrong")
        w.sw("block", j1, "just words")
        with open(os.path.join(w.repo, "scratch.txt"), "w") as fh:
            fh.write("x")
        w.journal(("in", request(RID)))
        w.add("next")
        rc, out, err = w.sw("switch")
        check("every failed check is named at once", rc == 1 and err.count("\n  - ") >= 3, err)

        print("owed replies: received, not sent; and the session's start counts")
        w = World()
        j1 = w.add("backlog")
        w.switch()
        w.sw("drop", j1, "done")
        w.add("n")
        w.journal(("in", request(RID)), ts="2020-01-01T00:00:00Z")
        rc, out, err = w.switch()
        check("a message the sender wrote before the job began, received during it, is owed", rc == 1 and RID in err, err)
        w = World()
        first = w.working("the session's first job")
        w.sw("drop", first, "x")
        next_second()
        w.journal(("in", request(RID)))
        next_second()
        second = w.add("second")
        w.sw("start", second)
        w.sw("drop", second, "x")
        w.add("third")
        rc, out, err = w.switch()
        check("a message that arrived after the session started but before this job did is owed (the earlier of the two)", rc == 1 and RID in err, err)

        w = World()
        j1 = w.working("blocked and cleared at once")
        gh_says({"o/r#5": "MERGED"})
        w.sw("block", j1, "--on", "pr:o/r#5")
        rc, out, err = w.switch()
        check("the job just blocked, whose blocker has already cleared, is taken again: nothing to settle first",
              rc == 0 and out.startswith(j1) and w.job(j1)["state"] == "active" and w.job(j1)["log"][-1]["note"].startswith("switch; ")
              and " from " not in w.job(j1)["log"][-1]["note"].split(";")[0], out + err + w.job(j1)["log"][-1]["note"])

        print("an active job is never passed; nothing queued is the pool's offer, as before")
        w = World()
        j1 = w.working("still going")
        w.add("waiting")
        rc, out, err = w.switch()
        check("switch refuses while a job is active, and says how to leave it", rc == 1 and f"{j1} is still active" in err and "pause" in err, err)
        w = World()
        rc, out, err = w.switch()
        check("with nothing queued it refuses as next did", rc == 1 and "no queued job" in err, err)
        w = World()
        j1 = w.working("alias")
        w.sw("drop", j1, "x")
        w.add("n")
        w.memory()
        rc, out, err = w.sw("next")
        check("next is the alias: the same settling, the same fresh command", rc == 0 and f"fabric-fresh --job j2" in out and "fresh session" in out, out + err)

        print("the branch, chosen before any work (rule 10 step 3)")
        counted: dict = {}
        branching = sys.modules["fabric_jobs"].branching
        real_addable = branching._addable

        def addable_with(row: dict) -> str | None:
            """The real _addable, over the arming count's row for the pull request."""
            class Counts:
                @staticmethod
                def count_rows(refs):
                    return [row]
            saved = branching._load
            branching._load = lambda name, path: Counts if name == "fabric_pr_counts" else saved(name, path)
            try:
                return real_addable("o/r", 7)
            finally:
                branching._load = saved
        base = {"ok": True, "state": "open", "armed": "unarmed", "work": 15, "branch_work": 15}
        check("a pull request with 15 work commits, unarmed, takes more", addable_with(base) is None)
        check("…16 work commits are landed, not added to", "16 work commits" in (addable_with({**base, "work": 16, "branch_work": 16}) or ""))
        # review of #703, F8: the branch's own count decides, not the arming count.
        check("…a branch of 16 whose arming count is 12 is landed, not added to",
              "16 work commits" in (addable_with({**base, "work": 12, "branch_work": 16}) or ""))
        check("…a row without the branch count is not added to",
              "size could not be read" in (addable_with({k: v for k, v in base.items() if k != "branch_work"}) or ""))
        check("…armed or queued is not added to", "is armed" in (addable_with({**base, "armed": "armed"}) or "") and "is queued" in (addable_with({**base, "armed": "queued"}) or ""))
        check("…a row that could not be read, or a closed one, is unknown, never addable",
              "could not be read" in (addable_with({"ok": False, "line": "x cannot be read: y"}) or "") and "could not be read" in (addable_with({**base, "state": "merged"}) or "")
              and "could not be read" in (addable_with({**base, "work": None, "branch_work": None}) or ""))
        branching._addable = lambda repo, number: counted.get(number)
        row_over: dict = {}      # --repoint reads the pull request's row itself (one read for the verdict and the armed note)
        branching._row = lambda repo, number: row_over.get(number, {"ok": True, "state": "open", "armed": "unarmed", "work": 3, "branch_work": 3})

        # j105: what the repository says of itself (gh api), keyed by path: the workflow file, then the rules on the default branch.
        api_says: dict = {}
        api_asked: list = []
        real_api = branching.vcs.gh.api     # restored after the j105 cases: later cases reach gh through the fake binary
        gh_error = branching.vcs.gh.GhError

        def fake_api(path, **kw):
            api_asked.append(path)
            for part, answer in api_says.items():
                if part in path:
                    if isinstance(answer, Exception):
                        raise answer
                    return answer
            raise gh_error("gh api GET " + path, "HTTP 404", status=404)

        branching.vcs.gh.api = fake_api
        WORKFLOW = {"contents/.github/workflows/disarm-on-push.yml": {"type": "file", "name": "disarm-on-push.yml"}}
        RULE = {"rules/branches/": [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "ci-ok"}, {"context": "fabric/armed"}]}}]}

        def other_clone(w: World) -> str:
            other = os.path.join(tmp, f"other{w.n}")
            subprocess.run(["git", "clone", "-q", os.path.join(origins, os.path.basename(w.repo) + ".git"), other], check=True, env=git_env())
            return other

        def advance_default(w: World) -> str:
            other = other_clone(w)
            subprocess.run(["git", "-C", other, "commit", "-q", "--allow-empty", "-m", "default moved"], check=True, env=git_env())
            subprocess.run(["git", "-C", other, "push", "-q", "origin", "main"], check=True, env=git_env())
            return subprocess.run(["git", "-C", other, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()

        w = World()
        tip = advance_default(w)
        j1 = w.add("Fix the (REQUEST 01a1396c) thing in the parser, quickly please")
        rc, out, err = w.switch("--type", "fix")
        job = w.job(j1)
        want = f"{host}/{login}/fix/{j1}-fix-the-thing-in-the-parser"
        check("no open pull request: a new branch named from the job, off the freshly fetched default", rc == 0 and job["branch"] == want
              and job["worktree"] == f"{w.repo}-{j1}-fix-the-thing-in-the-parser"
              and subprocess.run(["git", "-C", job["worktree"], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() == tip
              and f"branch {want}" in out, out + err + repr(job))
        check("the opening prompt names the branch", f"work on branch {want} in {job['worktree']}" in w.sw("show", j1, "--line")[1], w.sw("show", j1, "--line")[1])
        check("the log line carries the branch", f"branch {want}" in job["log"][-1]["note"], repr(job["log"]))
        check("the working copy itself is untouched", subprocess.run(["git", "-C", w.repo, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip() == "main")
        check("switch gives the job a worktree and sets working_copy to it in the same write (j474: a relaunch followed the older one)",
              job["working_copy"] == job["worktree"] != w.repo, repr(job))
        # A delivered job's branch and commits are asked of its working copy, which is its worktree now, and the leave sweep removes
        # that worktree: git is then asked in this login's checkout of the project, so `sweep` can still close the job.
        jpath = os.path.join(w.state, "agents", login, "jobs.json")
        doc = json.load(open(jpath))
        next(j for j in doc["jobs"] if j["id"] == j1)["project"] = "proj"
        with open(jpath, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        settle = sys.modules["fabric_jobs.settle"]
        # The fixture has no registry to find a project's checkout by; what is asked here is that the fallback is taken.
        real_working_copy_of = settle.working_copy_of
        settle.working_copy_of = lambda p: w.repo if p == "proj" else None
        check("the directory git is asked in is the job's working copy while it is there", settle.checkout_of(w.job(j1)) == job["worktree"], repr(job))
        subprocess.run(["git", "-C", w.repo, "worktree", "remove", "--force", job["worktree"]], check=True, env=git_env())
        os.chdir(w.repo)
        check("…and the project's checkout once the sweep has removed the worktree it names",
              settle.checkout_of(w.job(j1)) == w.repo, repr(w.job(j1)))
        # Through a settle call site, not the helper: a branch artifact is resolved on origin from the project's checkout.
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", job["branch"]], check=True, env=git_env())
        problems: list[str] = []
        _, tips = settle._branch_tips(w.job(j1) | {"artifacts": [job["branch"]]}, problems)
        check("a delivered job whose worktree is swept still has its branch artifact found on origin (what lets `sweep` close it)",
              [name for name, _ in tips] == [job["branch"]] and not problems, repr((tips, problems)))
        settle.working_copy_of = real_working_copy_of
        subprocess.run(["git", "-C", w.repo, "worktree", "add", "-q", job["worktree"], job["branch"]], check=True, env=git_env())
        # The record named two places until then; its own worktree is the one re-pointing the guard accepts.
        project = "proj"
        # `project` takes only ids the registry holds (j154): these three stand for registered projects here.
        ids_operator = os.path.join(tmp, "ids-operator")
        write_registry(os.path.join(ids_operator, "projects"), {"projects": {n: {"remotes": [f"https://example.invalid/{n}"]} for n in ("proj", "elsewhere", "somewhere")}})
        os.environ["AGENT_FABRIC_OPERATOR"] = ids_operator
        before = w.job(j1)
        rc, out, err = w.sw("project", j1, project, "--working-copy", job["worktree"])
        check("project --working-copy <the job's own worktree> is accepted and leaves the two fields equal",
              rc == 0 and w.job(j1)["working_copy"] == job["worktree"] == w.job(j1)["worktree"], out + err)
        check("…and changes nothing else: the project and where it came from stay, and the log says a sync, not a re-pointing",
              w.job(j1).get("project_from") == before.get("project_from") and w.job(j1)["project"] == "proj"
              and "synced to its worktree" in w.job(j1)["log"][-1]["note"], repr(w.job(j1)))
        rc, out, err = w.sw("project", j1, "elsewhere", "--working-copy", job["worktree"])
        check("…but it does not rename the job: another project is refused, with the reason",
              rc == 1 and "its work is in that project's checkout" in err and w.job(j1)["project"] == project, out + err)
        rc, out, err = w.sw("project", j1, "somewhere", "--working-copy", w.repo)
        check("…positive control: any other directory is still refused while the job has a worktree",
              rc == 1 and "its work is in that project's checkout" in err and w.job(j1)["working_copy"] == job["worktree"], out + err)
        del os.environ["AGENT_FABRIC_OPERATOR"]

        # A job whose working copy is a linked worktree (its record names one place, j474): the branch's worktree is made beside the
        # repository's main checkout, not beside that worktree.
        w = World()
        linked = f"{w.repo}-linked"
        subprocess.run(["git", "-C", w.repo, "worktree", "add", "-q", "-b", "linked-branch", linked], check=True, env=git_env())
        j1 = w.add("from a worktree", "--working-copy", linked)
        rc, out, err = w.switch("--type", "fix")
        check("a job whose working copy is a linked worktree gets its worktree beside the main checkout",
              rc == 0 and w.job(j1).get("worktree") == f"{w.repo}-{j1}-from-a-worktree", out + err + repr(w.job(j1)))

        w = World()
        j1 = w.working("first")
        w.sw("drop", j1, "x")
        j2 = w.add("second")
        os.makedirs(f"{w.repo}-{j2}-second")
        rc, out, err = w.switch()
        check("a worktree path that is taken gets a new name beside it, never a refusal with no way out",
              rc == 0 and w.job(j2)["branch"].endswith(f"{j2}-second-2") and w.job(j2)["worktree"] == f"{w.repo}-{j2}-second-2", out + err)
        check("…and the taken directory is left alone", os.listdir(f"{w.repo}-{j2}-second") == [])

        w = World()
        j1 = w.working("a branch of the generated name already exists")
        w.sw("drop", j1, "x")
        j2 = w.add("second")
        subprocess.run(["git", "-C", w.repo, "branch", f"{host}/{login}/feat/{j2}-second"], check=True, env=git_env())
        rc, out, err = w.switch()
        check("a branch of the generated name that exists (a landed one, a leftover) is not reused or refused: a suffix",
              rc == 0 and w.job(j2)["branch"] == f"{host}/{login}/feat/{j2}-second-2", out + err)

        # j232: a remote with no branch at all is refused naming the first push; one with branches but a dangling HEAD keeps the old message.
        def unhead(w: World, bare: str) -> None:
            g = lambda *a: subprocess.run(["git", "-C", w.repo, *a], check=True, env=git_env())
            g("remote", "set-url", "origin", bare)
            g("remote", "set-head", "origin", "-d")
            for ref in ("main",):
                g("update-ref", "-d", f"refs/remotes/origin/{ref}")

        w = World()
        j1 = w.add("first on an empty remote")
        empty = os.path.join(origins, "empty.git")
        subprocess.run(["git", "init", "-q", "--bare", empty], check=True, env=git_env())
        unhead(w, empty)
        before = subprocess.run(["git", "-C", w.repo, "branch", "-a"], capture_output=True, text=True, check=True, env=git_env()).stdout
        rc, out, err = w.switch()
        after = subprocess.run(["git", "-C", w.repo, "branch", "-a"], capture_output=True, text=True, check=True, env=git_env()).stdout
        check("empty origin: refused, naming the remote and the first push",
              rc == 1 and f"origin ({empty}) has no branches yet" in err and "git push origin HEAD:<branch>" in err and "Traceback" not in err, out + err)
        check("empty origin: no branch, no worktree, the job stays queued",
              before == after and w.job(j1)["state"] == "queued" and not w.job(j1).get("branch")
              and len(subprocess.run(["git", "-C", w.repo, "worktree", "list"], capture_output=True, text=True, env=git_env()).stdout.splitlines()) == 1,
              after)
        w = World()
        j1 = w.add("first on an empty remote with a token in its URL")
        unhead(w, empty)
        subprocess.run(["git", "-C", w.repo, "remote", "set-url", "origin", "file://u:sekrit@" + empty], check=True, env=git_env())
        rc, out, err = w.switch()
        check("empty origin: the URL is named without its userinfo (no token in the refusal)",
              rc == 1 and "no branches yet" in err and "sekrit" not in err and f"file://{empty}" in err, out + err)
        w = World()
        j1 = w.add("first on a headless remote")
        dangling = os.path.join(origins, "dangling.git")
        subprocess.run(["git", "clone", "-q", "--bare", w.repo, dangling], check=True, env=git_env())
        subprocess.run(["git", "-C", dangling, "symbolic-ref", "HEAD", "refs/heads/nothere"], check=True, env=git_env())
        unhead(w, dangling)
        rc, out, err = w.switch()
        check("origin with branches but no HEAD: today's message, not the first-push one (positive control)",
              rc == 1 and "origin/HEAD is unset and the remote names none" in err and "no branches yet" not in err, out + err)

        leave_sweep.BRANCHES = real_sweep      # the cases below read what the sweep removed and said
        print("leaving a job sweeps what it left (j301): a pushed worktree goes, no branch is deleted, the next job's worktree stays")

        def git_in(path: str, *args: str) -> None:
            subprocess.run(["git", "-C", path, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                           check=True, env=git_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def left_behind(w: World, push: bool) -> tuple[str, str]:
            """A job with a worktree of its own and one commit (pushed or not), dropped; a queued branch at the default's tip."""
            j1 = w.add("first thing")
            assert w.switch()[0] == 0
            left = w.job(j1)["worktree"]
            git_in(left, "commit", "-q", "--allow-empty", "-m", "work")
            if push:
                git_in(left, "push", "-q", "origin", "HEAD:left-work")
                git_in(left, "fetch", "-q", "origin")
            assert w.sw("drop", j1, "x")[0] == 0
            git_in(w.repo, "branch", "queued-at-tip", "origin/main")
            return j1, left

        def branches_of(w: World) -> str:
            return subprocess.run(["git", "-C", w.repo, "branch", "--format=%(refname:short)"], capture_output=True, text=True).stdout

        # A registry the sweep can read, that lists no session: it removes a worktree only then, and reads every scratch directory
        # under $TMPDIR as an ended session's, so the suite gives it a $TMPDIR of its own.
        readable = {"CLAUDE_CONFIG_DIR": os.path.join(tmp, "claude-config"), "TMPDIR": os.path.join(tmp, "scratch-tmp"),
                    "CLAUDE_CODE_TMPDIR": os.path.join(tmp, "scratch-tmp")}
        os.makedirs(os.path.join(readable["CLAUDE_CONFIG_DIR"], "sessions"))
        os.makedirs(readable["TMPDIR"])

        def with_readable_registry(fn):
            saved = {k: os.environ.get(k) for k in readable}
            os.environ.update(readable)
            try:
                return fn()
            finally:
                for k, v in saved.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v

        w = World()
        j1, left = left_behind(w, push=True)
        j2 = w.add("second thing")
        rc, out, err = w.switch()
        check("a registry that cannot be read keeps the clean pushed worktree the left job leaves, with that reason, and the switch goes on",
              rc == 0 and os.path.isdir(left) and "session registry unreadable" in out and "removed worktree" not in out, out + err)
        check("…no branch is deleted: a queued job's branch may sit at the default branch's tip", "queued-at-tip" in branches_of(w), branches_of(w))
        check("…and what the command said of itself on stderr (no session registry here) reaches the person though it exited 0",
              "fabric-branches: the sessions of this login cannot be listed" in out, out + err)
        check("…and the next job's own worktree is made after the sweep, and stays", os.path.isdir(w.job(j2)["worktree"]) and w.job(j2)["worktree"] != left, out + err)

        w = World()
        j1, left = left_behind(w, push=True)
        j2 = w.add("second thing")
        rc, out, err = with_readable_registry(w.switch)
        check("the worktree the left job leaves, clean and on the remote, is removed, said, with its size, when the registry is readable",
              rc == 0 and not os.path.exists(left) and f"removed worktree {left}" in out and "freed" in out, out + err)
        check("…no branch is deleted there either", "queued-at-tip" in branches_of(w), branches_of(w))

        w = World()
        j1, left = left_behind(w, push=False)
        w.add("second thing")
        rc, out, err = w.switch()
        check("a worktree with a commit on no remote is kept, and the switch says why and goes on",
              rc == 0 and os.path.isdir(left) and "1 commit(s) on no remote" in out, out + err)

        said = sys.modules["fabric_jobs"].leave_sweep.after_leaving(os.path.join(tmp, "not-a-checkout"), None)
        check("a sweep that cannot start is said once, in the line that says it did not finish, and the switch goes on",
              said == ["sweep skipped: no working copy of the job is a directory"], said)
        os.makedirs(os.path.join(tmp, "not-a-checkout"), exist_ok=True)
        said = sys.modules["fabric_jobs"].leave_sweep.after_leaving(os.path.join(tmp, "not-a-checkout"), None)
        check("a sweep that fails is said once, in the line that says it did not finish, naming the line that ended it",
              sum("not in a git working copy" in l for l in said) == 1 and said[-1].startswith("sweep of ")
              and "did not finish (exit 2): fabric-branches: not in a git working copy" in said[-1], said)

        w = World()
        j1, left = left_behind(w, push=True)
        w.add("second thing")
        rc, out, err = with_readable_registry(lambda: w.switch("--json"))
        check("--json: stdout is the one object, the sweep's report is on stderr", rc == 0 and json.loads(out)["job"] and f"removed worktree {left}" in err
              and "removed worktree" not in out, out + err)

        leave_sweep.BRANCHES = quiet_sweep
        print("review findings: a switch that races, a swept worktree, odd artifacts, pause elsewhere, blockers kept")
        w = World()
        j1 = w.working("first")
        w.sw("drop", j1, "x")
        j2 = w.add("second")
        real_choose = sys.modules["fabric_jobs"].verbs.choose

        def racing(job, **kw):
            made = real_choose(job, **kw)
            w.sw("add", "a high one that appeared meanwhile", "--working-copy", w.repo, "--priority", "high")
            return made
        sys.modules["fabric_jobs"].verbs.choose = racing
        try:
            rc, out, err = w.switch()
        finally:
            sys.modules["fabric_jobs"].verbs.choose = real_choose
        check("a list that changed while the branch was prepared refuses, and the branch and worktree made for it are taken back",
              rc == 1 and "list changed" in err and w.job(j2)["state"] == "queued" and not os.path.exists(f"{w.repo}-{j2}-second")
              and subprocess.run(["git", "-C", w.repo, "branch", "--list", f"{host}/{login}/feat/{j2}-second"], capture_output=True, text=True).stdout.strip() == "", err)
        rc, out, err = w.switch()
        check("…and the next switch works (the positive control)", rc == 0 and out.startswith("j3"), out + err)

        w = World()
        j1 = w.working("first")
        w.sw("drop", j1, "x")
        j2 = w.add("second")
        rc, out, err = w.switch()
        wt = w.job(j2)["worktree"]
        w.sw("drop", j2, "done")
        subprocess.run(["git", "-C", w.repo, "worktree", "remove", "--force", wt], check=True, env=git_env())
        w.add("third")
        rc, out, err = w.switch()
        check("a worktree that was swept after its job is not 'could not tell': nothing uncommitted there", rc == 0, err)

        w = World()
        j1 = w.working("merged, with a word that looks like a sha")
        gh_says({f"{jobs_world.GH_REPO}#2": "MERGED"})
        w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2", "answered request 01a1396c and deadbeef1")
        w.sw("done", j1)
        settles(w, j1, "a word that names no commit here is not evidence and not an unanswered check", None)

        w = World()
        j1 = w.add("on its own branch")
        rc, out, err = w.switch()
        branch, wt = w.job(j1)["branch"], w.job(j1)["worktree"]
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", "elsewhere"], check=True, env=git_env())
        w.sw("pause", j1, "later")
        check("pause run in another checkout keeps the branch and worktree switch recorded", w.job(j1)["branch"] == branch and w.job(j1)["worktree"] == wt, repr(w.job(j1)))
        w.sw("start", j1)
        subprocess.run(["git", "-C", wt, "checkout", "-q", "-b", "moved-on"], check=True, env=git_env())
        w.sw("pause", j1, "again, from its own checkout", cwd=wt)
        check("…and run in its own checkout it records what is checked out there", w.job(j1)["branch"] == "moved-on" and w.job(j1)["worktree"] == wt, repr(w.job(j1)))

        w = World()
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
        gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        counted[40] = f"{jobs_world.GH_REPO}#40 is armed"
        j1 = w.working("blocked twice over")
        gh_says({"o/r#5": "OPEN"}, open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        w.journal(("in", request(RID)))      # an id the journal holds: `block --on-request` takes no other (j746)
        w.sw("block", j1, "--on-request", RID, "--on", "pr:o/r#5")
        j2 = w.add("another")
        rc, out, err = w.switch(j1, "--needs-merged")
        check("switch --needs-merged on a job already blocked adds the pull request and keeps what it waits on", rc == 0 and w.job(j1)["state"] == "blocked"
              and w.job(j1)["blockers"] == ["pr:o/r#5", f"request:{RID}", f"pr:{jobs_world.GH_REPO}#40"] and w.job(j1).get("waits_on") == RID, out + err + repr(w.job(j1)))
        counted.clear()

        w = World()
        j1 = w.working("left")
        w.sw("drop", j1, "x")
        w.add("n")
        w.switch()
        last = w.job(j1)["log"][-1]
        check("the left job's switch line has no state, so it is not a transition to the fleet's finish time",
              last.get("kind") == "switch" and "state" not in last and last["note"].startswith("switch to j2"), repr(last))

        print("a message owed is scoped to the job (the owner, 2026-10-14)")
        w = World()
        j1 = w.add("scoped")
        w.journal(("in", request(RID)))
        next_second()
        w.switch()
        w.sw("drop", j1, "done")
        w.add("n")
        w.journal(("in", request("01a12bae-9f03-7d83-8795-bcac9d940242").replace("REQUEST", "REPLY", 1)))
        w.journal(("in", request(RID2).replace("REQUEST", "QUESTION", 1)))
        rc, out, err = w.switch()
        check("a message that arrived before the job started does not hold the switch; one that arrived during it, a QUESTION, does",
              rc == 1 and RID2 in err and RID not in err and "0242" not in err, err)
        w.journal(("out", answer("01a12bae-0000-7000-8000-000000000009", RID2)))
        rc, out, err = w.switch()
        check("…answered, it switches (the positive control)", rc == 0, err)
        check("…and leaving a job adds no second 'done' to its log (the finish time stays the finish)",
              [e.get("state") for e in w.job(j1)["log"]].count("dropped") == 1, repr(w.job(j1)["log"]))

        w = World()
        j1 = w.working("first")
        w.sw("drop", j1, "x")
        j2 = w.add("second")
        rc, out, err = w.switch()
        w2 = w.job(j2)
        subprocess.run(["git", "-C", w2["worktree"], "commit", "-q", "--allow-empty", "-m", "begun"], check=True, env=git_env())
        os.chdir(w2["worktree"])
        w.sw("pause", j2, "later", cwd=w2["worktree"])
        subprocess.run(["git", "-C", w2["worktree"], "push", "-q", "origin", w2["branch"]], check=True, env=git_env())
        j3 = w.add("third")
        rc, out, err = w.switch(cwd=w2["worktree"])
        check("a job that has a branch of its own goes back to it, not to a new one", rc == 0 and out.startswith(j2)
              and w.job(j2)["branch"] == w2["branch"] and f"{w2['branch']} (the job's own branch" in out, out + err)

        print("a job that records its own branch is never given another's (j201, the owner 2026-11-04: j511 got j513's)")

        def gitc(repo: str, *argv: str) -> None:
            subprocess.run(["git", "-C", repo, *argv], check=True, env=git_env(), capture_output=True)

        def two_with_branches():
            """Two paused jobs, each on a pushed branch of its own, and an open pull request of this login that could take more commits."""
            w = World()
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "on the pull request"], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
            first = w.working("first")
            w.sw("drop", first, "x")
            jobs_on = []
            for title in ("alpha", "beta"):
                jid = w.add(title)
                rc, out, err = w.switch(jid, cwd=jobs_on[-1][1]["worktree"] if jobs_on else w.repo)
                assert rc == 0, out + err
                rec = w.job(jid)
                assert rec.get("worktree"), out + err + repr(rec)
                gitc(rec["worktree"], "commit", "-q", "--allow-empty", "-m", f"{title} begun")
                gitc(rec["worktree"], "push", "-q", "origin", rec["branch"])
                w.sw("pause", jid, "later", cwd=rec["worktree"])
                jobs_on.append((jid, rec))
            gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
            return w, jobs_on

        w, ((ja, a), (jb, b)) = two_with_branches()
        check("two jobs with branches of their own got two different ones, neither the open pull request's", a["branch"] != b["branch"] and mine not in (a["branch"], b["branch"]), repr((a, b)))
        rc, out, err = w.switch(ja, cwd=b["worktree"])
        check("switching to the first resumes it on its own branch and worktree, the open pull request left alone",
              rc == 0 and w.job(ja)["branch"] == a["branch"] and w.job(ja)["worktree"] == a["worktree"], out + err + repr(w.job(ja)))
        w.sw("pause", ja, "later", cwd=a["worktree"])
        rc, out, err = w.switch(jb, cwd=a["worktree"])
        check("…and from it to the second, each keeps its own",
              rc == 0 and w.job(jb)["branch"] == b["branch"] and w.job(ja)["branch"] == a["branch"], out + err + repr((w.job(ja), w.job(jb))))
        w.sw("pause", jb, "later", cwd=b["worktree"])
        jc = w.add("gamma")
        rc, out, err = w.switch(jc, cwd=b["worktree"])
        check("a job with no branch still gets one (a pull request of this login that can take it, as before)",
              rc == 0 and w.job(jc).get("branch") == mine, out + err + repr(w.job(jc)))

        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        rc, out, err = w.switch(ja, cwd=b["worktree"])
        check("a recorded branch that a pull request landed is refused and said, not replaced by the open pull request's",
              rc == 1 and "landed" in err and a["branch"] in err and w.job(ja)["branch"] == a["branch"] and w.job(ja)["state"] == "paused",
              out + err + repr(w.job(ja)))
        # Kills: the offer made without the lookup (the two cases below), or the lookup's answer not named (#40).
        check("j641: with one open pull request of this login the refusal offers --repoint, naming it",
              f"your open pull request #40: fabric-jobs switch {ja} --repoint" in err, err)
        for label, prs in (("no open pull request", []), ("two open pull requests", [{"number": 40, "headRefName": mine, "isDraft": False},
                                                                                       {"number": 41, "headRefName": f"{me}/feat/other", "isDraft": False}])):
            w, ((ja, a), (jb, b)) = two_with_branches()
            gh_says(merged_heads=[a["branch"]], open_prs=prs)
            rc, out, err = w.switch(ja, cwd=b["worktree"])
            check(f"j641 control: with {label} the refusal stands and offers no re-point", rc == 1 and "landed" in err and "--repoint" not in err, err)
        rc, out, err = w.switch(jb, cwd=b["worktree"])
        check("…and another job switches as before (the positive control)", rc == 0 and w.job(jb)["branch"] == b["branch"], out + err)

        print("…a blocked job whose recorded branch landed, with no open pull request, starts on a new branch off main (rule 10 step 3, j125)")
        w, ((ja, a), (jb, b)) = two_with_branches()
        w.sw("start", ja)
        gh_says({"o/r#5": "MERGED"}, open_prs=[])
        rc, out, err = w.sw("block", ja, "--on", "pr:o/r#5")
        assert rc == 0, out + err
        gh_says({"o/r#5": "MERGED"}, merged_heads=[a["branch"]], open_prs=[])
        rc, out, err = w.switch(ja, cwd=b["worktree"])
        rec = w.job(ja)
        # Kills: dropping the `blocked` test in choose (a landed branch is refused for it, as for a paused job); dropping the `_landed`
        # test (a blocked job with a live branch would be given a new one); not clearing `own` (the landed branch is kept).
        check("a blocked job whose branch landed is started on a new branch off main, recorded in place of the landed one",
              rc == 0 and rec["state"] == "active" and rec["branch"] not in (None, a["branch"], mine) and os.path.isdir(rec["worktree"])
              and subprocess.run(["git", "-C", rec["worktree"], "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip() == rec["branch"],
              out + err + repr(rec))
        w, ((ja, a), (jb, b)) = two_with_branches()
        w.sw("start", ja)
        gh_says({"o/r#5": "MERGED"}, open_prs=[])
        rc, out, err = w.sw("block", ja, "--on", "pr:o/r#5")
        assert rc == 0, out + err
        rc, out, err = w.switch(ja, cwd=b["worktree"])
        check("…while a blocked job whose branch did not land resumes on it (the positive control)",
              rc == 0 and w.job(ja)["branch"] == a["branch"], out + err + repr(w.job(ja)))

        print("…--repoint: a paused job whose branch landed goes to the one open pull request (j641)")
        pr40 = {"number": 40, "headRefName": mine, "isDraft": False}
        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
        rec = w.job(ja)
        # Kills: dropping the flag test in _resume (the refusal case above then fails the other way: without the flag it would re-point);
        # leaving the branch/worktree fields at the landed ones (the three field checks); not routing through the R4 row (state check).
        check("--repoint with one open pull request takes the job: active, on the open pull request's branch, in its worktree",
              rc == 0 and rec["state"] == "active" and rec["branch"] == mine and rec["worktree"] != a["worktree"]
              and rec["working_copy"] == rec["worktree"] and os.path.isdir(rec["worktree"])
              and subprocess.run(["git", "-C", rec["worktree"], "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip() == mine
              and a["branch"] in out + err and "#40" in out, out + err + repr(rec))
        rc, out, err = w.switch(jb, cwd=b["worktree"])
        check("…the other paused job is untouched by it", w.job(jb)["branch"] == b["branch"] and w.job(jb)["state"] == "paused", out + err)

        for label, prs, said in (("no open pull request", [], "0 open pull requests"),
                                 ("two open pull requests", [pr40, {"number": 41, "headRefName": f"{me}/feat/other", "isDraft": False}],
                                  "2 open pull requests")):
            w, ((ja, a), (jb, b)) = two_with_branches()
            gh_says(merged_heads=[a["branch"]], open_prs=prs)
            rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
            # Kills: taking prs[0] without counting (two), or the empty list as a fallback to a new branch (none).
            check(f"--repoint with {label} is refused as without the flag, and says how many; the record is as it was",
                  rc == 1 and "landed" in err and said in err and w.job(ja)["branch"] == a["branch"] and w.job(ja)["state"] == "paused"
                  and w.job(ja)["worktree"] == a["worktree"], out + err + repr(w.job(ja)))

        # F1: the open pull request's branch is recorded by another open job (jc took it as a job with no branch): taken, and said.
        w, ((ja, a), (jb, b)) = two_with_branches()
        jc = w.add("gamma")
        rc, out, err = w.switch(jc, cwd=b["worktree"])
        assert rc == 0 and w.job(jc)["branch"] == mine, out + err
        w.sw("pause", jc, "later", cwd=w.job(jc)["worktree"])
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
        # Kills: dropping the sharing note (the output and the log).
        check("--repoint onto a branch another open job records takes it and names that job",
              rc == 0 and w.job(ja)["branch"] == mine and f"{jc} also record" in out and f"also recorded by {jc}" in w.job(ja)["log"][-1].get("note", ""),
              out + err + repr(w.job(ja)))

        # F2: a pull request that cannot take commits.
        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        row_over[40] = {"ok": True, "state": "open", "armed": "unarmed", "work": 16, "branch_work": 16}
        try:
            rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
        finally:
            row_over.pop(40, None)
        # Kills: deleting the `why is not None` raise in _repoint.
        check("--repoint onto a pull request that cannot take commits is refused, saying why; the record is as it was",
              rc == 1 and "holds 16 work commits" in err and "landed" in err and w.job(ja)["branch"] == a["branch"] and w.job(ja)["state"] == "paused",
              out + err + repr(w.job(ja)))

        # j104: an armed pull request that is held (in no merge queue) takes the re-point and says the push disarms it; a queued one does not.
        api_says.update(WORKFLOW)
        for armed, taken in (("armed", True), ("queued", False), ("unarmed", True)):
            w, ((ja, a), (jb, b)) = two_with_branches()
            gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
            row_over[40] = {"ok": True, "state": "open", "armed": armed, "work": 3, "branch_work": 3}
            try:
                rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
            finally:
                row_over.pop(40, None)
            if taken:
                # Kills: the `held_ok` allowance in _judge (armed refused); the armed note in _repoint (said only when armed).
                check(f"--repoint onto a {armed} pull request takes the job" + (" and says the first push disarms it" if armed == "armed" else " without that note"),
                      rc == 0 and w.job(ja)["branch"] == mine and w.job(ja)["state"] == "active"
                      and (("first push disarms it" in out) == (armed == "armed")), out + err + repr(w.job(ja)))
            else:
                # Kills: letting held_ok pass any state but armed (a queued pull request races the queue).
                check("--repoint onto a queued pull request is refused, saying it is queued; the record is as it was",
                      rc == 1 and "is queued" in err and w.job(ja)["branch"] == a["branch"] and w.job(ja)["state"] == "paused", out + err + repr(w.job(ja)))

        api_says.clear()
        # j105: an armed pull request is kept only where the repository disarms on push; anywhere else, or unread, --repoint refuses as before.
        for label, says, taken in (
                ("the workflow on the default branch", WORKFLOW, True),
                ("a ruleset requiring fabric/armed", RULE, True),
                ("a ruleset requiring only ci-ok", {"rules/branches/": [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "ci-ok"}]}}]}, False),
                ("neither", {"rules/branches/": []}, False),
                ("a workflow answer that is not a file", {"contents/": [{"type": "file"}], "rules/branches/": []}, False),
                ("neither readable", {"contents/": gh_error("gh api GET x", "HTTP 500", status=500), "rules/branches/": gh_error("gh api GET y", "HTTP 403", status=403)}, False),
                ("the workflow unreadable and the rules not a list", {"contents/": gh_error("gh api GET x", "HTTP 500", status=500), "rules/branches/": {"message": "x"}}, False),
                ("the workflow unreadable, the rule present", {"contents/": gh_error("gh api GET x", "HTTP 500", status=500), **RULE}, True)):
            w, ((ja, a), (jb, b)) = two_with_branches()
            gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
            row_over[40] = {"ok": True, "state": "open", "armed": "armed", "work": 3, "branch_work": 3}
            api_says.clear()
            api_says.update(says)
            try:
                rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
            finally:
                row_over.pop(40, None)
                api_says.clear()
            if taken:
                # Kills: the 404 for the workflow ending the search (the rule never read); an any() turned all().
                check(f"--repoint onto an armed pull request takes the job where the repository has {label}",
                      rc == 0 and w.job(ja)["branch"] == mine and "first push disarms it" in out, out + err + repr(w.job(ja)))
            else:
                # Kills: deleting the _no_disarm refusal; reading an unreadable answer as "does"; matching any required context.
                check(f"--repoint onto an armed pull request is refused where the repository has {label}, naming why; the record is as it was",
                      rc == 1 and "not known to disarm" in err and w.job(ja)["branch"] == a["branch"] and w.job(ja)["state"] == "paused"
                      and "first push disarms it" not in out, out + err + repr(w.job(ja)))
        # The check is asked of an armed pull request only: an unarmed one makes no call (a rate-limited gh must not refuse it).
        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        row_over[40] = {"ok": True, "state": "open", "armed": "unarmed", "work": 3, "branch_work": 3}
        del api_asked[:]
        try:
            rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
        finally:
            row_over.pop(40, None)
        # Kills: calling _no_disarm for every pull request.
        check("--repoint onto an unarmed pull request asks the repository nothing", rc == 0 and not api_asked, out + err + repr(api_asked))

        # F1 of the review: the scripted caller reads the armed warning in --json too.
        api_says.update(WORKFLOW)
        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        row_over[40] = {"ok": True, "state": "open", "armed": "armed", "work": 3, "branch_work": 3}
        try:
            rc, out, err = w.switch(ja, "--repoint", "--json", cwd=b["worktree"])
        finally:
            row_over.pop(40, None)
        # Kills: dropping "note" from the --json object.
        api_says.clear()
        branching.vcs.gh.api = real_api
        check("--repoint --json onto an armed pull request carries the note that it is armed and the first push disarms it",
              rc == 0 and "first push disarms it" in json.loads(out).get("note", ""), out + err)

        # Without the flag, a job with no branch is not put on an armed pull request: through `choose`, the real _addable.
        w, ((ja, a), (jb, b)) = two_with_branches()
        jc = w.add("gamma")
        row_over[40] = {"ok": True, "state": "open", "armed": "armed", "work": 3, "branch_work": 3}
        stubbed, branching._addable = branching._addable, real_addable
        try:
            rc, out, err = w.switch(jc, cwd=b["worktree"])
        finally:
            branching._addable = stubbed
            row_over.pop(40, None)
        # Kills: _addable (choose's judge) passing held_ok=True.
        check("a job with no branch is not put on an armed pull request without --repoint: it gets a branch of its own",
              rc == 0 and w.job(jc)["branch"] not in (None, mine), out + err + repr(w.job(jc)))

        # F6: --json carries the sharing jobs for a plain open-pull-request switch too (two jobs with no branch, one pull request).
        w, ((ja, a), (jb, b)) = two_with_branches()
        jc, jd = w.add("gamma"), w.add("delta")
        rc, out, err = w.switch(jc, cwd=b["worktree"])
        assert rc == 0 and w.job(jc)["branch"] == mine, out + err
        w.sw("pause", jc, "later", cwd=w.job(jc)["worktree"])
        rc, out, err = w.switch(jd, "--json", cwd=w.job(jc)["worktree"])
        # Kills: computing `sharing` only for a re-point.
        check("a plain switch onto the open pull request's branch names the job that already records it in --json",
              rc == 0 and json.loads(out).get("sharing") == [jc], out + err)


        # F6: the sharing jobs are in --json too, as a list (empty when none).
        w, ((ja, a), (jb, b)) = two_with_branches()
        jc = w.add("gamma")
        rc, out, err = w.switch(jc, cwd=b["worktree"])
        assert rc == 0, out + err
        w.sw("pause", jc, "later", cwd=w.job(jc)["worktree"])
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        rc, out, err = w.switch(ja, "--repoint", "--json", cwd=b["worktree"])
        # Kills: dropping "sharing" from the JSON object.
        check("--repoint --json names the jobs that also record the branch",
              rc == 0 and json.loads(out).get("sharing") == [jc], out + err)
        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        rc, out, err = w.switch(ja, "--repoint", "--json", cwd=b["worktree"])
        check("…and an empty list when none does (the positive control)", rc == 0 and json.loads(out).get("sharing") == [], out + err)

        # F5: the job stopped being paused while the branch was prepared (after `choose`, before the lock).
        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        real_choose = sys.modules["fabric_jobs"].verbs.choose

        def blocking(job, **kw):
            made = real_choose(job, **kw)
            w.sw("block", ja, "owner: a decision")
            return made
        sys.modules["fabric_jobs"].verbs.choose = blocking
        try:
            rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
        finally:
            sys.modules["fabric_jobs"].verbs.choose = real_choose
        # Kills: deleting the `choice.repointed and job["state"] != "paused"` raise in switch_job's commit.
        check("--repoint on a job that stopped being paused while the branch was prepared is refused under the lock; the record is as the block left it",
              rc == 1 and "now, not paused" in err and w.job(ja)["state"] == "blocked" and w.job(ja)["branch"] == a["branch"], out + err + repr(w.job(ja)))

        # F2/F3: a job that is not paused.
        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        w.sw("block", ja, "owner: a decision")
        rc, out, err = w.switch(ja, "--repoint", cwd=b["worktree"])
        # Kills: `if repoint:` without the paused test; and the missing explanation.
        check("--repoint on a job that is not paused is refused as a landed branch and says the flag applies to a paused job only",
              rc == 1 and "landed" in err and "applies only to a paused job" in err and w.job(ja)["branch"] == a["branch"] and w.job(ja)["state"] == "blocked",
              out + err + repr(w.job(ja)))

        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[a["branch"]], open_prs=[pr40])
        rc, out, err = w.switch(ja, cwd=b["worktree"])
        # Kills: making the re-point the default (no flag).
        check("without --repoint the landed branch is refused as before, and the flag is offered",
              rc == 1 and "landed" in err and "--repoint" in err and w.job(ja)["branch"] == a["branch"], out + err)
        rc, out, err = w.switch(jb, "--repoint", cwd=b["worktree"])
        check("--repoint on a paused job whose branch did not land changes nothing (the positive control)",
              rc == 0 and w.job(jb)["branch"] == b["branch"], out + err + repr(w.job(jb)))

        w, ((ja, a), (jb, b)) = two_with_branches()
        gitc(w.repo, "worktree", "remove", "--force", b["worktree"])
        gitc(w.repo, "branch", "-q", "-D", b["branch"])
        gitc(w.repo, "push", "-q", "origin", "--delete", b["branch"])
        gitc(w.repo, "fetch", "-q", "--prune", "origin")
        rc, out, err = w.switch(jb, cwd=a["worktree"])
        check("a recorded branch on neither this clone nor origin is refused and said, not replaced",
              rc == 1 and "neither this clone nor origin" in err and w.job(jb)["branch"] == b["branch"] and w.job(jb)["state"] == "paused",
              out + err + repr(w.job(jb)))

        w, ((ja, a), (jb, b)) = two_with_branches()
        gh_says(merged_heads=[b["branch"]], open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        gitc(w.repo, "worktree", "remove", "--force", b["worktree"])
        gitc(w.repo, "branch", "-q", "-D", b["branch"])
        gitc(w.repo, "push", "-q", "origin", "--delete", b["branch"])
        gitc(w.repo, "fetch", "-q", "--prune", "origin")
        rc, out, err = w.switch(jb, cwd=a["worktree"])
        check("a recorded branch that landed and was then deleted is said to have landed, not to be restored",
              rc == 1 and "landed" in err and "restore" not in err and w.job(jb)["branch"] == b["branch"], out + err)

        for how in ("git worktree remove", "directory deleted"):
            w, ((ja, a), (jb, b)) = two_with_branches()
            if how == "git worktree remove":
                gitc(w.repo, "worktree", "remove", "--force", b["worktree"])
            else:
                shutil.rmtree(b["worktree"])
            rc, out, err = w.switch(jb, cwd=a["worktree"])
            check(f"a worktree gone ({how}) is made again from the recorded branch, at the recorded place",
                  rc == 0 and w.job(jb)["branch"] == b["branch"] and w.job(jb)["worktree"] == b["worktree"]
                  and os.path.isdir(b["worktree"]) and subprocess.run(["git", "-C", b["worktree"], "rev-parse", "--abbrev-ref", "HEAD"],
                                                                      capture_output=True, text=True).stdout.strip() == b["branch"],
                  out + err + repr(w.job(jb)))

        print("…an open pull request of this login, when it is still addable")
        w = World()
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "on the pull request"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
        tip = advance_default(w)
        gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}, {"number": 41, "headRefName": "someone/else/feat/x", "isDraft": False}])
        j1 = w.working("done before")
        w.sw("drop", j1, "x")
        j2 = w.add("the next piece")
        rc, out, err = w.switch()
        wt = w.job(j2).get("worktree")
        merged_in = subprocess.run(["git", "-C", wt or w.repo, "merge-base", "--is-ancestor", tip, "HEAD"]).returncode == 0 if wt else False
        check("the next job goes on that pull request's branch, with the default merged in first", rc == 0 and w.job(j2).get("branch") == mine
              and merged_in and f"{mine} (your open pull request #40" in out, out + err + repr(w.job(j2)))
        check("…in a worktree beside the working copy, the working copy untouched",
              wt == f"{w.repo}-earlier" and subprocess.run(["git", "-C", w.repo, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip() == "main", wt)

        print("…not when the job's working copy is a worktree on another login's branch (j294): that branch, whatever pull requests this login has")
        theirs = "peer/other/feat/their-work"

        def foreign_world(checkout: str):
            w = World()
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", theirs], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "their work"], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", theirs], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
            where = w.repo + "-theirs"
            if checkout == "worktree":
                subprocess.run(["git", "-C", w.repo, "worktree", "add", "-q", where, theirs], check=True, env=git_env())
            elif checkout == "main":
                where = w.repo
                subprocess.run(["git", "-C", w.repo, "checkout", "-q", theirs], check=True, env=git_env())
            elif checkout == "detached":
                subprocess.run(["git", "-C", w.repo, "worktree", "add", "-q", "--detach", where, theirs], check=True, env=git_env())
            elif checkout == "scratch":
                subprocess.run(["git", "-C", w.repo, "worktree", "add", "-q", where, "main", "-b", "release/2026/12"], check=True, env=git_env())
            else:
                subprocess.run(["git", "-C", w.repo, "worktree", "add", "-q", where, "main", "-b", f"{host}/{login}/feat/wt"], check=True, env=git_env())
            gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
            rc, out, err = w.sw("add", "supply onto their branch", "--working-copy", where)
            assert rc == 0, err
            return w, where, out.split()[1]

        w, where, j1 = foreign_world("worktree")
        rc, out, err = w.switch(j1)
        check("a job whose working copy is a worktree on another login's branch is switched onto that branch and worktree, not onto the open pull request",
              rc == 0 and w.job(j1).get("branch") == theirs and os.path.realpath(w.job(j1).get("worktree") or "") == os.path.realpath(where)
              and "the branch the working copy has checked out" in out, out + err + repr(w.job(j1)))
        w, where, j1 = foreign_world("own")
        rc, out, err = w.switch(j1)
        check("positive control: the same job on a worktree of a branch of this login's own gets the open pull request",
              rc == 0 and w.job(j1).get("branch") == mine, out + err + repr(w.job(j1)))
        w, where, j1 = foreign_world("scratch")
        rc, out, err = w.switch(j1)
        check("a worktree on a branch named as no login's is not another login's work: the open pull request",
              rc == 0 and w.job(j1).get("branch") == mine, out + err + repr(w.job(j1)))
        w, where, j1 = foreign_world("detached")
        rc, out, err = w.switch(j1)
        check("a detached HEAD names no branch: the open pull request",
              rc == 0 and w.job(j1).get("branch") == mine, out + err + repr(w.job(j1)))
        w, where, j1 = foreign_world("main")
        rc, out, err = w.switch(j1)
        check("a main checkout on another login's branch is not read as the job's aim: the open pull request",
              rc == 0 and w.job(j1).get("branch") == mine, out + err + repr(w.job(j1)))
        w, where, j1 = foreign_world("worktree")
        gh_says(merged_heads=[theirs], open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        rc, out, err = w.switch(j1)
        check("a checked-out branch a pull request landed is refused, never replaced by the open pull request",
              rc != 0 and "landed" in err and not w.job(j1).get("branch"), out + err + repr(w.job(j1)))

        def conflicting_world(worked: bool, reason: str = "x"):
            w = World()
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "on the pull request"], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
            other = other_clone(w)
            with open(os.path.join(other, "f.txt"), "w") as fh:
                fh.write("default")
            subprocess.run(["git", "-C", other, "add", "f.txt"], check=True, env=git_env())
            subprocess.run(["git", "-C", other, "commit", "-q", "-m", "default adds f"], check=True, env=git_env())
            subprocess.run(["git", "-C", other, "push", "-q", "origin", "main"], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", mine], check=True, env=git_env())
            with open(os.path.join(w.repo, "f.txt"), "w") as fh:
                fh.write("branch")
            subprocess.run(["git", "-C", w.repo, "add", "f.txt"], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "commit", "-q", "-m", "branch adds f"], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
            subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
            gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
            j1 = w.working("done before") if worked else None
            if worked:
                w.sw("drop", j1, reason)
            return w, w.add("the next piece")

        w, j2 = conflicting_world(True)
        rc, out, err = w.switch()
        wt = f"{w.repo}-earlier"
        check("a default branch that does not merge cleanly is handed to the fresh session: job started, merge undone, fabric-fresh printed",
              rc == 0 and "does not merge into" in out and f"fabric-fresh --job {j2}" in out and w.job(j2)["state"] == "active"
              and w.job(j2).get("branch") == mine and w.job(j2).get("worktree") == wt
              and subprocess.run(["git", "-C", wt, "status", "--porcelain"], capture_output=True, text=True).stdout == ""
              and subprocess.run(["git", "-C", wt, "rev-parse", "-q", "--verify", "MERGE_HEAD"], capture_output=True).returncode != 0
              , out + err)

        check("...the job's log says which ref conflicts, and the printed merge names it",
              "origin/main conflicts: merge it first" in json.dumps(w.job(j2)["log"]) and f"git merge origin/main in {wt}" in out, out + repr(w.job(j2)))

        # The launcher's prompt carries the first 400 characters of the last note (launcher/session.py); the left job's drop reason is
        # free text, so the instruction must stand before it.
        w_long, j2_long = conflicting_world(True, "r" * 600)
        rc, out, err = w_long.switch()
        prompt_part = " ".join(str(w_long.job(j2_long)["log"][-1]["note"]).split())[:400]
        check("...and stays inside the 400 characters of the prompt when the job just left was dropped with a long reason",
              rc == 0 and prompt_part.startswith("origin/main conflicts: merge it first"), out + err + prompt_part)
        w, j2 = conflicting_world(False)
        # Standing inside the job's own worktree, a session that worked no job would be told "continue here" for any other branch: only
        # the conflict makes it fresh. The worktree is made first, as `_checkout` reuses a worktree the branch already has.
        inside = f"{w.repo}-earlier"
        subprocess.run(["git", "-C", w.repo, "worktree", "add", "-q", inside, mine], check=True, env=git_env())
        rc, out, err = w.switch("--json", cwd=inside)
        said = json.loads(out) if rc == 0 else {}
        check("a session that worked no job and stands inside the job's copy is still told fresh, reason conflict",
              rc == 0 and said.get("fresh") is True and said.get("reason") == "conflict" and w.job(j2)["state"] == "active", out + err)
        w, j2 = conflicting_world(True)
        branching = sys.modules["fabric_jobs"].branching
        real_up = branching.bring_up_to_date

        def trunk_conflicts(wc, branch, default):
            with contextlib.suppress(branching.MergeConflict):
                real_up(wc, branch, default)       # makes the real worktree; the conflict is then said of a default that is not main
            raise branching.MergeConflict("origin/trunk does not merge", branching._checkout(wc, branch), "origin/trunk")
        with mock.patch.object(branching, "bring_up_to_date", trunk_conflicts):
            rc, out, err = w.switch()
        check("the merge the fresh session is told to make names the ref that conflicted, not main",
              rc == 0 and "git merge origin/trunk in" in out and "git merge origin/main" not in out, f"rc={rc} out={out!r} err={err!r}")
        w, j2 = conflicting_world(True)
        real_run = sys.modules["fabric_jobs"].vcs.run

        def abort_fails(repo, *args, **kw):
            if args[:2] == ("merge", "--abort"):
                return subprocess.CompletedProcess(args, 1, "", "")
            return real_run(repo, *args, **kw)
        with mock.patch.object(sys.modules["fabric_jobs"].vcs, "run", abort_fails):
            rc, out, err = w.switch()
        check("a merge that cannot be undone is refused, never handed on half-merged: the job stays queued",
              rc == 1 and "could NOT be undone" in err and w.job(j2)["state"] == "queued", out + err)

        print("…not addable: blocked on it when the job needs it merged, else a new branch")
        w = World()
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "queued"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
        gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        counted[40] = f"{jobs_world.GH_REPO}#40 is armed"
        j1 = w.working("done before")
        w.sw("drop", j1, "x")
        j2 = w.add("depends on the pull request")
        j3 = w.add("independent")
        rc, out, err = w.switch(j2, "--needs-merged")
        check("it needs the pull request merged and the pull request cannot take more: blocked on it, nothing started",
              rc == 0 and w.job(j2)["state"] == "blocked" and w.job(j2)["blockers"] == [f"pr:{jobs_world.GH_REPO}#40"]
              and "fabric-fresh" not in out and "armed" in out, out + err + repr(w.job(j2)))
        w.memory()
        rc, out, err = w.switch(j3)
        check("otherwise a new branch off the default", rc == 0 and w.job(j3)["branch"].startswith(f"{host}/{login}/feat/{j3}-") , out + err)
        counted[40] = f"{jobs_world.GH_REPO}#40 holds 16 work commits"
        w2 = World()
        subprocess.run(["git", "-C", w2.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w2.repo, "push", "-q", "origin", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w2.repo, "checkout", "-q", "main"], check=True, env=git_env())
        gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        a = w2.working("done before")
        w2.sw("drop", a, "x")
        b = w2.add("a piece that does not need it")
        rc, out, err = w2.switch()
        check("a full pull request is not added to: a new branch", rc == 0 and w2.job(b)["branch"] != mine and w2.job(b)["branch"].startswith(f"{host}/{login}/feat/"), out + err)

        w = World()
        gh_says(open_prs=[{"number": 40, "headRefName": f"{host}/{login}/feat/a", "isDraft": False}, {"number": 41, "headRefName": f"{host}/{login}/feat/b", "isDraft": False}])
        j1 = w.add("two open")
        rc, out, err = w.switch()
        check("two open pull requests of this login are refused, named: the choice is not guessed", rc == 1 and "#40, #41" in err and w.job(j1)["state"] == "queued", err)

        print("never behind the default branch, and the unknown stays unknown")
        w = World()
        subprocess.run(["git", "-C", w.repo, "remote", "remove", "origin"], check=True, env=git_env())
        j1 = w.add("no origin")
        rc, out, err = w.switch()
        check("a working copy with no reachable origin cannot choose a branch: refused, nothing started", rc == 1 and "could not be chosen" in err
              and w.job(j1)["state"] == "queued", err)
        w = World()
        j1 = w.add("job")
        doc_path = os.path.join(w.state, "agents", login, "jobs.json")
        doc = json.load(open(doc_path))
        doc["jobs"][0]["working_copy"] = None
        json.dump(doc, open(doc_path, "w"))
        rc, out, err = w.switch()
        check("a job with no working copy is refused, said", rc == 1 and "no working copy" in err, err)

        w = World()
        j1 = w.add("bad row")
        w.switch()
        w.sw("drop", j1, "done")
        w.add("n")
        w.journal(("in", request(RID, "no")))       # makes the journal exist
        path = episodic_cli(["where"])[1].strip()
        conn = sqlite3.connect(path)
        conn.execute("UPDATE episodes SET metadata_json='not json', recorded_at='2099-01-01T00:00:00Z' WHERE message_id=?", (RID,))
        conn.commit()
        conn.close()
        rc, out, err = w.switch()
        check("a journal row whose metadata cannot be read is owed, never let through", rc == 1 and RID in err and "could not be read" in err, err)
        w.journal(("out", answer("01a12bae-0000-7000-8000-000000000011", RID)))
        rc, out, err = w.switch()
        check("…and answering it clears it, as it does any other (the positive control)", rc == 0, err)

        def broken_row(metadata: str | None, recorded: str) -> World:
            """A world whose journal holds one inbound request with `metadata` as its metadata_json, journaled at `recorded`."""
            w = World()
            j = w.add("bad row")
            w.switch()
            w.sw("drop", j, "done")
            w.add("n")
            w.journal(("in", request(RID, "yes")))
            conn = sqlite3.connect(episodic_cli(["where"])[1].strip())
            if metadata is None:      # keep the metadata the journal wrote: only the receipt time is broken
                conn.execute("UPDATE episodes SET recorded_at=? WHERE message_id=?", (recorded, RID))
            else:
                conn.execute("UPDATE episodes SET metadata_json=?, recorded_at=? WHERE message_id=?", (metadata, recorded, RID))
            conn.commit()
            conn.close()
            return w
        rc, out, err = broken_row("not json", "2000-01-01T00:00:00Z").switch()
        check("a row whose metadata cannot be read, journaled before the job, is outside its window", rc == 0, err)
        rc, out, err = broken_row("[1]", "2099-01-01T00:00:00Z").switch()
        check("metadata that parses but is no object is as unreadable: owed", rc == 1 and RID in err and "could not be read" in err, err)

        rc, out, err = broken_row(None, "not a time").switch()
        check("a readable row with no usable receipt time is owed, and the refusal names its subject",
              rc == 1 and RID in err and "receipt time could not be read" in err and "please do" in err, err)
        rc, out, err = broken_row(None, "2000-01-01T00:00:00Z").switch()
        check("…and the same row with a usable time, before the job, is outside its window (the positive control)", rc == 0, err)

        print("blocked_on owner's decision, a dangling link in memory, a repeated pull request")
        w = World()
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
        gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        counted[40] = f"{jobs_world.GH_REPO}#40 is armed"
        j1 = w.working("waits for the owner")
        w.sw("block", j1, "owner: which design")
        rc, out, err = w.switch(j1, "--needs-merged")
        check("a job blocked on an owner's decision is not also blocked on a pull request: refused, unchanged",
              rc == 1 and "nothing can check" in err and w.job(j1)["blocked_on"] == "owner: which design" and "blockers" not in w.job(j1), err)
        w2 = World()
        subprocess.run(["git", "-C", w2.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w2.repo, "push", "-q", "origin", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w2.repo, "checkout", "-q", "main"], check=True, env=git_env())
        gh_says({"o/r#5": "OPEN"}, open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        k = w2.working("twice")
        w2.sw("block", k, "--on", "pr:o/r#5")
        w2.switch(k, "--needs-merged")
        w2.memory()
        w2.switch(k, "--needs-merged")
        check("the same pull request added twice is said once", w2.job(k)["blocked_on"].count(f"pr:{jobs_world.GH_REPO}#40") == 1, w2.job(k)["blocked_on"])
        counted.clear()
        w = World()
        j1 = w.working("memory with a dangling link")
        w.sw("drop", j1, "x")
        w.add("n")
        mem = os.path.join(home, ".claude", "projects", jobs_world.re.sub(r"[^A-Za-z0-9]", "-", w.repo), "memory")
        os.symlink(os.path.join(tmp, "nowhere"), os.path.join(mem, "dangling.md"))
        rc, out, err = w.switch()
        check("a dangling link in the memory directory is not a change and not a failure", rc == 0, err)

        print("leaving a job clears its worktree's cargo targets (j75): only that worktree, never a held, live, linked or configured-out one")
        import fcntl

        def cargo_job(w: World, *layout: str) -> tuple[str, str]:
            """A job started with a worktree of its own (under the home, which the step requires) holding `layout`: a path ending
            in / is a directory with a file in it, else a file."""
            j = w.add("with a build")
            assert w.switch()[0] == 0
            left = w.job(j)["worktree"]
            for rel in layout:
                path = os.path.join(left, rel)
                os.makedirs(os.path.dirname(path) if not rel.endswith("/") else path, exist_ok=True)
                if not rel.endswith("/"):
                    with open(path, "w") as fh:
                        fh.write("x" * 2048)
            commit_all(left)
            return j, left

        def commit_all(left: str) -> None:
            """What a real checkout has: the sources committed, the build output ignored (a settled job has no uncommitted change)."""
            with open(os.path.join(left, ".gitignore"), "w") as fh:
                fh.write("target\n")
            git_in(left, "add", "-A")
            git_in(left, "commit", "-q", "-m", "sources")

        def leave(w: World, j: str, how: str = "drop", *flags: str) -> tuple[int, str, str]:
            if how == "drop":
                assert w.sw("drop", j, "x")[0] == 0
            else:
                left = w.job(j)["worktree"]
                branch = w.job(j)["branch"]
                git_in(left, "push", "-q", "origin", f"HEAD:{branch}")
                git_in(left, "fetch", "-q", "origin")
                assert w.sw("pause", j, "later")[0] == 0
            nxt = w.add("next one")
            return w.switch(nxt, *flags)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o", "app/Cargo.toml", "app/target/release/x", "docs/target/y", "a/b/c/Cargo.toml", "a/b/c/target/z", "a/b/c/d/Cargo.toml", "a/b/c/d/target/z")
        rc, out, err = leave(w, j)
        check("a target beside a Cargo.toml is removed, at the top and below, and said with its size",
              rc == 0 and not os.path.exists(os.path.join(left, "target")) and not os.path.exists(os.path.join(left, "app", "target"))
              and re.search(rf"removed {re.escape(left)}/target \(\d+(\.\d)? (B|KB)\)", out) and f"removed {left}/app/target" in out, out + err)
        check("…a target at the 4th level is removed, one at the 5th is kept",
              not os.path.exists(os.path.join(left, "a/b/c/target")) and os.path.exists(os.path.join(left, "a/b/c/d/target/z")), out + err)
        check("…a target beside no Cargo.toml, and one deeper than 4 levels, stay; so does the source",
              os.path.exists(os.path.join(left, "docs", "target", "y")) and os.path.exists(os.path.join(left, "a/b/c/d/target/z"))
              and os.path.exists(os.path.join(left, "Cargo.toml")), out + err)

        # The registry names each project by its remotes (tools/fabric/workingcopy.py); a stripped tree holds none (ADR-045 §5 rule 3),
        # so the cases below that match a checkout to its project read this operator's.
        project_operator = os.path.join(tmp, "project-operator")
        write_registry(os.path.join(project_operator, "projects"), {"projects": {
            "agent-fabric": {"remotes": ["git@github.com:BlueTeam-OU/agent-fabric.git", "https://github.com/BlueTeam-OU/agent-fabric",
                                         "git@github.com:gzapi-org/agent-fabric.git", "https://github.com/gzapi-org/agent-fabric"]},
            "gzapp": {"remotes": ["git@github.com:gzapi-org/gzapp.git", "https://github.com/gzapi-org/gzapp"]}}})
        os.environ["AGENT_FABRIC_OPERATOR"] = project_operator
        print("a job is never bound to another repository's branch or worktree (j164)")
        w = World()
        other = jobs_world.seeded(os.path.join(tmp, f"other{w.n}"), origins)      # a clone of another project, the session's directory
        git_in(other, "checkout", "-q", "-b", "elsewhere/j168")
        mine_job = w.working("a job of this project")
        rc, out, err = w.sw("pause", mine_job, "later", cwd=other)
        rec = w.job(mine_job)
        check("pause run in another repository's checkout does not record its branch or worktree",
              rc == 0 and not rec.get("branch") and not rec.get("worktree") and rec["working_copy"] == w.repo, out + err)
        rc, out, err = w.switch(mine_job)
        check("…so switch gives it a branch and worktree of its own repository (the working copy follows its worktree as j474 made it, never the other project's)",
              rc == 0 and w.job(mine_job)["branch"] != "elsewhere/j168" and w.job(mine_job)["worktree"].startswith(w.repo) and w.job(mine_job)["working_copy"] == w.job(mine_job)["worktree"], (out + err, w.job(mine_job)["working_copy"], w.repo))
        w.sw("pause", mine_job, "again", cwd=w.job(mine_job)["worktree"])
        check("control: a pause run in the job's own checkout still records its branch",
              w.job(mine_job)["branch"] and w.job(mine_job)["worktree"].startswith(w.repo), w.job(mine_job))
        stray = w.add("recorded elsewhere")
        jpath = os.path.join(w.state, "agents", login, "jobs.json")
        doc = json.load(open(jpath))
        rec = next(x for x in doc["jobs"] if x["id"] == stray)
        rec["branch"], rec["worktree"] = "elsewhere/j168", other
        json.dump(doc, open(jpath, "w"))
        rc, out, err = w.switch(stray)
        check("a job that already records another repository's checkout is refused, naming the repair, and left as it was",
              rc == 1 and "another repository" in err and "--forget-checkout" in err and w.job(stray)["state"] == "queued", out + err)
        # The shape a pause before j164 actually wrote: lifecycle copies the worktree over the working copy, so the record agrees with
        # itself and only the registry says the checkout is another project's.
        bare_of_other = subprocess.run(["git", "-C", other, "remote", "get-url", "origin"], check=True, env=git_env(), capture_output=True, text=True).stdout.strip()
        git_in(other, "remote", "set-url", "origin", "https://github.com/gzapi-org/gzapp.git")
        git_in(other, "config", f"url.{bare_of_other}.insteadOf", "https://github.com/gzapi-org/gzapp.git")      # fetch stays local
        poisoned = w.add("poisoned working copy too")
        doc = json.load(open(jpath))
        rec = next(x for x in doc["jobs"] if x["id"] == poisoned)
        rec["project"], rec["branch"], rec["worktree"], rec["working_copy"] = "agent-fabric", "elsewhere/j168", other, other
        json.dump(doc, open(jpath, "w"))
        rc, out, err = w.switch(poisoned)
        check("a job whose working copy was overwritten with the foreign worktree is refused too, by the registry's repository for its project",
              rc == 1 and "another repository" in err and w.job(poisoned)["state"] == "queued", out + err)
        rc, out, err = w.sw("project", mine_job, "agent-fabric", "--working-copy", other, "--forget-checkout")
        check("--forget-checkout with a DIR that is another project's checkout is refused, and the job's own branch and worktree are kept",
              rc == 1 and w.job(mine_job).get("branch") and w.job(mine_job).get("worktree") and "not a checkout of agent-fabric" in err, out + err)
        rc, out, err = w.switch(poisoned)
        check("…the refusal for it asks for a checkout of the project, never names the foreign DIR as the repair (that command is refused)",
              rc == 1 and "<a checkout of agent-fabric>" in err and f"--working-copy {other} " not in err, err)
        cop = sys.modules["fabric_jobs"].branching.checkout_of_project
        probe = os.path.join(tmp, f"probe{w.n}")
        subprocess.run(["git", "init", "-q", probe], check=True, env=git_env())
        def origin_is(url: str, alias: tuple[str, str] | None = None) -> bool | None:
            subprocess.run(["git", "-C", probe, "remote", "remove", "origin"], env=git_env(), capture_output=True)
            subprocess.run(["git", "-C", probe, "remote", "add", "origin", url], check=True, env=git_env())
            if alias:
                subprocess.run(["git", "-C", probe, "config", f"url.{alias[1]}.insteadOf", alias[0]], check=True, env=git_env())
            return cop(probe, "agent-fabric")
        check("a checkout of the project is known as it whatever listed remote or alias its origin is, another registered project's is not, an unlisted one is unknown",
              [origin_is("https://github.com/BlueTeam-OU/agent-fabric.git"), origin_is("git@github.com:gzapi-org/agent-fabric.git"),
               origin_is("gh:BlueTeam-OU/agent-fabric", ("gh:", "https://github.com/")), origin_is("https://github.com/gzapi-org/gzapp.git"),
               origin_is("https://github.com/nobody/nothing.git")] == [True, True, True, False, None],
              [origin_is("https://github.com/BlueTeam-OU/agent-fabric.git"), origin_is("git@github.com:gzapi-org/agent-fabric.git")])
        rc, out, err = w.sw("project", poisoned, "agent-fabric", "--working-copy", w.repo, "--forget-checkout")
        check("…and what it forgot is named in the job's log",
              rc == 0 and "forgot branch elsewhere/j168 and worktree" in w.job(poisoned)["log"][-1]["note"], out + err + str(w.job(poisoned)["log"][-1]))
        rc, out, err = w.sw("project", stray, "agent-fabric", "--working-copy", w.repo, "--forget-checkout")
        check("--forget-checkout clears it", rc == 0 and not w.job(stray).get("branch") and not w.job(stray).get("worktree"), out + err)
        rc, out, err = w.sw("project", mine_job, "agent-fabric", "--working-copy", w.repo, "--forget-checkout")
        check("…and is refused for a job whose checkout is its own repository's (control)",
              rc == 1 and w.job(mine_job).get("branch"), out + err)
        # A job whose recorded id is no registry id (j154: "agent-fabric-settings" for settings-gzapi) holds its own checkout, which no
        # command could re-point: switch called it another repository's, project called its work that project's, forget refused it.
        print("a job recorded under an unregistered project id is repaired by project (j154)")
        rc, out, err = w.sw("add", "typo id", "--project", "agent-fabric-nope")
        check("add --project refuses an id the registry does not hold", rc == 1 and "not a project id" in err, out + err)
        rc, out, err = w.sw("project", mine_job, "agent-fabric-nope", "--working-copy", w.repo)
        check("project refuses an id the registry does not hold, and leaves the job as it was",
              rc == 1 and "not a project id" in err and w.job(mine_job).get("project") != "agent-fabric-nope", (out + err, w.job(mine_job)["project"]))
        bare_of_repo = subprocess.run(["git", "-C", w.repo, "remote", "get-url", "origin"], check=True, env=git_env(), capture_output=True, text=True).stdout.strip()
        git_in(w.repo, "remote", "set-url", "origin", "https://github.com/BlueTeam-OU/agent-fabric.git")
        git_in(w.repo, "config", f"url.{bare_of_repo}.insteadOf", "https://github.com/BlueTeam-OU/agent-fabric.git")      # fetch stays local
        unreg = w.working("recorded under a retired id")
        doc = json.load(open(jpath))
        rec = next(x for x in doc["jobs"] if x["id"] == unreg)
        rec["project"], rec["branch"], rec["worktree"] = "agent-fabric-retired", w.job(mine_job)["branch"], w.job(mine_job)["worktree"]
        json.dump(doc, open(jpath, "w"))
        rc, out, err = w.sw("project", unreg, "agent-fabric", "--working-copy", w.repo)
        check("project re-points a job holding its checkout when its recorded id is unregistered and the working copy is the target's repository",
              rc == 0 and w.job(unreg)["project"] == "agent-fabric" and w.job(unreg).get("branch"), (out + err, w.job(unreg)))
        def holding(title: str, project: str, worktree: str) -> str:
            """A job recorded under `project` that holds branch and worktree, as pause leaves one."""
            made = w.add(title)
            held_doc = json.load(open(jpath))
            rec = next(x for x in held_doc["jobs"] if x["id"] == made)
            rec["project"], rec["branch"], rec["worktree"] = project, w.job(mine_job)["branch"], worktree
            json.dump(held_doc, open(jpath, "w"))
            return made
        mine_tree = w.job(mine_job)["worktree"]
        # Each clause of the exception has the case that only it refuses: the same repository and the same target, so the one clause varies.
        wrong = holding("registered but wrong id, work held", "gzapp", mine_tree)
        rc, out, err = w.sw("project", wrong, "agent-fabric", "--working-copy", w.repo)
        check("control: a job whose recorded id IS registered is refused re-pointing, though its worktree is the working copy's repository (only the registry clause refuses it)",
              rc == 1 and "its work is in that project's checkout" in err and w.job(wrong)["project"] == "gzapp", out + err)
        elsewhere = holding("unregistered id, target is another project", "agent-fabric-retired", mine_tree)
        rc, out, err = w.sw("project", elsewhere, "gzapp", "--working-copy", w.repo)
        check("an unregistered id is not re-pointed to a project whose registry remotes the working copy does not match",
              rc == 1 and "its work is in that project's checkout" in err and w.job(elsewhere)["project"] == "agent-fabric-retired", out + err)
        foreign = holding("unregistered id, worktree of another repository", "agent-fabric-retired", other)
        rc, out, err = w.sw("project", foreign, "agent-fabric", "--working-copy", w.repo)
        check("…nor when the job's worktree is another repository than the working copy named",
              rc == 1 and "its work is in that project's checkout" in err and w.job(foreign)["project"] == "agent-fabric-retired", out + err)
        sent = "sent by the sender (REQUEST 01a09fc1-0000-7000-8000-0000000000f1)"
        rc, out, err = w.sw("add", "--owner", "host/boss", "--project", "header-only-id", "--", sent)
        check("the sender's add of a REQUEST is not held to the registry: the id is the message headers'",
              rc == 0 and "header-only-id" in out, out + err)
        write_registry(os.path.join(project_operator, "projects"), {"projects": {}})
        rc, out, err = w.sw("add", "empty registry", "--project", "anything-at-all")
        check("a registry that lists no project (a stripped tree) refuses no id", rc == 0 and "anything-at-all" in out, out + err)
        del os.environ["AGENT_FABRIC_OPERATOR"]

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        assert w.sw("drop", j, "x")[0] == 0
        rc, out, err = w.switch()
        check("the last job of the day: nothing queued still refuses, but the left job's target is removed and the line is said",
              rc == 1 and "no queued job" in err and not os.path.exists(os.path.join(left, "target")) and f"removed {left}/target" in out + err, out + err)
        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        assert w.sw("drop", j, "x")[0] == 0
        rc, out, err = w.switch("--keep-targets")
        check("…and --keep-targets keeps it there too (the control)", rc == 1 and "no queued job" in err and os.path.exists(os.path.join(left, "target", "debug", "big.o")), out + err)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        rc, out, err = leave(w, j, "pause")
        check("a job left paused pays too: its target is removed", rc == 0 and not os.path.exists(os.path.join(left, "target")), out + err)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        rc, out, err = leave(w, j, "drop", "--keep-targets")
        check("--keep-targets skips the step: the target stays and nothing is said of it",
              rc == 0 and os.path.exists(os.path.join(left, "target", "debug", "big.o")) and "target" not in out.split("branch ")[0], out + err)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        standing = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=os.path.join(left, "target", "debug"))
        try:
            time.sleep(0.2)      # exec'd: /proc/<pid>/cwd is the child's, not ours
            rc, out, err = leave(w, j)
        finally:
            standing.kill()
            standing.wait()
        check("a target with this uid's process standing in it is kept, and says so",
              rc == 0 and os.path.exists(os.path.join(left, "target", "debug", "big.o")) and f"kept {left}/target: a process of this uid stands in it" in out, out + err)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o", "target/debug/.cargo-lock")
        holder = os.open(os.path.join(left, "target", "debug", ".cargo-lock"), os.O_RDONLY)
        fcntl.flock(holder, fcntl.LOCK_EX)
        try:
            rc, out, err = leave(w, j)
            kept_held = os.path.exists(os.path.join(left, "target", "debug", "big.o"))
        finally:
            os.close(holder)
        check("a target whose .cargo-lock is held is kept, and says a build is running",
              rc == 0 and kept_held and f"kept {left}/target: its .cargo-lock is held" in out, out + err)
        rc, out, err = w.sw("show", j)
        w2 = w.add("again")      # the positive control: the same tree, the lock let go, is removed
        w.sw("start", w2)
        shutil_target = os.path.join(left, "target")
        from fabric_jobs.leave_targets import clean_targets as _clean
        said = _clean(left, w.repo)
        check("…and the same target, the lock released, is removed", not os.path.exists(shutil_target) and said and said[0].startswith("removed "), said)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        # Reparented away (j212): a child of this test would sit in the tree of any harness session the suite runs under, which
        # `switch` rightly lets go; a stray one is outside every session, as a build the operator started by hand is.
        stray = int(subprocess.run(["sh", "-c", 'cd "$1" && (exec sleep 60 >/dev/null 2>&1 & echo $!)', "sh", left],
                                   capture_output=True, text=True, check=True, timeout=30).stdout)
        try:
            rc, out, err = leave(w, j)
            kept_busy = os.path.exists(os.path.join(left, "target", "debug", "big.o"))
        finally:
            os.kill(stray, 9)
            for _ in range(200):      # not our child: nothing to wait on, so read /proc until it is gone or a zombie
                try:
                    with open(f"/proc/{stray}/stat") as fh:
                        if fh.read().rpartition(")")[2].split()[0] == "Z":
                            break
                except OSError:
                    break
                time.sleep(0.05)
        check("j210: a process standing at the worktree root (not in target/, no lock) keeps the target on switch, naming it",
              rc == 0 and kept_busy and re.search(rf"kept {re.escape(left)}/target: process {stray} \(\S+\) stands in the checkout holding it", out), out + err)
        said = _clean(left, w.repo)
        check("j210: …positive control: the process gone, the same target is removed", said and said[0].startswith("removed "), said)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        here = os.getcwd()
        os.chdir(left)      # the leaving session's shell stands in the worktree it leaves (ADR-022 rule 12) ...
        try:
            pid = os.fork()
            if pid == 0:      # ... and `switch` runs as its child: the parent, not this pid (users() skips that alone), must be excluded
                try:
                    out = _clean(left, w.repo)
                    os._exit(0 if out and out[0].startswith("removed ") else 1)
                finally:
                    os._exit(2)
            _, status = os.waitpid(pid, 0)
        finally:
            os.chdir(here)
        check("j210: a parent standing at the worktree root does not keep the target (the session is leaving)",
              os.waitstatus_to_exitcode(status) == 0 and not os.path.exists(os.path.join(left, "target")), status)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        # j211: the parent is pid 1 of a pid namespace (bwrap, container) and stands in the left worktree. A real namespace,
        # since a patched getppid would not prove that /proc inside it is read as the code reads it.
        ns = ["unshare", "-U", "-r", "-p", "-f", "--mount-proc", "sh", "-c",
              'cd "$1" && "$2" -c "$3" "$4" "$5" "$6"; true', "sh", left, sys.executable,
              "import importlib.util,os,sys\n"
              "sp=importlib.util.spec_from_file_location('jobs_in_ns',os.path.join(sys.argv[3],'tools','fabric','jobs.py'))\n"
              "sp.loader.exec_module(importlib.util.module_from_spec(sp))\n"
              "from fabric_jobs.leave_targets import clean_targets\n"
              "out=clean_targets(sys.argv[1],sys.argv[2])\n"
              "print('PPID', os.getppid()); print(out[0] if out else '')",
              left, w.repo, ROOT]
        ns_env = {**os.environ, "PYTHONPATH": os.pathsep.join(dict.fromkeys(sys.path))}
        probe = subprocess.run(["unshare", "-U", "-r", "-p", "-f", "--mount-proc", "true"], capture_output=True, timeout=60)
        if probe.returncode != 0:
            print("SKIP j211: no user+pid namespace on this host:", probe.stderr.decode(errors="replace").strip())
        else:
            r = subprocess.run(ns, capture_output=True, text=True, timeout=120, env=ns_env)
            check("j211: a parent that is pid 1 of a pid namespace, standing at the worktree root, does not keep the target",
                  "PPID 1" in r.stdout and not os.path.exists(os.path.join(left, "target")), r.stdout + r.stderr)

        # j212: the session's other children (MCP servers, the inbox watch) stand in the worktree it leaves; `switch` is one
        # more child of the harness, so they are siblings, never ancestors. A harness is a process named `claude` (prctl).
        SESSION = (
            "import ctypes, os, subprocess, sys, time\n"
            "name, left, repo, root, hold = sys.argv[1:6]\n"
            "if name:\n"
            "    ctypes.CDLL(None).prctl(15, name.encode(), 0, 0, 0)\n"
            "kids = [] if hold == '2' else [subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'], cwd=left)]\n"
            "stray = 0\n"
            "try:\n"
            "    if hold == '2':\n"
            "        stray = int(subprocess.run(['sh', '-c', 'cd \"$1\" && (sleep 120 >/dev/null 2>&1 & echo $!)', 'sh', left], capture_output=True, text=True, check=True).stdout)\n"
            "    if hold == '1':\n"
            "        b = subprocess.Popen([sys.executable, '-c', 'import sys, time; f = open(sys.argv[1]); print(1, flush=True); time.sleep(120)',\n"
            "                              os.path.join(left, 'target', 'debug', 'big.o')], cwd='/', stdout=subprocess.PIPE, text=True)\n"
            "        kids.append(b)\n"
            "        b.stdout.readline()\n"
            "    caller = ('import importlib.util, os, sys\\n'\n"
            "              'sp = importlib.util.spec_from_file_location(\"jobs_in_s\", os.path.join(sys.argv[3], \"tools\", \"fabric\", \"jobs.py\"))\\n'\n"
            "              'sp.loader.exec_module(importlib.util.module_from_spec(sp))\\n'\n"
            "              'from fabric_jobs.leave_targets import clean_targets\\n'\n"
            "              'print(clean_targets(sys.argv[1], sys.argv[2])[0])')\n"
            "    subprocess.run([sys.executable, '-c', caller, left, repo, root], check=True, timeout=100)\n"
            "finally:\n"
            "    if stray:\n"
            "        os.kill(stray, 9)\n"
            "    for k in kids:\n"
            "        k.kill()\n"
            "        k.wait()\n")

        def as_session(left_dir: str, repo: str, mode: str) -> str:
            ns_wrap = ["unshare", "-U", "-r", "-p", "-f", "--mount-proc"] if mode == "ns" else []      # the harness is pid 1
            r = subprocess.run([*ns_wrap, sys.executable, "-c", SESSION, "claude", left_dir, repo, ROOT, "0" if mode == "ns" else mode], capture_output=True, text=True,
                               timeout=150, env={**os.environ, "PYTHONPATH": os.pathsep.join(dict.fromkeys(sys.path))})
            return r.stdout + r.stderr

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        out = as_session(left, w.repo, "0")
        check("j212: a sibling of the switch caller (a child of the session) merely standing in the worktree does not keep the target",
              out.startswith("removed ") and not os.path.exists(os.path.join(left, "target")), out)
        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        out = as_session(left, w.repo, "1")
        check("j212: …a second sibling holding a file under target open keeps it, naming that file",
              out.startswith("kept ") and "big.o open" in out and os.path.exists(os.path.join(left, "target", "debug", "big.o")), out)
        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        out = as_session(left, w.repo, "2")
        check("j212: …a process standing there that is outside the session's tree (reparented away) keeps it: the exemption is the session's own",
              out.startswith("kept ") and "stands in the checkout" in out and os.path.exists(os.path.join(left, "target")), out)

        if probe.returncode == 0:
            w = World(under=home)
            j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
            out = as_session(left, w.repo, "ns")
            check("j212: …the harness itself pid 1 of its namespace is the session: its sibling standing there does not keep the target",
                  out.startswith("removed ") and not os.path.exists(os.path.join(left, "target")), out)

        if probe.returncode == 0 and not shutil.which("nsenter"):
            print("SKIP j212: ...entered from outside (ppid 0), the pid-1 harness is not known to be above `switch`: its sibling keeps the target: "
                  "no nsenter on this host")
        if probe.returncode == 0 and shutil.which("nsenter"):
            # ...and a `switch` that entered that namespace from outside (docker exec, nsenter) has no parent there: the harness is
            # not above it, so nothing is known of a session and the sibling keeps the target.
            HARNESS = ("import ctypes, subprocess, sys, time\n"
                       "ctypes.CDLL(None).prctl(15, b'claude', 0, 0, 0)\n"
                       "k = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'], cwd=sys.argv[1])\n"
                       "print('ready', flush=True)\n"
                       "time.sleep(120)\n")
            CALLER2 = ("import importlib.util, os, sys\n"
                       "sp = importlib.util.spec_from_file_location('jobs_in_e', os.path.join(sys.argv[3], 'tools', 'fabric', 'jobs.py'))\n"
                       "sp.loader.exec_module(importlib.util.module_from_spec(sp))\n"
                       "from fabric_jobs.leave_targets import clean_targets\n"
                       "print('PPID', os.getppid(), clean_targets(sys.argv[1], sys.argv[2])[0])")
            w = World(under=home)
            j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
            ns_env2 = {**os.environ, "PYTHONPATH": os.pathsep.join(dict.fromkeys(sys.path))}
            h = subprocess.Popen(["unshare", "-U", "-r", "-p", "-f", "--mount-proc", sys.executable, "-c", HARNESS, left],
                                 stdout=subprocess.PIPE, text=True, env=ns_env2)
            pid1 = 0
            ready, out = "", ""
            try:
                ready = h.stdout.readline()
                with open(f"/proc/{h.pid}/task/{h.pid}/children") as fh:
                    pid1 = int(fh.read().split()[0])
                r = subprocess.run(["nsenter", "-t", str(pid1), "-U", "-p", "-m", "--preserve-credentials", sys.executable, "-c", CALLER2, left, w.repo, ROOT],
                                   capture_output=True, text=True, timeout=120, env=ns_env2)
                out = r.stdout + r.stderr
            finally:
                if pid1:
                    os.kill(pid1, 9)
                h.kill()
                h.wait()
            check("j212: ...entered from outside (ppid 0), the pid-1 harness is not known to be above `switch`: its sibling keeps the target",
                  ready.startswith("ready") and "PPID 0 kept " in out and "stands in the checkout" in out
                  and os.path.exists(os.path.join(left, "target")), out)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        git_in(left, "add", "-f", "target/debug/big.o")
        git_in(left, "commit", "-q", "-m", "oops: build output committed")
        rc, out, err = leave(w, j)
        check("a target with a tracked file under it is kept, said (switch and tidy share the judge)",
              rc == 0 and os.path.isfile(os.path.join(left, "target", "debug", "big.o")) and f"kept {left}/target: git tracks files under it" in out, out + err)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "real/keep.o")
        os.symlink(os.path.join(left, "real"), os.path.join(left, "target"))
        rc, out, err = leave(w, j)
        check("a symlinked target is not followed, nor removed", rc == 0 and os.path.exists(os.path.join(left, "real", "keep.o"))
              and os.path.islink(os.path.join(left, "target")) and f"kept {left}/target: a link" in out, out + err)
        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        outer = os.path.join(tmp, "outside-target")
        os.makedirs(outer)
        with open(os.path.join(outer, "precious"), "w") as fh:
            fh.write("x")
        os.symlink(outer, os.path.join(left, "target", "inner"))
        rc, out, err = leave(w, j)
        check("a link inside a target is removed as a link: what it points at is untouched",
              rc == 0 and not os.path.exists(os.path.join(left, "target")) and os.path.exists(os.path.join(outer, "precious")), out + err)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o", ".cargo/config.toml")
        with open(os.path.join(left, ".cargo", "config.toml"), "w") as fh:
            fh.write('[build]\ntarget-dir = "../../elsewhere"\n')
        commit_all(left)
        rc, out, err = leave(w, j)
        check("a cargo configuration sending the target directory outside the worktree keeps the target, and says where",
              rc == 0 and os.path.exists(os.path.join(left, "target", "debug", "big.o")) and "kept" in out and "sends the target directory to" in out, out + err)
        with open(os.path.join(left, ".cargo", "config.toml"), "w") as fh:
            fh.write('[env]\nCARGO_TARGET_DIR = "target-in"\n')
        said = _clean(left, w.repo)
        check("…the same tree with the directory named inside the worktree is removed", said and said[0].startswith("removed "), said)
        os.makedirs(os.path.join(left, "target"))
        with open(os.path.join(left, "Cargo.toml"), "w") as fh:
            fh.write("")
        with open(os.path.join(left, ".cargo", "config.toml"), "w") as fh:
            fh.write("[build\n")
        said = _clean(left, w.repo)
        check("…and a configuration that cannot be parsed keeps it (unknown is not free)", said and said[0].startswith("kept ") and "cannot be read" in said[0], said)

        w = World(under=home)
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "on the pull request"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", mine], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
        gh_says(open_prs=[{"number": 40, "headRefName": mine, "isDraft": False}])
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        rc, out, err = leave(w, j)
        check("the next job takes the left job's open-pull-request branch, hence its worktree: the targets there are not cleared",
              rc == 0 and f"cargo targets: {left} is, holds or lies in a checkout" in out and os.path.isdir(os.path.join(left, "target", "debug")),
              out + err + repr(w.job(j)))
        gh_says()

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o", "sub/keep")
        w.add("holds the checkout", "--working-copy", os.path.join(left, "sub"))
        rc, out, err = leave(w, j)
        check("a switch passes the other jobs' working copies: one inside the left worktree keeps its targets, said",
              rc == 0 and "left alone" in out and os.path.isdir(os.path.join(left, "target")), out + err)
        lt0 = sys.modules["fabric_jobs"].leave_targets
        tdir = os.path.join(left, "target")
        check("a target on another filesystem than the worktree's is kept whole, said",
              lt0.one(tdir, left, -1, [], "") == f"kept {tdir}: another filesystem")
        # A mount cannot be made here: a directory whose st_dev differs stands for it (F5: switch says what it does not enter).
        mnt_sub = os.path.join(left, "sub")
        real_lstat = os.lstat

        def lstat_sub_mount(path, *a, **kw):
            st = real_lstat(path, *a, **kw)
            if os.fspath(path) == mnt_sub:
                return os.stat_result((st.st_mode, st.st_ino, st.st_dev + 1, *st[3:]))
            return st
        os.lstat = lstat_sub_mount
        try:
            mount_said = lt0.clean_targets(left, w.repo)
        finally:
            os.lstat = real_lstat
        check("a directory on another filesystem inside the left worktree is said, not entered, by switch (F5)",
              f"kept {mnt_sub}: another filesystem, not entered" in mount_said, mount_said)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o", "q/Cargo.toml", "q/target/z")
        w.add("next one")
        racing_choose = sys.modules["fabric_jobs"].verbs.choose
        w.sw("drop", j, "x")

        def racing2(job, **kw):
            made = racing_choose(job, **kw)
            w.sw("add", "a high one that appeared meanwhile", "--working-copy", w.repo, "--priority", "high")
            return made
        sys.modules["fabric_jobs"].verbs.choose = racing2
        try:
            rc, out, err = w.switch()
        finally:
            sys.modules["fabric_jobs"].verbs.choose = racing_choose
        check("a switch that refuses afterwards (the list changed) leaves the targets as they were: the job was not left",
              rc == 1 and "list changed" in err and os.path.exists(os.path.join(left, "target", "debug", "big.o")), out + err)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/a")
        os.link(os.path.join(left, "target", "debug", "a"), os.path.join(left, "target", "debug", "b"))
        with open(os.path.join(left, "target", "debug", "a"), "w") as fh:
            fh.write("y" * 1_000_000)
        said = _clean(left, w.repo)
        check("a file hard-linked inside a target is counted once in the size", said and re.search(r"\(9\d\d\.\d KB\)|\(1\.0 MB\)", said[0]) and "2.0 MB" not in said[0], said)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        other = os.path.join(home, f"other-{w.n}")
        os.makedirs(os.path.join(other, "proj", "target"))
        for name in ("Cargo.toml",):
            open(os.path.join(other, "proj", name), "w").close()
        open(os.path.join(other, "proj", "target", "o"), "w").close()
        said = _clean(home, w.repo, (os.path.join(other, "proj"),))
        check("a worktree field above another job's working copy is refused, and nothing under it is touched",
              said and "left alone" in said[0] and os.path.exists(os.path.join(other, "proj", "target", "o")), said)
        os.makedirs(os.path.join(left, "inner", "target"))
        open(os.path.join(left, "inner", "Cargo.toml"), "w").close()
        said = _clean(os.path.join(left, "inner"), left, ())
        check("a worktree field inside a checkout (not a linked worktree) is refused", said and "left alone" in said[0] and os.path.isdir(os.path.join(left, "inner", "target")), said)
        said = _clean(left, w.repo, (left,))
        check("a worktree another job also names is refused", said and "left alone" in said[0] and os.path.isdir(os.path.join(left, "target")), said)
        os.makedirs(os.path.join(left, "sub"))
        said = _clean(left, w.repo, (os.path.join(left, "sub"),))
        check("a worktree that holds another job's working copy is refused (below)", said and "left alone" in said[0] and os.path.isdir(os.path.join(left, "target")), said)
        said = _clean(left, w.repo, (home,))
        check("a worktree that lies inside another job's working copy is refused (above)", said and "left alone" in said[0] and os.path.isdir(os.path.join(left, "target")), said)
        os.rmdir(os.path.join(left, "sub"))
        said = _clean(left, w.repo, (other,))
        check("…and the same worktree with unrelated other jobs is cleared (the positive control)", said and said[0].startswith("removed "), said)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        os.makedirs(os.path.join(home, ".cargo"), exist_ok=True)
        elsewhere = os.path.join(tmp, "elsewhere-target")
        with open(os.path.join(home, ".cargo", "config.toml"), "w") as fh:
            fh.write(f'[build]\ntarget-dir = "{elsewhere}"\n')
        try:
            said = _clean(left, w.repo)
        finally:
            os.unlink(os.path.join(home, ".cargo", "config.toml"))
            os.rmdir(os.path.join(home, ".cargo"))
        check("a configuration above the worktree ($CARGO_HOME) that sends the target outside keeps it",
              said and said[0].startswith("kept ") and elsewhere in said[0] and os.path.isdir(os.path.join(left, "target")), said)
        # …found by the walk up the parents alone (CARGO_HOME names another place), and by CARGO_HOME alone (no parent has one)
        saved_ch = os.environ.get("CARGO_HOME")
        os.makedirs(os.path.join(home, ".cargo"), exist_ok=True)
        with open(os.path.join(home, ".cargo", "config.toml"), "w") as fh:
            fh.write(f'[build]\ntarget-dir = "{elsewhere}"\n')
        os.environ["CARGO_HOME"] = os.path.join(tmp, "no-cargo-home")
        try:
            said = _clean(left, w.repo)
        finally:
            os.unlink(os.path.join(home, ".cargo", "config.toml"))
            os.rmdir(os.path.join(home, ".cargo"))
        check("…also when only a parent directory's .cargo holds it", said and said[0].startswith("kept ") and elsewhere in said[0], said)
        ch = os.path.join(tmp, "cargo-home")
        os.makedirs(ch, exist_ok=True)
        with open(os.path.join(ch, "config.toml"), "w") as fh:
            fh.write(f'[build]\ntarget-dir = "{elsewhere}"\n')
        os.environ["CARGO_HOME"] = ch
        try:
            said = _clean(left, w.repo)
        finally:
            if saved_ch is None:
                os.environ.pop("CARGO_HOME", None)
            else:
                os.environ["CARGO_HOME"] = saved_ch
        check("…and when only $CARGO_HOME does", said and said[0].startswith("kept ") and elsewhere in said[0], said)
        plain = os.path.join(home, f"plain-{w.n}")
        os.makedirs(os.path.join(plain, "target"))
        open(os.path.join(plain, "Cargo.toml"), "w").close()
        said = _clean(plain, None)
        check("a directory that is no linked worktree (no .git file) is refused though nothing else overlaps it",
              said and "not a linked worktree" in said[0] and os.path.isdir(os.path.join(plain, "target")), said)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o", "bad/Cargo.toml", "bad/target/z", "bad/.cargo/config.toml", "ok/Cargo.toml", "ok/target/z")
        with open(os.path.join(left, "bad", ".cargo", "config.toml"), "wb") as fh:
            fh.write(b"[build]\ntarget-dir = '\xff\xfe'\n")
        said = _clean(left, w.repo)
        check("a configuration that is not UTF-8 keeps only its own target: the others are still judged and said",
              len(said) == 3 and sum(l.startswith("removed ") for l in said) == 2 and any(l.startswith("kept ") and "/bad/target" in l for l in said)
              and os.path.isdir(os.path.join(left, "bad", "target")), said)
        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o", ".cargo/config.toml")
        os.chmod(os.path.join(left, ".cargo"), 0)
        try:
            said = _clean(left, w.repo)
        finally:
            os.chmod(os.path.join(left, ".cargo"), 0o755)
        check("a .cargo directory that cannot be looked into keeps the target: unknown is not absent",
              said and said[0].startswith("kept ") and os.path.isdir(os.path.join(left, "target")), said)

        w = World(under=home)
        j, left = cargo_job(w, "Cargo.toml", "target/debug/big.o")
        lt = sys.modules["fabric_jobs"].leave_targets
        real_cwds = lt.live_cwds

        def blind():
            raise lt.Unknown("processes cannot be listed")
        lt.live_cwds = blind
        try:
            said = _clean(left, w.repo)
        finally:
            lt.live_cwds = real_cwds
        check("a process list that cannot be read keeps every target", said and said[0].startswith("kept ") and "cannot be listed" in said[0]
              and os.path.isdir(os.path.join(left, "target")), said)
        real_listdir = os.listdir

        def no_proc(path="."):
            if path == "/proc":
                raise PermissionError(13, "Permission denied")
            return real_listdir(path)
        os.listdir = no_proc
        try:
            try:
                lt.live_cwds()
                listed_ok = True
            except lt.Unknown:
                listed_ok = False
        finally:
            os.listdir = real_listdir
        check("a /proc that cannot be listed is Unknown, never nobody", not listed_ok)
        unreadable = os.path.join(left, "target", "debug", "locked")
        os.makedirs(unreadable)
        os.chmod(unreadable, 0)
        try:
            said = _clean(left, w.repo)
        finally:
            os.chmod(unreadable, 0o755)
        check("a directory in the target that cannot be read keeps it", said and said[0].startswith("kept ") and "cannot be read" in said[0], said)
        try:
            lt.scan(os.path.join(left, "target"), -1)
            crossed = False
        except lt.Unknown:
            crossed = True
        check("a target on another filesystem than the worktree's is Unknown (scan), never removed", crossed)

        w = World(under=home)
        j1 = w.working("shared checkout")
        os.makedirs(os.path.join(w.repo, "target", "debug"))
        for name in ("Cargo.toml", os.path.join("target", "debug", "o")):
            with open(os.path.join(w.repo, name), "w") as fh:
                fh.write("x")
        with open(os.path.join(w.repo, ".gitignore"), "w") as fh:
            fh.write("target\nCargo.toml\n")
        git_in(w.repo, "add", ".gitignore")
        git_in(w.repo, "commit", "-q", "-m", "ignore")
        w.sw("drop", j1, "x")
        said = _clean(w.repo, w.repo)
        check("the job's working copy is never touched, though the worktree field names it", said and "left alone" in said[0] and os.path.exists(os.path.join(w.repo, "target", "debug", "o")), said)
        w.add("n")
        rc, out, err = w.switch()
        check("…and a switch from a job whose worktree is unset or gone touches nothing and does not fail",
              rc == 0 and os.path.exists(os.path.join(w.repo, "target", "debug", "o")), out + err)
        outside = os.path.join(tmp, "not-in-home")
        os.makedirs(os.path.join(outside, "target"))
        with open(os.path.join(outside, "Cargo.toml"), "w") as fh:
            fh.write("")
        said = _clean(outside, None)
        check("a worktree outside the home is left alone", said and "left alone" in said[0] and os.path.isdir(os.path.join(outside, "target")), said)
        check("an unset field, and a directory that is gone, say nothing", _clean(None, None) == [] and _clean(os.path.join(home, "gone"), None) == [])

        print("a supply job's for/ branch (deliver_to) is its worktree")
        supply = f"{me}/for/user/j333-review-server"

        def supply_job(w: World, branch: str | None) -> str:
            job = w.add("supply the review server")
            path = os.path.join(w.state, "agents", login, "jobs.json")
            doc = json.load(open(path))
            if branch:
                next(j for j in doc["jobs"] if j["id"] == job)["deliver_to"] = branch
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)
            return job

        def on(wt: str) -> str:
            return subprocess.run(["git", "-C", wt, "branch", "--show-current"], capture_output=True, text=True, env=git_env()).stdout.strip()

        w = World()
        j1 = supply_job(w, supply)
        rc, out, err = w.switch()
        v = w.job(j1)
        check("a job with deliver_to starts on that branch, new off the default branch, in a worktree of its own",
              rc == 0 and v["branch"] == supply and on(v["worktree"]) == supply and v["worktree"].endswith("-j333-review-server")
              and f"{supply} (the for/ branch" in out, out + err + repr(v))
        w = World()
        j1 = supply_job(w, None)
        rc, out, err = w.switch()
        check("…and the same job without it starts on a feat/ branch, as before", rc == 0 and w.job(j1)["branch"].startswith(f"{me}/feat/{j1}-"), out + err)

        w = World()
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "-b", supply], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "commit", "-q", "--allow-empty", "-m", "delivered earlier"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "push", "-q", "origin", supply], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "checkout", "-q", "main"], check=True, env=git_env())
        subprocess.run(["git", "-C", w.repo, "branch", "-q", "-D", supply], check=True, env=git_env())
        advance_default(w)
        j1 = supply_job(w, supply)
        rc, out, err = w.switch()
        wt = w.job(j1)["worktree"]
        log = subprocess.run(["git", "-C", wt, "log", "--format=%s", "-n", "5"], capture_output=True, text=True, env=git_env()).stdout
        check("a for/ branch already on origin is checked out with its commits and has the default branch merged in",
              rc == 0 and on(wt) == supply and "delivered earlier" in log and subprocess.run(
                  ["git", "-C", wt, "merge-base", "--is-ancestor", "origin/main", "HEAD"], env=git_env()).returncode == 0, out + err + log)

        w = World()
        gh_says(merged_heads=[supply])
        j1 = supply_job(w, supply)
        rc, out, err = w.switch()
        check("a for/ branch whose pull request merged is not taken again: the usual order",
              rc == 0 and w.job(j1)["branch"].startswith(f"{me}/feat/{j1}-"), out + err)
        gh_says()

        w = World()
        j1 = supply_job(w, None)
        w.switch()
        began = w.job(j1)["branch"]
        subprocess.run(["git", "-C", w.job(j1)["worktree"], "push", "-q", "origin", began], check=True, env=git_env())
        w.sw("pause", j1, "later", cwd=w.job(j1)["worktree"])
        jpath = os.path.join(w.state, "agents", login, "jobs.json")
        doc = json.load(open(jpath))
        next(j for j in doc["jobs"] if j["id"] == j1)["deliver_to"] = supply
        with open(jpath, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        w.add("another")
        rc, out, err = w.switch(j1)
        check("a job that began on its own branch keeps it when a for/ branch is recorded later",
              rc == 0 and w.job(j1)["branch"] == began and on(w.job(j1)["worktree"]) == began, out + err + repr(w.job(j1)))

        print("paused: a branch the hygiene run swept after it merged is settled; a worktree that is gone is not an error")

        def paused_on(branch: str):
            """A paused job on `branch`, checked out in the world's repository, with a next job queued."""
            w = World()
            j1 = w.working("the swept work")
            git(w.repo, "checkout", "-q", "-b", branch)
            git(w.repo, "commit", "-q", "--allow-empty", "-m", "work")
            return w, j1

        def git(repo: str, *argv: str) -> None:
            subprocess.run(["git", "-C", repo, *argv], check=True, env=git_env(), capture_output=True)

        def gone_worktree(w: World, j1: str) -> None:
            """The recorded worktree no longer exists, as after a sweep: the job still names it."""
            jpath = os.path.join(w.state, "agents", login, "jobs.json")
            doc = json.load(open(jpath))
            next(j for j in doc["jobs"] if j["id"] == j1)["worktree"] = os.path.join(tmp, f"swept-{w.n}")
            with open(jpath, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)

        w, j1 = paused_on("side/merged")
        git(w.repo, "push", "-q", "origin", "side/merged")
        w.sw("pause", j1, "set aside")
        git(w.repo, "checkout", "-q", "main")
        git(w.repo, "merge", "-q", "--no-ff", "side/merged", "-m", "Merge pull request #7 from some-org/side/merged")
        git(w.repo, "push", "-q", "origin", "main")
        git(w.repo, "push", "-q", "origin", "--delete", "side/merged")
        git(w.repo, "branch", "-q", "-D", "side/merged")
        git(w.repo, "fetch", "-q", "--prune", "origin")
        gone_worktree(w, j1)
        w.add("next", "--priority", "high")
        rc, out, err = w.switch()
        check("merged, deleted on origin, swept locally, worktree gone: the job is left with no push",
              rc == 0 and "on origin/main (its pull request merged)" in out, out + err)

        w, j1 = paused_on("side/ffmerged")
        git(w.repo, "push", "-q", "origin", "side/ffmerged")
        w.sw("pause", j1, "set aside")
        git(w.repo, "checkout", "-q", "main")
        git(w.repo, "merge", "-q", "--ff-only", "side/ffmerged")
        git(w.repo, "push", "-q", "origin", "main")
        git(w.repo, "branch", "-q", "-D", "side/ffmerged")
        gone_worktree(w, j1)
        w.add("next", "--priority", "high")
        rc, out, err = w.switch()
        check("a fast-forward merge whose origin branch is still there settles from its head", rc == 0 and "branch side/ffmerged on origin/main" in out, out + err)

        w, j1 = paused_on("side/lost")
        w.sw("pause", j1, "set aside")
        gone_worktree(w, j1)
        w.add("next", "--priority", "high")
        rc, out, err = w.switch()
        check("a branch with an unpushed commit still refuses, worktree gone or not",
              rc == 1 and "branch side/lost is not on origin: push it" in err and w.job(j1)["state"] != "active", err)

        w, j1 = paused_on("side/gone")
        git(w.repo, "push", "-q", "origin", "side/gone")
        w.sw("pause", j1, "set aside")
        git(w.repo, "checkout", "-q", "main")
        git(w.repo, "branch", "-q", "-D", "side/gone")
        git(w.repo, "push", "-q", "origin", "--delete", "side/gone")
        git(w.repo, "fetch", "-q", "--prune", "origin")
        gone_worktree(w, j1)
        w.add("next", "--priority", "high")
        rc, out, err = w.switch()
        check("a branch that is nowhere and on no merge is unknown, never settled", rc == 1 and "branch side/gone is not on origin" in err, err)

        w, j1 = paused_on("side/pushed")
        git(w.repo, "push", "-q", "origin", "side/pushed")
        w.sw("pause", j1, "set aside")
        gone_worktree(w, j1)
        w.add("next", "--priority", "high")
        rc, out, err = w.switch()
        check("a removed worktree on a pushed branch is fine", rc == 0 and "branch side/pushed pushed" in out, out + err)

        print("a session that has worked no job gets the first with its branch; standing in the main checkout it is outside the new worktree")
        w = World()
        j1 = w.add("first")
        rc, out, err = w.switch("--json")
        v = json.loads(out)
        check("--json carries the verdict, the branch and what was settled", rc == 0 and v["worked"] is None and v["reason"] == "outside_copy" and v["settled"] is None
              and v["branch"].startswith(f"{host}/{login}/feat/{j1}-") and v["branch_kind"] == "new", out + err)

        print("the fleet hold (ADR-037 rule 13): the old job is settled, nothing is started")
        DECISION = "01a18d02-edd3-7bef-8fe9-965718c256b5"

        def hold(w: World, reason: str = "release freeze") -> None:
            jobs.identity.set_hold(reason, set_by="h/operator", decision=DECISION)

        def lift() -> None:
            jobs.identity.clear_hold()

        def ready(reason: str = "release freeze") -> tuple[World, str, str]:
            """j1 worked and done with its evidence, j2 queued, the login held."""
            w = World()
            j1 = w.working("the finished work")
            w.sw("done", j1)
            jobs_world.landed(w.state, login, j1)
            gh_says({jobs_world.LANDED: "MERGED"})
            j2 = w.add("the next job")
            hold(w, reason)
            return w, j1, j2

        w, j1, j2 = ready()
        rc, out, err = w.switch()
        check("held: switch starts nothing, exits non-zero and names the hold's reason, decision and setter",
              rc == 1 and "release freeze" in err and DECISION in err and "h/operator" in err and w.job(j2)["state"] == "queued", out + err)
        check("held: ...and prints no fabric-fresh", "fabric-fresh" not in out + err, out + err)
        check("held: ...but the job being left was settled, and says how", f"{j1} left (done: " in err, err)
        lift()
        rc, out, err = w.switch()
        check("held: the control, the same list with the hold lifted starts the next job", rc == 0 and w.job(j2)["state"] == "active", out + err)

        w, j1, j2 = ready()
        # Like every other case that calls sw("next") directly: `since` is the job's start truncated to a second, so memory
        # written at World creation reads as older than a start that fell in the next second.
        w.memory()
        rc, out, err = w.sw("next")
        check("held: next is switch", rc == 1 and "release freeze" in err and w.job(j2)["state"] == "queued", out + err)
        w = World()
        j1 = w.working("done without evidence")
        w.sw("done", j1)
        w.add("the next job")
        hold(w)
        rc, out, err = w.switch()
        check("held: a job that cannot be left yet is still refused as before, not waved through", rc == 1 and "cannot leave" in err and "done needs evidence" in err, err)
        w = World()
        w.add("queued only")
        hold(w)
        rc, out, err = w.switch()
        check("held: with nothing worked yet, switch starts nothing and names the hold", rc == 1 and "release freeze" in err and "no queued job" not in err, out + err)
        w = World()
        busy = w.working("still going")
        w.add("the next job")
        hold(w)
        rc, out, err = w.switch()
        check("held: the active job is not left: switch refuses as ever", rc == 1 and "is still active" in err and w.job(busy)["state"] == "active", err)

        w, j1, j2 = ready()
        rc, out, err = w.sw("start", j2)
        check("held: start of a queued job refuses, naming the hold", rc == 1 and "release freeze" in err and w.job(j2)["state"] == "queued", out + err)
        w.sw("pause", j2, "x")      # not active: refused as ever, the job is untouched
        for state_setup in ("paused", "blocked"):
            w2 = World()
            jx = w2.working("work to set aside")
            if state_setup == "paused":
                w2.sw("pause", jx, "aside")
            else:
                w2.sw("block", jx, "an answer")
            hold(w2)
            rc, out, err = w2.sw("start", jx)
            check(f"held: start of a {state_setup} job refuses", rc == 1 and "release freeze" in err and w2.job(jx)["state"] == state_setup, out + err)
            lift()
            check(f"held: ...control, start of the {state_setup} job works once lifted", w2.sw("start", jx)[0] == 0 and w2.job(jx)["state"] == "active")

        w = World()
        jd = w.working("work delivered")
        w.sw("deliver", jd, f"{jobs_world.GH_REPO}#2")
        check("held: setup, the job is delivered", w.job(jd)["state"] == "delivered")
        hold(w)
        rc, out, err = w.sw("start", jd)
        check("held: start of a delivered job refuses, naming the hold, and the job stays delivered",
              rc == 1 and "release freeze" in err and w.job(jd)["state"] == "delivered", out + err)
        lift()
        check("held: ...control, start of the delivered job works once lifted", w.sw("start", jd)[0] == 0 and w.job(jd)["state"] == "active")

        w = World()
        j1 = w.working("the active one")
        hold(w)
        j2 = w.add("asked of the agent while held")
        check("held: add still queues", w.job(j2)["state"] == "queued")
        rc, out, err = w.sw("block", j1, "an answer")
        check("held: block works", rc == 0 and w.job(j1)["state"] == "blocked", err)
        jobs.identity.clear_hold()
        w.sw("start", j1)
        hold(w)
        check("held: pause works", w.sw("pause", j1, "aside")[0] == 0 and w.job(j1)["state"] == "paused")
        lift()
        w.sw("start", j1)
        hold(w)
        check("held: deliver works", w.sw("deliver", j1, f"{jobs_world.GH_REPO}#2")[0] == 0 and w.job(j1)["state"] == "delivered")
        check("held: done works", w.sw("done", j1)[0] == 0 and w.job(j1)["state"] == "done")
        check("held: drop works", w.sw("drop", j2, "not needed")[0] == 0 and w.job(j2)["state"] == "dropped")

        w = World()
        w.working("the finished work")
        w.sw("done", "j1")
        jobs_world.landed(w.state, login, "j1")
        gh_says({jobs_world.LANDED: "MERGED"})
        j2 = w.add("the next job")
        verbs = sys.modules["fabric_jobs.verbs"]
        real_choose = verbs.choose

        def hold_arrives(*a, **k):
            choice = real_choose(*a, **k)
            hold(w)             # set while the branch is prepared, after switch first looked
            return choice
        verbs.choose = hold_arrives
        try:
            rc, out, err = w.switch()
        finally:
            verbs.choose = real_choose
        check("held: a hold set while the branch is prepared stops the start, and no fabric-fresh is printed",
              rc == 1 and "release freeze" in err and w.job(j2)["state"] == "queued" and "fabric-fresh" not in out + err, out + err)
        lift()
        check("held: ...control, the same switch without the late hold starts it", w.switch()[0] == 0 and w.job(j2)["state"] == "active")

        w, j1, j2 = ready()
        os.remove(os.path.join(w.state, "agents", login, "hold.json"))
        os.mkdir(os.path.join(w.state, "agents", login, "hold.json"))
        rc, out, err = w.switch()
        check("held: a hold.json that cannot be opened holds too, named as unreadable (no traceback)",
              rc == 1 and "hold unreadable" in err and "Traceback" not in err and w.job(j2)["state"] == "queued", out + err)
        os.rmdir(os.path.join(w.state, "agents", login, "hold.json"))

        for label, body in (("not JSON", "{not json"), ("not a hold", "[1]")):
            w, j1, j2 = ready()
            with open(os.path.join(w.state, "agents", login, "hold.json"), "w", encoding="utf-8") as fh:
                fh.write(body)
            rc, out, err = w.switch()
            check(f"held: a hold.json that is {label} holds: switch refuses saying it is unreadable", rc == 1 and "hold unreadable" in err and w.job(j2)["state"] == "queued", out + err)
            rc, out, err = w.sw("start", j2)
            check(f"held: ...and start refuses", rc == 1 and "hold unreadable" in err and w.job(j2)["state"] == "queued", out + err)

    print("PASS" if not fails else f"FAILED: {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
