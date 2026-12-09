#!/usr/bin/env python3
"""tools/fabric/workspace_trust.py on scratch .claude.json files: the named
folders become trusted, every other key stays as read, the file keeps its
mode, and nothing is written when nothing changes."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "tools", "fabric", "workspace_trust.py")


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    with tempfile.TemporaryDirectory() as tmp:
        home = os.path.join(tmp, "home")
        ws, wc = os.path.join(home, "projects"), os.path.join(home, "projects", "demo")
        os.makedirs(wc)
        cfg = os.path.join(home, ".claude.json")
        before = {"oauthAccount": {"x": 1}, "projects": {wc: {"allowedTools": ["a"], "hasTrustDialogAccepted": False}}}
        with open(cfg, "w") as f:
            json.dump(before, f)
        os.chmod(cfg, 0o600)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        env["HOME"] = home

        def run(*a: str, e: dict | None = None) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, TOOL, *a], env=e or env, capture_output=True, text=True, timeout=60)

        r = run("--dry-run", ws, wc)
        check("--dry-run says what it would do and writes nothing", r.returncode == 0 and "(would write)" in r.stdout
              and json.load(open(cfg)) == before, r.stdout)
        r = run(ws, wc, os.path.join(home, "missing"))
        doc = json.load(open(cfg))
        check("the folders are trusted", doc["projects"][ws]["hasTrustDialogAccepted"] is True
              and doc["projects"][wc]["hasTrustDialogAccepted"] is True, doc)
        keys = ("hasTrustDialogAccepted", "hasClaudeMdExternalIncludesApproved", "hasClaudeMdExternalIncludesWarningShown")
        check("…and their external CLAUDE.md imports approved, the warning marked shown",
              all(doc["projects"][d].get(k) is True for d in (ws, wc) for k in keys), doc)
        check("…every other key kept as read", doc["oauthAccount"] == {"x": 1} and doc["projects"][wc]["allowedTools"] == ["a"])
        check("…a folder that does not exist is skipped, never recorded",
              os.path.join(home, "missing") not in doc["projects"] and "not a directory" in r.stdout, r.stdout)
        check("…and the file keeps its mode", os.stat(cfg).st_mode & 0o777 == 0o600, oct(os.stat(cfg).st_mode))
        mtime = os.stat(cfg).st_mtime_ns
        r = run(ws, wc)
        check("a re-run changes nothing and writes nothing", r.returncode == 0 and "+" not in r.stdout
              and os.stat(cfg).st_mtime_ns == mtime, r.stdout)
        doc["projects"][wc]["hasClaudeMdExternalIncludesApproved"] = False
        with open(cfg, "w") as f:
            json.dump(doc, f)
        r = run(ws, wc)
        doc = json.load(open(cfg))
        check("a folder trusted but with its imports unapproved is not settled: approved, said with +",
              r.returncode == 0 and doc["projects"][wc]["hasClaudeMdExternalIncludesApproved"] is True
              and f"  +  {os.path.realpath(wc)}:" in r.stdout and f"  =  {os.path.realpath(ws)}:" in r.stdout, r.stdout)

        with open(cfg, "w") as f:
            f.write("[1, 2]")
        r = run(ws)
        check("a file that is not a JSON object: exit 1, nothing written", r.returncode == 1 and open(cfg).read() == "[1, 2]", r.stderr)

        other = os.path.join(tmp, "cfgdir")
        os.makedirs(other)
        r = run(ws, e={**env, "CLAUDE_CONFIG_DIR": other})
        check("CLAUDE_CONFIG_DIR is where the file lives when set, as Claude Code reads it",
              r.returncode == 0 and json.load(open(os.path.join(other, ".claude.json")))["projects"][ws]["hasTrustDialogAccepted"] is True)
        sys.path.insert(0, os.path.dirname(TOOL))
        import workspace_trust as wt
        drain = os.path.join(home, "drain-wc")
        inside = os.path.join(drain, "2026-12-08", "copy-a")
        os.makedirs(inside)
        os.makedirs(os.path.join(drain, "2026-12-09", "copy-b"))
        sibling = os.path.join(home, "drain-wc-other", "2026-12-08", "copy-c")
        loose = os.path.join(home, "elsewhere")
        os.makedirs(sibling)
        os.makedirs(os.path.join(loose, "inner"))
        os.symlink(loose, os.path.join(drain, "2026-12-08", "link"))
        os.symlink(loose, os.path.join(drain, "2026-12-10"))
        open(os.path.join(drain, "stray-file"), "w").close()
        os.makedirs(os.path.join(drain, "2026-12-08", "copy-a", "sub"))
        copies = wt.drain_copies(home)
        check("the drain's copies are <date>/<copy>, two levels down, directories only, no symlink",
              copies == [inside, os.path.join(drain, "2026-12-09", "copy-b")], copies)
        check("no drain root: no copies", wt.drain_copies(os.path.join(tmp, "nohome")) == [])
        with open(cfg, "w") as f:
            f.write("{}")
        run(*copies)
        # A failure prints a count, never the set: CodeQL taints any value read from a .claude.json, which holds the
        # account's OAuth record in a real home, and fails the PR on printing it (#835).
        trusted = {d for d, v in json.load(open(cfg))["projects"].items() if v.get("hasTrustDialogAccepted") is True}
        check("a copy under the drain root is trusted after the trust step",
              os.path.realpath(inside) in trusted, f"{len(trusted)} trusted")
        check("…the root, the date, a sub-directory, a sibling path and a symlink target are not",
              not trusted & {os.path.realpath(p) for p in (drain, os.path.dirname(inside), os.path.join(inside, "sub"),
                                                            sibling, os.path.dirname(sibling), loose)}, f"{len(trusted)} trusted")
        linkhome = os.path.join(tmp, "linkhome")
        os.makedirs(os.path.join(linkhome, "real-root", "2026-12-08", "copy-z"))
        os.symlink(os.path.join(linkhome, "real-root"), os.path.join(linkhome, "drain-wc"))
        check("a drain root that is itself a symlink holds no copies: its folders are outside ~/drain-wc once resolved",
              wt.drain_copies(linkhome) == [], f"{len(wt.drain_copies(linkhome))} copies")
        check("usage: exit 2", run().returncode == 2)
    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
