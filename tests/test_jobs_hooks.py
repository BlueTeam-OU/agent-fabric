#!/usr/bin/env python3
"""fabric-jobs switch wires the fabric's hooks into the clone a job worktree is made from (tools/fabric/jobsparts/branching.py
ensure_hooks, j180). A linked worktree shares its clone's config, so a registered project's clone OUTSIDE projects/ (a drain
hygiene clone: bootstrap step 5 reaches only projects/*) with no core.hooksPath ran no commit-msg, stamped no Fabric-Role, and a
pull request failed its ban checks in CI alone.

The engine is a scratch fabric that is a git repository (githook_fixtures.Fabric.itself) holding a COPY of this checkout's code
(tests/engine_copy.py), and jobs.py is loaded from that copy: the engine root is the code's own checkout (agent-fabric ADR-045
§5 rule 1), so the hooks are the copy under test and "the engine's main checkout" is a directory the case controls, never this
tree; the hook run by a real `git commit` in the job's worktree is the
evidence, not a read of the config. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import jobs_world  # noqa: E402
from git_env import git_env, scrub_process_env  # noqa: E402
from engine_copy import engine_copy  # noqa: E402
from githook_fixtures import Fabric  # noqa: E402
from instance_fixtures import own_instance_tree, write_operator_projects  # noqa: E402
from test_jobs_switch import GH  # noqa: E402 — the fake gh the switch suite answers with
scrub_process_env()
own_instance_tree()
PID = "fixture-proj"


def load_jobs(engine: str):
    spec = importlib.util.spec_from_file_location("jobs_hooks_under_test", os.path.join(engine, "tools", "fabric", "jobs.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:900]}"))
        fails += not good

    def git(path: str, *args: str, ok: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", path, *args], capture_output=True, text=True, env=git_env(), check=ok, timeout=120)

    fab = Fabric(owner_role="fabric-coordinator", link_tools=False)
    with tempfile.TemporaryDirectory(prefix="jobs-hooks-") as tmp:
        try:
            # Copied, not linked: a linked module's real path is this checkout, and its engine_root() with it.
            engine_copy(fab.fabric, only=(".gitignore", "bin/", "runtime/", "routing/", "tools/"))
            fab.itself()
            fab.bind("python-dev")
            hooks = os.path.join(os.path.realpath(fab.fabric), "policies", "githooks")
            fake = os.path.join(tmp, "fake")
            os.makedirs(os.path.join(fake, "bin"))
            with open(os.path.join(fake, "bin", "gh"), "w", encoding="utf-8") as fh:
                fh.write(GH)
            os.chmod(os.path.join(fake, "bin", "gh"), 0o755)
            with open(os.path.join(fake, "gh.json"), "w", encoding="utf-8") as fh:
                json.dump({"states": {}, "open_prs": [], "merged_heads": [], "heads": {}, "head_fails": []}, fh)
            home = os.path.join(tmp, "home")
            os.makedirs(home)
            store = os.path.join(tmp, "store")
            os.makedirs(store)
            with open(os.path.join(store, ".agent-id"), "w") as fh:
                fh.write("01a0f782-7e06-7dee-811f-0a860ed93bf3\n")
            origins = os.path.join(tmp, "origins")
            # The clone is outside any projects/ directory, as a drain hygiene clone is, and registered by its origin.
            registered = jobs_world.seeded(os.path.join(tmp, "drain-wc", "fixture"), origins)
            unregistered = jobs_world.seeded(os.path.join(tmp, "scratch"), origins)
            operator = write_operator_projects(os.path.join(tmp, "operator"), {PID: ["git@example.org:fixture-org/fixture-proj.git"]})

            def register(clone: str) -> None:
                """By marker: a local-path origin is no remote the registry matches. Excluded, so the clone stays clean."""
                with open(os.path.join(clone, ".agent-fabric-project"), "w") as fh:
                    fh.write(PID + "\n")
                with open(os.path.join(clone, ".git", "info", "exclude"), "a") as fh:
                    fh.write(".agent-fabric-project\n")

            register(registered)
            os.environ.update(jobs_world.identity_env(), HOME=home, AGENT_FABRIC_OPERATOR=operator,
                              AGENT_FABRIC_STATE_DIR=fab.state, FAKE_DIR=fake, GH_REPO=jobs_world.GH_REPO,
                              PATH=os.path.join(fake, "bin") + os.pathsep + os.environ.get("PATH", ""), CLAUDE_CODE_SESSION_ID="sess-A",
                              CLAUDE_BRIDGE_URL="http://127.0.0.1:9", CLAUDE_BRIDGE_AUTH_TOKEN="tok",
                              AGENT_FABRIC_HOSTS_REGISTRY=os.path.join(tmp, "none.json"), AGENT_FABRIC_SECRET_STORE=store)
            jobs = load_jobs(fab.fabric)
            sweep = sys.modules["fabric_jobs"].leave_sweep
            quiet = os.path.join(tmp, "quiet-branches.py")
            open(quiet, "w").close()
            sweep.BRANCHES = quiet      # the sweep is not what this suite asks about

            def run(clone: str, *argv: str) -> tuple[int, str, str]:
                os.chdir(clone)
                jobs_world.touch_memory(home, clone)
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    try:
                        rc = jobs.main(list(argv))
                    except SystemExit as e:
                        rc = e.code if isinstance(e.code, int) else 1
                return rc, out.getvalue(), err.getvalue()

            def switch_on(clone: str, title: str, *flags: str) -> tuple[int, str, str, str]:
                """A job on `clone`, switched to; the worktree it made (from the output line)."""
                rc, out, err = run(clone, "add", title, "--working-copy", clone)
                assert rc == 0, err
                jid = out.split()[1]
                rc, out, err = run(clone, "switch", *flags)
                # Dropped whatever the switch said: the next case's switch must find neither an active nor a queued job.
                run(clone, "drop", jid, "the case is over")
                found = re.search(r"^  branch \S+ \(.*\) in (\S+)$", out, re.M)
                return rc, out, err, found.group(1) if found else ""

            def commit_in(path: str) -> str:
                with open(os.path.join(path, "work.txt"), "w") as fh:
                    fh.write("x\n")
                git(path, "add", "-A")
                # The suite's operator, named: the commit-msg hook refuses a work commit where no operator tree stands
                # (#890 F1), and without the variable it looks in the login's own home, which a CI runner keeps empty.
                r = subprocess.run(["git", "-C", path, "commit", "-q", "-m", "work\n\nKind: work"], capture_output=True, text=True,
                                   env=fab.env(AGENT_FABRIC_OPERATOR=operator), timeout=120)
                assert r.returncode == 0, r.stderr
                return git(path, "log", "-1", "--format=%B").stdout

            print("a registered project's clone outside projects/, core.hooksPath unset")
            check("control: the clone has no core.hooksPath", git(registered, "config", "--get", "core.hooksPath", ok=False).returncode == 1)
            rc, out, err, wt = switch_on(registered, "work on the fixture")
            line = f"  +  {registered} ({PID}): core.hooksPath = {hooks}"
            check("the switch succeeds and says the write in one line", rc == 0 and out.count(line + "\n") == 1, out + err)
            check("it is the engine's hooks, absolute, in the clone's shared config",
                  git(registered, "config", "--get", "core.hooksPath").stdout.strip() == hooks
                  and git(wt, "config", "--get", "core.hooksPath").stdout.strip() == hooks, wt)
            check("a real commit in the switch worktree carries the Fabric-Role trailer", "\nFabric-Role: python-dev\n" in commit_in(wt),
                  git(wt, "log", "-1", "--format=%B").stdout)

            print("…and a value already set is left, silently")
            git(registered, "config", "core.hooksPath", "/somewhere/else")
            rc, out, err, _ = switch_on(registered, "a second job")
            check("not re-pointed, not said", git(registered, "config", "--get", "core.hooksPath").stdout.strip() == "/somewhere/else"
                  and "core.hooksPath" not in out + err, out + err)

            print("a checkout that is no registered project's is left unwired")
            rc, out, err, wt = switch_on(unregistered, "scratch work")
            check("the switch works without hooks", rc == 0 and "core.hooksPath" not in out + err
                  and git(unregistered, "config", "--get", "core.hooksPath", ok=False).returncode == 1, out + err)

            print("the engine's own repository keeps its relative value")
            # Called directly: the scratch engine has no origin to switch from. It is registered, so only the rule skips it.
            ensure = sys.modules["fabric_jobs"].branching.ensure_hooks
            register(fab.fabric)
            git(fab.fabric, "worktree", "add", "-q", "-b", "side", os.path.join(tmp, "engine-wt"))
            # Unset, so only the engine rule can keep it out: a value already set would be left by the next rule anyway.
            git(fab.fabric, "config", "--unset", "core.hooksPath")
            said = [ensure(fab.fabric), ensure(os.path.join(tmp, "engine-wt"))]
            check("unset in the engine's own repository, not wired (bootstrap step 4 owns its relative value)",
                  said == ["", ""] and git(fab.fabric, "config", "--get", "core.hooksPath", ok=False).returncode == 1, said)
            git(fab.fabric, "config", "core.hooksPath", "policies/githooks")
            said = [ensure(fab.fabric), ensure(os.path.join(tmp, "engine-wt"))]
            check("registered, and left as bootstrap step 4 wrote it, from the checkout and from a job worktree of it",
                  said == ["", ""] and git(fab.fabric, "config", "--get", "core.hooksPath").stdout.strip() == "policies/githooks", said)

            print("the engine is anchored on its main checkout, never a job worktree of it a sweep removes")
            anchored = jobs_world.seeded(os.path.join(tmp, "drain-wc", "anchored"), origins)
            register(anchored)
            branching = sys.modules["fabric_jobs"].branching
            with mock.patch.object(branching, "FABRIC_ROOT", os.path.join(tmp, "engine-wt")):
                said = ensure(anchored)
            check("a switch run from the engine's job worktree writes the main checkout's hooks",
                  git(anchored, "config", "--get", "core.hooksPath").stdout.strip() == hooks, said)

            def fresh(name: str) -> str:
                clone = jobs_world.seeded(os.path.join(tmp, "drain-wc", name), origins)
                register(clone)
                return clone

            def unwired(clone: str) -> bool:
                return git(clone, "config", "--get", "core.hooksPath", ok=False).returncode == 1

            print("--json: the line is on stderr and stdout stays one JSON object")
            clone = fresh("json")
            rc, out, err, _ = switch_on(clone, "json mode", "--json")
            try:
                shape = sorted(json.loads(out))
            except ValueError:
                shape = None
            check("stderr carries the line, stdout parses", rc == 0 and f"  +  {clone} ({PID}): core.hooksPath = {hooks}" in err
                  and shape is not None and "branch" in shape and "core.hooksPath" not in out, out + err)

            print("a registry that cannot be read refuses the switch, nothing made")
            clone = fresh("badregistry")
            registry = os.path.join(operator, "projects", "registry.json")
            good = open(registry).read()
            rc, out, err = run(clone, "add", "no registry", "--working-copy", clone)
            jid = out.split()[1]
            open(registry, "w").write("{not json")
            try:
                rc, out, err = run(clone, "switch")
            finally:
                open(registry, "w").write(good)
            run(clone, "drop", jid, "the case is over")
            check("refused, said, nothing made, nothing written", rc == 1 and "could not be resolved" in err
                  and git(clone, "worktree", "list", "--porcelain").stdout.count("worktree ") == 1 and unwired(clone), out + err)

            print("a value that cannot be written refuses the switch, nothing made")
            clone = fresh("readonly")
            os.chmod(os.path.join(clone, ".git"), 0o555)
            try:
                rc, out, err, _ = switch_on(clone, "no write")
            finally:
                os.chmod(os.path.join(clone, ".git"), 0o755)
            check("refused, said, nothing made", rc == 1 and "core.hooksPath could not be written" in err
                  and git(clone, "worktree", "list", "--porcelain").stdout.count("worktree ") == 1 and unwired(clone), out + err)

            print("a switch refused after the value was written still says it")
            clone = fresh("fetchfails")
            git(clone, "remote", "set-url", "origin", os.path.join(origins, "gone.git"))
            rc, out, err, _ = switch_on(clone, "no origin")
            check("the refusal is the fetch's, and the written value is said on stderr, once",
                  rc == 1 and "could not be chosen" in err and err.count(f"  +  {clone} ({PID}): core.hooksPath = {hooks}") == 1
                  and git(clone, "config", "--get", "core.hooksPath").stdout.strip() == hooks, out + err)

            print("a switch refused by the job list's proof, after the clone was chosen, still says the value it wrote")
            clone = fresh("proofrefused")
            needs = sys.modules["fabric_jobs.needs"]
            refusal = sys.modules["fabric_jobs.base"].Refused("the world says no")
            rc, out, err = run(clone, "add", "proof refuses", "--working-copy", clone)
            jid = out.split()[1]
            # Only the switch: `add` and `drop` prove their own rows, and a dropped job is what the next case needs.
            with mock.patch.object(needs, "prove", side_effect=refusal):
                rc, out, err = run(clone, "switch")
            run(clone, "drop", jid, "the case is over")
            check("the refusal is the proof's, the written value is said on stderr once, no worktree is left",
                  rc == 1 and "the world says no" in err and err.count(f"  +  {clone} ({PID}): core.hooksPath = {hooks}") == 1
                  and git(clone, "worktree", "list", "--porcelain").stdout.count("worktree ") == 1
                  and git(clone, "config", "--get", "core.hooksPath").stdout.strip() == hooks, out + err)

            print("a clone whose hooks cannot be found refuses the switch, before any worktree is made")
            lost = jobs_world.seeded(os.path.join(tmp, "drain-wc", "lost"), origins)
            register(lost)
            os.rename(hooks, hooks + ".gone")
            try:
                rc, out, err, _ = switch_on(lost, "no hooks to point at")
            finally:
                os.rename(hooks + ".gone", hooks)
            worktrees = git(lost, "worktree", "list", "--porcelain").stdout.count("worktree ")
            check("refused, said, nothing made, nothing written", rc == 1 and "its commits would carry no Fabric-Role" in err and worktrees == 1
                  and git(lost, "config", "--get", "core.hooksPath", ok=False).returncode == 1, out + err)
        finally:
            fab.cleanup()
    print(f"{'FAILED' if fails else 'ok'}: {fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
