"""j244 (j1366): agentd held 300-430 MB after a day because every request executed runtime/identity.py (and the files it
loads by path) afresh, and the process kept each copy's classes. The bound pinned here: asking for the same file again
returns the module already loaded, a rewritten file is read, and a request-sized run of whoami() leaves no new module copies."""
from __future__ import annotations

import gc
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from control import opsutil  # noqa: E402
from gzcoord import gzmsg, paths  # noqa: E402


def _classes_named(name: str) -> int:
    return sum(1 for o in gc.get_objects() if isinstance(o, type) and o.__name__ == name)


def _child(code: str, *args: str) -> str:
    """`code` run by an interpreter of its own, with bytecode writing on and nothing of this process's environment."""
    return subprocess.run([sys.executable, "-c", code, *args], capture_output=True, text=True, check=True,
                          env={"PATH": os.environ.get("PATH", "")}).stdout.strip()


class LoadByPath(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.file = os.path.join(self.dir.name, "m.py")
        self._write("VALUE = 1\n")

    def _write(self, text: str, mtime_ns: int | None = None) -> None:
        with open(self.file, "w") as fh:
            fh.write(text)
        if mtime_ns is not None:
            os.utime(self.file, ns=(mtime_ns, mtime_ns))

    def test_same_file_same_module(self):
        a = paths.load_by_path("j244_probe", self.file)
        self.assertIs(a, paths.load_by_path("j244_probe", self.file))

    def test_a_rewritten_file_is_read_again(self):
        a = paths.load_by_path("j244_probe", self.file)
        self._write("VALUE = 2\n", mtime_ns=os.stat(self.file).st_mtime_ns + 10**9)
        b = paths.load_by_path("j244_probe", self.file)
        self.assertEqual((a.VALUE, b.VALUE), (1, 2))

    def test_a_replacement_with_the_same_size_and_mtime_is_read(self):
        # with bytecode written (the default): importlib alone would run the old .pyc
        a = paths.load_by_path("j244_probe", self.file)
        st = os.stat(self.file)
        other = self.file + ".new"
        with open(other, "w") as fh:
            fh.write("VALUE = 2\n")   # the size of "VALUE = 1\n"
        os.utime(other, ns=(st.st_atime_ns, st.st_mtime_ns))
        os.replace(other, self.file)
        self.assertEqual((a.VALUE, paths.load_by_path("j244_probe", self.file).VALUE), (1, 2))

    @unittest.skipIf(os.geteuid() == 0, "root reads a file whatever its mode")
    def test_a_file_made_unreadable_raises_not_the_cached_module(self):
        paths.load_by_path("j244_probe", self.file)
        os.chmod(self.file, 0)
        self.addCleanup(os.chmod, self.file, 0o644)
        with self.assertRaises(PermissionError):
            paths.load_by_path("j244_probe", self.file)

    def test_the_first_load_in_a_process_keeps_the_bytecode_cache_and_a_reload_does_not(self):
        a = paths.load_by_path("j244_probe", self.file)
        self.assertNotIsInstance(a.__loader__, paths._FromSource)
        self._write("VALUE = 22\n", mtime_ns=os.stat(self.file).st_mtime_ns + 10**9)
        b = paths.load_by_path("j244_probe", self.file)
        self.assertIsInstance(b.__loader__, paths._FromSource)

    def test_a_reload_leaves_no_stale_bytecode_for_the_next_process(self):
        # agentd reloads a file replaced with the same size and mtime; a process that starts afterwards must not run the
        # old code from the __pycache__ entry the first load wrote (#852 F3). Children write bytecode whatever this
        # process's flags are: under -B nothing here would.
        reload_in_a_process = (
            "import importlib.util, os, sys; sys.path.insert(0, sys.argv[1]); from gzcoord import paths\n"
            "f = sys.argv[2]; paths.load_by_path('j244_probe', f)\n"
            "assert os.path.exists(importlib.util.cache_from_source(f)), 'the first load writes bytecode'\n"
            "st = os.stat(f); open(f + '.new', 'w').write('VALUE = 2\\n'); os.utime(f + '.new', ns=(st.st_atime_ns, st.st_mtime_ns))\n"
            "os.replace(f + '.new', f)\n"
            "print(paths.load_by_path('j244_probe', f).VALUE)\n")
        self.assertEqual(_child(reload_in_a_process, os.path.join(HERE, "tools", "fabric"), self.file), "2")
        next_process = "import sys; sys.path.insert(0, sys.argv[1]); from gzcoord import paths; print(paths.load_by_path('j244_probe', sys.argv[2]).VALUE)"
        self.assertEqual(_child(next_process, os.path.join(HERE, "tools", "fabric"), self.file), "2")

    def test_a_missing_file_raises_not_a_stale_module(self):
        paths.load_by_path("j244_probe", self.file)
        os.unlink(self.file)
        with self.assertRaises(OSError):
            paths.load_by_path("j244_probe", self.file)


class WhoamiDoesNotAccumulate(unittest.TestCase):
    def test_no_new_identity_classes_per_call(self):
        gzmsg.whoami()   # the first call loads the module once
        gc.collect()
        before = _classes_named("AgentIdentity")
        for _ in range(20):
            gzmsg.whoami()
        gc.collect()
        self.assertEqual(_classes_named("AgentIdentity"), before)

    def test_no_new_identity_classes_through_opsutil(self):
        opsutil.state_dir()   # state_dir and binding_session are what agentd's deaf section asks on every status
        try:
            opsutil.binding_session()
        except ValueError:
            pass
        gc.collect()
        before = _classes_named("AgentIdentity")
        for _ in range(20):
            opsutil.state_dir()
            try:
                opsutil.binding_session()
            except ValueError:
                pass
        gc.collect()
        self.assertEqual(_classes_named("AgentIdentity"), before)


class StatusDoesNotAccumulate(unittest.TestCase):
    """j254: after #852 the status op still executed runtime/identity.py once per running session pid per request (routing.local_override_path; none with no session),
    ~200 KB each. Pinned on the op itself, in a child that owns AGENT_FABRIC_ROOT, so the code under test is this tree's."""

    def _counts(self, body: str) -> list[str]:
        code = (
            "import gc, sys; sys.path.insert(0, sys.argv[1] + '/tools/fabric')\n"
            "n = lambda: sum(1 for o in gc.get_objects() if isinstance(o, type) and o.__name__ == 'AgentIdentity')\n" + body)
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "USER", "LOGNAME", "XDG_STATE_HOME", "AGENT_FABRIC_STATE_DIR")}
        env["AGENT_FABRIC_ROOT"] = HERE
        return subprocess.run([sys.executable, "-c", code, HERE], capture_output=True, text=True, check=True, env=env, timeout=300).stdout.split()

    def test_the_override_path_and_the_other_identity_loaders_share_one_module(self):
        # Needs no running harness (the status op reaches routing only when it finds sessions, which CI has none of), and
        # pins that the loaders agree on one name: a second name executes the same file again and keeps its fork hook.
        out = self._counts(
            "import routing\n"
            "from control import opsutil\n"
            "opsutil.state_dir(); routing.local_override_path('a'); gc.collect(); before = n()\n"
            "for _ in range(20): routing.local_override_path('a'); opsutil.state_dir()\n"
            "gc.collect(); print(before, n())\n")
        self.assertEqual(out[0], out[1])
        self.assertEqual(out[0], "1")

    def test_no_new_identity_classes_per_status_request(self):
        # The status op resolves routing once per running session (ops._session -> launched.section), and a host with no
        # session never reaches the call that leaked: a session is injected, and that the call was reached is asserted.
        out = self._counts(
            "import os, routing\n"
            "calls = [0]; real = routing.local_override_path\n"
            "def counted(*a, **k):\n"
            "    calls[0] += 1\n"
            "    return real(*a, **k)\n"
            "routing.local_override_path = counted\n"
            "from control import agentd\n"
            "ctx = {'me': {'address': 'h/a'}, 'started': '2026-01-01T00:00:00.000Z', 'usage_cached': lambda: {},\n"
            "       'accounts_cached': lambda: {}, 'disk_cached': lambda: {}, 'drift_cached': lambda: {},\n"
            "       'who': {'role': 'python-dev', 'agent': 'python-dev-03'},\n"
            "       'session_opts': {'pids': [os.getpid()], 'env_of': lambda pid: b'AGENT_FABRIC_LAUNCH_PROVIDER=anthropic\\0'}}\n"
            "agentd.answer({'id': 's', 'op': 'status'}, ctx); gc.collect(); before = n()\n"
            "for _ in range(3): agentd.answer({'id': 's', 'op': 'status'}, ctx)\n"
            "gc.collect(); print(before, n(), calls[0])\n")
        self.assertGreaterEqual(int(out[2]), 4, "the status op never asked routing for the override path: the test would pass on the leak")
        self.assertEqual(out[0], out[1])


class IdentityWorkingcopyCache(unittest.TestCase):
    """runtime/identity.py's own cache of tools/fabric/workingcopy.py, under a root of its own."""

    def setUp(self):
        self.root = tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        tools = os.path.join(self.root.name, "tools", "fabric")
        os.makedirs(tools)
        self.file = os.path.join(tools, "workingcopy.py")
        self._write("V = 1\n")
        saved = os.environ.get("AGENT_FABRIC_ROOT")
        os.environ["AGENT_FABRIC_ROOT"] = self.root.name
        self.addCleanup(lambda: os.environ.pop("AGENT_FABRIC_ROOT") if saved is None else os.environ.__setitem__("AGENT_FABRIC_ROOT", saved))
        # a copy of identity.py of this test's own (its FABRIC_ROOT is read when it loads): a name per test, or the cache returns the first test's
        self.identity = paths.load_by_path("j244_identity_" + os.path.basename(self.root.name), os.path.join(HERE, "runtime", "identity.py"))

    def _write(self, text: str) -> None:
        with open(self.file, "w") as fh:
            fh.write(text)

    def test_one_load_until_the_file_changes(self):
        a = self.identity._workingcopy()
        self.assertIs(a, self.identity._workingcopy())
        self.assertEqual(a.V, 1)
        self._write("V = 22\n")   # another size: the version moves
        b = self.identity._workingcopy()
        self.assertIsNot(a, b)
        self.assertEqual(b.V, 22)

    def test_the_first_load_keeps_the_bytecode_cache_and_a_reload_does_not(self):
        # The first load of a process trusts a .pyc, as any import does (a replacement no reload saw, with the same size
        # and mtime, runs the old code: the accepted cost of the compile, tens of ms in every short-lived tool).
        first = self.identity._workingcopy()
        self.assertNotIn("get_code", vars(first.__loader__))
        self._write("V = 22\n")
        reloaded = self.identity._workingcopy()
        self.assertIn("get_code", vars(reloaded.__loader__))

    def test_a_reload_leaves_no_stale_bytecode_of_workingcopy_for_the_next_process(self):
        # as LoadByPath's, for identity's own loader: a restarted agentd must not take the old workingcopy.py from its .pyc
        ident = os.path.join(HERE, "runtime", "identity.py")
        prelude = ("import importlib.util, os, sys; sys.path.insert(0, sys.argv[1]); from gzcoord import paths\n"
                   "m = paths.load_by_path('j244_identity_child', sys.argv[2]); f = sys.argv[3]\n")
        reload_in_a_process = prelude + (
            "m._workingcopy(); assert os.path.exists(importlib.util.cache_from_source(f)), 'the first load writes bytecode'\n"
            "st = os.stat(f); open(f + '.new', 'w').write('V = 3\\n'); os.utime(f + '.new', ns=(st.st_atime_ns, st.st_mtime_ns))\n"
            "os.replace(f + '.new', f)\n"
            "print(m._workingcopy().V)\n")
        next_process = prelude + "print(m._workingcopy().V)\n"
        env_root = self.root.name   # identity.FABRIC_ROOT is read from AGENT_FABRIC_ROOT, set by setUp for this process
        tools = os.path.join(HERE, "tools", "fabric")
        run = lambda code: subprocess.run([sys.executable, "-c", code, tools, ident, self.file], capture_output=True, text=True, check=True,  # noqa: E731
                                          env={"PATH": os.environ.get("PATH", ""), "AGENT_FABRIC_ROOT": env_root}).stdout.strip()
        self.assertEqual(run(reload_in_a_process), "3")
        self.assertEqual(run(next_process), "3")

    def test_a_replacement_with_the_same_size_and_mtime_is_read(self):
        a = self.identity._workingcopy()
        st = os.stat(self.file)
        other = self.file + ".new"
        with open(other, "w") as fh:
            fh.write("V = 3\n")   # the size of "V = 1\n"
        os.utime(other, ns=(st.st_atime_ns, st.st_mtime_ns))
        os.replace(other, self.file)   # cp -p, rsync -a: same size and mtime, another inode
        self.assertEqual(self.identity._workingcopy().V, 3)
        self.assertIsNot(a, self.identity._workingcopy())

    @unittest.skipIf(os.geteuid() == 0, "root reads a file whatever its mode")
    def test_a_file_made_unreadable_raises_not_the_cached_module(self):
        self.identity._workingcopy()
        os.chmod(self.file, 0)
        self.addCleanup(os.chmod, self.file, 0o644)
        with self.assertRaises(PermissionError):
            self.identity._workingcopy()


if __name__ == "__main__":
    unittest.main()
