#!/usr/bin/env python3
"""tools/fabric/provisioning/install_ots.py, run as the real command with a
minimal environment, offline: the client is a fixture wheel built here. The
real wheels need the network; they are exercised by a root run on a host,
not by this test.
What is proved: a venv holding an `ots` that prints the pinned version is made
under the prefix; a second run touches nothing; a different version in the
venv is rebuilt, as is one without this REQUIREMENTS' marker (another
installer's at the same prefix); a wheel whose hash is not the pinned one is refused and no
`ots` results; a dependency no requirement line names fails the run (pip
check) and leaves no `ots`; a missing interpreter and a bad argument are said in one line
and write nothing; the real pin names exactly one hash per pure wheel and two
for the compiled one."""
from __future__ import annotations

import base64
import hashlib
import functools
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric", "provisioning"))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import install_ots  # noqa: E402
import python_pin  # noqa: E402
from signing import proof  # noqa: E402

SCRIPT = os.path.join(HERE, "tools", "fabric", "provisioning", "install_ots.py")


def make_wheel(directory: str, version: str, requires: str | None = None) -> str:
    """A wheel of one module whose console script `ots` prints v<version>, needing `requires` when given; returns its sha256."""
    name = f"opentimestamps_client-{version}-py3-none-any.whl"
    dist = f"opentimestamps_client-{version}.dist-info"
    files = {
        "otsfixture.py": f"def main():\n    print('v{version}')\n",
        f"{dist}/METADATA": f"Metadata-Version: 2.1\nName: opentimestamps-client\nVersion: {version}\n"
                            + (f"Requires-Dist: {requires}\n" if requires else ""),
        f"{dist}/WHEEL": "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        f"{dist}/entry_points.txt": "[console_scripts]\nots = otsfixture:main\n",
    }
    record = "".join(f"{n},sha256={base64.urlsafe_b64encode(hashlib.sha256(c.encode()).digest()).rstrip(b'=').decode()},{len(c)}\n"
                     for n, c in files.items()) + f"{dist}/RECORD,,\n"
    with zipfile.ZipFile(os.path.join(directory, name), "w") as z:
        for n, c in files.items():
            z.writestr(n, c)
        z.writestr(f"{dist}/RECORD", record)
    with open(os.path.join(directory, name), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


@functools.cache
def venv_with_pip_problem() -> str | None:
    """Why this interpreter cannot make a venv that has pip (None: it can). A distribution's python without
    ensurepip (Debian's, with python3-venv absent) cannot; the installer then has nothing to be tested on."""
    with tempfile.TemporaryDirectory(prefix="iots-probe-") as t:
        probe = os.path.join(t, "venv")
        for argv in ([sys.executable, "-m", "venv", probe], [os.path.join(probe, "bin", "python3"), "-m", "pip", "--version"]):
            p = subprocess.run(argv, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL,
                               env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": os.devnull})
            if p.returncode != 0:
                return (p.stderr.strip().splitlines() or [f"exit {p.returncode}"])[-1]
    return None


def needs_venv_with_pip(test):
    """Skip, naming why, a test that builds a venv when this interpreter cannot make one with pip, and never
    on the fleet's pinned build: there a failure is the installer's or the pin's, not the image's."""
    @functools.wraps(test)
    def wrapper(self):
        why = venv_with_pip_problem()
        if why is not None:
            if platform.python_version() == python_pin.pin()["python"]:
                self.fail(f"the pinned Python {platform.python_version()} cannot make a venv with pip: {why}")
            self.skipTest(f"{sys.executable} cannot make a venv with pip ({why})")
        return test(self)
    return wrapper


class InstallOts(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(prefix="iots-")
        self.addCleanup(shutil.rmtree, self.t, True)
        self.wheels = os.path.join(self.t, "wheels")
        os.makedirs(self.wheels)
        self.prefix = os.path.join(self.t, "venv")
        self.digest = make_wheel(self.wheels, install_ots.VERSION)
        self.write_reqs(self.digest)

    def write_reqs(self, digest: str) -> None:
        self.reqs = os.path.join(self.t, "requirements.txt")
        with open(self.reqs, "w", encoding="utf-8") as f:
            f.write(f"opentimestamps-client=={install_ots.VERSION} --hash=sha256:{digest}\n")

    def run_cmd(self, *argv, python=None, **extra):
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "OTS_PREFIX": self.prefix, "OTS_PYTHON": python or sys.executable,
               "OTS_FIND_LINKS": self.wheels, "OTS_REQUIREMENTS": self.reqs, "PYTHONDONTWRITEBYTECODE": "1", **extra}
        return subprocess.run([sys.executable, SCRIPT, *argv], capture_output=True, text=True, env=env, timeout=300, stdin=subprocess.DEVNULL)

    def ots(self) -> str:
        return subprocess.run([os.path.join(self.prefix, "bin", "ots")], capture_output=True, text=True, timeout=30).stdout.strip()

    @needs_venv_with_pip
    def test_install_then_idempotent_then_rebuilt(self):
        p = self.run_cmd()
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        self.assertIn("installed to", p.stdout)
        self.assertEqual(self.ots(), f"v{install_ots.VERSION}")
        self.assertFalse(os.path.exists(os.path.join(self.prefix, ".requirements.txt")), "the requirements file is left behind")
        sentinel = os.path.join(self.prefix, "sentinel")
        with open(sentinel, "w") as f:
            f.write("x")
        p = self.run_cmd()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("already in place", p.stdout)
        self.assertTrue(os.path.exists(sentinel), "an installed venv was rebuilt")
        # A client of another version in the venv (a moved pin) is not "in place".
        with open(os.path.join(self.prefix, "bin", "ots"), "w") as f:
            f.write("#!/bin/sh\necho v0.0.1\n")
        p = self.run_cmd()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("installed to", p.stdout)
        self.assertEqual(self.ots(), f"v{install_ots.VERSION}")
        self.assertFalse(os.path.exists(sentinel), "a stale venv was kept")

    @needs_venv_with_pip
    def test_a_venv_this_pin_did_not_build_is_rebuilt(self):
        # Another installer's venv at the same prefix: the right versions, but no hash here ever checked its wheels.
        marker = os.path.join(self.prefix, install_ots.MARKER)
        with open(self.reqs, encoding="utf-8") as f:
            want = hashlib.sha256(f.read().encode()).hexdigest()
        for foreign in (None, "0" * 64 + "\n"):
            with self.subTest(marker=foreign):
                p = self.run_cmd()
                self.assertEqual(p.returncode, 0, p.stderr)
                with open(marker, encoding="utf-8") as f:
                    self.assertEqual(f.read().strip(), want, "the marker names this REQUIREMENTS")
                os.remove(marker)
                if foreign is not None:
                    with open(marker, "w", encoding="utf-8") as f:
                        f.write(foreign)
                sentinel = os.path.join(self.prefix, "sentinel")
                open(sentinel, "w").close()
                p = self.run_cmd()
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn("installed to", p.stdout)
                self.assertFalse(os.path.exists(sentinel), "a venv without this pin's marker was kept")
                self.assertEqual(self.ots(), f"v{install_ots.VERSION}")

    @needs_venv_with_pip
    def test_a_wheel_that_is_not_the_pinned_one_is_refused(self):
        self.write_reqs("0" * 64)
        p = self.run_cmd()
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertTrue(p.stderr.startswith("install_ots: pip install failed"), p.stderr)
        self.assertEqual(len(p.stderr.splitlines()), 1, p.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.prefix, "bin", "ots")), "an unverified client is installed")

    @needs_venv_with_pip
    def test_a_dependency_no_line_names_fails_the_run_and_leaves_no_ots(self):
        # --no-deps installs the client without it and exits 0; only pip check sees the gap.
        os.remove(os.path.join(self.wheels, f"opentimestamps_client-{install_ots.VERSION}-py3-none-any.whl"))
        self.write_reqs(make_wheel(self.wheels, install_ots.VERSION, requires="otsfixture-missing-dep"))
        p = self.run_cmd()
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertTrue(p.stderr.startswith("install_ots: pip check failed ("), p.stderr)
        self.assertIn("otsfixture-missing-dep", p.stderr)
        self.assertEqual(len(p.stderr.splitlines()), 1, p.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.prefix, "bin", "ots")), "a client missing a dependency is left to run")

    @needs_venv_with_pip
    def test_the_venv_is_runnable_by_every_account_whatever_the_umask(self):
        # A root shell under umask 077 builds a venv only root can enter; the installer sets its own.
        for umask in (0o077, 0o027):
            with self.subTest(umask=oct(umask)):
                shutil.rmtree(self.prefix, ignore_errors=True)
                env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "OTS_PREFIX": self.prefix, "OTS_PYTHON": sys.executable,
                       "OTS_FIND_LINKS": self.wheels, "OTS_REQUIREMENTS": self.reqs, "PYTHONDONTWRITEBYTECODE": "1"}
                p = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True, env=env, timeout=300,
                                   stdin=subprocess.DEVNULL, preexec_fn=lambda m=umask: os.umask(m))
                self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
                lacking = []
                for root, dirs, files in os.walk(self.prefix):
                    for n in dirs + files:
                        path = os.path.join(root, n)
                        if os.path.islink(path):
                            continue
                        mode = os.stat(path).st_mode
                        need = 0o005 if os.path.isdir(path) or n == "ots" else 0o004
                        if mode & need != need:
                            lacking.append(f"{oct(mode & 0o777)} {os.path.relpath(path, self.prefix)}")
                self.assertEqual(lacking, [], "files other accounts cannot read or enter")
                self.assertEqual(os.stat(self.prefix).st_mode & 0o005, 0o005)

    def test_a_missing_interpreter_writes_nothing(self):
        p = self.run_cmd(python=os.path.join(self.t, "no-python"))
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("the fleet's pinned Python", p.stderr)
        self.assertFalse(os.path.exists(self.prefix))

    def test_usage(self):
        p = self.run_cmd("now")
        self.assertEqual((p.returncode, p.stdout), (2, ""), p.stderr)
        p = self.run_cmd("--help")
        self.assertEqual(p.returncode, 0)
        self.assertFalse(os.path.exists(self.prefix))

    def test_the_installed_ots_is_where_fabric_sign_looks(self):
        # Two literals in two files; a prefix moved in one alone would leave fabric-sign saying "not installed".
        self.assertEqual(os.path.join(install_ots.PREFIX, "bin", "ots"), proof.OTS_DEFAULT)

    def test_fabric_sign_takes_no_ots_from_path(self):
        # PATH's ots is the shared-key wrapper's unpinned client on hosts it set up.
        self.assertEqual(proof.ots_command({"PATH": "/usr/local/bin:/usr/bin"}), proof.OTS_DEFAULT)
        self.assertEqual(proof.ots_command({"FABRIC_SIGN_OTS": "/x/ots"}), "/x/ots")
        # On a host where the fabric venv IS installed OTS_DEFAULT exists, and a fallback that prefers PATH only
        # when it does not would pass the line above: aim the default at nothing, with an `ots` on PATH to be taken.
        with tempfile.TemporaryDirectory(prefix="iots-path-") as t:
            ots = os.path.join(t, "ots")
            with open(ots, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\n")
            os.chmod(ots, 0o755)
            missing = os.path.join(t, "no-venv", "bin", "ots")
            real = proof.OTS_DEFAULT
            proof.OTS_DEFAULT = missing
            try:
                self.assertEqual(proof.ots_command({"PATH": t}), missing)
            finally:
                proof.OTS_DEFAULT = real

    def test_the_prefix_is_not_the_shared_key_wrappers_venv(self):
        # A rebuild there would take ots-git-gpg-wrapper away from every account still signing through it.
        self.assertNotEqual(os.path.realpath(install_ots.PREFIX), "/usr/local/share/opentimestamps-venv")

    def test_the_real_pin_is_hashed_for_every_wheel(self):
        lines = install_ots.REQUIREMENTS.splitlines()
        self.assertTrue(lines[0].startswith(f"opentimestamps-client=={install_ots.VERSION} "))
        for line in lines:
            hashes = re.findall(r"--hash=sha256:([0-9a-f]{64})\b", line)
            self.assertEqual(len(hashes), 2 if line.startswith("pycryptodomex") else 1, line)
            self.assertRegex(line, r"^[A-Za-z0-9_.-]+==[0-9][0-9.]* ")


if __name__ == "__main__":
    unittest.main()
