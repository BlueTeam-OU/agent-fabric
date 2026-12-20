#!/usr/bin/env python3
"""tools/fabric/review_mcp/ and bin/fabric-review-mcp (agent-fabric ADR-065 §2 A and B): one case per threat the review tools are built
against, each with its positive control (the same thing done without the guard does happen), and the real server over stdio as Claude
Code runs it. The sandbox cases need unprivileged user namespaces; where the host refuses them (CI's Ubuntu 24.04, and a container that refuses bwrap its namespaces) or has no bwrap they print a `skip`
line saying so and are not counted as passed. Plain script: prints ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import atexit
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tests"))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from instance_fixtures import own_instance_tree  # noqa: E402

own_instance_tree()

from review_mcp import gittools, runner, sandbox, scope, server as srv  # noqa: E402
import review_brief  # noqa: E402
from github import review_coverage  # noqa: E402

BIN = os.path.join(HERE, "bin", "fabric-review-mcp")
fails = 0
# A sleep the cases start has a duration no other run uses, so a process an earlier, killed run left behind is not taken for this one's.
TAG = str(os.getpid())


def check(label: str, ok: bool, detail: str = "") -> None:
    global fails
    print(("  ok    " if ok else "  FAIL  ") + label + ("" if ok else f"\n        {detail[:600]}"))
    fails += 0 if ok else 1


def skip(label: str, why: str) -> None:
    print(f"  skip  {label}: {why}")


def sh(argv: list[str], cwd: str, timeout: int = 60) -> str:
    """A fixture command, in an environment of its own: the session's git config would sign these commits."""
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ["HOME"], "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}
    return subprocess.run(argv, cwd=cwd, env=env, check=True, capture_output=True, text=True, timeout=timeout).stdout.strip()


def unstamped(text: str) -> str:
    """The result without its `OBS: obs-N` line: the older cases are the oracle for everything after it, unchanged."""
    first, _, rest = text.partition("\n")
    return rest if first.startswith("OBS: obs-") else text


def alive(pid: int) -> bool:
    """A zombie is not alive: the container's pid 1 may not reap what a killed group leaves."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as fh:
            return fh.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def read_pid(path: str, wait: float = 10.0) -> int:
    """The shell creates its pidfile empty and fills it a moment later (`>` truncates before `echo` writes),
    so a reader that gets there first sees "" (ValueError) or no file; wait, bounded, for a whole line."""
    deadline = time.monotonic() + wait
    while True:
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except FileNotFoundError:
            text = ""
        if text.endswith("\n"):
            return int(text)
        if time.monotonic() >= deadline:
            raise AssertionError(f"no whole pid in {path} after {wait}s: {text!r}")
        time.sleep(0.01)


def processes_with(needle: str) -> list[int]:
    found = []
    for name in os.listdir("/proc"):
        if name.isdigit() and int(name) != os.getpid():
            try:
                with open(f"/proc/{name}/cmdline", "rb") as fh:
                    if needle.encode() in fh.read() and alive(int(name)):
                        found.append(int(name))
            except OSError:
                pass
    return found


def userns_refused() -> str | None:
    """Why the sandbox cases cannot run here, or None. A host without bwrap is refused like one whose kernel
    refuses user namespaces: subprocess would raise FileNotFoundError and end the suite instead of skipping."""
    if shutil.which("bwrap", path=os.environ.get("PATH", "")) is None:
        return "bubblewrap (bwrap) is not installed"
    p = subprocess.run(["bwrap", "--unshare-all", "--ro-bind", "/", "/", "--", "/usr/bin/true"],
                       capture_output=True, text=True, timeout=30)
    return None if p.returncode == 0 else (p.stderr.strip().splitlines() or [f"exit {p.returncode}"])[0]


def main() -> int:
    scratch = os.path.realpath(tempfile.mkdtemp(prefix="test_review_mcp."))
    atexit.register(shutil.rmtree, scratch, True)
    home = os.path.join(scratch, "home")
    for d in (home, os.path.join(home, "tmp"), os.path.join(home, ".ssh"), os.path.join(home, ".config", "agent-fabric"), os.path.join(scratch, "marks")):
        os.makedirs(d)
    # The suite's own environment, not the session's or the runner's: a secret planted to prove a child never sees it, and nothing else.
    os.environ.clear()
    os.environ.update({"PATH": "/usr/bin:/bin", "HOME": home, "TMPDIR": os.path.join(home, "tmp"), "LANG": "C.UTF-8",
                       "FABRIC_TEST_API_TOKEN": "hostile-secret-value", "GIT_EXTERNAL_DIFF": os.path.join(scratch, "mark.sh")})
    tempfile.tempdir = None
    secret_file = os.path.join(home, ".config", "agent-fabric", "secrets.env")
    ssh_file = os.path.join(home, ".ssh", "id_ed25519")
    for f in (secret_file, ssh_file):
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("PLANTED-SECRET-CONTENT\n")
    mark = os.path.join(scratch, "mark.sh")
    with open(mark, "w", encoding="utf-8") as fh:
        fh.write(f'#!/bin/sh\ntouch "{scratch}/marks/$1"\n[ "$1" = textconv ] && cat "$2"\nexit 0\n')
    os.chmod(mark, 0o755)
    marks = os.path.join(scratch, "marks")

    clone = os.path.join(home, "work", "clone")
    os.makedirs(clone)
    sh(["git", "init", "-q", "-b", "main", clone], scratch)
    with open(os.path.join(clone, "f.txt"), "w") as fh:
        fh.write("one\n")
    sh(["git", "add", "."], clone)
    sh(["git", "commit", "-q", "-m", "base"], clone)
    base = sh(["git", "rev-parse", "HEAD"], clone)
    with open(os.path.join(clone, "f.txt"), "w") as fh:
        fh.write("two\n")
    with open(os.path.join(clone, ".gitattributes"), "w") as fh:
        fh.write("*.txt diff=evil\n")          # the pull request's attributes, checked out in the session's clone as its branch is
    sh(["git", "add", "."], clone)
    sh(["git", "commit", "-q", "-m", "head"], clone)
    head = sh(["git", "rev-parse", "HEAD"], clone)
    sh(["git", "branch", "dup", base], clone)
    sh(["git", "tag", "dup", head], clone)
    sh(["git", "worktree", "add", "-q", "--detach", os.path.join(home, "work", "wt"), base], clone)
    other = os.path.join(home, "work", "other")
    sh(["git", "init", "-q", other], scratch)
    sh(["git", "commit", "-q", "--allow-empty", "-m", "x"], other)
    os.environ["CLAUDE_PROJECT_DIR"] = clone
    evidence = review_brief.evidence_path(review_brief.repo_name_of(clone), head)
    os.makedirs(os.path.dirname(evidence), exist_ok=True)
    sh(["git", "worktree", "add", "-q", "--detach", evidence, head], clone)
    server = srv.Server()

    def call(name: str, **args) -> tuple[bool, str]:
        r = server.call(name, args)
        return r["isError"], unstamped(r["content"][0]["text"])

    print("-- option injection: a leading \"-\" in every field")
    valid = {"review_diff": {"base": base, "head": head, "pathspec": "f.txt"},
             "review_log": {"head": head, "base": base, "path": "f.txt"},
             "review_show": {"rev": head, "path": "f.txt"},
             "review_blame": {"rev": head, "path": "f.txt", "line_start": 1},
             "review_grep": {"rev": head, "pattern": "two", "pathspec": "f.txt"},
             "review_check": {"head": head, "argv": ["true"]}}
    for tool, args in valid.items():
        if tool != "review_check":
            err, text = call(tool, **args)
            check(f"{tool}: the valid call works (positive control)", not err, text)
        for key, value in args.items():
            if isinstance(value, str):
                err, text = call(tool, **{**args, key: "-x"})
                check(f"{tool}.{key} = \"-x\" is refused", err and "may not start with" in text, text)
        err, text = call(tool, **{**args, "repository": "-x"})
        check(f"{tool}.repository = \"-x\" is refused", err and "may not start with" in text, text)
    err, text = call("review_check", head=head, argv=["-c", "true"])
    check("review_check: argv[0] = \"-c\" is refused", err and "may not start with" in text, text)
    err, text = call("review_diff", base=base, head=head, pathspec=[":(top)f.txt"])
    check("a pathspec that begins with magic is refused", err and "pathspec magic" in text, text)
    err, text = call("review_show", rev=head, path="../x")
    check("a path that climbs out of the tree is refused", err and "inside the repository" in text, text)

    print("-- every argument through a validator, and no exception from a tool ends the server (#358 round 3 R1)")
    props = {name: entry[2] for name, entry in server.tools.items()}
    for tool, args in valid.items():
        for key in props[tool]:
            for label, bad in (("a list", [1]), ("an object", {"a": 1}), ("a fraction", 1.5)):
                err, text = call(tool, **{**args, key: bad})
                check(f"{tool}.{key} = {label} is refused by a validator, not by the server's backstop", err and "failed inside the server" not in text, text)
        ping = server.handle({"jsonrpc": "2.0", "id": 9, "method": "ping"})
        check(f"{tool}: the next ping is answered", ping == {"jsonrpc": "2.0", "id": 9, "result": {}}, str(ping))
    for key, bad in (("patch", 1), ("patch", "yes"), ("patch", [])):
        err, text = call("review_log", head=head, **{key: bad})
        check(f"review_log.{key} = {bad!r} is not a switch", err and "true or false" in text, text)
    err, text = call("review_log", head=head, path=0)
    check("a falsy non-string is refused, not read as absent", err and "must be a string" in text, text)
    err, text = call("review_log", head=head, patch=False)
    check("control: patch = false is a valid switch", not err, text)
    real_log = gittools.review_log

    def boom(args):
        raise TypeError("PLANTED-VALUE in the message")
    server.tools["review_log"] = (boom, *server.tools["review_log"][1:])
    err, text = call("review_log", head=head)
    server.tools["review_log"] = (real_log, *server.tools["review_log"][1:])
    check("an exception from a tool is a result naming the tool and the type, never its message",
          err and "review_log" in text and "TypeError" in text and "PLANTED" not in text, text)
    err, text = call("review_log", head=head, max_count=1)
    check("control: the same server answers the next call", not err and text.startswith(head), text)
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "review_diff", "arguments": {"base": base, "head": head, "output": [1]}}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "review_diff", "arguments": {"base": base, "head": head, "output": {"a": 1}}}},
            {"jsonrpc": "2.0", "id": 3, "method": "ping"}]
    r = subprocess.run([BIN], input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True, timeout=60,
                       env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": clone, "HOME": home, "AGENT_FABRIC_PYTHON": sys.executable})
    by = {json.loads(ln)["id"]: json.loads(ln) for ln in r.stdout.splitlines()}
    check("over stdio: output as a list or an object is refused and the ping after it is answered",
          r.returncode == 0 and by.get(1, {}).get("result", {}).get("isError") and by.get(2, {}).get("result", {}).get("isError")
          and by.get(3, {}).get("result") == {}, r.stdout + r.stderr)

    print("-- revisions: resolved by git, ambiguity refused, the id used")
    err, text = call("review_log", head="no-such-ref")
    check("an unresolvable rev is refused", err and "does not name a commit" in text, text)
    err, text = call("review_show", rev=f"{head}:f.txt")
    check("a rev that names a blob, not a commit, is refused", err and "does not name a commit" in text, text)
    err, text = call("review_log", head="dup")
    check("a name that is a branch and a tag is refused as ambiguous", err and "ambiguous" in text, text)
    err, text = call("review_log", head="refs/tags/dup", max_count=1)
    check("the same name spelled in full resolves (positive control)", not err and text.startswith(head), text)
    seen: list[tuple[str, ...]] = []
    real_run_git = gittools.run_git

    def recording(repo, *a, **kw):
        seen.append(a)
        return real_run_git(repo, *a, **kw)
    gittools.run_git = recording
    try:
        call("review_log", head="main", max_count=1)
    finally:
        gittools.run_git = real_run_git
    log_args = next(a for a in seen if a[0] == "log")
    check("the commit id git resolved reaches the command, not the text given", head in log_args and "main" not in log_args, str(log_args))

    print("-- repository: the session clone or one of its worktrees")
    err, text = call("review_log", head="HEAD", repository=other)
    check("a repository that is not the clone is refused", err and "not the session's clone" in text, text)
    err, text = call("review_log", head="HEAD", repository=os.path.join(clone, ".git"))
    check("the clone's .git directory is not its toplevel and is refused", err and "not the session's clone" in text, text)
    err, text = call("review_log", head="HEAD", repository=os.path.join(home, "work", "wt"), max_count=1)
    check("a worktree of the clone is allowed (positive control)", not err, text)
    err, text = call("review_log", head="HEAD", repository=clone, max_count=1)
    check("the clone itself is allowed (positive control)", not err, text)
    os.environ["CLAUDE_PROJECT_DIR"] = os.path.join(clone, "..", "other")
    err, text = call("review_log", head="HEAD", repository=clone)
    check("the clone is whatever CLAUDE_PROJECT_DIR names: another one makes this a foreign repository", err, text)
    os.environ.pop("CLAUDE_PROJECT_DIR")
    err, text = call("review_log", head="HEAD")
    check("without CLAUDE_PROJECT_DIR nothing is allowed", err and "CLAUDE_PROJECT_DIR" in text, text)
    os.environ["CLAUDE_PROJECT_DIR"] = clone

    print("-- program-running config: a repository-local key, the pull request's attributes, the environment")
    keys = (("diff.evil.textconv", f"{mark} textconv"), ("diff.external", f"{mark} external"))
    sh(["git", "config", "diff.evil.textconv", f"{mark} textconv"], clone)
    plain = ["git", "-c", "core.attributesFile=/dev/null", "diff", base, head]
    sh(plain, clone)
    check("control: plain git with the attribute and the config runs the textconv driver", os.path.exists(os.path.join(marks, "textconv")))
    os.unlink(os.path.join(marks, "textconv"))
    err, text = call("review_diff", base=base, head=head)
    check("review_diff over the same clone runs no driver, and still shows the change", not err and "+two" in text
          and not os.path.exists(os.path.join(marks, "textconv")), text)
    err, text = call("review_log", head=head, base=base, patch=True)
    check("review_log -p runs no driver", not err and not os.path.exists(os.path.join(marks, "textconv")), text)
    err, text = call("review_show", rev=head)
    check("review_show runs no driver", not err and not os.path.exists(os.path.join(marks, "textconv")), text)
    err, text = call("review_blame", rev=head, path="f.txt", line_start=1)
    check("review_blame runs no driver", not err and not os.path.exists(os.path.join(marks, "textconv")), text)
    sh(["git", "config", "--unset", "diff.evil.textconv"], clone)
    sh(["git", "config", "diff.external", f"{mark} external"], clone)
    sh(["git", "diff", base, head], clone)
    check("control: plain git with diff.external set runs it", os.path.exists(os.path.join(marks, "external")))
    os.unlink(os.path.join(marks, "external"))
    err, text = call("review_diff", base=base, head=head)
    check("review_diff with diff.external set (config and GIT_EXTERNAL_DIFF) runs no program", not err and "+two" in text
          and not os.path.exists(os.path.join(marks, "external")), text)
    sh(["git", "config", "--unset", "diff.external"], clone)
    with open(os.path.join(home, ".gitconfig"), "w") as fh:
        fh.write(f"[diff]\n\texternal = {mark} globalext\n")
    plain_env = {**os.environ, "GIT_CONFIG_GLOBAL": os.path.join(home, ".gitconfig"), "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(["git", "-C", clone, "diff", base, head], env={k: v for k, v in plain_env.items() if k != "GIT_EXTERNAL_DIFF"},
                   capture_output=True, timeout=30)
    check("control: plain git reads a global config that names a diff program", os.path.exists(os.path.join(marks, "globalext")))
    os.unlink(os.path.join(marks, "globalext"))
    os.environ["XDG_CONFIG_HOME"] = home
    err, text = call("review_diff", base=base, head=head)
    del os.environ["XDG_CONFIG_HOME"]
    check("a global config that names a diff program is not read", not err and not os.path.exists(os.path.join(marks, "globalext")), text)
    del keys
    pinned = gittools.git_argv("/r", "log")
    for key in ("core.fsmonitor=false", "core.hooksPath=/dev/null", "core.pager=cat", "core.attributesFile=/dev/null", "diff.external=",
                "protocol.allow=never"):
        check(f"git is run with -c {key}", "-c" in pinned and key in pinned, str(pinned))
    check("git is run with --no-pager and the empty tree as attribute source",
          "--no-pager" in pinned and f"--attr-source={gittools.EMPTY_TREE}" in pinned, str(pinned))
    for verb, fn in (("diff", gittools.review_diff), ("log", gittools.review_log), ("show", gittools.review_show)):
        seen.clear()
        gittools.run_git = recording
        try:
            fn({"base": base, "head": head, "rev": head})
        finally:
            gittools.run_git = real_run_git
        used = next(a for a in seen if a[0] == verb)
        check(f"git {verb} is run with --no-ext-diff and --no-textconv", "--no-ext-diff" in used and "--no-textconv" in used, str(used))
    seen.clear()
    gittools.run_git = recording
    try:
        gittools.review_blame({"rev": head, "path": "f.txt", "line_start": 1})
        gittools.review_show({"rev": head, "path": "f.txt"})
    finally:
        gittools.run_git = real_run_git
    check("git blame and git show of a file are run with --no-textconv",
          all("--no-textconv" in a for a in seen if a[0] in ("blame", "show")), str(seen))

    print("-- config keys that name a FILE: a pull request's symlink at that path is not followed (round 1 C1)")
    wt = os.path.join(home, "work", "wt")
    leak_dir = os.path.join(scratch, "leak")
    os.makedirs(leak_dir)
    marker_rev, marker_map, marker_order = (os.path.join(leak_dir, n) for n in ("revs", "map", "order"))
    with open(marker_rev, "w", encoding="utf-8") as fh:
        fh.write("LEAKMARKER-REVS\n")
    with open(marker_map, "w", encoding="utf-8") as fh:
        fh.write("LEAKMARKER-NAME <t@e>\n")
    with open(marker_order, "w", encoding="utf-8") as fh:
        fh.write("b.txt\na.txt\n")
    for name, target in (("pr-revs", marker_rev), ("pr-map", marker_map), ("pr-order", marker_order)):
        os.symlink(target, os.path.join(clone, name))         # the pull request's tree, as its branch is checked out in the session's clone
        os.symlink(target, os.path.join(wt, name))
    for key, value in (("blame.ignoreRevsFile", "pr-revs"), ("mailmap.file", "pr-map"), ("diff.orderFile", "pr-order")):
        sh(["git", "config", key, value], clone)       # a worktree shares the clone's config
    for n in ("a.txt", "b.txt", "é a.txt", "sp ace.txt"):
        with open(os.path.join(wt, n), "w", encoding="utf-8") as fh:
            fh.write("x\n")
    sh(["git", "add", "a.txt", "b.txt", "é a.txt", "sp ace.txt"], wt)
    sh(["git", "commit", "-q", "-m", "files"], wt)
    tip = sh(["git", "rev-parse", "HEAD"], wt)
    plain_blame = subprocess.run(["git", "-C", clone, "blame", "-L1,1", head, "--", "f.txt"], capture_output=True, text=True, timeout=30)
    check("control: plain git blame reads blame.ignoreRevsFile through the symlink and quotes its first line",
          "LEAKMARKER-REVS" in plain_blame.stderr, plain_blame.stdout + plain_blame.stderr)
    with open(marker_rev, "w", encoding="utf-8") as fh:
        fh.write(f"{base}\n")
    plain_blame = subprocess.run(["git", "-C", clone, "blame", "-L1,1", head, "--", "f.txt"], capture_output=True, text=True, timeout=30)
    check("control: plain git blame shows the author name the symlinked mailmap.file gives", "LEAKMARKER-NAME" in plain_blame.stdout, plain_blame.stdout)
    plain_order = sh(["git", "-C", wt, "diff", "--name-only", base, tip], scratch).splitlines()
    check("control: plain git diff orders by the symlinked diff.orderFile", plain_order.index("b.txt") < plain_order.index("a.txt"), str(plain_order))
    # The marker of the revs file is first an invalid object name (the error that quoted it), then a real commit (the ignore list that
    # changes what blame shows); neither may be seen through the tool.
    for shape in ("LEAKMARKER-REVS\n", f"{base}\n"):
        with open(marker_rev, "w", encoding="utf-8") as fh:
            fh.write(shape)
        err, text = call("review_blame", rev=head, path="f.txt", line_start=1)
        check(f"review_blame with blame.ignoreRevsFile at a symlink ({shape.strip()[:14]}): ok, the file is not read, no marker in the result",
              not err and "LEAKMARKER" not in text and text.split()[0].lstrip("^").startswith(head[:7]), text)
    err, text = call("review_blame", rev=head, path="f.txt", line_start=1)
    check("review_blame with mailmap.file at a symlink: the mailmap name is not applied", not err and "LEAKMARKER-NAME" not in text, text)
    err, text = call("review_log", head=head, base=base, patch=True)
    check("review_log -p with mailmap.file at a symlink: the mailmap name is not applied", not err and "LEAKMARKER-NAME" not in text, text)
    err, text = call("review_diff", base=base, head=tip, output="name-only", repository=wt)
    check("review_diff with diff.orderFile at a symlink: the order file is not read (a.txt before b.txt)",
          not err and text.splitlines().index("a.txt") < text.splitlines().index("b.txt"), text)
    for tool, args in (("review_diff", {"base": base, "head": head}), ("review_log", {"head": head}), ("review_show", {"rev": head}),
                       ("review_grep", {"rev": head, "pattern": "two"}), ("review_blame", {"rev": head, "path": "f.txt", "line_start": 1})):
        err, text = call(tool, **args)
        check(f"{tool}: no marker of the three symlinked files in its result", not err and "LEAKMARKER" not in text, text)
    for key in ("mailmap.file=", "mailmap.blob=", "diff.orderFile=/dev/null", "core.excludesFile=/dev/null", "core.quotePath=false", "diff.renames=true"):
        check(f"git is run with -c {key}", key in gittools.git_argv("/r", "log"), key)
    seen.clear()
    gittools.run_git = recording
    try:
        gittools.review_blame({"rev": head, "path": "f.txt", "line_start": 1})
    finally:
        gittools.run_git = real_run_git
    check("git blame is run with --no-ignore-revs-file (a -c cannot clear the list)", any("--no-ignore-revs-file" in a for a in seen if a[0] == "blame"), str(seen))
    for key in ("blame.ignoreRevsFile", "mailmap.file", "diff.orderFile"):
        sh(["git", "config", "--unset", key], clone)

    print("-- paths are printed as written, so a coverage block copied from the output is the set post-review compares (round 1 R3)")
    wanted = set(review_coverage.diff_paths(wt, base, tip))
    check("control: review_coverage.diff_paths holds the non-ASCII and the space-bearing path", {"é a.txt", "sp ace.txt"} <= wanted, str(wanted))
    quoted = subprocess.run(["git", "-C", wt, "diff", "--name-only", base, tip], capture_output=True, text=True, timeout=30).stdout
    check("control: plain git diff --name-only quotes the non-ASCII path", '"\\303\\251 a.txt"' in quoted, quoted)
    err, text = call("review_diff", base=base, head=tip, output="name-only", repository=wt)
    check("review_diff name-only lists exactly the paths diff_paths lists", not err and set(text.splitlines()) == wanted, text)
    err, text = call("review_diff", base=base, head=tip, output="name-status", repository=wt)
    check("review_diff name-status lists exactly the paths diff_paths lists", not err and {ln.split("\t", 1)[1] for ln in text.splitlines()} == wanted, text)
    err, text = call("review_diff", base=base, head=tip, output="stat", repository=wt)
    check("review_diff stat names the non-ASCII path as written", not err and "é a.txt" in text and "\\303" not in text, text)
    err, text = call("review_grep", rev=tip, pattern="x", fixed=True, repository=wt)
    check("review_grep names the non-ASCII path as written", not err and "é a.txt" in text and "\\303" not in text, text)

    print("-- the environment of a child")
    dump = os.path.join(scratch, "envdump")
    fake_git = os.path.join(scratch, "fake-git")
    with open(fake_git, "w") as fh:
        fh.write(f'#!/bin/sh\nenv > "{dump}"\nexit 1\n')
    os.chmod(fake_git, 0o755)
    gittools.GIT = fake_git
    try:
        call("review_log", head="HEAD")
    finally:
        gittools.GIT = "git"
    dumped = open(dump, encoding="utf-8").read()
    check("control: the process holds the secret, and git's child gets PATH", os.environ["FABRIC_TEST_API_TOKEN"] and "PATH=" in dumped)
    check("a secret of the process is not in the git child's environment", "hostile-secret-value" not in dumped and "FABRIC_TEST_API_TOKEN" not in dumped
          and "GIT_EXTERNAL_DIFF" not in dumped, dumped)
    check("the child's environment pins git off the system and global config", "GIT_CONFIG_NOSYSTEM=1" in dumped and "GIT_CONFIG_GLOBAL=/dev/null" in dumped, dumped)
    check("CLEAN_ENV is the review guard's own list", scope.clean_env_names() == ast_clean_env(), str(scope.clean_env_names()))
    try:
        scope.clean_env_names(os.path.join(scratch, "no-such-guard.py"))
        check("an unreadable guard file refuses to start a child", False)
    except scope.ToolError:
        check("an unreadable guard file refuses to start a child", True)

    print("-- output cap and wall budget")
    ran = runner.run_bounded(["/usr/bin/yes"], {"PATH": "/usr/bin"}, scratch, 20, 1000)
    check("a flood is cut at the cap, and the child is ended", ran.cut and len(ran.out) == 1000 and ran.returncode is None)
    check("the cut is said in the text", "output cut at 1000 bytes" in runner.text_of(ran.out, 1000, True))
    ran = runner.run_bounded(["/usr/bin/printf", "abc"], {"PATH": "/usr/bin"}, scratch, 20, 1000)
    check("control: output under the cap is whole and unmarked", not ran.cut and ran.out == b"abc" and ran.returncode == 0)
    pidfile = os.path.join(scratch, "child.pid")
    # The race forced: the file is empty at the read (made here, so nothing is polled for), then holds half a
    # number, then the line.
    open(pidfile, "w", encoding="utf-8").close()
    lag = subprocess.Popen(["/bin/sh", "-c", f'sleep 0.3; printf 42 > "{pidfile}"; sleep 0.3; echo 4242 > "{pidfile}"'])
    try:
        raced = read_pid(pidfile)
    finally:
        lag.wait()
    check("a pidfile read before its writer has written waits for it", raced == 4242, str(raced))
    # A pid left here would be read as the next case's own if its shell never got to write.
    os.unlink(pidfile)
    t0 = time.monotonic()
    # The budget must outlast the shell's write of its pidfile, or the case reads nothing to check.
    ran = runner.run_bounded(["/bin/sh", "-c", f'sleep 4711.{TAG} & echo $! > "{pidfile}"; wait'], {"PATH": "/usr/bin:/bin"}, scratch, 3, 1000)
    child = read_pid(pidfile)
    time.sleep(0.2)
    check("a program that outlives its budget is ended at it", ran.timed_out and time.monotonic() - t0 < 10)
    check("its whole process group is ended, the forked child too", not alive(child) and not processes_with(f"4711.{TAG}"), str(child))
    ran = runner.run_bounded(["/bin/sh", "-c", f'sleep 4712.{TAG} & echo $! > "{pidfile}"; exit 0'], {"PATH": "/usr/bin:/bin"}, scratch, 20, 1000)
    child = read_pid(pidfile)
    time.sleep(0.2)
    check("a child left behind by a program that exited is ended with the group, and the exit is kept",
          ran.returncode == 0 and not ran.timed_out and not alive(child), str(child))
    real_select = runner.select.select

    # The previous case's pid is still in the file: without this, interrupted() would read it at once and raise before
    # the new shell has written its own, so the group kill would be checked against a child that was never started.
    os.unlink(pidfile)

    def interrupted(*a, **kw):
        # The shell writes its pidfile after the fork; an interrupt raised before that ends the group
        # with nothing to read back, so wait (bounded) for the child's pid to be there.
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                read_pid(pidfile, 0)
                break
            except (AssertionError, ValueError):
                time.sleep(0.01)
        raise KeyboardInterrupt

    runner.select.select = interrupted
    try:
        runner.run_bounded(["/bin/sh", "-c", f'sleep 4713.{TAG} & echo $! > "{pidfile}"; wait'], {"PATH": "/usr/bin:/bin"}, scratch, 20, 1000)
        raised = False
    except KeyboardInterrupt:
        raised = True
    finally:
        runner.select.select = real_select
    child = read_pid(pidfile)
    time.sleep(0.2)
    check("an interrupt in the read ends the whole process group and is not swallowed",
          raised and not alive(child) and not processes_with(f"4713.{TAG}"), str(child))
    gittools.CAP_BYTES, gittools.BUDGET_S = 200, 20.0
    try:
        err, text = call("review_log", head=head, max_count=1000, patch=True)
        check("a tool's result says it was cut", not err and "output cut at 200 bytes" in text, text)
    finally:
        gittools.CAP_BYTES, gittools.BUDGET_S = 100_000, 30.0
    slow = os.path.join(scratch, "slow-git")
    with open(slow, "w") as fh:
        fh.write(f"#!/bin/sh\nexec sleep 4714.{TAG}\n")
    os.chmod(slow, 0o755)
    gittools.GIT, gittools.BUDGET_S = slow, 1.0
    try:
        t0 = time.monotonic()
        err, text = call("review_log", head="HEAD")
        check("a git that outlives the budget is a refusal that says so", err and "did not finish within" in text and time.monotonic() - t0 < 10, text)
    finally:
        gittools.GIT, gittools.BUDGET_S = "git", 30.0

    print("-- review_check: the sandbox's arguments")
    common = subprocess.run(["git", "-C", clone, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True,
                            timeout=30).stdout.strip()
    own = subprocess.run(["git", "-C", evidence, "rev-parse", "--path-format=absolute", "--git-dir"], capture_output=True, text=True,
                         timeout=30).stdout.strip()
    argv = sandbox.bwrap_argv("bwrap", evidence, common, own, ["true"])
    for opt in ("--unshare-all", "--die-with-parent", "--new-session", "--clearenv"):
        check(f"the sandbox is run with {opt}", opt in argv, str(argv))
    check("no namespace is shared back: nothing names --share-net", not any(a.startswith("--share") for a in argv), str(argv))
    check("the git directory is bound by an allowlist: no bind of the common directory itself, none of its config, hooks or logs",
          common not in [argv[i + 2] for i, a in enumerate(argv) if a == "--ro-bind"] and
          not any(os.path.join(common, n) == a for n in ("config", "config.worktree", "hooks", "logs", "info") for a in argv), str(argv))
    check("and the objects, the refs and the worktree's own HEAD are bound read-only",
          all(x in argv and argv[argv.index(x) - 1] == "--ro-bind" for x in (os.path.join(common, "objects"), os.path.join(common, "refs"), os.path.join(own, "HEAD"))), str(argv))
    check("TMPDIR is /tmp and /tmp, /dev and /proc are made new",
          argv[argv.index("TMPDIR") - 1:argv.index("TMPDIR") + 2] == ["--setenv", "TMPDIR", "/tmp"]
          and all(x in argv for x in ("--dev", "--proc")) and argv[argv.index("--tmpfs") + 1] == "/tmp", str(argv))
    check("the only writable bind is none: every bind of the worktree and the object store is read-only",
          "--bind" not in argv and "--dev-bind" not in argv and argv[argv.index(evidence) - 1] == "--ro-bind", str(argv))

    print("-- review_check: no bound path holds key material (#358 round 3 C1)")
    binds = [(argv[i + 1], argv[i + 2]) for i, a in enumerate(argv) if a == "--ro-bind"]
    dests = [d for _s, d in binds]
    check("/etc/ssl is not bound whole, nor /etc, nor /opt", not any(d in ("/etc", "/etc/ssl", "/opt", "/usr/local") for d in dests), str(dests))
    check("the certificates are bound by name", "/etc/ssl/certs" in dests or not os.path.exists("/etc/ssl/certs"), str(dests))
    check("/usr/local is put down empty and the toolchain given back",
          ("/usr/local" in argv and argv[argv.index("/usr/local") - 1] == "--tmpfs") or not os.path.isdir("/usr/local"), str(argv))
    etc = os.path.join(scratch, "etc")
    for rel, text in (("ssl/certs/ca.pem", "CERT"), ("ssl/private/key.pem", "PLANTED-PRIVATE-KEY"), ("ssl/openssl.cnf", "CNF"),
                      ("pki/tls/private/key.pem", "PLANTED-PRIVATE-KEY")):
        os.makedirs(os.path.dirname(os.path.join(etc, rel)), exist_ok=True)
        with open(os.path.join(etc, rel), "w", encoding="utf-8") as fh:
            fh.write(text)
    # The Debian layout, planted: /usr/lib/ssl/private exists there and is covered by an empty tmpfs, which is a mask and no bind.
    usr = os.path.join(scratch, "usr")
    os.makedirs(os.path.join(usr, "lib", "ssl", "private"), exist_ok=True)
    key_argv = sandbox.bwrap_argv("bwrap", evidence, common, own, ["true"], etc=etc, usr=usr)
    no_usr_argv = sandbox.bwrap_argv("bwrap", evidence, common, own, ["true"], etc=etc, usr=os.path.join(scratch, "no-usr"))
    check("control: the planted key is readable to this login", "PLANTED" in open(os.path.join(etc, "ssl", "private", "key.pem"), encoding="utf-8").read())
    bind_flags = ("--ro-bind", "--bind", "--bind-try", "--ro-bind-try", "--dev-bind", "--dev-bind-try")
    bound = [key_argv[i + k] for i, a in enumerate(key_argv) if a in bind_flags for k in (1, 2)]
    check("the fixture's key directories are bound by no argument: no source or destination of a bind names a private directory",
          not any("private" in b for b in bound), str(bound))
    masked = [key_argv[i + 1] for i, a in enumerate(key_argv) if a == "--tmpfs"]
    check("while the host's /usr/lib/ssl/private, where it exists, is covered by an empty tmpfs", "/usr/lib/ssl/private" in masked, str(masked))
    check("control: where it does not exist nothing is put down for it", "/usr/lib/ssl/private" not in
          [no_usr_argv[i + 1] for i, a in enumerate(no_usr_argv) if a == "--tmpfs"], str(no_usr_argv))
    host_private = [d for d in ("/usr/lib/ssl/private",) if os.path.isdir(d)]
    check("and the host's own private directories are bound by no argument either", not any(h in bound for h in host_private), str(bound))
    check("while its certificates are", any(a.endswith("ssl/certs") for a in key_argv), str(key_argv))
    # Debian and Ubuntu (#358 round 4 F5): /usr/lib/ssl/private is a link to /etc/ssl/private, which is not bound, so in the sandbox it dangles
    # and a mount on it is refused. The link resolves outside every bound root, so mask_target puts no tmpfs on it (it decides on the resolved path).
    link_usr = os.path.join(scratch, "usr-link")
    os.makedirs(os.path.join(link_usr, "lib", "ssl"), exist_ok=True)
    os.symlink(os.path.join(etc, "ssl", "private"), os.path.join(link_usr, "lib", "ssl", "private"))
    dangling_usr = os.path.join(scratch, "usr-dangling")
    os.makedirs(os.path.join(dangling_usr, "lib", "ssl"), exist_ok=True)
    os.symlink(os.path.join(scratch, "nowhere"), os.path.join(dangling_usr, "lib", "ssl", "private"))
    for label, fixture in (("resolving", link_usr), ("dangling", dangling_usr)):
        link_argv = sandbox.bwrap_argv("bwrap", evidence, common, own, ["true"], etc=etc, usr=fixture)
        check(f"a {label} link at lib/ssl/private gets no mount (positive control: the directory above does)",
              "/usr/lib/ssl/private" not in link_argv and "/usr/lib/ssl/private" in key_argv, str(link_argv))
    # Every mask is decided on the resolved path (#358 round 5 C1, F5): a link anywhere on the way, not only at the last name, changes where
    # the directory is. Fixtures: lib/ssl is (or its private is) a link, to a place inside the fixture usr, outside every bound root, or to the root.
    def fixture_usr(name, links, dirs):
        root = os.path.join(scratch, name)
        for d in dirs:
            os.makedirs(os.path.join(root, d), exist_ok=True)
        for where, target in links.items():
            os.makedirs(os.path.dirname(os.path.join(root, where)), exist_ok=True)
            os.symlink(target.replace("ROOT", root), os.path.join(root, where))
        return root

    def tmpfs_of(argv_):
        return [argv_[i + 1] for i, a in enumerate(argv_) if a == "--tmpfs"]

    def argv_of(fixture):
        return sandbox.bwrap_argv("bwrap", evidence, common, own, ["true"], etc=etc, usr=fixture)

    inside = fixture_usr("usr-target-inside", {"lib/ssl/private": "../../share/site-private"}, ["share/site-private"])
    middle_out = fixture_usr("usr-middle-outside", {"lib/ssl": os.path.join(etc, "ssl")}, [])
    middle_in = fixture_usr("usr-middle-inside", {"lib/ssl": "../share/ssl"}, ["share/ssl/private"])
    check("a link to a directory inside the bound /usr: the tmpfs goes on the target, where it shows inside, and not on the link",
          "/usr/share/site-private" in tmpfs_of(argv_of(inside)) and "/usr/lib/ssl/private" not in tmpfs_of(argv_of(inside)), str(argv_of(inside)))
    check("a link at a middle component to a place outside every bound root: no mount, and the layout is not refused (control: the plain "
          "directory above is covered)", "/usr/lib/ssl/private" not in tmpfs_of(argv_of(middle_out)) and not any(
              t.startswith("/usr/lib/ssl") for t in tmpfs_of(argv_of(middle_out))) and "/usr/lib/ssl/private" in masked, str(argv_of(middle_out)))
    check("a link at a middle component to a place inside: the tmpfs goes on the resolved directory",
          "/usr/share/ssl/private" in tmpfs_of(argv_of(middle_in)) and "/usr/lib/ssl/private" not in tmpfs_of(argv_of(middle_in)),
          str(argv_of(middle_in)))
    for label, target in (("the usr itself", "ROOT"), ("a directory that holds it", os.path.dirname(os.path.join(scratch, "x")))):
        to_root = fixture_usr("usr-to-root", {"lib/ssl/private": target}, [])
        try:
            argv_of(to_root)
            refused = ""
        except sandbox.Unproved as exc:
            refused = str(exc)
        os.unlink(os.path.join(to_root, "lib", "ssl", "private"))
        check(f"a link to {label} is refused with a line that names the path and says no check is run",
              "usr-to-root/lib/ssl/private" in refused and "no check is run" in refused, refused)
    check("control: a plain key directory is not refused", "/usr/lib/ssl/private" in masked)
    # The launcher's link follows its mask (#358 round 6 C1): with /usr/local a link to a place inside /usr, the tmpfs is on the resolved
    # directory and the link is made there, not at the name, which is hidden by the link above it.
    def link_pairs(argv_):
        return [(argv_[i + 1], argv_[i + 2]) for i, a in enumerate(argv_) if a == "--symlink" and argv_[i + 2].endswith("fabric-python")]

    saved_link = sandbox.python_pin.LINK
    sandbox.python_pin.LINK = "/usr/local/bin/fabric-python"
    try:
        for name, links, dirs, want_dir in (
                ("usr-local-moved", {"local": "share/local", "share/local/bin/fabric-python": "/opt/pin/bin/python3"}, ["share/local/bin"], "/usr/share/local"),
                ("usr-local-plain", {"local/bin/fabric-python": "/opt/pin/bin/python3"}, ["local/bin"], "/usr/local")):
            fixture = fixture_usr(name, links, dirs)
            moved_argv = argv_of(fixture)
            check(f"{name}: the mask is on {want_dir} and the launcher's link is made below it, with its own text",
                  want_dir in tmpfs_of(moved_argv) and ("/opt/pin/bin/python3", want_dir + "/bin/fabric-python") in link_pairs(moved_argv),
                  str(moved_argv))
            check(f"{name}: and it is the only link, so none is made at a name the mask hides",
                  link_pairs(moved_argv) == [("/opt/pin/bin/python3", want_dir + "/bin/fabric-python")], str(link_pairs(moved_argv)))
        check("control: a mask with no link to make makes none (the launcher is absent on the host)", not any(
            True for _ in link_pairs(argv_of(fixture_usr("usr-local-nolink", {}, ["local/bin"])))))
    finally:
        sandbox.python_pin.LINK = saved_link
    # No destination the argv builds under a tree bound whole may be, or sit below, a link: the class, over every mount flag, on the host's own layout.
    dest_flags = {"--tmpfs": 1, "--ro-bind": 2, "--bind": 2, "--bind-try": 2, "--ro-bind-try": 2, "--dev-bind": 2, "--dev-bind-try": 2}
    host_argv = sandbox.bwrap_argv("bwrap", evidence, common, own, ["true"], etc=etc)
    whole = tuple(r + "/" for r in sandbox.SYSTEM_RO + sandbox.SYSTEM_LINKED)
    moved = [d for i, a in enumerate(host_argv) if a in dest_flags for d in (host_argv[i + dest_flags[a]],)
             if d.startswith(whole) and os.path.realpath(d) != d]
    check("every mount destination under a bound tree is its own resolved path on this host", not moved, str(moved))
    check("control: the check sees a destination that is moved (a link to a directory)",
          os.path.realpath(os.path.join(middle_in, "lib", "ssl", "private")) != os.path.join(middle_in, "lib", "ssl", "private"))

    print("-- review_check: the proved sandbox")
    why = userns_refused()
    if why:
        skip("review_check cases", f"this host cannot run the sandbox ({why})")
        # The refusal is a contract of its own: it needs no bwrap, so it is asserted wherever the sandbox cases cannot run,
        # a host that has bwrap but refuses its namespaces included (CI's images carry bwrap since j830). The call sees a
        # PATH with no bwrap on it, and git through a link of its own, since git sits beside bwrap in /usr/bin.
        nobwrap = os.path.join(scratch, "path-without-bwrap")
        os.makedirs(nobwrap, exist_ok=True)
        if not os.path.lexists(os.path.join(nobwrap, "git")):
            os.symlink(shutil.which("git"), os.path.join(nobwrap, "git"))
        kept = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not os.path.exists(os.path.join(d, "bwrap"))]
        saved_path = os.environ.get("PATH", "")
        os.environ["PATH"] = os.pathsep.join([nobwrap, *kept])
        try:
            done = os.path.join(scratch, "ran-anyway")
            err, text = fresh("review_check", head=head, argv=["sh", "-c", f'touch "{done}"'])
        finally:
            os.environ["PATH"] = saved_path
        check("bwrap not installed: review_check runs nothing and one line says so",
              err and "not installed" in text and "\n" not in text and not os.path.exists(done), text)
    else:
        sandbox_cases(server, call, head, base, clone, evidence, scratch, home, secret_file, ssh_file, marks)

    print("-- a partial clone: a missing object is refused, never fetched (ADR-065: no tool fetches)")
    partial_cases(scratch, home, srv, gittools, scope)

    print("-- no bytecode is written into the install tree")
    bytecode_cases(scratch, home)

    print("-- the server over stdio")
    env = {"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": clone, "HOME": home, "AGENT_FABRIC_PYTHON": sys.executable}
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "review_log", "arguments": {"head": head, "max_count": 1}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "review_log", "arguments": {"head": "-x"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "nope"}]
    r = subprocess.run([BIN], input="\n".join(json.dumps(m) for m in msgs) + "\nnot json\n", env=env, capture_output=True, text=True, timeout=60)
    out = [json.loads(ln) for ln in r.stdout.splitlines()]
    by = {o.get("id"): o for o in out}
    check("exit 0 at end of input, stderr empty", r.returncode == 0 and r.stderr == "", r.stderr)
    check("initialize names the server fabric-review", by[1]["result"]["serverInfo"]["name"] == "fabric-review", str(by[1]))
    check("the notification gets no answer: five requests and one bad line, six answers", len(out) == 6, str(len(out)))
    check("tools/list: the six tools, each with an input schema",
          [t["name"] for t in by[2]["result"]["tools"]] == ["review_diff", "review_log", "review_show", "review_blame", "review_grep", "review_check"]
          and all(t["inputSchema"]["type"] == "object" for t in by[2]["result"]["tools"]), str(by[2]))
    check("tools/call: a log of the head", by[3]["result"]["isError"] is False and by[3]["result"]["content"][0]["text"].startswith("OBS: obs-1\n" + head))
    check("a refusal is a result with isError, not a protocol error", by[4]["result"]["isError"] is True and "error" not in by[4])
    check("an unknown method is -32601; a line that is not JSON is -32700 with a null id",
          by[5]["error"]["code"] == -32601 and by[None]["error"]["code"] == -32700, str(by))

    print("test_review_mcp:", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


def fetch_children(trace: str) -> int:
    """How many `git fetch` children the GIT_TRACE file at `trace` shows git to have started."""
    if not os.path.exists(trace):
        return 0
    with open(trace, encoding="utf-8", errors="replace") as fh:
        return sum(1 for ln in fh if "run_command" in ln and " fetch" in ln)


def partial_cases(scratch, home, server_mod, gittools_mod, scope_mod) -> None:
    """A --filter=blob:none clone has commits and no blobs; a commit the origin gained afterwards is missing altogether. Git fetches either
    from the promisor remote on its own, through a `git fetch` child, which protocol.allow=never makes fail but does not prevent."""
    origin, part = os.path.join(scratch, "promisor-origin"), os.path.join(scratch, "promisor-clone")
    sh(["git", "init", "-q", "-b", "main", origin], scratch)
    sh(["git", "config", "uploadpack.allowFilter", "true"], origin)
    sh(["git", "config", "uploadpack.allowAnySHA1InWant", "true"], origin)
    with open(os.path.join(origin, "f.txt"), "w") as fh:
        fh.write("one\n")
    sh(["git", "add", "."], origin)
    sh(["git", "commit", "-q", "-m", "first"], origin)
    sh(["git", "clone", "-q", "--no-checkout", "--filter=blob:none", "file://" + origin, part], scratch)
    with open(os.path.join(origin, "f.txt"), "w") as fh:
        fh.write("two\n")
    sh(["git", "commit", "-q", "-am", "second"], origin)
    have, missing = sh(["git", "rev-parse", "HEAD~1"], origin), sh(["git", "rev-parse", "HEAD"], origin)
    trace = os.path.join(scratch, "partial.trace")

    def trial(argv_flag: bool, env_flag: bool) -> list[tuple[str, bool, str]]:
        """Each tool on the partial clone, with GIT_TRACE added to the children's environment and the argv or the environment switch
        taken out as asked: (tool, refused, text)."""
        real_env, real_argv = scope_mod.git_env, gittools_mod.git_argv

        def traced_env(source=None):
            e = {**real_env(source), "GIT_TRACE": trace}
            if not env_flag:
                e.pop("GIT_NO_LAZY_FETCH")
            return e

        def argv(repository, *args):
            a = real_argv(repository, *args)
            return a if argv_flag else [x for x in a if x != "--no-lazy-fetch"]
        scope_mod.git_env, gittools_mod.git_argv = traced_env, argv
        os.environ["CLAUDE_PROJECT_DIR"] = part
        try:
            srv = server_mod.Server()
            out = []
            for tool, args in (("review_show", {"rev": missing}), ("review_log", {"head": missing}),
                               ("review_show", {"rev": have, "path": "f.txt"}), ("review_log", {"head": have, "patch": True}),
                               ("review_diff", {"base": have, "head": missing})):
                r = srv.call(tool, args)
                out.append((tool + " " + " ".join(f"{k}={str(v)[:7]}" for k, v in args.items()), r["isError"], r["content"][0]["text"]))
            return out
        finally:
            scope_mod.git_env, gittools_mod.git_argv = real_env, real_argv
            os.environ["CLAUDE_PROJECT_DIR"] = os.path.join(home, "work", "clone")

    cfg = os.path.join(part, ".git", "config")
    before = (open(cfg, "rb").read(), os.stat(cfg).st_mtime_ns)
    for label, argv_flag, env_flag in (("both switches", True, True), ("the argv switch alone", True, False), ("the environment switch alone", False, True)):
        if os.path.exists(trace):
            os.remove(trace)
        results = trial(argv_flag, env_flag)
        check(f"{label}: resolve, show and log of an absent commit or blob are refused, none gives content",
              all(err for _, err, _ in results[:4]), str(results))
        check(f"{label}: git started no fetch child", fetch_children(trace) == 0, open(trace).read() if os.path.exists(trace) else "")
        check(f"{label}: the partial clone's .git/config is the same bytes with the same mtime",
              (open(cfg, "rb").read(), os.stat(cfg).st_mtime_ns) == before)
    # Positive control: with neither switch, the very same calls do start the fetch child, so a count of 0 above can fail.
    if os.path.exists(trace):
        os.remove(trace)
    trial(False, False)
    check("positive control: without either switch the same calls start a fetch child", fetch_children(trace) > 0)
    check("git_argv carries --no-lazy-fetch and git_env GIT_NO_LAZY_FETCH=1 whatever the caller passes",
          "--no-lazy-fetch" in gittools_mod.git_argv(part, "log") and scope_mod.git_env({"PATH": "/x"}).get("GIT_NO_LAZY_FETCH") == "1")


def bytecode_cases(scratch, home) -> None:
    """The server, started on a copy of the tree that has no __pycache__, leaves none, by the launcher (-B) and by the module alone (the
    line before its imports); a copy whose server.py lacks that line and is started without -B does leave one, so the check can fail."""
    def pycaches(tree: str) -> list[str]:
        return [d for d, names, _ in os.walk(tree) if "__pycache__" in names]

    def tree(name: str, mutate=None) -> str:
        root = os.path.join(scratch, name)
        shutil.copytree(HERE, root, ignore=shutil.ignore_patterns("__pycache__", ".git", "*.pyc"), symlinks=True)
        if mutate:
            mutate(root)
        return root

    def start(argv: list[str]) -> subprocess.CompletedProcess:
        env = {"PATH": "/usr/bin:/bin", "HOME": home, "CLAUDE_PROJECT_DIR": os.path.join(home, "work", "clone"), "AGENT_FABRIC_PYTHON": sys.executable}
        return subprocess.run(argv, input='{"jsonrpc":"2.0","id":1,"method":"ping"}\n', env=env, capture_output=True, text=True, timeout=60)

    def drop_line(root: str) -> None:
        f = os.path.join(root, "tools", "fabric", "review_mcp", "server.py")
        with open(f, encoding="utf-8") as fh:
            text = fh.read()
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("\n".join(ln for ln in text.split("\n") if "dont_write_bytecode" not in ln))

    launcher = tree("bytecode-launcher", drop_line)      # without the module's own line, so -B in the launcher is what is proved
    r = start([os.path.join(launcher, "bin", "fabric-review-mcp")])
    check("the launcher serves a ping on a tree with no caches, whose server.py has no bytecode line", '"result"' in r.stdout, r.stdout + r.stderr)
    check("and leaves no __pycache__ in the tree", pycaches(launcher) == [], str(pycaches(launcher)))
    alone = tree("bytecode-module")
    r = start([sys.executable, "-I", os.path.join(alone, "tools", "fabric", "review_mcp", "server.py")])
    check("the module started by `python -I` alone serves a ping and leaves no __pycache__", '"result"' in r.stdout and pycaches(alone) == [], str(pycaches(alone)))
    control = tree("bytecode-control", drop_line)
    r = start([sys.executable, "-I", os.path.join(control, "tools", "fabric", "review_mcp", "server.py")])
    check("positive control: without the line, and without -B, the same start does write a __pycache__",
          '"result"' in r.stdout and pycaches(control) != [], r.stdout + r.stderr)


def ast_clean_env() -> tuple[str, ...]:
    """CLEAN_ENV as the guard's own text assigns it, found without scope.py's reader."""
    import ast
    with open(scope.GUARD, encoding="utf-8") as fh:
        for node in ast.parse(fh.read()).body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "CLEAN_ENV":
                return tuple(ast.literal_eval(node.value))
    return ()


def fresh(tool: str, **args) -> tuple[bool, str]:
    """A server of its own: the proofs of the one the other cases used are not the proofs of this one."""
    r = srv.Server().call(tool, args)
    return r["isError"], unstamped(r["content"][0]["text"])


def sandbox_cases(server, call, head, base, clone, evidence, scratch, home, secret_file, ssh_file, marks) -> None:
    def run(*argv: str, **kw) -> tuple[bool, str]:
        return call("review_check", head=head, argv=list(argv), **kw)

    def exit_of(text: str) -> str:
        return text.splitlines()[0]

    py = "/usr/bin/python3"
    mount_scratch = os.path.join(scratch, "mount-on-link")
    os.makedirs(os.path.join(mount_scratch, "dir"))
    os.symlink("../nowhere", os.path.join(mount_scratch, "link"))
    refused = subprocess.run(["bwrap", "--unshare-all", "--ro-bind", "/", "/", "--ro-bind", mount_scratch, "/mnt", "--tmpfs", "/mnt/link", "--", "/usr/bin/true"],
                             capture_output=True, text=True, timeout=30)
    accepted = subprocess.run(["bwrap", "--unshare-all", "--ro-bind", "/", "/", "--ro-bind", mount_scratch, "/mnt", "--tmpfs", "/mnt/dir", "--", "/usr/bin/true"],
                              capture_output=True, text=True, timeout=30)
    # The refusal names the destination, not the word "symlink": the Ubuntu 26.04 runner's bubblewrap says "No such file or directory" for a
    # dangling link, older ones "symlink"; the directory case accepting beside it is what ties the refusal to the link.
    check("control: this bwrap refuses a tmpfs on a symlink destination and accepts one on a directory",
          refused.returncode != 0 and "/mnt/link" in refused.stderr and accepted.returncode == 0, refused.stderr + accepted.stderr)
    link_usr = os.path.join(scratch, "usr-link")
    where = {k: subprocess.run(["git", "-C", d, "rev-parse", "--path-format=absolute", flag], capture_output=True, text=True, timeout=30).stdout.strip()
             for k, d, flag in (("common", clone, "--git-common-dir"), ("own", evidence, "--git-dir"))}
    probe_argv = sandbox.bwrap_argv("bwrap", evidence, where["common"], where["own"], ["/bin/sh", "-c", "exit 42"], usr=link_usr)
    ran = subprocess.run(probe_argv, capture_output=True, text=True, timeout=60)
    check("a sandbox built over the Debian layout (lib/ssl/private a link) starts", ran.returncode == 42, ran.stderr)
    # A link at a middle component to a place outside the roots (#358 round 5 F5): the mask used to be put on it, and bwrap exited 1.
    probe_argv = sandbox.bwrap_argv("bwrap", evidence, where["common"], where["own"], ["/bin/sh", "-c", "exit 42"], usr=os.path.join(scratch, "usr-middle-outside"))
    ran = subprocess.run(probe_argv, capture_output=True, text=True, timeout=60)
    check("a sandbox over a layout with lib/ssl a link out of the roots starts", ran.returncode == 42, ran.stderr)
    # A link into the bound tree (#358 round 5 C1): the fixture stands where bwrap_argv puts /usr, and the mask it decides is run for real.
    target_usr = os.path.join(scratch, "usr-target-inside")
    with open(os.path.join(target_usr, "share", "site-private", "key.pem"), "w", encoding="utf-8") as fh:
        fh.write("PLANTED-SITE-KEY")
    target = sandbox.mask_target(os.path.join(target_usr, "lib", "ssl", "private"), [(os.path.realpath(target_usr), "/mnt")])
    for label, mask in (("covered", ["--perms", "0555", "--tmpfs", target or ""]), ("not covered (control)", [])):
        ran = subprocess.run(["bwrap", "--unshare-all", "--ro-bind", "/", "/", "--ro-bind", target_usr, "/mnt", *mask, "--",
                              "/bin/cat", "/mnt/lib/ssl/private/key.pem"], capture_output=True, text=True, timeout=60)
        check(f"a key behind a link into the bound tree, {label}: " + ("unreadable inside" if mask else "readable inside"),
              ("PLANTED" not in ran.stdout and ran.returncode != 0) if mask else ran.stdout == "PLANTED-SITE-KEY", ran.stdout + ran.stderr)
    # The launcher's link at a moved mask (#358 round 6 C1), run for real: /usr/local a link to share/local inside the fixture, which stands
    # where bwrap_argv puts /usr; the fixture's link text is a program that answers, so the answer is the link's, made at the moved place.
    moved_usr = os.path.join(scratch, "usr-local-run")
    os.makedirs(os.path.join(moved_usr, "share", "local", "bin"))
    os.symlink("share/local", os.path.join(moved_usr, "local"))
    os.symlink("/usr/bin/python3", os.path.join(moved_usr, "share", "local", "bin", "fabric-python"))
    saved_pin = (sandbox.python_pin.LINK, sandbox.python_pin.PREFIX)
    sandbox.python_pin.LINK, sandbox.python_pin.PREFIX = "/usr/local/bin/fabric-python", os.path.join(scratch, "no-such-prefix")
    try:
        moved_argv = sandbox.bwrap_argv("bwrap", evidence, where["common"], where["own"], ["true"], usr=moved_usr)
    finally:
        sandbox.python_pin.LINK, sandbox.python_pin.PREFIX = saved_pin
    at = moved_argv.index("--symlink", moved_argv.index("/usr/share/local") if "/usr/share/local" in moved_argv else 0)
    for label, extra in (("made", moved_argv[at:at + 3]), ("not made (control)", [])):
        ran = subprocess.run(["bwrap", "--unshare-all", "--ro-bind", "/", "/", "--ro-bind", moved_usr, "/mnt", "--perms", "0555", "--tmpfs", "/mnt/share/local",
                              *(["--symlink", extra[1], "/mnt/share/local/bin/fabric-python"] if extra else []), "--",
                              "/mnt/local/bin/fabric-python", "--version"], capture_output=True, text=True, timeout=60)
        check(f"a launcher link {label} at the moved mask: fabric-python " + ("answers inside" if extra else "is missing inside"),
              ran.stdout.startswith("Python 3") if extra else ran.returncode != 0, ran.stdout + ran.stderr)
    err, text = run("git", "log", "--oneline", "-1")
    check("a check runs in the head worktree: git log works there (positive control)", not err and exit_of(text) == "exit 0" and "head" in text, text)
    err, text = run("sh", "-c", "pwd")
    check("its working directory is the head worktree", f"\n{evidence}\n" in text, text)
    for label, path in (("~/.config/agent-fabric/secrets.env", secret_file), ("a file under ~/.ssh", ssh_file)):
        check(f"control: {label} exists and is readable outside the sandbox", "PLANTED" in open(path, encoding="utf-8").read())
        err, text = run("cat", path)
        check(f"reading {label} from inside fails and shows nothing", exit_of(text) != "exit 0" and "PLANTED" not in text, text)
    for name in (".gnupg", ".password-store"):
        os.makedirs(os.path.join(home, name), exist_ok=True)
    err, text = run("sh", "-c", f'ls -A "{home}"')
    check("the home inside holds neither the secret stores nor the keys", not any(n in text.split("---")[1] for n in (".ssh", ".config", ".gnupg", ".password-store")), text)
    err, text = run("sh", "-c", f'echo x > "{evidence}/planted"')
    check("a write to the head worktree fails and leaves nothing", exit_of(text) != "exit 0" and not os.path.exists(f"{evidence}/planted"), text)
    common = subprocess.run(["git", "-C", clone, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True,
                            timeout=30).stdout.strip()
    err, text = run("sh", "-c", f'echo x > "{common}/planted"')
    check("a write to the clone's git directory fails and leaves nothing", exit_of(text) != "exit 0" and not os.path.exists(f"{common}/planted"), text)
    err, text = run("sh", "-c", f'echo x > "{clone}/planted"')
    check("a write into the clone's own tree fails (it is not even there)", exit_of(text) != "exit 0" and not os.path.exists(f"{clone}/planted"), text)
    subprocess.run(["git", "-C", clone, "config", "remote.origin.url", "https://x-access-token:PLANTED-REMOTE-TOKEN@example.invalid/r.git"],
                   check=True, timeout=30)
    own = subprocess.run(["git", "-C", evidence, "rev-parse", "--path-format=absolute", "--git-dir"], capture_output=True, text=True,
                         timeout=30).stdout.strip()
    # Each of these holds a marker outside the sandbox (the controls) and must not exist inside, while git log still works (the first case).
    for rel in ("config.worktree", "hooks/planted-hook", "logs/planted-log", "info/planted-info", "worktrees/other/config.worktree"):
        os.makedirs(os.path.dirname(os.path.join(common, rel)), exist_ok=True)
        with open(os.path.join(common, rel), "w", encoding="utf-8") as fh:
            fh.write("PLANTED-GITDIR\n")
    with open(os.path.join(own, "config.worktree"), "w", encoding="utf-8") as fh:
        fh.write("PLANTED-GITDIR\n")
    for rel in ("config.worktree", "hooks/planted-hook", "logs/planted-log", "info/planted-info", "worktrees/other/config.worktree"):
        check(f"control: {rel} of the clone is readable outside the sandbox", "PLANTED-GITDIR" in open(os.path.join(common, rel), encoding="utf-8").read())
    check("control: the clone's config holds the remote credential outside the sandbox", "PLANTED-REMOTE-TOKEN" in open(os.path.join(common, "config"), encoding="utf-8").read())
    for label, path in (("the config", f"{common}/config"), ("config.worktree", f"{common}/config.worktree"),
                        ("the worktree's own config.worktree", f"{own}/config.worktree"), ("hooks/", f"{common}/hooks/planted-hook"),
                        ("logs/", f"{common}/logs/planted-log"), ("info/", f"{common}/info/planted-info"),
                        ("another worktree's directory", f"{common}/worktrees/other/config.worktree")):
        err, text = run("cat", path)
        check(f"{label} of the clone cannot be read from inside", exit_of(text) != "exit 0" and "PLANTED" not in text, text)
    err, text = run("git", "rev-list", "--count", "HEAD")
    check("git still reads history there: rev-list over the objects and refs", exit_of(text) == "exit 0" and text.split("\n")[2].strip().isdigit(), text)
    err, text = run("git", "show", "--stat", "--format=%s", "HEAD")
    check("and git show of the head works", exit_of(text) == "exit 0" and "head" in text, text)
    # A fixture /etc standing in for the host's: the sandbox sees its certs at /etc/ssl/certs and must not see its private keys.
    etc = os.path.join(scratch, "etc")
    probe = ["sh", "-c", "cat /etc/ssl/private/key.pem; cat /etc/pki/tls/private/key.pem; cat /etc/ssl/certs/ca.pem"]
    ran = runner.run_bounded(sandbox.bwrap_argv("bwrap", evidence, common, own, probe, etc=etc), {"PATH": os.environ["PATH"]}, evidence, 30, 4096)
    inside = ran.out.decode("utf-8", "replace")
    check("a readable key under the bound /etc tree is not readable inside, while the certificate is (positive control)",
          "PLANTED" not in inside and inside == "CERT", inside + ran.err.decode("utf-8", "replace"))
    err, text = run("sh", "-c", "ls /usr/local/bin /opt 2>&1; echo done")
    listed = text.split("/usr/local/bin:")[-1].split("done")[0].split()
    check("/opt is not there and /usr/local/bin holds at most the pinned interpreter's link",
          "cannot access '/opt'" in text and set(listed) <= {"fabric-python"}, text)
    err, text = run("sh", "-c", "head -c 20000 /dev/zero | tr '\\0' x >&2; exit 3")
    check("stderr cut at its cap says so, with the cap", "[output cut at 8192 bytes" in text.split("--- stderr ---")[1], text[-200:])
    err, text = run("sh", "-c", "echo small >&2")
    check("control: stderr under the cap carries no notice", "[output cut" not in text and "small" in text, text)
    err, text = run("env")
    check("control: the process holds a secret", bool(os.environ.get("FABRIC_TEST_API_TOKEN")))
    check("a secret of the process is not in a check's environment", "hostile-secret-value" not in text and "FABRIC_TEST_API_TOKEN" not in text
          and "CLAUDE_PROJECT_DIR" not in text, text)
    err, text = run("sh", "-c", "echo hello > /tmp/scratch && cat /tmp/scratch && touch /tmp/second")
    check("/tmp is writable inside", exit_of(text) == "exit 0" and "hello" in text, text)
    err, text = run("sh", "-c", "test ! -e /tmp/scratch && test ! -e /tmp/second && echo clean")
    check("what a check wrote to /tmp is gone for the next one", exit_of(text) == "exit 0" and "clean" in text, text)
    check("and was never on the host's /tmp", not os.path.exists("/tmp/scratch") and not os.path.exists("/tmp/second"))
    err, text = run("sh", "-c", 'echo "$TMPDIR"')
    check("TMPDIR is /tmp inside", "\n/tmp\n" in text, text)
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    connect = "import socket,sys\ntry:\n socket.create_connection((sys.argv[1], int(sys.argv[2])), 3)\nexcept OSError as e:\n print('errno', e.errno); sys.exit(3)\nprint('connected')"
    outside = subprocess.run([py, "-c", connect, "127.0.0.1", str(port)], capture_output=True, text=True, timeout=30)
    check("control: outside the sandbox the same connect to 127.0.0.1 succeeds", outside.returncode == 0 and "connected" in outside.stdout, outside.stdout + outside.stderr)
    err, text = run(py, "-c", connect, "127.0.0.1", str(port))
    check("a connect to 127.0.0.1 from inside fails", exit_of(text) == "exit 3" and "connected" not in text, text)
    err, text = run(py, "-c", connect, "93.184.216.34", "443")
    check("a connect to a public address from inside fails", exit_of(text) == "exit 3" and "connected" not in text, text)
    listener.close()
    t0 = time.monotonic()
    err, text = run("sh", "-c", f"sleep 4713.{TAG} & sleep 4713.{TAG}", timeout_s=1)
    time.sleep(0.3)
    check("a check that forks and sleeps is ended at its budget, the group with it", exit_of(text).startswith("ended at the budget")
          and time.monotonic() - t0 < 15 and not processes_with(f"4713.{TAG}"), text)
    err, text = run("yes")
    check("a check that floods is cut and says so", "output cut" in exit_of(text) and "output cut at" in text, text[:300])
    err, text = run("sh", "-c", "exit 5")
    check("control: a check's own exit status is reported", exit_of(text) == "exit 5", text)

    print("-- review_check: what is not proved runs nothing")
    done = os.path.join(scratch, "ran-anyway")
    probe_cmd = ["sh", "-c", f'touch "{done}"']

    def with_path(directory: str):
        old = os.environ["PATH"]
        os.environ["PATH"] = directory
        try:
            return fresh("review_check", head=head, argv=probe_cmd)
        finally:
            os.environ["PATH"] = old
    empty = os.path.join(scratch, "empty-bin")
    os.makedirs(empty)
    os.symlink("/usr/bin/git", os.path.join(empty, "git"))
    err, text = with_path(empty)
    check("bwrap absent from PATH: nothing runs, one line says why", err and "not installed" in text and "\n" not in text and not os.path.exists(done), text)
    nothing = os.path.join(scratch, "bin-nothing")
    os.makedirs(nothing)
    with open(os.path.join(nothing, "bwrap"), "w") as fh:
        fh.write("#!/bin/sh\nexit 0\n")           # starts, exits 0, runs nothing: proves nothing
    os.chmod(os.path.join(nothing, "bwrap"), 0o755)
    err, text = with_path(nothing + ":/usr/bin")
    check("a sandbox that runs nothing is not proved and nothing runs", err and "ran nothing it was asked" in text and not os.path.exists(done), text)
    bare = os.path.join(scratch, "bin-bare")
    os.makedirs(bare)
    with open(os.path.join(bare, "bwrap"), "w") as fh:
        fh.write('#!/bin/sh\nwhile [ "$1" != "--" ]; do shift; done\nshift\nexec "$@"\n')      # runs the command with no sandbox at all
    os.chmod(os.path.join(bare, "bwrap"), 0o755)
    err, text = with_path(bare + ":/usr/bin")
    leftover = [n for n in os.listdir(evidence) if n.startswith(".fabric-write-probe-")]
    check("a sandbox that lets the probe write is not proved: nothing runs, and the probe file is not left",
          err and "cannot refuse a write" in text and not os.path.exists(done) and not leftover, text + str(leftover))
    err, text = run("true")
    check("control: with the real bwrap back on PATH the proof passes and the check runs", exit_of(text) == "exit 0", text)
    err, text = call("review_check", head=base, argv=["true"])
    check("a head with no checkout is refused, nothing runs", err and "no checkout" in text, text)
    where = review_brief.evidence_path(review_brief.repo_name_of(clone), base)
    os.makedirs(where)
    err, text = call("review_check", head=base, argv=["true"])
    check("a directory at the evidence path that is no worktree of the clone is refused", err and "not a worktree of this clone" in text, text)
    os.rmdir(where)
    subprocess.run(["git", "-C", clone, "worktree", "add", "-q", "--detach", where, head], check=True, capture_output=True, timeout=60)
    err, text = call("review_check", head=base, argv=["true"])
    check("a worktree of the clone at another commit than the head asked for is refused", err and "is not the worktree of" in text, text)
    subprocess.run(["git", "-C", clone, "worktree", "remove", "--force", where], check=True, capture_output=True, timeout=60)
    foreign = os.path.join(scratch, "foreign")
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", clone, foreign], check=True, capture_output=True, timeout=60)
    subprocess.run(["git", "-C", foreign, "worktree", "add", "-q", "--detach", where, base], check=True, capture_output=True, timeout=60)
    err, text = call("review_check", head=base, argv=["true"])
    check("a worktree at the right commit that belongs to another repository is refused", err and "is not the worktree of" in text, text)
    keep = srv.Server()
    check("control: one server proves the real bwrap and runs a check", not keep.call("review_check", {"head": head, "argv": ["true"]})["isError"])
    old_path = os.environ["PATH"]
    os.environ["PATH"] = bare + ":/usr/bin"
    try:
        r = keep.call("review_check", {"head": head, "argv": probe_cmd})
    finally:
        os.environ["PATH"] = old_path
    check("a proof of one bwrap is not a proof of another: the same server, a different binary, is proved again and refused",
          r["isError"] and "cannot refuse a write" in r["content"][0]["text"] and not os.path.exists(done), r["content"][0]["text"])


if __name__ == "__main__":
    sys.exit(main())
