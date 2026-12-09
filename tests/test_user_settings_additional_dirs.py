#!/usr/bin/env python3
"""permissions.additionalDirectories at user scope (runtime/claude-code/user-settings.py):
a session that moves into a job worktree outside its launch directory is not
asked for folder access. Real paths, existing directories only, add-only."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

from instance_fixtures import write_operator_policy

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(HERE, "runtime", "claude-code", "user-settings.py")
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import launch  # noqa: E402,F401  (loads the fabric_launcher package)
from fabric_launcher import session  # noqa: E402


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    with tempfile.TemporaryDirectory(prefix="test_user_settings_additional_dirs.") as tmp:
        tmp = os.path.realpath(tmp)
        fake = os.path.join(tmp, "claude")
        with open(fake, "w") as f:
            f.write('#!/bin/sh\necho \'{"environment": [], "allow": [], "soft_deny": [], "hard_deny": []}\'\n')
        os.chmod(fake, 0o755)
        home = os.path.join(tmp, "home")
        os.makedirs(home)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "AGENT_FABRIC_"))}
        env.update(AGENT_FABRIC_CLAUDE=fake, AGENT_FABRIC_LOCAL_BIN=os.path.join(tmp, "bin"),
                   AGENT_FABRIC_OPERATOR=write_operator_policy(tmp), HOME=home)
        settings = os.path.join(tmp, "settings.json")

        def run(*extra):
            return subprocess.run([sys.executable, SCRIPT, settings, *extra], capture_output=True, text=True,
                                  env=env, timeout=120)

        def dirs():
            with open(settings) as f:
                return json.load(f)["permissions"].get("additionalDirectories")

        def put(d):
            with open(settings, "w") as f:
                json.dump(d, f)

        projects, drain, scratch = (os.path.join(home, n) for n in ("projects", "drain-wc", "agent-fabric-tmp"))

        # The writer repeats the launcher's scratch root rather than import it.
        want = session.default_tmpdir({"HOME": home})
        check("the scratch root is the launcher's", want == scratch, want)

        put({})
        os.makedirs(projects)
        os.makedirs(scratch)
        r = run()
        check("first write lists the existing ones as real paths, in order",
              r.returncode == 0 and dirs() == [projects, scratch], (dirs(), r.stderr))
        r = run()
        check("a missing one is not written and the file settles",
              r.stdout.startswith("  =  ") and dirs() == [projects, scratch], (r.stdout, dirs()))
        os.makedirs(drain)
        r = run("--dry-run")
        check("a dry run on an unsettled file says so and writes nothing",
              r.stdout.startswith("  +  ") and "(would write)" in r.stdout and dirs() == [projects, scratch],
              (r.stdout, dirs()))
        run()
        check("creating it later adds it on the next run", dirs() == [projects, scratch, drain], dirs())
        r = run()
        check("no duplicate on rerun", r.stdout.startswith("  =  ") and len(dirs()) == 3, (r.stdout, dirs()))

        put({"permissions": {"additionalDirectories": ["/mine"]}})
        run()
        check("the account's own entry is kept and first", dirs() == ["/mine", projects, drain, scratch], dirs())
        put({"permissions": {"additionalDirectories": [projects, "/mine"]}})
        run()
        check("an entry already there keeps its place", dirs() == [projects, "/mine", drain, scratch], dirs())

        for bad in ("/srv/mine", ["/srv/mine", 7]):
            put({"permissions": {"additionalDirectories": bad}})
            r = run()
            check(f"a value that is not a list of paths is refused, the file untouched: {bad!r}",
                  r.returncode == 1 and r.stderr.startswith("  !  ") and "additionalDirectories" in r.stderr
                  and dirs() == bad, (r.returncode, r.stderr, dirs()))

        os.rmdir(drain)
        os.symlink(projects, drain)
        put({})
        run()
        r = run()
        check("two names for one directory are listed once, and the file settles",
              dirs() == [projects, scratch] and r.stdout.startswith("  =  "), (dirs(), r.stdout))
        os.remove(drain)
        os.makedirs(drain)

        real = os.path.join(tmp, "real-projects")
        os.rename(projects, real)
        os.symlink(real, projects)
        put({})
        run()
        check("a symlinked projects is written as its target", dirs() == [real, drain, scratch], dirs())
    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
