#!/usr/bin/env python3
"""Behavioural tests for runtime/claude-code/hooks/session-start.py and
runtime/claude-code/bootstrap.sh: a session started from the parent
projects/ directory learns the agent from the OS, records the working
copy and project it is in, and never touches the role.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
import socket
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import HOSTS_REGISTRY, write_json, write_operator_policy, write_operator_projects, write_registry  # noqa: E402
scrub_process_env()
HOST = socket.gethostname().split('.')[0]
ROOT = os.path.dirname(HERE)
HOOK = os.path.join(ROOT, "runtime", "claude-code", "hooks", "session-start.sh")


def id_un() -> str:
    return subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()


def listener() -> tuple[socket.socket, list, threading.Thread]:
    """A local port that records each request line it is sent and answers nothing: a stand-in relay that shows
    whether a process reached for one."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(8)
    hits: list = []

    def accept() -> None:
        while True:
            try:
                conn, _ = srv.accept()
            except OSError:
                return   # closed by the test
            with conn:
                conn.settimeout(2)
                try:
                    hits.append(conn.recv(200).split(b"\r\n")[0])   # the request line alone: the headers carry the bearer token
                except OSError:
                    hits.append(b"")
    thread = threading.Thread(target=accept, daemon=True)
    thread.start()
    return srv, hits, thread


def stop_listener(srv: socket.socket, thread: threading.Thread) -> None:
    """close() from another thread does not wake a blocked accept() on Linux, and the port would stay open for the
    rest of the run; shutdown() does."""
    try:
        srv.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass   # not listening any more
    srv.close()
    thread.join(timeout=5)
    assert not thread.is_alive(), "the stand-in relay's accept thread did not end"


def git_repo(path: str, remote: str) -> None:
    os.makedirs(path, exist_ok=True)
    subprocess.run(["git", "init", "-q", "."], cwd=path, check=True, env=git_env())
    subprocess.run(["git", "remote", "add", "origin", remote], cwd=path, check=True, env=git_env())


def fabric_copy(tmp: str) -> str:
    """The fabric as it stands in this tree — tracked and untracked files,
    not what .gitignore keeps out — in a checkout of its own. Bootstrap
    finds its root from its own path and sets that checkout's
    core.hooksPath (step 4); run in place, it wrote the config of the
    clone running the suite, which a scratch clone outside projects/
    showed (devex-tooling, review of #89)."""
    root = os.path.join(tmp, "fabric", "agent-fabric")
    listed = subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard", "-z"],
                            capture_output=True, check=True, timeout=60, env=git_env()).stdout
    for rel in filter(None, listed.decode("utf-8", "surrogateescape").split("\0")):
        src, dst = os.path.join(ROOT, rel), os.path.join(root, rel)
        if not os.path.lexists(src):
            continue                                   # deleted in the tree, not yet in the index
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.islink(src):
            os.symlink(os.readlink(src), dst)
        else:
            shutil.copy2(src, dst)
    quiet = {"PATH": os.environ["PATH"], "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    for args in (["init", "-q", "-b", "main"], ["add", "-A"],
                 ["-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture"]):
        subprocess.run(["git", "-C", root, *args], check=True, env=quiet, timeout=120, stdout=subprocess.DEVNULL)
    return root


def operator(tmp: str) -> str:
    """The projects the hook matches a working copy's remote against: a
    fixture registry with an id the live one lacks (tests/instance_fixtures.py),
    so a reader of the live projects/registry.json finds no project."""
    return write_operator_projects(os.path.join(tmp, "operator"),
                                   {"fixture-proj": ["git@example.org:fixture-org/fixture-proj.git"]})


def langid_present(tmp: str) -> dict:
    """Bootstrap's language-detector step pip-installs pycld2 into a venv under the HOME: about 30 s and the network on a first
    run, a venv of its own even when pip fails, and a different answer on a runner with no compiler. A detector already
    installed is the step's "=" branch: a `python` that imports anything, in the dir the step is pointed at. The step's own
    behaviour, install included, is tests/test_langid_install.py's."""
    exe = os.path.join(tmp, "langid", "venv", "bin", "python")
    os.makedirs(os.path.dirname(exe), exist_ok=True)
    with open(exe, "w", encoding="utf-8") as fh:
        fh.write("#!/bin/sh\nexit 0\n")
    os.chmod(exe, 0o755)
    return {"AGENT_FABRIC_LANGID_DIR": os.path.join(tmp, "langid")}


def operator_remote(tmp: str) -> dict:
    """Where bootstrap's operator-checkout step clones from: an empty repository of the case's own, blueteam-fabric's state
    today. The step's default is the real GitHub remote by ssh, which every bootstrap run in this file reached for (a
    clone, then a fetch per run) and which answers by the machine's keys. The step's own behaviour is
    tests/test_operator_checkout.py's."""
    bare = os.path.join(tmp, "operator-remote.git")
    subprocess.run(["git", "init", "-q", "--bare", bare], check=True, env=git_env(), timeout=60)
    return {"AGENT_FABRIC_OPERATOR_CLONE_URL": bare}


def run_hook(payload: dict, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", HOOK], input=json.dumps(payload), capture_output=True, text=True, env=env)


def bind_role(state: str, role: str) -> None:
    os.makedirs(os.path.join(state, "agents", id_un()))
    with open(os.path.join(state, "agents", id_un(), "binding.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": id_un(), "host": HOST, "role": role, "updated_at": "x"}, fh)


def context_of(proc: subprocess.CompletedProcess) -> str:
    """The hook's stdout is one JSON object whose additionalContext is
    what the session is given; the human line is its first line."""
    doc = json.loads(proc.stdout)
    assert doc["hookSpecificOutput"]["hookEventName"] == "SessionStart", proc.stdout
    return doc["hookSpecificOutput"]["additionalContext"]


def test_hook_records_context_not_identity(tmp: str) -> None:
    state = os.path.join(tmp, "state")
    wc = os.path.join(tmp, "legacy-clone-2")
    git_repo(wc, "git@example.org:fixture-org/fixture-proj.git")
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state, "AGENT_FABRIC_OPERATOR": operator(tmp),
           "USER": "architect01", "LOGNAME": "architect01"}
    # A pre-existing binding with a role: the hook must keep it.
    os.makedirs(os.path.join(state, "agents", id_un()))
    with open(os.path.join(state, "agents", id_un(), "binding.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": id_un(), "host": HOST, "role": "architect-cto", "updated_at": "x"}, fh)
    proc = run_hook({"cwd": wc, "session_id": "sess-123"}, env)
    assert proc.returncode == 0, proc.stderr
    ctx = context_of(proc)
    assert ctx.splitlines()[0].startswith(f"agent-fabric: agent={id_un()}"), ctx
    assert "project=fixture-proj" in ctx and "role=architect-cto" in ctx, ctx
    b = json.load(open(os.path.join(state, "agents", id_un(), "binding.json"), encoding="utf-8"))
    assert b["agent"] == id_un() and b["role"] == "architect-cto"
    assert b["project"] == "fixture-proj" and b["working_copy"] == wc and b["session"] == "sess-123", b


def test_hook_gives_the_project_layer_from_the_working_copy(tmp: str) -> None:
    """The remit for the role in THIS working copy and the pointer to its
    INDEX are the hook's to give (the role layer is the launcher's); what
    the working copy lacks is said in one line, and outside a working
    copy there is no project layer at all."""
    state = os.path.join(tmp, "state")
    wc = os.path.join(tmp, "fixture-proj")
    git_repo(wc, "git@example.org:fixture-org/fixture-proj.git")
    os.makedirs(os.path.join(state, "agents", id_un()))
    with open(os.path.join(state, "agents", id_un(), "binding.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": id_un(), "host": HOST, "role": "db-admin", "updated_at": "x"}, fh)
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state, "AGENT_FABRIC_OPERATOR": operator(tmp)}
    ctx = context_of(run_hook({"cwd": wc}, env))
    assert "has no remit for db-admin" in ctx and "no distilled knowledge for db-admin" in ctx, ctx
    os.makedirs(os.path.join(wc, ".agent-fabric", "roles"))
    os.makedirs(os.path.join(wc, ".agent-fabric", "memory", "db-admin"))
    with open(os.path.join(wc, ".agent-fabric", "roles", "db-admin.md"), "w", encoding="utf-8") as fh:
        fh.write("---\nrole: db-admin\nclass: remit\nproject: fixture-proj\n---\n\n# db-admin — remit in fixture-proj\n\nREMIT-BODY-LINE: migrations under infra/db/.\n")
    with open(os.path.join(wc, ".agent-fabric", "memory", "db-admin", "INDEX.md"), "w", encoding="utf-8") as fh:
        fh.write("# index\n")
    ctx = context_of(run_hook({"cwd": wc}, env))
    assert "REMIT-BODY-LINE" in ctx and "class: remit" not in ctx, ctx
    assert "# db-admin — remit in fixture-proj (.agent-fabric/roles/db-admin.md)" in ctx, ctx
    assert "ask `memory_find` before changing" in ctx and "`memory_read`" in ctx and "nothing else now" in ctx, ctx
    assert "INDEX.md" not in ctx, ctx   # ADR-049 rule 8: the tools, not a path
    client = [n for n, l in enumerate(ctx.splitlines()) if l.startswith("agent-fabric: client fixture-client (")]
    remit = [n for n, l in enumerate(ctx.splitlines()) if l.startswith("# db-admin — remit in fixture-proj")]
    assert len(client) == 1 and remit and 0 < client[0] < remit[0], ctx
    parent = os.path.join(tmp, "projects"); os.makedirs(parent)
    ctx = context_of(run_hook({"cwd": parent}, env))
    assert "not in a registered working copy" in ctx and "REMIT-BODY-LINE" not in ctx, ctx
    # The binding still names fixture-proj; its client is not this directory's.
    assert "agent-fabric: client" not in ctx, ctx


def agents_md_ctx(tmp: str, claude: str | None, agents: str | None = "AGENTS-MD-MARKER rule\n", setup=None) -> str:
    state = os.path.join(tmp, "state")
    wc = os.path.join(tmp, "fixture-proj")
    git_repo(wc, "git@example.org:fixture-org/fixture-proj.git")
    for name, body in (("CLAUDE.md", claude), ("AGENTS.md", agents)):
        if body is not None:
            with open(os.path.join(wc, name), "w", encoding="utf-8") as fh:
                fh.write(body)
    if setup:
        setup(wc)
    os.makedirs(os.path.join(state, "agents", id_un()))
    with open(os.path.join(state, "agents", id_un(), "binding.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": id_un(), "host": HOST, "role": "db-admin", "updated_at": "x"}, fh)
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state, "AGENT_FABRIC_OPERATOR": operator(tmp)}
    return context_of(run_hook({"cwd": wc}, env))


def test_hook_loads_agents_md_when_there_is_no_claude_md(tmp: str) -> None:
    ctx = agents_md_ctx(tmp, None)
    assert ctx.count("AGENTS-MD-MARKER rule") == 1, ctx


def test_hook_loads_agents_md_beside_a_claude_md_that_does_not_import_it(tmp: str) -> None:
    ctx = agents_md_ctx(tmp, "# own rules\nmention AGENTS.md in prose, no import\n")
    assert ctx.count("AGENTS-MD-MARKER rule") == 1, ctx


def test_hook_does_not_load_agents_md_twice_through_an_import(tmp: str) -> None:
    ctx = agents_md_ctx(tmp, "@AGENTS.md\n\n## Claude Code\n")
    assert "AGENTS-MD-MARKER" not in ctx, ctx


def _sub(tmp: str, name: str) -> str:
    path = os.path.join(tmp, name)
    os.makedirs(path)
    return path


def load_hook():
    spec = importlib.util.spec_from_file_location("session_start_hook_agents", os.path.join(ROOT, "runtime", "claude-code", "hooks", "session-start.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _notice_only(ctx: str, secret: str = "") -> None:
    assert ctx.count("AGENTS.md of this working copy") == 1, ctx
    assert "AGENTS-MD-MARKER" not in ctx and (not secret or secret not in ctx), ctx


def test_hook_agents_md_import_from_dot_claude_resolves_against_that_directory(tmp: str) -> None:
    def claude_dir(wc: str) -> None:
        os.makedirs(os.path.join(wc, ".claude"))
    def put(body: str):
        def setup(wc: str) -> None:
            claude_dir(wc)
            with open(os.path.join(wc, ".claude", "CLAUDE.md"), "w", encoding="utf-8") as fh:
                fh.write(body)
        return setup
    ctx = agents_md_ctx(_sub(tmp, "a"), None, setup=put("@../AGENTS.md\n"))
    assert "AGENTS-MD-MARKER" not in ctx, ctx
    # @AGENTS.md there names .claude/AGENTS.md, so the root file is still not carried.
    ctx = agents_md_ctx(_sub(tmp, "b"), None, setup=put("@AGENTS.md\n"))
    assert ctx.count("AGENTS-MD-MARKER rule") == 1, ctx


def test_hook_says_when_agents_md_is_over_the_limit(tmp: str) -> None:
    hook = load_hook()
    ctx = agents_md_ctx(tmp, None, agents="x" * (hook.AGENTS_MD_LIMIT + 1))
    assert ctx.count("AGENTS.md of this working copy is over") == 1, ctx


def test_hook_says_when_agents_md_is_unreadable(tmp: str) -> None:
    if os.geteuid() == 0:
        return
    def lock(wc: str) -> None:
        os.chmod(os.path.join(wc, "AGENTS.md"), 0)
    _notice_only(agents_md_ctx(tmp, None, setup=lock))


def test_hook_never_follows_an_agents_md_link_out_of_the_tree(tmp: str) -> None:
    secret = os.path.join(tmp, "outside.txt")
    with open(secret, "w", encoding="utf-8") as fh:
        fh.write("OUTSIDE-SECRET-TEXT\n")
    def link(wc: str) -> None:
        os.remove(os.path.join(wc, "AGENTS.md"))
        os.symlink(secret, os.path.join(wc, "AGENTS.md"))
    _notice_only(agents_md_ctx(_sub(tmp, "out"), None, setup=link), "OUTSIDE-SECRET-TEXT")
    def dangling(wc: str) -> None:
        os.remove(os.path.join(wc, "AGENTS.md"))
        os.symlink(os.path.join(wc, "nowhere"), os.path.join(wc, "AGENTS.md"))
    _notice_only(agents_md_ctx(_sub(tmp, "dang"), None, setup=dangling))


def test_hook_does_not_load_agents_md_when_claude_md_is_the_same_file(tmp: str) -> None:
    def link(wc: str) -> None:
        os.symlink("AGENTS.md", os.path.join(wc, "CLAUDE.md"))
    ctx = agents_md_ctx(tmp, None, setup=link)
    assert "AGENTS-MD-MARKER" not in ctx and "AGENTS.md of this working copy" not in ctx, ctx


def test_hook_survives_a_nul_in_an_import_token(tmp: str) -> None:
    ctx = agents_md_ctx(tmp, "@foo\0bar and @AGENTS.md\n")
    assert "AGENTS-MD-MARKER" not in ctx, ctx
    ctx = agents_md_ctx(_sub(tmp, "n2"), "@x\0y\n")
    assert ctx.count("AGENTS-MD-MARKER rule") == 1, ctx


def track(wc: str, *paths: str) -> None:
    subprocess.run(["git", "-C", wc, "add", "--", *paths], check=True, env=git_env(), timeout=60)


def _with_timeout(fn, seconds: float = 20):
    """fn() on a thread joined with a bound: a regression that opens a FIFO blocks that thread, not the suite."""
    box: list = []
    t = threading.Thread(target=lambda: box.append(fn()), daemon=True)
    t.start()
    t.join(timeout=seconds)
    assert not t.is_alive(), "the call blocked (a FIFO was opened?)"
    return box[0]


def test_tree_file_problem_refuses_an_in_tree_fifo(tmp: str) -> None:
    hook = load_hook()
    wc = os.path.join(tmp, "wc"); os.makedirs(wc)
    fifo = os.path.join(wc, "pipe"); os.mkfifo(fifo)
    assert _with_timeout(lambda: hook.tree_file_problem(os.path.realpath(fifo), wc)) == "is not a regular file"
    with open(os.path.join(wc, "plain"), "w", encoding="utf-8") as fh:   # positive control: a regular file passes
        fh.write("x")
    assert hook.tree_file_problem(os.path.realpath(os.path.join(wc, "plain")), wc) is None


def test_hook_refuses_an_in_tree_fifo_behind_a_link(tmp: str) -> None:
    hook = load_hook()
    def fifo(wc: str) -> None:
        os.remove(os.path.join(wc, "AGENTS.md"))
        os.mkfifo(os.path.join(wc, "pipe"))
        os.symlink("pipe", os.path.join(wc, "AGENTS.md"))
    ctx = agents_md_ctx(_sub(tmp, "a"), None, setup=fifo)
    _notice_only(ctx)
    assert "is not a regular file" in ctx, ctx
    wc = os.path.join(tmp, "wc")
    roles = os.path.join(wc, ".agent-fabric", "roles"); os.makedirs(roles)
    os.mkfifo(os.path.join(wc, "pipe"))
    os.symlink(os.path.join("..", "..", "pipe"), os.path.join(roles, "db-admin.md"))
    out = "\n".join(_with_timeout(lambda: hook.project_layer("db-admin", "p", wc)))
    assert "no remit for db-admin" in out and "was not read: is not a regular file" in out, out


def test_hook_refuses_an_in_tree_untracked_link_target(tmp: str) -> None:
    hook = load_hook()
    for n, name in enumerate((".env", os.path.join(".git", "config"))):
        def link(wc: str, name=name) -> None:
            if name == ".env":
                with open(os.path.join(wc, ".env"), "w", encoding="utf-8") as fh:
                    fh.write("IN-TREE-SECRET-TEXT\n")
            os.remove(os.path.join(wc, "AGENTS.md"))
            os.symlink(name, os.path.join(wc, "AGENTS.md"))
        ctx = agents_md_ctx(_sub(tmp, f"a{n}"), None, setup=link)
        _notice_only(ctx, "IN-TREE-SECRET-TEXT")
        assert "git does not track" in ctx and "[remote" not in ctx, ctx
        wc = os.path.join(tmp, f"wc{n}")
        git_repo(wc, "git@example.org:fixture-org/fixture-proj.git")
        roles = os.path.join(wc, ".agent-fabric", "roles"); os.makedirs(roles)
        with open(os.path.join(wc, ".env"), "w", encoding="utf-8") as fh:
            fh.write("IN-TREE-SECRET-TEXT\n")
        os.symlink(os.path.join("..", "..", name), os.path.join(roles, "db-admin.md"))
        out = "\n".join(hook.project_layer("db-admin", "p", wc))
        assert "no remit for db-admin" in out and "git does not track" in out, out
        assert "IN-TREE-SECRET-TEXT" not in out and "[remote" not in out, out


def _linked_wc(tmp: str, name: str = "real.md") -> str:
    """A directory with AGENTS.md a link to `name`, which holds a secret marker; no repository."""
    wc = os.path.join(tmp, "wc"); os.makedirs(wc)
    with open(os.path.join(wc, name), "w", encoding="utf-8") as fh:
        fh.write("LINKED-SECRET\n")
    os.symlink(name, os.path.join(wc, "AGENTS.md"))
    return wc


def _refusal(hook, wc: str) -> str:
    try:
        data = hook.read_tree_file(os.path.join(wc, "AGENTS.md"), wc, 100)
    except OSError as exc:
        return str(exc)
    raise AssertionError(f"a link git did not vouch for was read: {data!r}")


def _with_git(stubs: str, body: str | None):
    """PATH with a `git` of `body` (None: no git at all) in front; returns the PATH to restore."""
    os.makedirs(stubs, exist_ok=True)
    if body is not None:
        with open(os.path.join(stubs, "git"), "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\n" + body + "\n")
        os.chmod(os.path.join(stubs, "git"), 0o755)
    old = os.environ["PATH"]
    os.environ["PATH"] = stubs if body is None else stubs + os.pathsep + old
    return old


def test_hook_refuses_a_link_when_git_cannot_say(tmp: str) -> None:
    """git failing (exit 128: no repository, dubious ownership) refuses, named as git failing, not as "not
    tracked"; a slow git refuses within the call's bound; no git refuses. The positive control is the tracked
    case of test_hook_follows_links_that_stay_inside_the_tree. Stubs, not a real repository-less directory:
    the hook strips GIT_CEILING_DIRECTORIES with every GIT_ variable, so a repository above tmp would answer."""
    hook = load_hook()
    cases = (("echo 'fatal: detected dubious ownership' >&2; exit 128",
              ("could not say whether it tracks it (exit 128: fatal: detected dubious ownership)",)),
             ("exec sleep 30", ("did not say within",)),
             (None, ("git could not be run",)))
    for n, (body, wanted) in enumerate(cases):
        wc = _linked_wc(_sub(tmp, f"c{n}"))
        old = _with_git(os.path.join(tmp, f"stubs{n}"), body)
        try:
            hook.LINK_TRACKED_CALL_S = 0.5
            started = time.monotonic()
            said = _refusal(hook, wc)
            assert time.monotonic() - started < 10, "the git call was not bounded"
        finally:
            os.environ["PATH"] = old
        assert all(w in said for w in wanted) and "does not track" not in said and "LINKED-SECRET" not in said, said


def test_hook_refuses_an_untracked_link_target_whose_name_is_a_glob(tmp: str) -> None:
    """An untracked `a[b]` behind the link, a tracked `ab` that the name matches as a glob: refused (#915 F1)."""
    hook = load_hook()
    wc = _linked_wc(tmp, "a[b]")
    git_repo(wc, "git@example.org:fixture-org/fixture-proj.git")
    with open(os.path.join(wc, "ab"), "w", encoding="utf-8") as fh:
        fh.write("decoy\n")
    subprocess.run(["git", "add", "ab"], cwd=wc, check=True, env=git_env())
    said = _refusal(hook, wc)
    assert "does not track" in said and "LINKED-SECRET" not in said, said
    subprocess.run(["git", "add", "a[b]"], cwd=wc, check=True, env=git_env())   # positive control: tracked, read
    assert hook.read_tree_file(os.path.join(wc, "AGENTS.md"), wc, 100) == b"LINKED-SECRET\n"


def test_a_working_copy_behind_a_link_is_no_followed_link(tmp: str) -> None:
    """The working copy reached through a linked parent: its plain, untracked AGENTS.md is read, no git asked."""
    hook = load_hook()
    real_parent = os.path.join(tmp, "real"); os.makedirs(os.path.join(real_parent, "wc"))
    with open(os.path.join(real_parent, "wc", "AGENTS.md"), "w", encoding="utf-8") as fh:
        fh.write("PLAIN\n")
    os.symlink(real_parent, os.path.join(tmp, "lnk"))
    wc = os.path.join(tmp, "lnk", "wc")
    old = _with_git(os.path.join(tmp, "stubs"), "exit 1")   # a git asked would say "not tracked"
    try:
        assert hook.read_tree_file(os.path.join(wc, "AGENTS.md"), wc, 100) == b"PLAIN\n"
    finally:
        os.environ["PATH"] = old


def test_hook_still_loads_an_untracked_agents_md_named_directly(tmp: str) -> None:
    ctx = agents_md_ctx(tmp, None)   # git init'd, nothing added
    assert ctx.count("AGENTS-MD-MARKER rule") == 1, ctx


def test_hook_survives_a_fifo_as_claude_md(tmp: str) -> None:
    def fifo(wc: str) -> None:
        os.mkfifo(os.path.join(wc, "CLAUDE.md"))
    result: list = []
    def run() -> None:
        result.append(agents_md_ctx(tmp, None, setup=fifo))
    t = threading.Thread(target=run, daemon=True); t.start(); t.join(timeout=30)
    assert not t.is_alive(), "the hook blocked on a FIFO CLAUDE.md"
    assert result[0].count("AGENTS-MD-MARKER rule") == 1, result[0]


def test_hook_never_follows_a_remit_directory_link_out_of_the_tree(tmp: str) -> None:
    hook = load_hook()
    outside = os.path.join(tmp, "outside"); os.makedirs(outside)
    with open(os.path.join(outside, "db-admin.md"), "w", encoding="utf-8") as fh:
        fh.write("OUTSIDE-SECRET-TEXT\n")
    wc = os.path.join(tmp, "wc")
    os.makedirs(os.path.join(wc, ".agent-fabric"))
    os.symlink(outside, os.path.join(wc, ".agent-fabric", "roles"))
    out = "\n".join(hook.project_layer("db-admin", "p", wc))
    assert "OUTSIDE-SECRET-TEXT" not in out and "no remit for db-admin" in out, out


def test_hook_strips_front_matter_from_a_crlf_remit(tmp: str) -> None:
    hook = load_hook()
    wc = os.path.join(tmp, "wc")
    os.makedirs(os.path.join(wc, ".agent-fabric", "roles"))
    with open(os.path.join(wc, ".agent-fabric", "roles", "db-admin.md"), "wb") as fh:
        fh.write(b"---\r\nname: x\r\n---\r\nREMIT-BODY\r\n")
    out = "\n".join(hook.project_layer("db-admin", "p", wc))
    assert "REMIT-BODY" in out and "name: x" not in out, out


def test_hook_never_follows_a_remit_link_out_of_the_tree(tmp: str) -> None:
    hook = load_hook()
    secret = os.path.join(tmp, "outside.txt")
    with open(secret, "w", encoding="utf-8") as fh:
        fh.write("OUTSIDE-SECRET-TEXT\n")
    wc = os.path.join(tmp, "wc")
    os.makedirs(os.path.join(wc, ".agent-fabric", "roles"))
    os.symlink(secret, os.path.join(wc, ".agent-fabric", "roles", "db-admin.md"))
    out = "\n".join(hook.project_layer("db-admin", "p", wc))
    assert "OUTSIDE-SECRET-TEXT" not in out and "no remit for db-admin" in out, out


def test_hook_follows_links_that_stay_inside_the_tree(tmp: str) -> None:
    hook = load_hook()
    def link(wc: str) -> None:
        os.makedirs(os.path.join(wc, "docs"))
        os.rename(os.path.join(wc, "AGENTS.md"), os.path.join(wc, "docs", "agents.md"))
        os.symlink(os.path.join("docs", "agents.md"), os.path.join(wc, "AGENTS.md"))
        track(wc, "docs/agents.md")
    ctx = agents_md_ctx(_sub(tmp, "a"), None, setup=link)
    assert ctx.count("AGENTS-MD-MARKER rule") == 1 and "could not be read" not in ctx, ctx
    wc = os.path.join(tmp, "wc")
    git_repo(wc, "git@example.org:fixture-org/fixture-proj.git")
    roles = os.path.join(wc, ".agent-fabric", "roles"); os.makedirs(roles)
    with open(os.path.join(roles, "base.md"), "w", encoding="utf-8") as fh:
        fh.write("IN-TREE-REMIT\n")
    os.symlink("base.md", os.path.join(roles, "db-admin.md"))
    track(wc, ".agent-fabric/roles/base.md")
    out = "\n".join(hook.project_layer("db-admin", "p", wc))
    assert "IN-TREE-REMIT" in out and "was not read" not in out, out


def test_hook_says_when_the_binding_drifted_from_the_launch(tmp: str) -> None:
    """Launched as one role (the stamp the launcher exports), bound to
    another since: the hook prints the drift line; same role, no line."""
    state = os.path.join(tmp, "state")
    parent = os.path.join(tmp, "projects"); os.makedirs(parent)
    os.makedirs(os.path.join(state, "agents", id_un()))
    with open(os.path.join(state, "agents", id_un(), "binding.json"), "w", encoding="utf-8") as fh:
        json.dump({"agent": id_un(), "host": HOST, "role": "db-admin", "updated_at": "x"}, fh)
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state, "AGENT_FABRIC_LAUNCH_ROLE": "backend-dev"}
    proc = run_hook({"cwd": parent}, env)
    assert proc.returncode == 0, proc.stderr
    assert "DRIFT launched as backend-dev, binding now db-admin" in proc.stdout and "relaunch" in proc.stdout, proc.stdout
    env["AGENT_FABRIC_LAUNCH_ROLE"] = "db-admin"
    proc = run_hook({"cwd": parent}, env)
    assert "DRIFT" not in proc.stdout, proc.stdout
    env.pop("AGENT_FABRIC_LAUNCH_ROLE")
    proc = run_hook({"cwd": parent}, env)
    assert "DRIFT" not in proc.stdout, "an unlaunched session has nothing to drift from"


def test_hook_says_when_the_working_copy_trails_its_origin(tmp: str) -> None:
    """A working copy behind its origin's default branch (as of its last
    fetch) is said to the session, which would otherwise take an older
    CLAUDE.md for the project's; a current one says nothing."""
    state = os.path.join(tmp, "state"); os.makedirs(os.path.join(state, "agents", id_un()))
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state}
    g = lambda cwd, *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                                      cwd=cwd, check=True, capture_output=True, env=git_env())
    origin = os.path.join(tmp, "origin.git"); g(tmp, "init", "-q", "--bare", "-b", "main", origin)
    wc = os.path.join(tmp, "gzapp"); g(tmp, "clone", "-q", origin, wc)
    g(wc, "commit", "-q", "--allow-empty", "-m", "base"); g(wc, "push", "-q", "origin", "HEAD:main")
    g(wc, "remote", "set-url", "--push", "origin", origin)
    ctx = context_of(run_hook({"cwd": wc}, env))
    assert "lacks" not in ctx, ctx
    other = os.path.join(tmp, "other"); g(tmp, "clone", "-q", origin, other)
    g(other, "commit", "-q", "--allow-empty", "-m", "newer"); g(other, "push", "-q", "origin", "HEAD:main")
    g(wc, "fetch", "-q", "origin")
    ctx = context_of(run_hook({"cwd": wc}, env))
    assert "this working copy (main) lacks 1 commit(s) of origin/main" in ctx, ctx


def test_hook_says_when_the_branch_sweep_is_due(tmp: str) -> None:
    """A working copy never swept, or last swept over a week ago, is said
    to the session; a sweep by bin/fabric-branches records the working copy
    under the same name the hook reads, and silences it."""
    state = os.path.join(tmp, "state"); os.makedirs(os.path.join(state, "agents", id_un()))
    # CLAUDE_CONFIG_DIR names no directory: the sweep removes the ended sessions' scratch under $TMPDIR that the harness's registry
    # there does not list, and with none it keeps all, so this suite never touches the real login's cache.
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state, "CLAUDE_CONFIG_DIR": "/nonexistent/claude-config"}
    g = lambda cwd, *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                                      cwd=cwd, check=True, capture_output=True, env=git_env())
    origin = os.path.join(tmp, "origin.git"); g(tmp, "init", "-q", "--bare", "-b", "main", origin)
    wc = os.path.join(tmp, "gzapp"); g(tmp, "clone", "-q", origin, wc)
    g(wc, "commit", "-q", "--allow-empty", "-m", "base"); g(wc, "push", "-q", "origin", "HEAD:main")
    # A clone of an empty origin has no origin/HEAD, and before git 2.48 no
    # fetch sets it: set it as a clone of a non-empty one has it.
    g(wc, "remote", "set-head", "origin", "main")
    ctx = context_of(run_hook({"cwd": wc}, env))
    assert "branch sweep due in this working copy (never swept)" in ctx, ctx
    sweep = subprocess.run([os.path.join(ROOT, "bin", "fabric-branches"), "--sweep"], cwd=wc,
                           capture_output=True, text=True, env={**env, "GH_TOKEN": ""})
    assert sweep.returncode == 0, sweep.stdout + sweep.stderr
    ctx = context_of(run_hook({"cwd": wc}, env))
    assert "branch sweep due" not in ctx, ctx
    record = os.path.join(state, "agents", id_un(), "branch-sweep.json")
    with open(record, encoding="utf-8") as fh:
        doc = json.load(fh)
    doc = {k: "2026-01-01T00:00:00Z" for k in doc}
    with open(record, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    ctx = context_of(run_hook({"cwd": wc}, env))
    assert "branch sweep due in this working copy (last 2026-01-01)" in ctx, ctx


def _subagent_env(tmp: str, claude: str | None, root: str = ROOT) -> tuple[dict, str, str]:
    state = os.path.join(tmp, "state")
    wc = os.path.join(tmp, "fixture-proj")
    git_repo(wc, "git@example.org:fixture-org/fixture-proj.git")
    for name, body in (("CLAUDE.md", claude), ("AGENTS.md", "AGENTS-MD-MARKER rule\n")):
        if body is not None:
            with open(os.path.join(wc, name), "w", encoding="utf-8") as fh:
                fh.write(body)
    binding = os.path.join(state, "agents", id_un(), "binding.json")
    os.makedirs(os.path.dirname(binding))
    with open(binding, "w", encoding="utf-8") as fh:
        json.dump({"agent": id_un(), "host": HOST, "role": "db-admin", "updated_at": "x"}, fh)
    return {**os.environ, "AGENT_FABRIC_ROOT": root, "AGENT_FABRIC_STATE_DIR": state,
            "AGENT_FABRIC_OPERATOR": operator(tmp)}, wc, binding


def test_a_subagent_start_gives_agents_md_and_nothing_else(tmp: str) -> None:
    """SessionStart never runs for a dispatched subagent; SubagentStart does, and carries only the AGENTS.md layer."""
    env, wc, binding = _subagent_env(tmp, "# own rules, no import\n")
    env_file = os.path.join(tmp, "claude-env")
    before = open(binding, "rb").read()
    proc = run_hook({"hook_event_name": "SubagentStart", "cwd": wc, "session_id": "parent", "agent_id": "a1"},
                    {**env, "CLAUDE_ENV_FILE": env_file})
    assert proc.returncode == 0 and proc.stderr == "", proc.stderr
    doc = json.loads(proc.stdout)["hookSpecificOutput"]
    assert doc["hookEventName"] == "SubagentStart" and doc["additionalContext"].count("AGENTS-MD-MARKER rule") == 1, proc.stdout
    assert "agent-fabric: agent=" not in doc["additionalContext"] and "remit" not in doc["additionalContext"], doc
    assert open(binding, "rb").read() == before, "the subagent mode touched the binding"
    assert not os.path.exists(env_file), "the subagent mode wrote the session's env file"
    # One level below the toplevel still finds it.
    below = os.path.join(wc, "sub", "dir")
    os.makedirs(below)
    proc = run_hook({"hook_event_name": "SubagentStart", "cwd": below}, env)
    assert "AGENTS-MD-MARKER rule" in json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"], proc.stdout


def test_a_subagent_start_gives_the_review_class_nothing(tmp: str) -> None:
    """The reviewer runs without the project's instruction files (ADR-020 §5 rule 9); review of #915, F5."""
    env, wc, _ = _subagent_env(tmp, "# own rules, no import\n")
    proc = run_hook({"hook_event_name": "SubagentStart", "cwd": wc, "agent_type": "code-review"}, env)
    assert proc.returncode == 0 and proc.stdout == "" and proc.stderr == "", (proc.stdout, proc.stderr)
    # The control: the same copy gives a writing class the file.
    proc = run_hook({"hook_event_name": "SubagentStart", "cwd": wc, "agent_type": "code-medium"}, env)
    assert "AGENTS-MD-MARKER rule" in json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"], proc.stdout


def test_no_agents_md_outside_a_repository(tmp: str) -> None:
    """A directory no repository holds is no working copy: its AGENTS.md is loaded on neither the SubagentStart nor the
    refused-binding path (review of #915, F6)."""
    env, _, _ = _subagent_env(tmp, None, root=os.path.join(tmp, "no-such-root"))
    loose = os.path.join(tmp, "loose")
    os.makedirs(loose)
    with open(os.path.join(loose, "AGENTS.md"), "w", encoding="utf-8") as fh:
        fh.write("LOOSE-MARKER rule\n")
    env = {**env, "GIT_CEILING_DIRECTORIES": tmp}
    proc = run_hook({"hook_event_name": "SubagentStart", "cwd": loose}, env)
    # Silence, not a "not loaded" report: no repository is an answer, not a failure (round 5, F12).
    assert proc.returncode == 0 and proc.stdout == "" and proc.stderr == "", (proc.stdout, proc.stderr)
    ctx = context_of(run_hook({"hook_event_name": "SessionStart", "cwd": loose}, env))
    assert "could not resolve" in ctx and "LOOSE-MARKER" not in ctx and "was not loaded" not in ctx, ctx
    # A GIT_DIR exported into the session does not turn a working copy's file into silence.
    env2, wc, _ = _subagent_env(os.path.join(tmp, "wc2"), "# own rules, no import\n", root=os.path.join(tmp, "no-such-root"))
    ctx = context_of(run_hook({"hook_event_name": "SessionStart", "cwd": wc}, {**env2, "GIT_DIR": os.path.join(tmp, "nope")}))
    assert "AGENTS-MD-MARKER rule" in ctx, ctx


def test_a_git_failure_is_said_not_taken_for_no_repository(tmp: str) -> None:
    """git refusing to answer (here: dubious ownership) is an unknown, never "outside a repository": the refused-binding
    start says the file was not loaded, and SubagentStart says so on stderr (review of #915, F9)."""
    env, wc, _ = _subagent_env(tmp, None, root=os.path.join(tmp, "no-such-root"))
    stub = os.path.join(tmp, "stub-bin")
    os.makedirs(stub)
    with open(os.path.join(stub, "git"), "w", encoding="utf-8") as fh:
        fh.write('#!/bin/sh\ncase "$*" in *--show-toplevel*) echo "fatal: detected dubious ownership in repository" >&2;'
                 ' exit 128;; esac\nexec /usr/bin/git "$@"\n')
    os.chmod(os.path.join(stub, "git"), 0o755)
    env = {**env, "PATH": stub + os.pathsep + env.get("PATH", "")}
    ctx = context_of(run_hook({"hook_event_name": "SessionStart", "cwd": wc}, env))
    assert "could not resolve" in ctx and "AGENTS.md of this working copy was not loaded" in ctx, ctx
    assert "dubious ownership" in ctx, ctx   # the reason, not only the fact (round 5, F13)
    proc = run_hook({"hook_event_name": "SubagentStart", "cwd": wc}, env)
    assert proc.returncode == 0 and proc.stdout == "" and "AGENTS.md not loaded" in proc.stderr, (proc.stdout, proc.stderr)


def test_a_subagent_start_is_silent_when_claude_md_imports_agents_md(tmp: str) -> None:
    env, wc, _ = _subagent_env(tmp, "@AGENTS.md\n")
    proc = run_hook({"hook_event_name": "SubagentStart", "cwd": wc}, env)
    assert proc.returncode == 0 and proc.stdout == "" and proc.stderr == "", (proc.stdout, proc.stderr)


def test_a_session_start_that_cannot_resolve_still_gives_agents_md(tmp: str) -> None:
    """identity.py refusing (here: absent from the root) costs the binding, not the project's instructions."""
    env, wc, _ = _subagent_env(tmp, None, root=os.path.join(tmp, "no-such-root"))
    ctx = context_of(run_hook({"hook_event_name": "SessionStart", "cwd": wc}, env))
    lines = ctx.splitlines()
    assert lines[0].startswith("agent-fabric: session-start could not resolve this session's binding"), ctx
    assert ctx.count("AGENTS-MD-MARKER rule") == 1, ctx
    # A cwd that is no directory: git cannot answer, which is an unknown, so the not-loaded line follows with git's
    # reason (review of #915, round 6, F14).
    ctx = context_of(run_hook({"hook_event_name": "SessionStart", "cwd": os.path.join(tmp, "gone")}, env))
    assert "could not resolve" in ctx and "AGENTS-MD-MARKER" not in ctx, ctx
    assert "was not loaded" in ctx and "cannot change to" in ctx, ctx


def test_a_failing_agents_md_layer_on_the_error_path_is_said(tmp: str) -> None:
    """An unknown is never silence: when the layer itself raises beside a refused binding, the context says so."""
    import io
    hook = load_hook()
    hook.FABRIC_ROOT = os.path.join(tmp, "no-such-root")
    hook.agents_md_layer = lambda wc: (_ for _ in ()).throw(RuntimeError("boom"))
    old_in, old_out, old_err = sys.stdin, sys.stdout, sys.stderr
    old_env = os.environ.get("CLAUDE_ENV_FILE")
    os.environ.pop("CLAUDE_ENV_FILE", None)
    sys.stdin, sys.stdout, sys.stderr = io.StringIO(json.dumps({"hook_event_name": "SessionStart", "cwd": tmp})), io.StringIO(), io.StringIO()
    try:
        rc = hook.main()
        out = sys.stdout.getvalue()
    finally:
        sys.stdin, sys.stdout, sys.stderr = old_in, old_out, old_err
        if old_env is not None:
            os.environ["CLAUDE_ENV_FILE"] = old_env
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert rc == 0 and "could not resolve" in ctx and "AGENTS.md of this working copy was not loaded" in ctx, ctx


def test_a_subagent_start_never_rebinds_the_login(tmp: str) -> None:
    """A worktree-isolated subagent starts in <checkout>/.claude/worktrees/
    <name>/ with the parent's session id; the hook ran there and repointed
    the login's binding at the subagent's scratch checkout (2026-10-01)."""
    state = os.path.join(tmp, "state")
    main_wc = os.path.join(tmp, "agent-fabric")
    git_repo(main_wc, "git@github.com:gzapi-org/agent-fabric.git")
    sub_wc = os.path.join(main_wc, ".claude", "worktrees", "agent-abc123")
    git_repo(sub_wc, "git@github.com:gzapi-org/agent-fabric.git")
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state}
    binding_path = os.path.join(state, "agents", id_un(), "binding.json")
    os.makedirs(os.path.dirname(binding_path))
    with open(binding_path, "w", encoding="utf-8") as fh:
        json.dump({"agent": id_un(), "host": HOST, "role": "fabric-coordinator", "working_copy": main_wc,
                   "session": "parent", "updated_at": "x"}, fh)
    before = open(binding_path, "rb").read()
    for payload in ({"cwd": sub_wc, "session_id": "parent"},
                    {"cwd": main_wc, "session_id": "parent", "agent_id": "abc123", "agent_type": "code-medium"}):
        proc = run_hook(payload, env)
        assert proc.returncode == 0, proc.stderr
        # Not a byte of it: a rewrite to the same fields re-stamps updated_at.
        assert open(binding_path, "rb").read() == before, (payload, open(binding_path).read())
    # A subagent's start creates no binding where there was none.
    os.unlink(binding_path)
    run_hook({"cwd": sub_wc, "session_id": "parent"}, env)
    assert not os.path.exists(binding_path), "a subagent's start created a binding"
    with open(binding_path, "wb") as fh:
        fh.write(before)
    # agent_type alone is a main session launched with --agent: it binds.
    run_hook({"cwd": main_wc, "session_id": "main-agent", "agent_type": "code-plan"}, env)
    assert json.load(open(binding_path, encoding="utf-8"))["session"] == "main-agent", open(binding_path).read()
    # The session's own start still writes it.
    other = os.path.join(tmp, "other-clone")
    git_repo(other, "git@github.com:gzapi-org/agent-fabric.git")
    run_hook({"cwd": other, "session_id": "next"}, env)
    b = json.load(open(binding_path, encoding="utf-8"))
    assert b["working_copy"] == other and b["session"] == "next", b


def test_hook_from_the_parent_directory_has_no_project(tmp: str) -> None:
    state = os.path.join(tmp, "state")
    parent = os.path.join(tmp, "projects")
    os.makedirs(parent)
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state}
    proc = run_hook({"cwd": parent}, env)
    assert proc.returncode == 0, proc.stderr
    assert f"agent={id_un()}" in proc.stdout and "project=(none)" in proc.stdout, proc.stdout
    assert "role=(none" in proc.stdout, proc.stdout


def test_hook_reports_a_bad_marker_and_still_starts(tmp: str) -> None:
    """An invalid .agent-fabric-project is a hard error in the resolver
    (workingcopy.resolve); the hook turns it into context the session
    reads, never a blocked start."""
    state = os.path.join(tmp, "state")
    wc = os.path.join(tmp, "typo")
    git_repo(wc, "git@github.com:gzapi-org/gzapp.git")
    with open(os.path.join(wc, ".agent-fabric-project"), "w", encoding="utf-8") as fh:
        fh.write("gzap\n")
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state}
    proc = run_hook({"cwd": wc, "session_id": "sess-9"}, env)
    assert proc.returncode == 0, proc.stderr
    ctx = context_of(proc)
    assert ".agent-fabric-project" in ctx and "'gzap'" in ctx, ctx
    assert "project=gzapp" not in ctx, "the marker was ignored and the remote decided"


def test_hook_never_blocks(tmp: str) -> None:
    env = {**os.environ, "AGENT_FABRIC_ROOT": os.path.join(tmp, "nowhere"),
           "AGENT_FABRIC_STATE_DIR": os.path.join(tmp, "state")}
    proc = run_hook({"cwd": "/"}, env)
    assert proc.returncode == 0, "a broken control plane must not block a session start"
    proc = subprocess.run(["bash", HOOK], input="not json", capture_output=True, text=True,
                          env={**os.environ, "AGENT_FABRIC_STATE_DIR": os.path.join(tmp, "state2")})
    assert proc.returncode == 0


def test_hook_exports_the_control_plane_into_the_session_shell(tmp: str) -> None:
    """A SessionStart hook may append `export` lines to $CLAUDE_ENV_FILE;
    the harness sources them into every later Bash call. AGENT_FABRIC_ROOT
    must be one of them — the integration docs run gzcoord-inbox through it,
    and until 2026-09-14 it was set only for the hook's own child."""
    env_file = os.path.join(tmp, "claude-env")
    env = {**os.environ, "AGENT_FABRIC_STATE_DIR": os.path.join(tmp, "state"), "CLAUDE_ENV_FILE": env_file}
    env.pop("AGENT_FABRIC_ROOT", None)
    proc = run_hook({"cwd": "/"}, env)
    assert proc.returncode == 0, proc.stderr
    exported = subprocess.run(["bash", "-c", f'source "{env_file}" && printf %s "$AGENT_FABRIC_ROOT"'],
                              capture_output=True, text=True).stdout
    assert exported == ROOT, exported
    # Resume and compaction run the hook again: the line is written once.
    run_hook({"cwd": "/"}, env)
    assert open(env_file, encoding="utf-8").read().count("export AGENT_FABRIC_ROOT=") == 1
    # Without the file nothing is written anywhere and the hook still runs.
    env.pop("CLAUDE_ENV_FILE")
    assert run_hook({"cwd": "/"}, env).returncode == 0


SEAL_MARKER = "# agent-fabric: no secret in the session shell"
SEAL_NAMES = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENROUTER_API_KEY", "GH_TOKEN",
              "CLAUDE_BRIDGE_AUTH_TOKEN", "OPENAI_API_KEY", "DEMO_PORT_OFFSET")


def seal_home(tmp: str, name: str) -> str:
    home = os.path.join(tmp, name)
    cfg = os.path.join(home, ".config", "agent-fabric")
    os.makedirs(cfg)
    with open(os.path.join(cfg, "secrets.env"), "w", encoding="utf-8") as fh:
        fh.write("# agent-fabric secrets\nexport GH_TOKEN=x-secret-gh\nexport OPENAI_API_KEY='y z secret'\n"
                 "export DEMO_PORT_OFFSET=640\n")
    with open(os.path.join(cfg, "env.sh"), "w", encoding="utf-8") as fh:
        fh.write("# agent-fabric secrets\nexport DEMO_PORT_OFFSET=640\n")
    return home


def seal_env(home: str) -> dict:
    """Built from scratch: the fixture HOME alone, no credential of the host's, no bytecode written."""
    env = {"PATH": os.environ["PATH"], "HOME": home, "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    if "AGENT_FABRIC_PYTHON" in os.environ:
        env["AGENT_FABRIC_PYTHON"] = os.environ["AGENT_FABRIC_PYTHON"]
    return env


def seal_state(env_file: str) -> list[str]:
    """Each name, set or unset, after sourcing the env file in a clean shell where all were planted: a failure
    prints a name, never a value."""
    script = "; ".join(f'[ -n "${{{n}+x}}" ] && echo {n}=set || echo {n}=unset' for n in SEAL_NAMES)
    return subprocess.run(["bash", "-c", f'source "{env_file}"; {script}'], capture_output=True, text=True, timeout=30,
                          env={"PATH": "/usr/bin:/bin", **{n: "planted" for n in SEAL_NAMES}}).stdout.split()


SEAL_WANT = [f"{n}=unset" for n in SEAL_NAMES[:-1]] + ["DEMO_PORT_OFFSET=set"]


def test_hook_seals_the_session_shell(tmp: str) -> None:
    """The shell seal (ADR-038 rule 9) runs from this workspace hook: rendered settings change only on bootstrap
    and a launcher pull carries code alone, so a separate workspace entry would be missing on an account that pulled
    without bootstrapping (review of #464, F1). Credentials and synced names unset, env.sh's plain value kept, the
    marker once across two runs; asked as set/unset per name, never as a value."""
    home = seal_home(tmp, "home-secrets")
    env_file = os.path.join(tmp, "claude-env-secrets")
    env = {**seal_env(home), "AGENT_FABRIC_STATE_DIR": os.path.join(tmp, "state-s"), "CLAUDE_ENV_FILE": env_file}
    for _ in range(2):
        assert run_hook({"cwd": "/"}, env).returncode == 0
    text = open(env_file, encoding="utf-8").read()
    assert "export AGENT_FABRIC_ROOT=" in text, "the hook did not run as far as its export"
    assert seal_state(env_file) == SEAL_WANT, seal_state(env_file)
    assert text.count(SEAL_MARKER) == 1, text.count(SEAL_MARKER)
    assert not any(v in text for v in ("x-secret-gh", "y z secret", "=640")), "a value reached the env file"


def test_hook_starts_without_the_seal_file(tmp: str) -> None:
    """A hooks directory that lacks session-seal.py (or whose seal raises) never blocks the start: exit 0, the
    export still written, at most a line on stderr."""
    hooks = os.path.join(tmp, "copy", "runtime", "claude-code", "hooks")
    shutil.copytree(os.path.join(ROOT, "runtime", "claude-code", "hooks"), hooks)
    os.remove(os.path.join(hooks, "session-seal.py"))
    env_file = os.path.join(tmp, "claude-env-noseal")
    env = {**seal_env(seal_home(tmp, "home-noseal")), "AGENT_FABRIC_ROOT": ROOT,
           "AGENT_FABRIC_STATE_DIR": os.path.join(tmp, "state-ns"), "CLAUDE_ENV_FILE": env_file}
    proc = subprocess.run(["bash", os.path.join(hooks, "session-start.sh")], input=json.dumps({"cwd": "/"}),
                          capture_output=True, text=True, env=env, timeout=120)
    assert proc.returncode == 0, proc.stderr
    assert "export AGENT_FABRIC_ROOT=" in open(env_file, encoding="utf-8").read(), "the export was lost"
    assert len(proc.stderr.strip().splitlines()) <= 1, proc.stderr
    with open(os.path.join(hooks, "session-seal.py"), "w", encoding="utf-8") as fh:
        fh.write("raise RuntimeError('seal broke')\n")
    env_file2 = os.path.join(tmp, "claude-env-brokenseal")
    proc = subprocess.run(["bash", os.path.join(hooks, "session-start.sh")], input=json.dumps({"cwd": "/"}),
                          capture_output=True, text=True, env={**env, "CLAUDE_ENV_FILE": env_file2}, timeout=120)
    assert proc.returncode == 0, proc.stderr
    assert "export AGENT_FABRIC_ROOT=" in open(env_file2, encoding="utf-8").read(), "the export was lost"
    assert "SessionStart" in proc.stdout, "the context was lost"


def load_inbox_watch(path: str):
    spec = importlib.util.spec_from_file_location("inbox_watch_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_inbox_watch_reads_both_spellings(tmp: str) -> None:
    """inbox-watch.py's is_watch decides alike for `gzcoord-inbox …` and `fabric gzcoord inbox …` (ADR-068 rule 7:
    canonical() reads the word, no pattern for the name), each pair's verdict pinned and both verdicts present; and a
    command table it cannot read raises, never answering "no watch"."""
    hook = os.path.join(ROOT, "runtime", "claude-code", "hooks", "inbox-watch.py")
    mod = load_inbox_watch(hook)
    pairs = [
        ("/usr/local/bin/fabric-python -I /home/u/.local/bin/gzcoord-inbox --until-delivery",
         "/usr/local/bin/fabric-python -I /home/u/.local/bin/fabric gzcoord inbox --until-delivery", True),
        ("gzcoord-inbox --wait", "fabric gzcoord inbox --wait", True),
        ("python3 /x/bin/gzcoord-inbox --follow", "bash /x/bin/fabric gzcoord inbox --follow", True),
        ("python3 /tmp/links-1/gzcoord-inbox --follow", "bash /tmp/links-1/fabric gzcoord inbox --follow", True),
        ("env X=1 gzcoord-inbox --until-delivery", "env X=1 fabric gzcoord inbox --until-delivery", True),
        ("gzcoord-inbox --status", "fabric gzcoord inbox --status", False),
        ("gzcoord-inbox", "fabric gzcoord inbox", False),
        ("gzcoord-send --wait", "fabric gzcoord send --wait", False),
        ("tail --wait gzcoord-inbox-log", "tail --wait fabric gzcoord-inbox-log", False),
    ]
    for direct, dispatched, want in pairs:
        assert mod.is_watch(direct) is want, f"{direct!r}: want {want}"
        assert mod.is_watch(dispatched) is want, f"{dispatched!r}: want {want}, as {direct!r}"
    assert {w for _, _, w in pairs} == {True, False}
    # The Node shim is no fabric command: known by its file name, still a watch only with a watch flag after it.
    assert mod.is_watch("node inbox.mjs --follow") and mod.is_watch("node /h/scripts/inbox.mjs --until-delivery")
    assert not mod.is_watch("node inbox.mjs") and not mod.is_watch("node inbox.mjs --status")

    # argv as a list: one argument holding a space is one word, so a process that only names a watch in an argument
    # is no watch (the string form splits on spaces and cannot tell).
    assert mod.is_watch(["gzcoord-inbox", "--until-delivery"])
    assert mod.is_watch(["/home/a b/bin/python3", "/h/gzcoord-inbox", "--wait"])
    assert not mod.is_watch(["grep", "-r", "gzcoord-inbox --until-delivery", "."])
    assert not mod.is_watch(["claude", "-p", "run gzcoord-inbox --follow"])

    tree = os.path.join(tmp, "tree")
    os.makedirs(os.path.join(tree, "runtime", "claude-code", "hooks"))
    shutil.copy(hook, os.path.join(tree, "runtime", "claude-code", "hooks"))
    shutil.copytree(os.path.join(ROOT, "tools", "fabric", "cli"), os.path.join(tree, "tools", "fabric", "cli"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    with open(os.path.join(tree, "runtime", "claude-code", "commands.json"), "w", encoding="utf-8") as fh:
        fh.write("{not json")
    saved = {k: sys.modules.pop(k) for k in [k for k in sys.modules if k.split(".")[0] == "fabric_cli"]}
    try:
        broken = load_inbox_watch(os.path.join(tree, "runtime", "claude-code", "hooks", "inbox-watch.py"))
        try:
            said = broken.is_watch("gzcoord-inbox --until-delivery")
        except Exception as exc:  # noqa: BLE001 — the class is the fixture copy's own, compared by name
            assert type(exc).__name__ == "TableError", repr(exc)
        else:
            raise AssertionError(f"an unreadable commands.json answered {said!r}")
        assert broken.is_watch("sleep 20") is False, "no watch flag: the table is not asked"
    finally:
        for k in [k for k in sys.modules if k.split(".")[0] == "fabric_cli"]:
            sys.modules.pop(k)
        sys.modules.update(saved)


def test_receive_skill_names_no_exit_5_for_the_watch(tmp: str) -> None:
    """The watch no longer exits 5 (W15-A: the relay half is gone; an unreachable carrier is retried to the deadline and
    ends quiet, exit 0). The skill says a quiet end is run again at once, every other exit is read, and names no
    exit 5 or relay token for the watch. The projects' snippets, instance data, are checked by tests/test_session_commands.py."""
    with open(os.path.join(ROOT, "communication", "gzcoord", "skills", "gzcoord-receive", "SKILL.md"), encoding="utf-8") as fh:
        skill = " ".join(fh.read().split())
    assert "xit 5" not in skill, "gzcoord-receive still names exit 5"
    assert "After a token rotation" not in skill, "gzcoord-receive still has the relay-token section"
    assert "it ends quiet (exit 0) like any quiet end, and is run again at once" in skill, "§1 lost the quiet-end re-run"
    assert "On any other exit the output is the reason, and you do not run it again until it is fixed" in skill, skill
    assert "when it is back" not in skill, "gzcoord-receive §1 still waits for the carrier"


def test_hook_says_when_the_session_has_no_inbox_watch(tmp: str) -> None:
    """Under a process named claude with no `gzcoord-inbox --until-delivery` (or `--follow`) beneath it,
    the context says to arm the watch; with one beneath it, it does not."""
    state = os.path.join(tmp, "state")
    # A fabric-launched login (a binding with a role) in a project with no relay integration file and no relay in the
    # environment: the inbox runs for it, so the hook says to arm the watch (j927). A login with no role gets no line (below).
    bind_role(state, "db-admin")
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state}
    for k in ("CLAUDE_BRIDGE_URL", "GZCOORD_CHANNEL"):
        env.pop(k, None)
    fake = os.path.join(tmp, "bin", "claude")
    os.makedirs(os.path.dirname(fake))
    # A watch that ends with the kill that follows the hook: killing the bash alone leaves its `sleep` holding the
    # captured stdout open, and the case then waited out every sleep (20 s each, 80 s in all, for no CPU). Its argv stays
    # `bash -c … node …`, which is what is_watch reads.
    WATCH_BODY = 'trap "kill \\$p" TERM; sleep 20 & p=$!; wait; :'
    payload = os.path.join(tmp, "payload.json")
    with open(payload, "w", encoding="utf-8") as fh:
        json.dump({"cwd": tmp, "session_id": "sess-w", "source": "resume"}, fh)
    with open(fake, "w", encoding="utf-8") as fh:
        # The fake watches carry real argv (bash -c with a trailing `:`, so bash stays and keeps its argv): `exec -a` would put a whole command
        # line into argv[0], one word holding spaces, which is exactly what is_watch no longer reads as a watch.
        fh.write("#!/bin/bash\n"  # not env: env re-execs bash and the process is no longer named claude
                 f"if [ \"$1\" = watch ]; then (exec bash -c '{WATCH_BODY}' node inbox.mjs --follow) & w=$!; sleep 0.3; fi\n"
                 f"if [ \"$1\" = until ]; then (exec bash -c '{WATCH_BODY}' node /home/x/.local/bin/gzcoord-inbox --until-delivery) & w=$!; sleep 0.3; fi\n"
                 f"if [ \"$1\" = wait ]; then (exec bash -c '{WATCH_BODY}' gzcoord-inbox --wait) & w=$!; sleep 0.3; fi\n"
                 f"if [ \"$1\" = named ]; then (exec bash -c '{WATCH_BODY}' node /home/x/.local/bin/gzcoord-inbox --follow) & w=$!; sleep 0.3; fi\n"
                 f"bash {HOOK} < {payload}\n"
                 "[ -n \"${w:-}\" ] && kill $w\n")
    os.chmod(fake, 0o755)
    bare = subprocess.run([fake], capture_output=True, text=True, env=env)
    assert "NO INBOX WATCH is running for this session (resume)" in context_of(bare), bare.stdout
    # Its quiet end is a reason to run it again, as a delivery is (#283 round 6).
    assert "after its deadline ended it quiet (exit 0)" in context_of(bare), bare.stdout
    armed = subprocess.run([fake, "watch"], capture_output=True, text=True, env=env)
    assert "NO INBOX WATCH" not in context_of(armed), armed.stdout
    until = subprocess.run([fake, "until"], capture_output=True, text=True, env=env)
    assert "NO INBOX WATCH" not in context_of(until), "the background wait was not seen:\n" + until.stdout
    waiting = subprocess.run([fake, "wait"], capture_output=True, text=True, env=env)
    assert "NO INBOX WATCH" not in context_of(waiting), "--wait counts as a watch, as in watch-on-stop:\n" + waiting.stdout
    said = context_of(bare)
    assert "run_in_background: true" in said and "--until-delivery" in said and "Never a Monitor" in said, said
    assert "do not run it again until it is fixed" in said, said
    # An unreachable carrier ends the watch quiet (exit 0), so the line names no exit 5 any more.
    assert "exit 5" not in said and "unreachable relay" not in said, said
    assert "after its timeout stopped it" in said, said
    # The old rule (integration_config) said "configured" for a relay in the environment; the inbox ignores it, so must the hook.
    relayed = subprocess.run([fake], capture_output=True, text=True,
                             env={**env, "CLAUDE_BRIDGE_URL": "http://127.0.0.1:1", "GZCOORD_CHANNEL": "fixture:chan"})
    assert "NO INBOX WATCH" in context_of(relayed), relayed.stdout
    roleless_state = os.path.join(tmp, "state-roleless")
    unlaunched = subprocess.run([fake], capture_output=True, text=True, env={**env, "AGENT_FABRIC_STATE_DIR": roleless_state})
    assert "NO INBOX WATCH" not in context_of(unlaunched), "no role bound, not fabric-launched: " + unlaunched.stdout
    named = subprocess.run([fake, "named"], capture_output=True, text=True, env=env)
    assert "NO INBOX WATCH" not in context_of(named), "the watch armed by its name on PATH was not seen:\n" + named.stdout


def test_bootstrap_restarts_the_control_agent_unless_its_caller_is_the_control_agent(tmp: str) -> None:
    """A changed unit is restarted by bootstrap run by hand, and left to the
    daemon when the daemon runs it (`fabric-ctl upgrade fabric`): a restart
    there would kill the process waiting on bootstrap."""
    root = fabric_copy(tmp)
    bootstrap = os.path.join(root, "runtime", "claude-code", "bootstrap.sh")
    import socket
    runtime_dir = os.path.join(tmp, "run"); os.makedirs(runtime_dir)
    bus = socket.socket(socket.AF_UNIX); bus.bind(os.path.join(runtime_dir, "bus"))
    bindir = os.path.join(tmp, "bin"); os.makedirs(bindir)
    calls = os.path.join(tmp, "systemctl.log")
    with open(os.path.join(bindir, "systemctl"), "w") as fh:
        fh.write(f'#!/bin/sh\necho "$*" >> {calls}\n[ "$2" = is-active ] && echo active\nexit 0\n')
    os.chmod(os.path.join(bindir, "systemctl"), 0o755)
    try:
        for defer in (True, False):
            projects = os.path.join(tmp, f"projects-{defer}"); home = os.path.join(tmp, f"home-{defer}")
            os.makedirs(projects); os.makedirs(home)
            if os.path.exists(calls): os.unlink(calls)
            env = {**os.environ, "HOME": home, "AGENT_FABRIC_STATE_DIR": os.path.join(tmp, f"state-{defer}"),
                   "XDG_RUNTIME_DIR": runtime_dir, "PATH": bindir + os.pathsep + os.environ["PATH"], **langid_present(tmp), **operator_remote(tmp)}
            env.pop("CLAUDE_CONFIG_DIR", None)
            env.pop("AGENT_FABRIC_LOCAL_BIN", None)  # else the command links go to a real directory
            # The units follow XDG_CONFIG_HOME, which a CI runner sets to its
            # real config directory: the scratch home's is the one under test.
            env["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
            if defer: env["AGENT_FABRIC_DEFER_AGENTD_RESTART"] = "1"
            else: env.pop("AGENT_FABRIC_DEFER_AGENTD_RESTART", None)
            proc = subprocess.run(["bash", bootstrap, "--projects", projects], capture_output=True, text=True, env=env)
            assert proc.returncode == 0, proc.stdout + proc.stderr
            restarted = "restart agent-fabric-agentd" in open(calls).read()
            if defer:
                assert not restarted, "the daemon running bootstrap was restarted under it"
                assert "agent-fabric-agentd: unit changed; restart left to the caller" in proc.stdout, proc.stdout
            else:
                assert restarted, "a changed unit was not restarted by a hand bootstrap"
    finally:
        bus.close()


def test_bootstrap_writes_only_the_workspace_and_home_files(tmp: str) -> None:
    root = fabric_copy(tmp)
    bootstrap = os.path.join(root, "runtime", "claude-code", "bootstrap.sh")
    projects = os.path.join(tmp, "projects")
    home = os.path.join(tmp, "home")
    os.makedirs(projects); os.makedirs(home)
    # A runtime dir with no bus: the control agent's unit is installed and
    # never handed to THIS account's real user manager.
    runtime_dir = os.path.join(tmp, "run"); os.makedirs(runtime_dir)
    env = {**os.environ, "HOME": home, "AGENT_FABRIC_STATE_DIR": os.path.join(tmp, "state"), "XDG_RUNTIME_DIR": runtime_dir, **langid_present(tmp), **operator_remote(tmp)}
    env.pop("CLAUDE_CONFIG_DIR", None)
    env.pop("AGENT_FABRIC_LOCAL_BIN", None)  # else the command links go to a real directory
    # The units follow XDG_CONFIG_HOME, which a CI runner sets to its real
    # config directory: the scratch home's is the one under test.
    env["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
    # The operator's auto-mode policy, which the account's settings are built from:
    # a fixture, never the checkout's (absent from one without its instance data).
    env["AGENT_FABRIC_OPERATOR"] = write_operator_policy(tmp)
    # autoMode is written only when the harness says its defaults (`claude auto-mode defaults`): a stand-in
    # that does, so the case holds on a runner with no Claude Code as on an account that has one.
    fake_claude = os.path.join(tmp, "claude")
    with open(fake_claude, "w", encoding="utf-8") as fh:
        fh.write("#!/bin/sh\n[ \"$1 $2\" = 'auto-mode defaults' ] || exit 3\n"
                 "echo '{\"environment\": [\"**Organization**: None configured\"], \"allow\": [], \"soft_deny\": [], \"hard_deny\": []}'\n")
    os.chmod(fake_claude, 0o755)
    env["AGENT_FABRIC_CLAUDE"] = fake_claude
    # bootstrap.py reads the registry as every reader does: the exported operator's.
    write_registry(os.path.join(env["AGENT_FABRIC_OPERATOR"], "projects"), {"projects": {"fixture-proj": {
        "remotes": ["git@example.org:fixture-org/fixture-proj.git"]}}})
    # A folder in the workspace that is not a registered working copy: never trusted.
    stray = os.path.join(projects, "not-a-project"); os.makedirs(stray)
    proc = subprocess.run(["bash", bootstrap, "--projects", projects, "--dry-run"], capture_output=True, text=True, env=env)
    assert "systemd/user/agent-fabric-agentd.service (would write)" in proc.stdout, proc.stdout
    # Claude Code itself may create .claude.json when bootstrap asks it
    # something; what the dry run must not do is record any trust there.
    cfg = os.path.join(home, ".claude.json")
    recorded = json.load(open(cfg, encoding="utf-8")).get("projects", {}) if os.path.exists(cfg) else {}
    assert "trusted in Claude Code, its external imports approved (would write)" in proc.stdout and not any(
        v.get("hasTrustDialogAccepted") for v in recorded.values()), "the dry run says what it would trust and records none"
    proc = subprocess.run(["bash", bootstrap, "--projects", projects], capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    unit = os.path.join(home, ".config", "systemd", "user", "agent-fabric-agentd.service")
    assert os.path.isfile(unit), "the control agent's unit is installed per account"
    origin = subprocess.run(["git", "-C", os.path.join(projects, "blueteam-fabric"), "config", "--get", "remote.origin.url"],
                            capture_output=True, text=True, env=git_env(), timeout=60).stdout.strip()
    assert origin == env["AGENT_FABRIC_OPERATOR_CLONE_URL"], f"the operator checkout came from {origin!r}, not the case's own remote"
    trusted = {d for d, v in json.load(open(os.path.join(home, ".claude.json"), encoding="utf-8"))["projects"].items()
               if v.get("hasTrustDialogAccepted") is True}
    assert trusted == {os.path.realpath(projects), os.path.realpath(root)}, \
        ("the workspace and the fabric are trusted, and a folder that is no registered working copy is not", trusted)
    assert "agent-fabric-agentd: installed, not started" in proc.stdout and "no user manager" in proc.stdout, proc.stdout
    claude_md = open(os.path.join(projects, "CLAUDE.md"), encoding="utf-8").read()
    assert "@agent-fabric/CLAUDE.md" in claude_md and len(claude_md.splitlines()) <= 8, claude_md
    settings = json.load(open(os.path.join(projects, ".claude", "settings.json"), encoding="utf-8"))
    hooks = json.dumps(settings["hooks"])
    assert "session-start.sh" in hooks and "agent-dispatch-guard.sh" in hooks and root in hooks
    assert "bin/gzcoord-inbox" in hooks and "scripts/inbox.mjs" not in hooks and "node " not in hooks, \
        "the workspace drains the GZCoord inbox too, by the entry point"
    for event in ("PreToolUse", "UserPromptSubmit", "SessionEnd"):
        assert "plan-hold.sh" in json.dumps(settings["hooks"][event]), f"the plan hold follows the mode on {event}"
    assert "model-fallback-note.sh" in json.dumps(settings["hooks"]["PostModelSwitch"]), "an automatic fallback is announced to the session"
    assert any("plan-hold.sh" in json.dumps(g) and "matcher" not in g for g in settings["hooks"]["PreToolUse"]), "the plan hold sees every tool call"
    assert "statusline.sh" in settings["statusLine"]["command"]
    assert settings["env"]["CLAUDE_CODE_DISABLE_TERMINAL_TITLE"] == "1", "the hook must be the only tab-title writer"
    assert not os.path.exists(os.path.join(home, ".claude", "commands", "role.md")), "/role is retired; nothing installs it"
    with open(os.path.join(home, ".claude", "agents", "code-review.md"), encoding="utf-8") as fh:
        assert "\nmodel: claude-opus-5-5\n" in fh.read(), "the reviewer file carries the anthropic column's pin"
    with open(os.path.join(home, ".claude", "agents", "code-high.md"), encoding="utf-8") as fh:
        assert "\nmodel: opus\n" in fh.read(), "an unpinned class keeps its alias"
    for skill in ("subagent-dispatch", "gzcoord-send", "gzcoord-receive"):
        assert os.path.isfile(os.path.join(home, ".claude", "skills", skill, "SKILL.md")), skill
    # Every command a session is told to run is on PATH by name and allowed
    # by a narrow rule — never a wrapper that runs another command (the
    # owner, 2026-09-26: no approval for any fabric script or executable).
    cmds = json.load(open(os.path.join(root, "runtime", "claude-code", "commands.json"), encoding="utf-8"))
    for name, rel in cmds["commands"].items():
        link = os.path.join(home, ".local", "bin", name)
        assert os.path.islink(link) and os.readlink(link) == os.path.join(root, rel), (name, link)
    written = json.load(open(os.path.join(home, ".claude", "settings.json"), encoding="utf-8"))
    assert "the fixture operator" in json.dumps(written), "the account's settings carry the operator's policy: the fixture's, not the checkout's"
    allow = written["permissions"]["allow"]
    assert "Bash(gzcoord-inbox *)" in allow and "Bash(fabric-status *)" in allow, allow
    assert not any(f"Bash({n} *)" in allow for n in cmds["not_allowed"]), allow
    # A file at a command's name that the fabric did not make is the
    # account's: refused, named, never replaced.
    foreign = os.path.join(home, ".local", "bin", "gzmsg")
    os.remove(foreign); open(foreign, "w").write("mine\n")
    again = subprocess.run(["bash", bootstrap, "--projects", projects], capture_output=True, text=True, env=env)
    assert "is not a link this fabric made" in again.stderr and open(foreign).read() == "mine\n", again.stderr
    allow = json.load(open(os.path.join(home, ".claude", "settings.json"), encoding="utf-8"))["permissions"]["allow"]
    assert "Bash(gzmsg *)" not in allow, "a foreign gzmsg on PATH kept the fabric's allow rule"
    os.remove(foreign)
    for f in ("code-low.md", "code-medium.md", "code-high.md"):
        assert os.path.isfile(os.path.join(home, ".claude", "agents", f))
    assert not os.path.exists(os.path.join(projects, ".git")), "projects/ must not become a repository"
    # A registered working copy beside the fabric gets the hooks — also
    # when it is a LINKED WORKTREE, whose .git is a file, not a directory.
    main_repo = os.path.join(tmp, "main-repo")
    subprocess.run(["git", "init", "-q", "-b", "main", main_repo], check=True, env=git_env())
    subprocess.run(["git", "-C", main_repo, "remote", "add", "origin", "git@example.org:fixture-org/fixture-proj.git"], check=True, env=git_env())
    open(os.path.join(main_repo, "seed"), "w").write("s\n")
    subprocess.run(["git", "-C", main_repo, "add", "seed"], check=True, env=git_env())
    subprocess.run(["git", "-C", main_repo, "-c", "commit.gpgsign=false", "commit", "-q", "-m", "seed"], check=True, env=git_env())
    linked = os.path.join(projects, "fixture-proj-linked")
    subprocess.run(["git", "-C", main_repo, "worktree", "add", "-q", "--detach", linked, "HEAD"], check=True, env=git_env())
    assert os.path.isfile(os.path.join(linked, ".git")), "a linked worktree's .git is a file"
    proc = subprocess.run(["bash", bootstrap, "--projects", projects], capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    hooks_path = subprocess.run(["git", "-C", linked, "config", "--get", "core.hooksPath"], capture_output=True, text=True, env=git_env()).stdout.strip()
    assert hooks_path == os.path.join(root, "policies", "githooks"), f"the linked worktree got no hooks: {hooks_path!r}\n{proc.stdout}"
    # Idempotent: a second run changes nothing.
    proc = subprocess.run(["bash", bootstrap, "--projects", projects], capture_output=True, text=True, env=env)
    assert "0 written" in proc.stdout, proc.stdout
    # An account that still carries the retired /role command from an
    # earlier bootstrap: our copy is removed (dry-run says so first), a
    # human's own commands/role.md and a .before-agent-fabric backup stay.
    retired = os.path.join(home, ".claude", "commands", "role.md")
    os.makedirs(os.path.dirname(retired), exist_ok=True)
    with open(retired, "w", encoding="utf-8") as fh:
        fh.write("---\ndescription: x\n---\n!`python3 /old/agent-fabric/tools/fabric/role.py $ARGUMENTS`\n")
    with open(retired + ".before-agent-fabric", "w", encoding="utf-8") as fh:
        fh.write("the human's own\n")
    proc = subprocess.run(["bash", bootstrap, "--projects", projects, "--dry-run"], capture_output=True, text=True, env=env)
    assert "would remove" in proc.stdout and os.path.isfile(retired), proc.stdout
    proc = subprocess.run(["bash", bootstrap, "--projects", projects], capture_output=True, text=True, env=env)
    assert not os.path.exists(retired) and "removed: /role is retired" in proc.stdout, proc.stdout
    assert os.path.isfile(retired + ".before-agent-fabric"), "the human's backup was touched"
    with open(retired, "w", encoding="utf-8") as fh:
        fh.write("---\ndescription: my own role command\n---\nnothing to do with the fabric\n")
    # One bootstrap for what three states of the account each said (a run takes about two CPU-seconds): the human's own
    # role command stays; an existing settings file keeps its own entries; and entries from an EARLIER bootstrap out of
    # another checkout are replaced, not kept beside the new ones: an account that moved from a shared path to its own
    # clone must end up with one set of hooks.
    with open(os.path.join(projects, ".claude", "settings.json"), "w", encoding="utf-8") as fh:
        json.dump({"permissions": {"allow": ["Bash(ls:*)"]}, "env": {"MY_OWN": "x"}, "hooks": {"SessionStart": [
            {"hooks": [{"type": "command", "command": "echo mine"}]},
            {"hooks": [{"type": "command", "command": "bash \"/somewhere/else/agent-fabric/runtime/claude-code/hooks/session-start.sh\""}]}]}}, fh)
    proc = subprocess.run(["bash", bootstrap, "--projects", projects], capture_output=True, text=True, env=env)
    assert os.path.isfile(retired), "a command the human wrote was removed"
    settings = json.load(open(os.path.join(projects, ".claude", "settings.json"), encoding="utf-8"))
    assert settings["env"] == {"MY_OWN": "x", "CLAUDE_CODE_DISABLE_TERMINAL_TITLE": "1"}, settings["env"]
    assert settings["permissions"] == {"allow": ["Bash(ls:*)"]}
    assert any("echo mine" in json.dumps(g) for g in settings["hooks"]["SessionStart"])
    starts = [json.dumps(g) for g in settings["hooks"]["SessionStart"]]
    assert not any("/somewhere/else" in g for g in starts), starts
    assert sum("session-start.sh" in g for g in starts) == 1, starts


def test_hook_says_the_job_list(tmp: str) -> None:
    """Silent with no open job; the active job and the queue when there is
    one; a warning when the active job's working copy is not this session's."""
    relays: list = []
    try:
        says_the_job_list(tmp, relays)
    finally:
        for srv, thread in relays:
            stop_listener(srv, thread)


def says_the_job_list(tmp: str, relays: list) -> None:
    state = os.path.join(tmp, "state"); os.makedirs(os.path.join(state, "agents", id_un()))
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state}
    here, there = os.path.join(tmp, "here"), os.path.join(tmp, "there")
    git_repo(here, "https://example.invalid/here.git"); git_repo(there, "https://example.invalid/there.git")
    jobs = lambda *a, env=env: subprocess.run([os.path.join(ROOT, "bin", "fabric-jobs"), *a], cwd=here, env=env,  # noqa: E731
                                              capture_output=True, text=True, check=True)
    # gh and fabric-ctl that fail and say they were called, in front of PATH from here on: `block --on` checks its blocker
    # through gh, and with the real one the case would reach GitHub (j161).
    stubs, called = os.path.join(tmp, "stubs"), os.path.join(tmp, "network-called")
    os.makedirs(stubs)
    for name in ("gh", "fabric-ctl"):
        with open(os.path.join(stubs, name), "w", encoding="utf-8") as fh:
            fh.write(f"#!/bin/sh\necho {name} >> {called}\nexit 1\n")
        os.chmod(os.path.join(stubs, name), 0o755)
    stubbed = {**env, "PATH": stubs + os.pathsep + os.environ["PATH"]}
    assert "jobs —" not in context_of(run_hook({"cwd": here}, env))
    jobs("add", "the job here"); jobs("add", "the job there", "--working-copy", there)
    ctx = context_of(run_hook({"cwd": here}, env))
    assert "jobs — none active; 2 queued. `fabric-jobs switch`" in ctx, ctx
    jobs("start", "j1")
    ctx = context_of(run_hook({"cwd": here}, env))
    assert "jobs — active j1: the job here; 1 queued" in ctx and "Your active job is in" not in ctx, ctx
    jobs("block", "j1", "owner: a reply"); jobs("start", "j2")
    ctx = context_of(run_hook({"cwd": here}, env))
    assert f"active j2: the job there; 1 blocked" in ctx and f"Your active job is in {there}, and this session is in {here}" in ctx \
        and "fabric-fresh --job j2" in ctx, ctx
    # A blocked job whose checkable blocker the cache says cleared is named, from the cache alone.
    jobs("block", "j2", "--on", "pr:example/none#5", "a PR", env=stubbed)
    if os.path.exists(called):
        os.unlink(called)   # what block's own check asked of gh is not the hook's
    with open(os.path.join(state, "agents", id_un(), "jobs-blockers.json"), "w", encoding="utf-8") as fh:
        json.dump({"pr:example/none#5": {"state": "cleared", "detail": "merged", "checked_at": time.time()}}, fh)
    ctx = context_of(run_hook({"cwd": here}, env))
    assert "blocker cleared: j2 (pr:example/none#5)" in ctx, ctx
    # No network: with a queued job from a message (which makes a plain list ask the state stream) and
    # failing gh/fabric-ctl on PATH, the hook checks nothing and the blocker cache is left as it was.
    jobs("add", "from a message")
    jp = os.path.join(state, "agents", id_un(), "jobs.json")
    doc = json.load(open(jp, encoding="utf-8"))
    doc["jobs"][-1]["source"] = {"kind": "message", "message_id": "M-1"}
    # A second, uncleared blocker whose last check is stale: a plain list would check it through gh.
    doc["jobs"][0]["blockers"] = ["pr:example/none#6"]
    with open(os.path.join(state, "agents", id_un(), "jobs-blockers.json"), "w", encoding="utf-8") as fh:
        json.dump({"pr:example/none#5": {"state": "cleared", "detail": "merged", "checked_at": time.time()},
                   "pr:example/none#6": {"state": "waiting", "detail": "open", "checked_at": 1.0}}, fh)
    with open(jp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    # The relay is a local listener that records who connects: the state stream (queue.py waits, which a plain list
    # asks for a queued job from a message) is the other way out of the hook, and it fails quietly by design.
    relay, relay_hits, relay_thread = listener()
    relays.append((relay, relay_thread))
    # An empty HOME: the relay token is read from the account's secrets.env before the environment, and the real one
    # must not be sent to a test's socket.
    bare_home = os.path.join(tmp, "bare-home")
    os.makedirs(bare_home)
    # queue.py reads the hosts registry before it calls the relay; a stripped copy has none, so the case would
    # prove nothing there (ADR-045 §5 rule 3).
    hosts = write_json(os.path.join(tmp, "hosts-registry.json"), HOSTS_REGISTRY)
    # The relay control is pinned here too: with the committed control_carrier on "interweave", queue.py waits asks the
    # state op, never the relay, so the listener sees nothing when this file runs directly (tests/run.py's run_environment pins it
    # for the suite and the stripped run, not for a plain `python3 tests/test_session_start.py`).
    wired = {**stubbed, "HOME": bare_home, "AGENT_FABRIC_HOSTS_REGISTRY": hosts, "CLAUDE_BRIDGE_URL": f"http://127.0.0.1:{relay.getsockname()[1]}",
             "CLAUDE_BRIDGE_AUTH_TOKEN": "t", "FABRIC_CONTROL_CARRIER": "relay"}
    cache_path = os.path.join(state, "agents", id_un(), "jobs-blockers.json")
    before = open(cache_path, encoding="utf-8").read()
    started = time.monotonic()
    ctx = context_of(run_hook({"cwd": here}, wired))
    assert "blocker cleared: j2 (pr:example/none#5)" in ctx, ctx
    assert not os.path.exists(called), open(called, encoding="utf-8").read()
    assert not relay_hits, relay_hits
    assert open(cache_path, encoding="utf-8").read() == before and time.monotonic() - started < 8
    # The positive control for the two assertions above: a plain list from the same environment does reach the relay.
    jobs("list", env=wired)
    assert relay_hits, "a plain `fabric-jobs list` did not ask the state stream, so the no-network case proves nothing"
    stop_listener(*relays.pop())
    # cleared_jobs runs no subprocess unless a blocked job has a blocker.
    spec = importlib.util.spec_from_file_location("session_start_hook_cleared",
                                                  os.path.join(ROOT, "runtime", "claude-code", "hooks", "session-start.py"))
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    ran: list = []
    hook.subprocess = types.SimpleNamespace(run=lambda argv, **kw: ran.append(argv) or subprocess.CompletedProcess(argv, 1, "", ""),
                                            DEVNULL=subprocess.DEVNULL)
    for doc_ in ({}, {"jobs": []}, {"jobs": [{"id": "j1", "state": "queued", "blockers": ["pr:o/r#1"]}]},
                 {"jobs": [{"id": "j1", "state": "blocked"}]}, {"jobs": [{"id": "j1", "state": "blocked", "blockers": []}]}):
        assert hook.cleared_jobs(doc_) == [] and not ran, (doc_, ran)
    # A paused job (the agent's own choice, ADR-037 rule 2) is counted apart from a blocked one, and alone it still
    # makes a line: a list of only paused jobs is not an empty list.
    line = hook.jobs_line({"jobs": [{"id": "j1", "state": "paused"}, {"id": "j2", "state": "blocked"},
                                    {"id": "j3", "state": "queued"}]}, None)
    assert line and "1 queued, 1 paused, 1 blocked" in line[0], line
    assert hook.jobs_line({"jobs": [{"id": "j1", "state": "paused"}]}, None), "a paused job alone is still said"
    # A job handed over stays the giver's until the taker answers, so alone it still makes a line, and is counted.
    line = hook.jobs_line({"jobs": [{"id": "j1", "state": "handing-over"}]}, None)
    assert line and "1 handing-over" in line[0], line
    assert hook.cleared_jobs({"jobs": [{"id": "j1", "state": "blocked", "blockers": ["pr:o/r#1"]}]}) == [] and len(ran) == 1 \
        and ran[0][-3:] == ["list", "--json", "--stored"], ran   # the control: a blocker makes the one stored read
    # The cleared part is bounded: three jobs are named, the rest counted.
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    line = hook.jobs_line({"jobs": [{"id": "j1", "state": "active", "title": "t"}]}, None,
                          [f"j{n} (pr:o/r#{n})" for n in range(2, 7)])[0]
    assert "blocker cleared: j2 (pr:o/r#2), j3 (pr:o/r#3), j4 (pr:o/r#4), +2 more" in line and "j5" not in line, line
    # A list the hook cannot read never costs the session its start.
    with open(os.path.join(state, "agents", id_un(), "jobs.json"), "w", encoding="utf-8") as fh:
        fh.write("{ not json")
    proc = run_hook({"cwd": here}, env)
    ctx = context_of(proc)
    assert proc.returncode == 0 and "agent=" in ctx and "jobs —" not in ctx, proc.stdout + proc.stderr


def test_hook_says_the_fleet_hold(tmp: str) -> None:
    """A fleet hold (ADR-037 rule 13) is said on the jobs line with its
    reason, decision and setter, also when the list is empty or cannot be
    read; an unreadable hold.json is said as a hold; no hold, no word of one."""
    state = os.path.join(tmp, "state"); agent_dir = os.path.join(state, "agents", id_un()); os.makedirs(agent_dir)
    env = {**os.environ, "AGENT_FABRIC_ROOT": ROOT, "AGENT_FABRIC_STATE_DIR": state}
    here = os.path.join(tmp, "here"); git_repo(here, "https://example.invalid/here.git")
    hold_path = os.path.join(agent_dir, "hold.json")
    decision = "01a18b15-0000-7000-8000-000000000000"
    def hold(**fields) -> None:
        with open(hold_path, "w", encoding="utf-8") as fh:
            json.dump({"agent": id_un(), "reason": "dual-run window", "decision": decision,
                       "set_by": "develop-qzapp/user", "set_at": "2026-10-30T10:00:00Z", **fields}, fh)
    # The control: no hold, an empty list, nothing said.
    assert "jobs —" not in (ctx := context_of(run_hook({"cwd": here}, env))) and "FLEET HOLD" not in ctx, ctx
    hold()
    ctx = context_of(run_hook({"cwd": here}, env))
    assert "jobs — none open. FLEET HOLD: dual-run window (decision " + decision in ctx \
        and "set by develop-qzapp/user" in ctx and "Take no new job" in ctx, ctx
    jobs = lambda *a: subprocess.run([os.path.join(ROOT, "bin", "fabric-jobs"), *a], cwd=here, env=env,  # noqa: E731
                                     capture_output=True, text=True, check=False)
    jobs("add", "queued while held")
    ctx = context_of(run_hook({"cwd": here}, env))
    assert "jobs — none active; 1 queued. FLEET HOLD: dual-run window" in ctx and "`fabric-jobs switch` starts" not in ctx, ctx
    # A job started before the hold: the line names it and the hold together.
    os.unlink(hold_path); assert jobs("start", "j1").returncode == 0; hold()
    ctx = context_of(run_hook({"cwd": here}, env))
    assert "jobs — active j1: queued while held; nothing waiting (`fabric-jobs list`). FLEET HOLD: dual-run window" in ctx, ctx
    # A job list the hook cannot read, or cannot render, does not hide the hold, and is never said to be empty.
    for body in ("{ not json", json.dumps({"jobs": [{"id": "j1", "state": "active", "title": 5}]})):
        with open(os.path.join(agent_dir, "jobs.json"), "w", encoding="utf-8") as fh:
            fh.write(body)
        ctx = context_of(run_hook({"cwd": here}, env))
        assert "jobs — the list could not be read" in ctx and "FLEET HOLD: dual-run window" in ctx and "none open" not in ctx, (body, ctx)
    os.unlink(os.path.join(agent_dir, "jobs.json"))
    # A hold.json that is not a hold is a hold: somebody wrote it to stop job starts.
    with open(hold_path, "w", encoding="utf-8") as fh:
        fh.write("{ not json")
    ctx = context_of(run_hook({"cwd": here}, env))
    assert "FLEET HOLD: hold unreadable: identity: " in ctx, ctx
    with open(hold_path, "w", encoding="utf-8") as fh:
        fh.write("[" * 200000)     # json.load raises RecursionError, not ValueError (review of #429, F1)
    ctx = context_of(run_hook({"cwd": here}, env))
    assert "FLEET HOLD: hold unreadable: " in ctx and "RecursionError" in ctx, ctx
    os.unlink(hold_path)
    assert "FLEET HOLD" not in context_of(run_hook({"cwd": here}, env))


def clone_config() -> str:
    return subprocess.run(["git", "-C", ROOT, "config", "--local", "--list"], capture_output=True, text=True,
                          check=True, timeout=30, env=git_env()).stdout


def test_hook_says_missing_tools(tmp: str) -> None:
    """The control agent's tools report (fabric-tools --all --json) is read,
    never re-run: a required tool missing for this project is named, an
    optional one, another project's, an ok one and no report are silent, and
    a report older than two days says its age."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("session_start_hook",
                                                  os.path.join(ROOT, "runtime", "claude-code", "hooks", "session-start.py"))
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    state = os.path.join(tmp, "state"); os.makedirs(state)
    assert hook.tools_line("gzapp", state) == [], "no report: nothing said"
    rows = [{"project": "gzapp", "name": "pnpm", "status": "missing", "version": "11.6.0", "where": "account", "optional": False},
            {"project": "gzapp", "name": "doppler", "status": "missing", "version": "", "where": "account", "optional": True},
            {"project": "gzapp", "name": "git", "status": "ok", "version": "", "where": "host", "optional": False},
            {"project": "interweave", "name": "cargo", "status": "missing", "version": "", "where": "account", "optional": False}]
    path = os.path.join(state, "tools.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"projects": ["gzapp", "interweave"], "tools": rows, "ok": False}, fh)
    line = hook.tools_line("gzapp", state)
    assert len(line) == 1 and "pnpm (missing, needs 11.6.0, account)" in line[0], line
    assert "doppler" not in line[0] and "git" not in line[0] and "cargo" not in line[0], line
    assert "days old" not in line[0], line
    assert "`fabric-tools --install <name>`" in line[0] and "never installed by a session" not in line[0], line
    old = os.stat(path).st_mtime - 3 * 86400
    os.utime(path, (old, old))
    assert "the report is 3 days old" in hook.tools_line("gzapp", state)[0]
    assert hook.tools_line(None, state) == [] and hook.tools_line("dcs", state) == []
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("not json")
    assert hook.tools_line("gzapp", state) == [], "an unreadable report: nothing said"


def test_hook_names_the_client_of_the_project(tmp: str) -> None:
    """The client line follows the project's registry `client`; a project
    with none says nothing, and a declaration error is a line, not a raise."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("session_start_hook",
                                                  os.path.join(ROOT, "runtime", "claude-code", "hooks", "session-start.py"))
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    # The hook's FABRIC_ROOT is AGENT_FABRIC_ROOT when set, which a launched
    # session points at another checkout: this tree's resolver is the one tested.
    hook.FABRIC_ROOT = ROOT
    registry = {"projects": {"app": {"client": "acme"}, "loose": {}, "stray": {"client": "ghost"}}}
    clients = {"clients": {"acme": {"title": "Acme", "engagement": None, "secrets_store": None, "channel": "acme:chan"}}}
    assert hook.client_line("app", registry, clients) == [
        "agent-fabric: client acme (Acme) \u2014 channel acme:chan, secrets store none, engagement none yet (ADR-045 stage 5); "
        "a client is the project's, never the GitHub organization's (ADR-045 \u00a75 rule 5)"]
    clients["clients"]["acme"].update(engagement="acme/rules", secrets_store="acme/secrets")
    line = hook.client_line("app", registry, clients)[0]
    assert "secrets store acme/secrets, engagement acme/rules;" in line, line
    assert hook.client_line(None, registry, clients) == [] and hook.client_line("loose", registry, clients) == []
    clients["clients"]["bare"] = {"settings_repo": "o/s"}
    registry["projects"]["thin"] = {"client": "bare"}
    line = hook.client_line("thin", registry, clients)[0]
    assert "client bare (untitled) \u2014 channel none, secrets store none" in line and "None" not in line, line
    bad = hook.client_line("stray", registry, clients)
    assert len(bad) == 1 and bad[0].startswith("agent-fabric: client unresolved \u2014 ") and "ghost" in bad[0], bad


def test_the_jobs_line_says_the_branch_size(tmp: str) -> None:
    """The branch's count against advice and refuse, from branch_size's own thresholds and no GitHub call: three forms
    by count, and nothing on the default branch."""
    state = os.path.join(tmp, "state")
    spec = importlib.util.spec_from_file_location("session_start_hook_branch", os.path.join(ROOT, "runtime", "claude-code", "hooks", "session-start.py"))
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    g = lambda cwd, *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],  # noqa: E731
                                      cwd=cwd, check=True, capture_output=True, text=True, env=git_env())
    wc = os.path.join(tmp, "wc"); os.makedirs(wc)
    g(wc, "init", "-q", "-b", "main"); g(wc, "commit", "-q", "--allow-empty", "-m", "base")
    g(wc, "update-ref", "refs/remotes/origin/main", "HEAD"); g(wc, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    g(wc, "remote", "add", "origin", "https://github.com/o/r.git")
    cache = os.path.join(state, "agents", id_un(), "arming-cache", "o", "r.json")
    os.makedirs(os.path.dirname(cache))
    with open(cache, "w", encoding="utf-8") as fh:
        json.dump({"repository": "o/r", "read_at": "2026-11-24T00:00:00+00:00", "advice_over": 2, "refuse_over": 3}, fh)
    old = {k: os.environ.get(k) for k in ("AGENT_FABRIC_STATE_DIR", "AGENT_FABRIC_OPERATOR")}
    os.environ["AGENT_FABRIC_STATE_DIR"] = state
    # An operator tree of its own, holding no arming.json: the fleet rung is then what answers once the copy is gone,
    # wherever this runs; with none named, the login's home is looked in, and a CI runner has no clone there (j1489).
    operator = os.path.join(tmp, "operator")
    os.makedirs(operator)
    os.environ["AGENT_FABRIC_OPERATOR"] = operator
    try:
        assert hook.branch_clause(wc) == "", "the default branch has no clause"
        g(wc, "checkout", "-q", "-b", "feature")
        g(wc, "commit", "-q", "--allow-empty", "-m", "w1", "-m", "Kind: work")
        one = hook.branch_clause(wc)
        assert one.startswith("branch 1 work commits (advice 2, refuse 3, o/r's policy as read 2026-11-24T00:00:00+00:00)"), one
        assert "STOP ADDING WORK" not in one and "Owner-Word" not in one, one
        g(wc, "commit", "-q", "--allow-empty", "-m", "w2", "-m", "Kind: work")
        two = hook.branch_clause(wc)
        assert "branch 2 work commits" in two and "STOP ADDING WORK" in two and "it arms up to 3" in two and "only review fixes and delivered supplies" in two and "Owner-Word" not in two, two
        g(wc, "commit", "-q", "--allow-empty", "-m", "f", "-m", "Answers: F1")      # a fix is not counted
        assert "branch 2 work commits" in hook.branch_clause(wc)
        g(wc, "commit", "-q", "--allow-empty", "-m", "w3", "-m", "Kind: work")
        at = hook.branch_clause(wc)      # exactly at refuse_over: still no word needed, it is the next commit that does
        assert "branch 3 work commits" in at and "Owner-Word" not in at and "STOP ADDING WORK" in at, at
        g(wc, "commit", "-q", "--allow-empty", "-m", "w4", "-m", "Kind: work")
        four = hook.branch_clause(wc)
        assert "branch 4 work commits" in four and "past 3: each new work commit needs Owner-Word:" in four \
            and "STOP ADDING WORK" in four and "each commit past it carrying Owner-Word" in four \
            and "arms up to" not in four, four
        os.unlink(cache)
        fleet = hook.branch_clause(wc)
        assert "no copy of o/r's own read yet" in fleet and "fleet" in fleet, fleet
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def main() -> int:
    cases = [test_the_jobs_line_says_the_branch_size,
             test_hook_loads_agents_md_when_there_is_no_claude_md,
             test_hook_loads_agents_md_beside_a_claude_md_that_does_not_import_it,
             test_hook_does_not_load_agents_md_twice_through_an_import,
             test_hook_agents_md_import_from_dot_claude_resolves_against_that_directory,
             test_hook_says_when_agents_md_is_over_the_limit,
             test_hook_says_when_agents_md_is_unreadable,
             test_hook_never_follows_an_agents_md_link_out_of_the_tree,
             test_hook_does_not_load_agents_md_when_claude_md_is_the_same_file,
             test_hook_never_follows_a_remit_link_out_of_the_tree,
             test_hook_follows_links_that_stay_inside_the_tree,
             test_tree_file_problem_refuses_an_in_tree_fifo,
             test_hook_refuses_an_in_tree_fifo_behind_a_link,
             test_hook_refuses_an_in_tree_untracked_link_target,
             test_hook_refuses_a_link_when_git_cannot_say,
             test_hook_refuses_an_untracked_link_target_whose_name_is_a_glob,
             test_a_working_copy_behind_a_link_is_no_followed_link,
             test_hook_still_loads_an_untracked_agents_md_named_directly,
             test_hook_survives_a_fifo_as_claude_md,
             test_hook_survives_a_nul_in_an_import_token,
             test_hook_never_follows_a_remit_directory_link_out_of_the_tree,
             test_hook_strips_front_matter_from_a_crlf_remit,
             test_hook_names_the_client_of_the_project, test_hook_records_context_not_identity,
             test_a_subagent_start_gives_agents_md_and_nothing_else,
             test_a_subagent_start_gives_the_review_class_nothing,
             test_no_agents_md_outside_a_repository,
             test_a_git_failure_is_said_not_taken_for_no_repository,
             test_a_subagent_start_is_silent_when_claude_md_imports_agents_md,
             test_a_session_start_that_cannot_resolve_still_gives_agents_md,
             test_a_failing_agents_md_layer_on_the_error_path_is_said,
             test_a_subagent_start_never_rebinds_the_login,
             test_hook_gives_the_project_layer_from_the_working_copy,
             test_hook_says_when_the_binding_drifted_from_the_launch,
             test_hook_from_the_parent_directory_has_no_project,
             test_hook_says_when_the_working_copy_trails_its_origin,
             test_hook_reports_a_bad_marker_and_still_starts,
             test_hook_never_blocks, test_hook_exports_the_control_plane_into_the_session_shell,
             test_hook_seals_the_session_shell,
             test_hook_starts_without_the_seal_file,
             test_hook_says_when_the_session_has_no_inbox_watch,
             test_receive_skill_names_no_exit_5_for_the_watch,
             test_inbox_watch_reads_both_spellings,
             test_hook_says_when_the_branch_sweep_is_due,
             test_hook_says_the_job_list,
             test_hook_says_the_fleet_hold,
             test_hook_says_missing_tools,
             test_bootstrap_restarts_the_control_agent_unless_its_caller_is_the_control_agent,
             test_bootstrap_writes_only_the_workspace_and_home_files]
    # The clone running the suite is not a fixture: whatever the cases do,
    # its own git config is what it was (core.hooksPath appeared in a
    # scratch clone outside projects/ after a run, review of #89).
    own_config = clone_config()
    failures = 0
    for case in cases:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                case(tmp)
                print(f"  ok   {case.__name__}")
            except AssertionError as exc:
                failures += 1
                print(f"  FAIL {case.__name__}: {exc}")
    if clone_config() != own_config:
        failures += 1
        print(f"  FAIL the running clone's git config changed:\n{own_config}\n->\n{clone_config()}")
    print(f"\n{len(cases) - failures}/{len(cases)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
