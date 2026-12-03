#!/usr/bin/env python3
"""tools/fabric/provisioning/install_ots.py — the OpenTimestamps client
fabric-sign calls (agent-fabric ADR-057 §5 rules 2 and 9), in a virtual
environment of its own. Needs root.

    sudo /usr/local/bin/fabric-python tools/fabric/provisioning/install_ots.py

The fabric owns this installer: no repository's wrapper or installer is
copied (rule 9). The fleet's Python takes no third-party package into its
own tree (ADR-040 rule 1), so the client and its dependencies live in a venv
beside it, built from that interpreter, and fabric-sign reaches the `ots`
there (signing/proof.py OTS_DEFAULT).

CONTRACT
  argv      none; -h/--help usage. Anything else: exit 2.
  env       OTS_PREFIX replaces /usr/local/share/fabric-ots-venv and
            OTS_PYTHON the interpreter (/usr/local/bin/fabric-python), and
            OTS_FIND_LINKS a directory of wheels pip reads instead of the
            index (offline) and OTS_REQUIREMENTS a file read instead of
            REQUIREMENTS, all for a test and honoured only when not root,
            as python_pin.py's overrides are. Nothing else is read.
  installs  <prefix>: a venv of the interpreter, then exactly the wheels
            REQUIREMENTS names, each checked against its sha256 (pip
            --require-hashes, --no-deps: pip resolves nothing itself, so a
            dependency no line names is not fetched, and `pip check` after
            the install fails the run when any installed package's
            requirement is missing). pip's own cache and version check are
            off, so a root run leaves nothing in a home.
  umask     0022 while it builds, whatever the caller's: the venv is run by every
            account, a root shell's umask must not decide who may.
  idempotent  when <prefix>/bin/ots already prints this pin's version, the
            venv's Python is the interpreter's version, and
            <prefix>/.fabric-requirements.sha256 holds the sha256 of this
            REQUIREMENTS (written last by a run that finished, so a venv
            another installer made at the prefix has none), nothing is touched
            (stdout "already in place"). Otherwise the venv is made anew over
            the old one (`venv --clear`): a venv's scripts carry its own path
            in their shebangs, so a copy built elsewhere cannot be renamed in;
            a failed rebuild leaves no `ots` (one pip installed before a
            later step failed is removed), which fabric-sign says, and
            `fabric-sign ready` fails on.
  stdout    one line: installed (the path, the version) or already in place
  exit      0 done; 1 not root (when the prefix is the real one), the
            interpreter missing, or a step failed (said on stderr in one
            line, nothing after it ran); 2 usage.

WHY
  The venv's interpreter is a link into the pinned build's directory. A pin
  that moves leaves the old build in place (python_pin.py renames nothing
  away) so the venv keeps working; the version comparison above rebuilds it
  on the next run of this installer, which a pin move asks for.
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import subprocess
import sys
from collections.abc import Mapping

VERSION = "0.7.2"
# Not /usr/local/share/opentimestamps-venv: the shared-key wrapper's installer
# made that one, and the wrapper runs ots-git-gpg-wrapper from it. A rebuild
# there (venv --clear) would stop every account signing through the wrapper
# until it finished, or for good if it failed. ADR-057 rule 9 keeps that
# wrapper until develop-qzapp signs through fabric-sign.
PREFIX = "/usr/local/share/fabric-ots-venv"
PYTHON = "/usr/local/bin/fabric-python"
# Resolved from PyPI on 2026-12-03 for `opentimestamps-client==0.7.2`; every
# line is one wheel that install needs on Python 3.14, x86_64 and aarch64
# (the only compiled one, pycryptodomex, carries both hashes). A moved pin is
# a commit here, as runtime/python.json is.
REQUIREMENTS = f"""\
opentimestamps-client=={VERSION} --hash=sha256:84e604d7f76534da4bab61ab62b211a6559aa988da51438408ae7947b0e8b7ba
opentimestamps==0.4.5 --hash=sha256:a4912b3bd1b612a3ef5fac925b9137889e6c5cb91cc9e76c8202a2bf8abe26b5
python-bitcoinlib==0.12.2 --hash=sha256:2f29a9f475f21c12169b3a6cc8820f34f11362d7ff1200a5703dce3e4e903a44
appdirs==1.4.4 --hash=sha256:a841dacd6b99318a741b166adb07e19ee71a274450e68237b4650ca1055ab128
GitPython==3.2.1 --hash=sha256:d66b0832aa8755c1a84892937282df0befb16c97e5a64aeebd68be9c5e323f53
gitdb==4.0.12 --hash=sha256:67073e15955400952c6565cc3e707c554a4eea2e428946f7a4c162fab9bd9bcf
smmap==5.0.3 --hash=sha256:c106e05d5a61449cf6ba9a1e650227ecfb141590d2a98412103ff35d89fc7b2f
pycryptodomex==3.24.2 --hash=sha256:e340408a601003f235b50117cd16f87b2a5b4760765aafe93340eeaadeb0414d --hash=sha256:97dc6ea02ec1ed55dca0fbc98758ac23d0ca8ce9d7ea32d538c2851e23b8b27f
PySocks==1.7.1 --hash=sha256:2725bd0a9925919b9b51739eea5f9e2bae91e83288108a9ad338b2e3a4435ee5
"""
STEP_TIMEOUT_S = 600
PROBE_TIMEOUT_S = 30
MARKER = ".fabric-requirements.sha256"


class Failed(Exception):
    """One line on stderr, exit 1."""


def _run(argv: list[str], what: str, env: Mapping[str, str] | None = None, timeout: float = STEP_TIMEOUT_S) -> str:
    try:
        p = subprocess.run(argv, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, env=dict(env) if env else None)
    except FileNotFoundError:
        raise Failed(f"{what}: {argv[0]} not found") from None
    except subprocess.TimeoutExpired:
        raise Failed(f"{what}: no answer within {timeout:g} s") from None
    if p.returncode != 0:
        # pip check says what is broken on stdout, and nothing on stderr.
        tail = (p.stderr.decode(errors="replace").strip().splitlines()[-1:]
                or p.stdout.decode(errors="replace").strip().splitlines()[-1:] or [f"exit {p.returncode}"])
        raise Failed(f"{what} failed ({tail[0]})")
    return p.stdout.decode(errors="replace")


def _version_of(interpreter: str) -> str | None:
    try:
        p = subprocess.run([interpreter, "-c", "import sys;print('%d.%d.%d' % sys.version_info[:3])"], capture_output=True,
                           timeout=PROBE_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.decode().strip() if p.returncode == 0 else None


def _pin_digest(requirements: str) -> str:
    return hashlib.sha256(requirements.encode("utf-8")).hexdigest()


def in_place(prefix: str, python: str, requirements: str = REQUIREMENTS) -> bool:
    """True when the venv already is this pin's: the client's version and the
    interpreter's both read back from the files, and the marker naming this
    REQUIREMENTS. The versions alone would accept a venv built from an older
    REQUIREMENTS (a dependency pin moved under the same client version),
    or one another tool made at the prefix, whose wheels no hash here
    checked."""
    try:
        with open(os.path.join(prefix, MARKER), encoding="utf-8") as f:
            if f.read().strip() != _pin_digest(requirements):
                return False
    except (OSError, ValueError):
        return False
    ots_version = None
    try:
        p = subprocess.run([os.path.join(prefix, "bin", "ots"), "--version"], capture_output=True,
                           timeout=PROBE_TIMEOUT_S, stdin=subprocess.DEVNULL)
        ots_version = p.stdout.decode().strip() if p.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        pass
    want = _version_of(python)
    return ots_version == f"v{VERSION}" and want is not None and _version_of(os.path.join(prefix, "bin", "python3")) == want


def install(prefix: str, python: str, requirements: str = REQUIREMENTS, find_links: str | None = None) -> bool:
    """True when something was installed, False when it was already in place."""
    if not os.access(python, os.X_OK):
        raise Failed(f"{python} is not installed (the fleet's pinned Python); as root: "
                     "/usr/bin/python3 <agent-fabric>/tools/fabric/python_pin.py install")
    if in_place(prefix, python, requirements):
        return False
    # Every account runs this venv, and a root shell under umask 077 would
    # build one only root can enter: fabric-sign would then say "cannot be run".
    previous = os.umask(0o022)
    try:
        _build(prefix, python, requirements, find_links)
    finally:
        os.umask(previous)
    return True


def _build(prefix: str, python: str, requirements: str, find_links: str | None) -> None:
    _run([python, "-m", "venv", "--clear", prefix], "venv")
    venv_python = os.path.join(prefix, "bin", "python3")
    pip_env = {"PATH": "/usr/bin:/bin", "HOME": os.devnull, "LANG": "C.UTF-8", "PIP_CONFIG_FILE": os.devnull}
    try:
        # Hash-pinned requirements through a file: pip reads no hash from argv.
        req = os.path.join(prefix, ".requirements.txt")
        with open(req, "w", encoding="utf-8") as f:
            f.write(requirements)
        try:
            argv = [venv_python, "-m", "pip", "install", "--require-hashes", "--no-deps",
                    "--no-cache-dir", "--disable-pip-version-check", "-r", req]
            if find_links is not None:
                argv[argv.index("-r"):argv.index("-r")] = ["--no-index", "--find-links", find_links]
            _run(argv, "pip install", pip_env)
        finally:
            os.unlink(req)
        # --no-deps skips a dependency REQUIREMENTS forgot without a word, and
        # ots --version imports too little to notice it: the first stamp would.
        _run([venv_python, "-m", "pip", "check", "--disable-pip-version-check"], "pip check", pip_env)
        got = _run([os.path.join(prefix, "bin", "ots"), "--version"], "ots --version", timeout=PROBE_TIMEOUT_S).strip()
        if got != f"v{VERSION}":
            raise Failed(f"ots --version said {got!r}, not v{VERSION}")
        with open(os.path.join(prefix, MARKER), "w", encoding="utf-8") as f:
            f.write(_pin_digest(requirements) + "\n")
    except BaseException:
        # An `ots` on disk is what fabric-sign runs: none beats one whose
        # install did not finish.
        with contextlib.suppress(FileNotFoundError):
            os.unlink(os.path.join(prefix, "bin", "ots"))
        raise


def main(argv: list[str] | None = None, environ: Mapping[str, str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    env = os.environ if environ is None else environ
    if args in (["-h"], ["--help"]):
        print("usage: install_ots.py   (as root; installs the OpenTimestamps client for fabric-sign)")
        return 0
    if args:
        print("usage: install_ots.py", file=sys.stderr)
        return 2
    as_root = os.geteuid() == 0
    prefix = PREFIX if as_root else env.get("OTS_PREFIX", PREFIX)
    python = PYTHON if as_root else env.get("OTS_PYTHON", PYTHON)
    find_links = None if as_root else env.get("OTS_FIND_LINKS")
    try:
        requirements = REQUIREMENTS if as_root else _requirements_for_test(env)
        if not as_root and prefix == PREFIX:
            raise Failed(f"writes {PREFIX}: run it as root")
        done = install(prefix, python, requirements, find_links)
    except Failed as e:
        print(f"install_ots: {e}; nothing after it ran", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"install_ots: {e.strerror or e}{': ' + e.filename if e.filename else ''}; nothing after it ran", file=sys.stderr)
        return 1
    print(f"opentimestamps-client {VERSION} " + (f"installed to {prefix}" if done else f"already in place at {prefix}"))
    return 0


def _requirements_for_test(env: Mapping[str, str]) -> str:
    path = env.get("OTS_REQUIREMENTS")
    if not path:
        return REQUIREMENTS
    with open(path, encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    sys.exit(main())
