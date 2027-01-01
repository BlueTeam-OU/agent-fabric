#!/usr/bin/env python3
"""tools/fabric/drain_due.py, bin/fabric-drain-due and the drain units (ADR-034 §7 step 3, j434). A fixture fabric-ctl
prints the rows a real one would, from a state directory of the test's own: no relay, no account, no network. Each rule
has its positive control (the same run with the rule's condition changed does the thing)."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from git_env import scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
scrub_process_env()
own_instance_tree()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAY = 86_400_000
NOW = 1_800_000_000_000          # 2027-01-15 08:00:00 UTC
TODAY = "2027-01-15"
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
_spec = importlib.util.spec_from_file_location("drain_due_under_test", os.path.join(ROOT, "tools", "fabric", "drain_due.py"))
dd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dd)
identity = dd.identity


def bundle(slug: str, claims: int, oldest_days: float | None, *, rendering: int = 0, **extra) -> dict:
    report = {"claims": claims, "counts": {"in_scope": claims}, "needs_rendering": ["r"] * rendering, "skipped_no_roles_class": []}
    if oldest_days is not None:
        report["oldest_drainable_ms"] = int(NOW - oldest_days * DAY)
    elif claims + rendering == 0:
        report["oldest_drainable_ms"] = None
    return {"slug": slug, "status": "ok", "files": 3, "working_copy": f"/w/{slug}", "report": report, **extra}


def row(account: str, bundles: list | None, **extra) -> dict:
    return {"account": account, "host": "h", "status": "ok", "memory": {"status": "ok", "bundles": bundles}, **extra}


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:900]}"))
        fails += not good

    with tempfile.TemporaryDirectory(prefix="drain-due-", dir="/tmp") as raw:
        tmp = os.path.realpath(raw)
        state = os.path.join(tmp, "state")
        os.makedirs(state)
        os.environ["AGENT_FABRIC_STATE_DIR"] = state
        operator = os.path.join(tmp, "operator")
        os.makedirs(os.path.join(operator, "policies"))
        os.environ["AGENT_FABRIC_OPERATOR"] = operator
        authority_path = os.path.join(operator, "policies", "authority.json")
        login = identity.current_agent()

        def bind(role: str | None) -> None:
            os.makedirs(identity.agent_state_dir(), exist_ok=True)
            with open(identity.binding_path(), "w", encoding="utf-8") as fh:
                json.dump({"agent": login, "host": identity.current_host(), "role": role, "updated_at": "2027-01-01T00:00:00Z"}, fh)

        def authority(holder: object = dd, *, raw: str | None = None) -> None:
            """The operator's authority.json: `holder` is drain_holder's value, `dd` (the module) meaning the field is absent."""
            definitions = {"role": "fabric-coordinator", "holders": ["user", "operator-fabric-h2"]}
            if holder is not dd:
                definitions["drain_holder"] = holder
            with open(authority_path, "w", encoding="utf-8") as fh:
                fh.write(raw if raw is not None else json.dumps({"version": 1, "role_definitions": definitions}))

        authority()

        def ctl(rows: list[str] | list[dict], *, status: int = 0, name: str = "ctl") -> str:
            """A fabric-ctl that prints `rows`, records its argv beside itself and the directory it was given."""
            path = os.path.join(tmp, name)
            lines = [r if isinstance(r, str) else json.dumps(r) for r in rows]
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(f"#!{sys.executable}\nimport json, os, sys\n"
                         f"open({path + '.argv'!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
                         f"out = sys.argv[sys.argv.index('--out') + 1]\nos.makedirs(os.path.join(out, 'acct'), exist_ok=True)\n"
                         f"open(os.path.join(out, 'acct', 'wc.tar'), 'w').write('x')\n"
                         f"sys.stdout.write({chr(10).join(lines) + chr(10)!r})\nsys.exit({status})\n")
            os.chmod(path, 0o755)
            return path

        def run(path: str, *extra: str, now: int = NOW) -> tuple[int, str, str]:
            import contextlib
            import io
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = dd.main(["--ctl", path, *extra], now_ms=lambda: now)
            return code, out.getvalue(), err.getvalue()

        def jobs() -> list[dict]:
            return json.loads(dd.jobs_cli("list", "--json", "--stored", "--all").stdout)

        def report(day: str = TODAY) -> dict:
            with open(os.path.join(identity.agent_state_dir(), "drain", day, "report.json"), encoding="utf-8") as fh:
                return json.load(fh)

        # --- the fleet of the acceptance: an over-bound store, a store within it, an empty one, an account that is silent
        fleet = [row("dev-01", [bundle("alpha", 3, 20.0), bundle("beta", 2, 4.5, rendering=1)]),
                 row("dev-02", [bundle("gamma", 0, None)]),
                 {"account": "dev-03", "host": "h", "status": "no answer"}]

        print("fabric-drain-due: off the coordinator's role it changes nothing")
        marker = ctl(fleet, name="ctl-off")
        for role in ("python-dev", None):
            bind(role)
            before = sorted(os.walk(state))
            code, out, err = run(marker)
            check(f"role {role}: exit 0, one line, nothing run, nothing written",
                  code == 0 and len(out.strip().splitlines()) == 1 and "fabric-coordinator" in out and err == ""
                  and not os.path.exists(marker + ".argv") and sorted(os.walk(state)) == before, (code, out, err))
        os.remove(identity.binding_path())
        code, out, err = run(marker)
        check("no binding at all is no role, not a failure", code == 0 and not os.path.exists(marker + ".argv"), (code, out, err))
        with open(identity.binding_path(), "w", encoding="utf-8") as fh:
            fh.write("{broken")
        code, out, err = run(marker)
        check("an unreadable binding is said and fails: it is not 'another role'", code == 1 and "not valid JSON" in err and not os.path.exists(marker + ".argv"), (code, err))

        print("fabric-drain-due: with several coordinators, only authority.json's drain_holder collects")
        bind("fabric-coordinator")
        # Nothing drainable: these runs add no job, so "the first run" below is still the first to add one.
        held = ctl([row("dev-01", [bundle("alpha", 0, None)])], name="ctl-holder")
        drain_dir = os.path.join(identity.agent_state_dir(), "drain")
        # The positive control: the same fleet, the holder being this login, is collected: the cases below would
        # otherwise pass on a ctl that never runs.
        authority(login)
        code, out, err = run(held, now=NOW + 5 * DAY)
        check("control: drain_holder is this login: it collects", code == 0 and os.path.exists(held + ".argv") and os.path.isdir(os.path.join(drain_dir, "2027-01-20")), (code, out, err))
        shutil.rmtree(os.path.join(drain_dir, "2027-01-20"))
        os.remove(held + ".argv")
        jobs_before = jobs()
        # Never the running login, whatever login the suite runs as: the holder check would otherwise pass and reach the flock.
        other = login + "-other"
        authority(other)
        # The drain lock is held by another process meanwhile: a run that took it would fail, so only a run that
        # decided before the lock exits 0.
        import fcntl
        lockfd = os.open(os.path.join(drain_dir, ".lock"), os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(lockfd, fcntl.LOCK_EX)
        try:
            code, out, err = run(held, now=NOW + 5 * DAY)
        finally:
            os.close(lockfd)
        check("another login holds the drain: one line naming it, exit 0, no ctl run, no directory, no job",
              code == 0 and err == "" and len(out.strip().splitlines()) == 1 and other in out and "drain_holder" in out
              and not os.path.exists(held + ".argv") and not os.path.exists(os.path.join(drain_dir, "2027-01-20"))
              and jobs() == jobs_before, (code, out, err))
        authority()
        code, out, err = run(held, now=NOW + 5 * DAY)
        check("control: no drain_holder field: every holder collects", code == 0 and os.path.exists(held + ".argv"), (code, out, err))
        shutil.rmtree(os.path.join(drain_dir, "2027-01-20"))
        os.remove(held + ".argv")
        bad = {"not JSON": dict(raw="{broken"), "a non-string holder": dict(holder=7), "an empty holder": dict(holder=""),
               "a null holder": dict(holder=None), "no role_definitions": dict(raw="{}"), "a JSON list": dict(raw="[]")}
        for label, kw in bad.items():
            authority(**kw)
            code, out, err = run(held, now=NOW + 5 * DAY)
            check(f"{label}: said on stderr, exit 1, nothing run or made",
                  code == 1 and out == "" and err.startswith("fabric-drain-due: ") and "authority.json" in err and len(err.strip().splitlines()) == 1
                  and not os.path.exists(held + ".argv") and not os.path.exists(os.path.join(drain_dir, "2027-01-20")), (code, out, err))
        os.remove(authority_path)
        code, out, err = run(held, now=NOW + 5 * DAY)
        check("no authority.json (no operator clone): said and fails, not 'every holder'", code == 1 and "authority.json" in err and not os.path.exists(held + ".argv"), (code, out, err))
        os.chmod(os.path.join(operator, "policies"), 0)
        try:
            code, out, err = run(held, now=NOW + 5 * DAY)
            check("an unreadable authority.json (EACCES) fails the same", (code, out) == (1, "") and "authority.json" in err and not os.path.exists(held + ".argv") or os.geteuid() == 0, (code, out, err))
        finally:
            os.chmod(os.path.join(operator, "policies"), 0o755)
        authority(other)
        bind("python-dev")
        code, out, err = run(held, now=NOW + 5 * DAY)
        check("the role is checked first: another role says so, whatever authority.json holds", code == 0 and "fabric-coordinator" in out and "drain_holder" not in out, (code, out, err))
        authority()

        print("fabric-drain-due: the first run")
        bind("fabric-coordinator")
        path = ctl(fleet)
        code, out, err = run(path)
        check("exit 0, summary line names the job", code == 0 and err == "" and "job j" in out, (code, out, err))
        argv = json.load(open(path + ".argv"))
        run_dir = os.path.join(identity.agent_state_dir(), "drain", TODAY)
        check("ctl was asked for every account's memory into the dated directory, as JSON",
              argv[:2] == ["all", "memory"] and argv[argv.index("--out") + 1] == run_dir and "--json" in argv, argv)
        rep = report()
        stores = {(s["account"], s["store"]): s for s in rep["stores"]}
        a = stores[("dev-01", "alpha")]
        check("an over-bound store: count, age, over_bound true", a["drainable"] == 3 and a["oldest_age_days"] == 20.0 and a["over_bound"] is True and a["status"] == "ok", a)
        b = stores[("dev-01", "beta")]
        check("a held memory counts as drainable; within the bound", b["drainable"] == 3 and b["oldest_age_days"] == 4.5 and b["over_bound"] is False, b)
        g = stores[("dev-02", "gamma")]
        check("a store with nothing waiting is ok, no age, not over", g["drainable"] == 0 and g["oldest_age_days"] is None and g["over_bound"] is False and g["status"] == "ok", g)
        u = stores[("dev-03", None)]
        check("an account that did not answer is unknown, never 0 and never within the bound",
              u["status"] == "unknown" and u["drainable"] is None and u["over_bound"] is None and u["oldest_age_days"] is None and "no answer" in u["why"], u)
        check("totals", rep["totals"] == {"claims": 6, "stores": 2, "oldest_age_days": 20.0, "over_bound": 1, "unknown": 1, "stranded": 0} and rep["bound_days"] == 14, rep["totals"])
        check("report.json is private", stat.S_IMODE(os.stat(os.path.join(run_dir, "report.json")).st_mode) == 0o600
              and stat.S_IMODE(os.stat(run_dir).st_mode) == 0o700)
        js = [j for j in jobs() if j.get("topic") == "drain-due"]
        check("one job, high, titled with count, stores, age and bound, the unknown account said",
              len(js) == 1 and js[0]["priority"] == "high" and js[0]["title"] == f"drain {TODAY}: 6 claims in 2 stores, oldest 20.0 d (bound 14), 1 unknown", js)
        first = js[0]["id"]

        print("fabric-drain-due: the second run updates that job")
        better = [row("dev-01", [bundle("alpha", 1, 6.0)])]
        code, out, err = run(ctl(better, name="ctl2"), now=NOW + 3600_000)
        js = [j for j in jobs() if j.get("topic") == "drain-due"]
        check("still one job, the same id, new title, priority back to normal, the change logged",
              code == 0 and len(js) == 1 and js[0]["id"] == first and js[0]["title"] == f"drain {TODAY}: 1 claims in 1 stores, oldest 6.0 d (bound 14)"
              and js[0]["priority"] == "normal" and js[0]["log"][-1].get("note", "").startswith("title updated"), (code, err, js))
        dd.jobs_cli("prio", first, "blocking")
        run(ctl(fleet, name="ctl3"))
        js = [j for j in jobs() if j["id"] == first]
        check("an owner's blocking priority stays; the title still follows", js[0]["priority"] == "blocking" and js[0]["title"].startswith(f"drain {TODAY}: 6 claims"), js)
        dd.jobs_cli("prio", first, "normal")
        run(ctl(fleet, name="ctl3b"))
        check("a normal job is raised to high when a store goes over (positive control of the above)", [j for j in jobs() if j["id"] == first][0]["priority"] == "high")

        print("fabric-drain-due: a delivered drain is past; a new one is a new job")
        # Delivered as another writer of the list could leave it: `deliver` asks for an artifact that is open (rule 14, R7), and no
        # branch of this name is on any origin here. What the drain does with a delivered drain job is the case.
        identity.update_jobs(lambda doc: next(j for j in doc["jobs"] if j["id"] == first).update(state="delivered", artifacts=["develop-qzapp/x/feat/landing"]))
        code, out, err = run(ctl(fleet, name="ctl4"))
        mine = [j for j in jobs() if j.get("topic") == "drain-due"]
        check("a second job beside the delivered one", code == 0 and len(mine) == 2 and sorted(j["state"] for j in mine) == ["delivered", "queued"], (code, err, mine))

        print("fabric-drain-due: nothing drainable, nothing known")
        code, out, err = run(ctl([row("dev-01", [bundle("alpha", 0, None)])], name="ctl5"))
        check("no drainable memory adds no job", code == 0 and len([j for j in jobs() if j.get("topic") == "drain-due"]) == 2 and "no job" in out, (code, out, err))
        code, out, err = run(ctl([{"account": "dev-01", "host": "h", "status": "no answer"}], name="ctl6"))
        check("no store answered at all is a failed unit, the report still written", code == 1 and "no store answered" in err and report()["totals"]["unknown"] == 1, (code, err))
        code, out, err = run(ctl([row("dev-01", [bundle("alpha", 0, None)]), {"account": "dev-02", "host": "h", "status": "no answer"}], name="ctl6b"))
        check("a partial answer with nothing known drainable does not say 'nothing drainable'", code == 0 and "nothing known drainable, 1 unknown" in out, (code, out, err))
        code, out, err = run(ctl([row("dev-01", [])], name="ctl7"))
        check("an account with no memory directory is known and empty, not a failure", code == 0, (code, err))

        old_agents = [row("o1", [bundle("a", 5, None)]), row("o2", [bundle("b", 5, None)])]
        code, out, err = run(ctl(old_agents, name="ctl-old"))
        check("stores that give a count and no age (older control agents) are answers: the job is kept, the age unknown",
              code == 0 and "10 claims in 2 stores, oldest ? d" in out and "job j" in out and "no store answered" not in err, (code, out, err))
        print("fabric-drain-due: a store no working copy owns is work, not unknown")
        strand = {"slug": "-home-x-drain-wc-2026-12-07-fabric", "status": "no-working-copy", "files": 2, "drainable": 1}
        empty = {"slug": "-home-x-scratch", "status": "no-working-copy", "files": 1, "drainable": 0}
        older = {"slug": "-home-x-old", "status": "no-working-copy", "files": 1}   # an older control agent: no count
        amb = {"slug": "-home-x-projects-a-b", "status": "ambiguous-working-copy", "files": 3, "drainable": 2}
        got = dd.stores_of([row("d", [strand, empty, older, amb, bundle("alpha", 3, 20.0)])], NOW)
        check("a no-working-copy store with a count is stranded, its count kept, its age and bound unknown",
              (got[0]["status"], got[0]["drainable"], got[0]["oldest_age_days"], got[0]["over_bound"]) == ("stranded", 1, None, None), got[0])
        check("an ambiguous one is stranded too", (got[3]["status"], got[3]["drainable"]) == ("stranded", 2), got[3])
        check("control: none drainable, or no count given, stays unknown as before",
              [(g["status"], g["drainable"]) for g in got[1:3]] == [("unknown", None)] * 2 and "no-working-copy" in got[1]["why"], got[1:3])
        check("control: a resolved store is untouched", (got[4]["status"], got[4]["drainable"], got[4]["over_bound"]) == ("ok", 3, True), got[4])
        rep_s = dd.build_report([row("d", [strand, empty, amb])], NOW)
        check("the totals count the stranded claims and stores, and the title says so",
              rep_s["totals"] == {"claims": 3, "stores": 2, "oldest_age_days": None, "over_bound": 0, "unknown": 1, "stranded": 2}
              and "3 claims in 2 stores" in dd.title_of(rep_s) and "2 stranded" in dd.title_of(rep_s), (rep_s["totals"], dd.title_of(rep_s)))
        check("a fleet whose only work is stranded still earns a job and is an answer",
              dd.summarize(dd.stores_of([row("d", [strand])], NOW))["claims"] == 1)

        print("fabric-drain-due: what cannot be told stays unknown")
        stale = bundle("old", 2, None)       # an older control agent: counts, no age
        for label, rows_, why in (
                ("a report with no age", [row("d", [stale])], "no age"),
                ("a failed harvest", [row("d", [{"slug": "x", "status": "harvest-failed"}])], "harvest-failed"),
                ("a refused memory section", [{"account": "d", "host": "h", "status": "ok", "memory": {"status": "refused"}}], "refused"),
                ("a row with no memory section", [{"account": "d", "host": "h", "status": "ok"}], "no memory section"),
                ("an age that is not a time", [row("d", [{**bundle("x", 1, 1.0), "report": {"claims": 1, "needs_rendering": [], "oldest_drainable_ms": "soon"}}])], "no age"),
                ("a claims count that is not a number", [row("d", [{**bundle("x", 1, 1.0), "report": {"claims": True, "needs_rendering": []}}])], "usable")):
            s = dd.stores_of(rows_, NOW)[0]
            check(f"{label}: unknown, not over, not 0 days", s["status"] == "unknown" and s["over_bound"] is None and s["oldest_age_days"] is None and why in s["why"], s)
        check("an unknown age keeps the count it did give", dd.stores_of([row("d", [stale])], NOW)[0]["drainable"] == 2)
        edge = dd.stores_of([row("d", [{**bundle("x", 1, None), "report": {"claims": 1, "needs_rendering": [], "oldest_drainable_ms": NOW - 14 * DAY}}]),
                             row("d", [{**bundle("y", 1, None), "report": {"claims": 1, "needs_rendering": [], "oldest_drainable_ms": NOW - 14 * DAY - 1}}])], NOW)
        check("exactly the bound is within it, a millisecond more is over", [s["over_bound"] for s in edge] == [False, True], edge)
        # j217: under --all `claims` is every harvested memory; `drainable` is what waits outside the corpus.
        waiting = {**bundle("w", 800, 1.0, rendering=2), "report": {**bundle("w", 800, 1.0, rendering=2)["report"], "drainable": 3}}
        none_waiting = {**bundle("n", 800, None), "report": {**bundle("n", 800, None)["report"], "drainable": 0, "oldest_drainable_ms": None}}
        got = dd.stores_of([row("d", [waiting, none_waiting])], NOW)
        check("the count is the report's drainable, held included, not claims plus the held",
              got[0]["drainable"] == 3 and got[1]["drainable"] == 0 and got[1]["status"] == "ok" and got[1]["over_bound"] is False, got)
        rep_ = dd.build_report([row("d", [waiting, none_waiting])], NOW)
        check("the totals and the job title read it", rep_["totals"]["claims"] == 3 and "3 claims in 1 stores" in dd.title_of(rep_), dd.title_of(rep_))

        print("fabric-drain-due: the collection itself failing")
        runs = os.path.join(identity.agent_state_dir(), "drain")
        before = sorted(os.listdir(runs))
        for label, spec, want in (("ctl exit 3", ctl([], status=3, name="c8"), "exited 3"),
                                  ("a line that is not JSON", ctl(["not json"], name="c9"), "not JSON"),
                                  ("no rows", ctl([], name="c10"), "no rows"),
                                  ("a missing ctl", os.path.join(tmp, "absent"), "cannot run")):
            code, out, err = run(spec, now=NOW + 40 * DAY)
            check(f"{label}: exit 1, said", code == 1 and want in err, (code, err))
        check("a failing run kept every earlier run and left no directory of its own", sorted(os.listdir(runs)) == before, os.listdir(runs))

        print("fabric-drain-due: the last 4 runs are kept")
        full = ["2026-12-01", "2026-12-08", "2026-12-15", "2026-12-22"]
        for d in full:
            os.makedirs(os.path.join(runs, d), exist_ok=True)
        before_none = sorted(os.listdir(runs))
        code, out, err = run(ctl([{"account": "dev-01", "host": "h", "status": "no answer"}], name="c12"), now=NOW + 60 * DAY)
        check("a run in which no store answered fails and prunes nothing, its report kept",
              code == 1 and "no store answered" in err and set(before_none) <= set(os.listdir(runs))
              and os.path.exists(os.path.join(runs, "2027-03-16", "report.json")), (code, err, os.listdir(runs)))
        shutil.rmtree(os.path.join(runs, "2027-03-16"))
        for d in ("2026-12-01", "2026-12-08", "2026-12-15", "2026-12-22", "2026-12-29", "2027-01-05"):
            os.makedirs(os.path.join(runs, d), exist_ok=True)
        os.makedirs(os.path.join(runs, "notes"), exist_ok=True)
        os.makedirs(os.path.join(tmp, "elsewhere"))
        os.symlink(os.path.join(tmp, "elsewhere"), os.path.join(runs, "2026-11-01"))
        code, out, err = run(ctl(fleet, name="c11"))
        left = sorted(d for d in os.listdir(runs) if d[:1].isdigit())
        check("the newest four dated directories remain", code == 0 and left == ["2026-12-22", "2026-12-29", "2027-01-05", "2027-01-15"], (code, err, left))
        check("a name that is not a date and a link's target are untouched, the link itself is gone",
              "notes" in os.listdir(runs) and os.path.isdir(os.path.join(tmp, "elsewhere")) and not os.path.lexists(os.path.join(runs, "2026-11-01")), os.listdir(runs))

        print("fabric-drain-due: one run at a time, and a stuck fabric-jobs is said")
        import fcntl
        holder = os.open(os.path.join(runs, ".lock"), os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(holder, fcntl.LOCK_EX)
        marker2 = ctl(fleet, name="c13")
        code, out, err = run(marker2)
        check("a run while another holds the lock fails, said, and runs nothing", code == 1 and "holds the drain lock" in err and not os.path.exists(marker2 + ".argv"), (code, err))
        os.close(holder)
        code, out, err = run(marker2)
        check("the lock is released with its holder (positive control)", code == 0, (code, err))
        real_run = dd.subprocess.run

        def hang(argv, **kw):
            if len(argv) > 1 and str(argv[1]).endswith("jobs.py"):
                raise subprocess.TimeoutExpired(argv, kw.get("timeout"))
            return real_run(argv, **kw)
        dd.subprocess.run = hang
        try:
            code, out, err = run(ctl(fleet, name="c14"))
        finally:
            dd.subprocess.run = real_run
        check("a fabric-jobs timeout is a prefixed failure line, not a traceback", code == 1 and err.startswith("fabric-drain-due: fabric-jobs") and "did not finish" in err, (code, err))

        print("fabric-drain-due: the installed command and the units")
        env = {**os.environ, "AGENT_FABRIC_PYTHON": sys.executable}
        bind("python-dev")
        r = subprocess.run([os.path.join(ROOT, "bin", "fabric-drain-due"), "--ctl", marker], capture_output=True, text=True, timeout=60, env=env, check=False)
        check("bin/fabric-drain-due off-role: one line, exit 0", r.returncode == 0 and len(r.stdout.strip().splitlines()) == 1 and "fabric-coordinator" in r.stdout, (r.returncode, r.stdout, r.stderr))
        bind("fabric-coordinator")
        authority(other)
        r = subprocess.run([os.path.join(ROOT, "bin", "fabric-drain-due"), "--ctl", marker], capture_output=True, text=True, timeout=60, env=env, check=False)
        check("bin/fabric-drain-due as a coordinator that is not the holder: names the holder, exit 0",
              r.returncode == 0 and other in r.stdout and len(r.stdout.strip().splitlines()) == 1 and r.stderr == "", (r.returncode, r.stdout, r.stderr))
        authority("")
        r = subprocess.run([os.path.join(ROOT, "bin", "fabric-drain-due"), "--ctl", marker], capture_output=True, text=True, timeout=60, env=env, check=False)
        check("bin/fabric-drain-due with a malformed holder: exit 1 on stderr", r.returncode == 1 and r.stdout == "" and "drain_holder" in r.stderr, (r.returncode, r.stdout, r.stderr))
        authority()
        bind("python-dev")
        r = subprocess.run([os.path.join(ROOT, "bin", "fabric-drain-due"), "--bogus"], capture_output=True, text=True, timeout=60, env=env, check=False)
        check("bad argv exits 2", r.returncode == 2, (r.returncode, r.stderr))
        unit = {}
        for kind in ("service", "timer"):
            with open(os.path.join(ROOT, "runtime", "control", f"agent-fabric-drain.{kind}"), encoding="utf-8") as fh:
                unit[kind] = fh.read()
        svc, timer = unit["service"], unit["timer"]
        check("service: oneshot, runs the shim, bounded to cover the ctl budget plus the job work",
              "Type=oneshot" in svc and "bin/fabric-drain-due" in svc and "TimeoutStartSec=15min" in svc
              and dd.CTL_TIMEOUT_S + 60 + dd.JOBS_TIMEOUT_S * 3 < 15 * 60, svc)
        check("timer: Monday 06:00 UTC, persistent, 15 min spread",
              "OnCalendar=Mon *-*-* 06:00:00 UTC" in timer and "Persistent=true" in timer and "RandomizedDelaySec=15min" in timer and "WantedBy=timers.target" in timer, timer)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
