"""j244 (j1366): agentd held 300-430 MB after a day because every request executed runtime/identity.py (and the files it
loads by path) afresh, and the process kept each copy's classes. The bound pinned here: asking for the same file again
returns the module already loaded, a rewritten file is read, and a request-sized run of whoami() leaves no new module copies."""
from __future__ import annotations

import gc
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from gzcoord import gzmsg, paths  # noqa: E402


def _classes_named(name: str) -> int:
    return sum(1 for o in gc.get_objects() if isinstance(o, type) and o.__name__ == name)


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


if __name__ == "__main__":
    unittest.main()
