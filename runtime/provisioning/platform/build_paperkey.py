#!/usr/bin/env python3
"""runtime/provisioning/platform/build_paperkey.py — build and install
paperkey on AlmaLinux 10, where no repository of the release carries it
(almalinux.sh PLATFORM_NO_PACKAGE; runtime/hosts/README.md step 8).

    /usr/local/bin/fabric-python -I build_paperkey.py    as the operator, who has sudo -n
                                          (the fleet's pinned Python, ADR-040 rule 1; stdlib only)

CONTRACT
  1. Platform: refuses anywhere but a plain AlmaLinux (os-release ID, no
     Qubes marker; $AGENT_FABRIC_PLATFORM=almalinux names it as for
     detect.sh). Refuses as root: the build runs as the operator, and only
     dnf and the final install go through `sudo -n`.
  2. Idempotent: `paperkey --version` on PATH reporting the pinned version
     is said, and the exit is 0 with nothing fetched or changed.
  3. Two sources that do not depend on each other, or nothing is built. The
     tarball and its .sig come from the author's site; then (a) the SHA-512
     of both must equal Fedora dist-git's `sources` file at a pinned
     commit, and (b) the .sig must verify against the key Fedora ships
     there, whose primary fingerprint is pinned here, in a throwaway
     GNUPGHOME, never the account's keyring. A fetch is not a check on
     itself: a missing source, a mismatch, a different key or a bad
     signature refuses before dnf is asked anything.
  4. gcc and make go in one dnf transaction of their own; ./configure &&
     make && make check build as the operator; paperkey is installed mode
     0755 into /usr/local/bin.
  5. Afterwards exactly the packages that transaction added are removed, by
     name, and what was already installed stays — also when the build
     failed. `dnf history undo` is not used: it refuses when the
     transaction also upgraded glibc or libgcc, whose old builds are gone
     from the mirrors.

  Exit 0: installed, or already there. 1: a source refused, a build, install
  or removal step failed (stderr says which; a failed removal names the
  packages left behind). 2: not applicable here (wrong platform, root, an
  argument). stdout carries the one result line; stderr everything else.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

NAME = "build_paperkey"


@dataclass(frozen=True)
class Pins:
    version: str = "1.6"
    # The primary key's fingerprint, from the key Fedora ships (checked
    # against gpgkey-DB698D7199242560.asc on 2026-12-04): a subkey may sign.
    fingerprint: str = "7D92FD313AB6F3734CC59CA1DB698D7199242560"
    # A commit, not the branch: the independent source must not move under a
    # rerun (rawhide at 2026-12-04).
    distgit_ref: str = "68a06b07968a9973b2ca16c7343beac88be43f53"
    upstream_base: str = "https://www.jabberwocky.com/software/paperkey"
    distgit_base: str = "https://src.fedoraproject.org/rpms/paperkey/raw"
    key_file: str = "gpgkey-DB698D7199242560.asc"

    @property
    def tarball(self) -> str:
        return f"paperkey-{self.version}.tar.gz"


class Refused(Exception):
    """A source check or a build step said no; the message is the one line."""


class NotHere(Exception):
    """Not applicable on this host."""


MAX_BYTES = 8 << 20  # the tarball is 270 kB; a source larger than this is not it
FETCH_TIMEOUT_S = 60


def http_fetch(url: str) -> bytes:
    """https only (a redirect to http included: urllib follows it, so the
    final URL is checked), bounded in size and time. Any failure is Refused:
    an unreachable source is "no source", never a default."""
    if not url.startswith("https://"):
        raise Refused(f"{url}: not an https URL")
    try:
        with urllib.request.urlopen(url, timeout=FETCH_TIMEOUT_S) as resp:  # noqa: S310 (scheme checked above)
            if not resp.geturl().startswith("https://"):
                raise Refused(f"{url}: redirected to {resp.geturl()}, not https")
            data = resp.read(MAX_BYTES + 1)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise Refused(f"{url}: unreachable ({exc})") from exc
    if len(data) > MAX_BYTES:
        raise Refused(f"{url}: larger than {MAX_BYTES} bytes")
    if not data:
        raise Refused(f"{url}: empty")
    return data


@dataclass
class Env:
    environ: Mapping[str, str] = field(default_factory=lambda: dict(os.environ))
    fetch: Callable[[str], bytes] = http_fetch
    geteuid: Callable[[], int] = os.geteuid
    os_release: str = "/etc/os-release"
    qubes_markers: tuple[str, ...] = ("/usr/share/qubes", "/etc/qubes-release")
    bindir: str = "/usr/local/bin"
    scratch: str | None = None

    def child_env(self, home: str) -> dict[str, str]:
        # Minimal and explicit: no session credentials, locale or proxy
        # reach a build or gpg.
        return {"PATH": self.environ.get("PATH") or "/usr/bin:/bin", "LC_ALL": "C", "HOME": home, "TMPDIR": home}


def say(msg: str) -> None:
    print(f"{NAME}: {msg}", file=sys.stderr)


def run(cmd: list[str], env: Mapping[str, str], *, cwd: str | None = None, timeout: int = 120) -> subprocess.CompletedProcess:
    """An argument list, a timeout, output captured (stdout and stderr
    together); a command that cannot start or hangs is Refused, so callers
    see non-zero exit as the only other failure."""
    try:
        return subprocess.run(cmd, env=dict(env), cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout, check=False, text=True,
                              encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as exc:
        raise Refused(f"{' '.join(cmd[:3])}: no end within {timeout} s") from exc
    except OSError as exc:
        raise Refused(f"{cmd[0]}: {exc.strerror or exc}") from exc


def run_ok(cmd: list[str], env: Mapping[str, str], what: str, *, cwd: str | None = None, timeout: int = 120) -> str:
    done = run(cmd, env, cwd=cwd, timeout=timeout)
    if done.returncode != 0:
        tail = "\n".join(done.stdout.splitlines()[-30:])
        raise Refused(f"{what} failed (exit {done.returncode}):\n{tail}")
    return done.stdout


# ── platform ───────────────────────────────────────────────────────────────

def check_platform(env: Env) -> None:
    named = env.environ.get("AGENT_FABRIC_PLATFORM")
    if named is not None and named != "":
        if named != "almalinux":
            raise NotHere(f"platform {named}: this builds paperkey for almalinux only")
    else:
        ident = ""
        try:
            with open(env.os_release, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if line.startswith("ID="):
                        ident = line[3:].strip().strip("\"'")
        except OSError as exc:
            raise NotHere(f"{env.os_release} unreadable ({exc.strerror}): platform unknown") from exc
        if ident != "almalinux":
            raise NotHere(f"platform {ident or 'unknown'}: this builds paperkey for almalinux only")
        if any(os.path.exists(m) for m in env.qubes_markers):
            raise NotHere("almalinux under Qubes is not a platform of the fabric")
    if env.geteuid() == 0:
        raise NotHere("run as the operator, not root: the build is not root's; dnf and install use sudo -n")


def installed_version(env: Env) -> str | None:
    """The version the paperkey on PATH reports, None when there is none or
    it does not say (then the build proceeds: a paperkey that cannot name
    its version is not the pinned one)."""
    exe = shutil.which("paperkey", path=env.environ.get("PATH") or "/usr/bin:/bin")
    if exe is None:
        return None
    try:
        done = run([exe, "--version"], {"PATH": env.environ.get("PATH") or "/usr/bin:/bin", "LC_ALL": "C"}, timeout=10)
    except Refused:
        return None
    m = re.match(r"paperkey (\S+)", done.stdout.splitlines()[0] if done.stdout else "")
    return m.group(1) if done.returncode == 0 and m else None


# ── the two sources ─────────────────────────────────────────────────────────

def parse_sources(text: str, names: list[str]) -> dict[str, str]:
    """Fedora's `sources`: `SHA512 (name) = <128 hex>`. Each wanted name must
    appear exactly once; anything unparseable for it is a refusal, not a
    skipped line."""
    found: dict[str, list[str]] = {}
    for line in text.splitlines():
        m = re.fullmatch(r"SHA512 \(([^)]+)\) = ([0-9a-f]{128})", line.strip())
        if m:
            found.setdefault(m.group(1), []).append(m.group(2))
    out = {}
    for name in names:
        got = found.get(name, [])
        if len(got) != 1:
            raise Refused(f"dist-git `sources` has {len(got)} SHA512 entries for {name}, not one")
        out[name] = got[0]
    return out


def check_hashes(pins: Pins, files: Mapping[str, bytes], sources_text: str) -> None:
    want = parse_sources(sources_text, list(files))
    for name, data in files.items():
        have = hashlib.sha512(data).hexdigest()
        if have != want[name]:
            raise Refused(f"{name}: SHA-512 {have[:16]}… is not dist-git's {want[name][:16]}… (commit {pins.distgit_ref[:12]})")


def judge_status(status_text: str, gpg_exit: int, fingerprint: str) -> str | None:
    """gpg's --status-fd lines for a --verify: None when the signature is
    good for the pinned primary key, else why it is not."""
    status = [ln.split() for ln in status_text.splitlines() if ln.startswith("[GNUPG:] ")]
    kinds = {s[1] for s in status if len(s) > 1}
    valid = [s for s in status if s[1:2] == ["VALIDSIG"]]
    # VALIDSIG's last field is the primary key's fingerprint, also when a
    # subkey signed; it is the one the pin names.
    if gpg_exit != 0 or len(valid) != 1 or valid[0][-1] != fingerprint or kinds & {"BADSIG", "ERRSIG", "EXPSIG", "REVKEYSIG"}:
        return f"does not verify against {fingerprint} (gpg exit {gpg_exit})"
    if "GOODSIG" in kinds:
        return None
    # The key Fedora ships expired on 2022-01-31 and the 1.6 tarball was
    # signed in 2018: gpg says EXPKEYSIG for it. That is accepted only for a
    # signature made before every expiry gpg names, never for a key that had
    # already expired when it signed.
    expiries = [int(s[2]) for s in status if s[1:2] == ["KEYEXPIRED"] and len(s) > 2 and s[2].isdigit()]
    made = int(valid[0][4]) if len(valid[0]) > 4 and valid[0][4].isdigit() else None
    if "EXPKEYSIG" not in kinds or made is None or not expiries or made >= min(expiries):
        return "the signing key had expired when it signed, or gpg did not say good"
    return None


def check_signature(env: Env, pins: Pins, key_asc: bytes, tarball: str, sig: str, tmp: str) -> None:
    home = tempfile.mkdtemp(prefix="gnupg-", dir=tmp)  # 0700, throwaway: never the account's keyring
    genv = env.child_env(tmp) | {"GNUPGHOME": home}
    gpg = ["gpg", "--batch", "--no-tty", "--homedir", home]
    keyfile = os.path.join(tmp, "fedora-key.asc")
    with open(keyfile, "wb") as fh:
        fh.write(key_asc)
    try:
        shown = run_ok([*gpg, "--with-colons", "--import-options", "show-only", "--import", keyfile], genv, "reading the key")
        fprs = [ln.split(":")[9] for ln in shown.splitlines() if ln.startswith("fpr:")]
        if not fprs or fprs[0] != pins.fingerprint:
            raise Refused(f"the key Fedora ships has primary fingerprint {fprs[0] if fprs else 'none'}, not the pinned {pins.fingerprint}")
        run_ok([*gpg, "--import", keyfile], genv, "importing the key")
        done = run([*gpg, "--status-fd", "1", "--verify", sig, tarball], genv)
        problem = judge_status(done.stdout, done.returncode, pins.fingerprint)
        if problem:
            raise Refused(f"{os.path.basename(sig)}: {problem}")
    finally:
        # gpg may have started an agent in the throwaway home; it must not outlive it.
        try:
            subprocess.run(["gpgconf", "--homedir", home, "--kill", "all"], env=genv, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired):
            say("gpgconf could not stop the throwaway gpg-agent")  # said, not raised: the verdict above is what the operator must read
        shutil.rmtree(home, ignore_errors=True)


def fetch_and_check(env: Env, pins: Pins, tmp: str) -> str:
    base = f"{pins.upstream_base}/{pins.tarball}"
    distgit = f"{pins.distgit_base}/{pins.distgit_ref}/f"
    files = {pins.tarball: env.fetch(base), f"{pins.tarball}.sig": env.fetch(base + ".sig")}
    sources = env.fetch(f"{distgit}/sources").decode("utf-8", "replace")
    key = env.fetch(f"{distgit}/{pins.key_file}")
    check_hashes(pins, files, sources)
    say("the SHA-512 of the tarball and its signature equal Fedora dist-git's")
    paths = {}
    for name, data in files.items():
        paths[name] = os.path.join(tmp, name)
        with open(paths[name], "wb") as fh:
            fh.write(data)
    check_signature(env, pins, key, paths[pins.tarball], paths[f"{pins.tarball}.sig"], tmp)
    say(f"the signature verifies against {pins.fingerprint}")
    return paths[pins.tarball]


# ── the build ───────────────────────────────────────────────────────────────

def rpm_names(env: Env, genv: Mapping[str, str]) -> set[str]:
    out = run_ok(["rpm", "-qa", "--qf", "%{NAME}.%{ARCH}\\n"], genv, "rpm -qa", timeout=120)
    # gpg-pubkey entries are keys dnf imports during a transaction, not
    # packages it installed: removing one is not what the transaction added.
    return {ln for ln in out.split() if not ln.startswith("gpg-pubkey.")}


def remove_added(env: Env, genv: Mapping[str, str], before: set[str], added: list[str], problem: Exception | None) -> None:
    say(f"removing what the transaction added: {' '.join(added)}")
    first = f"{problem}\n" if problem else ""
    try:
        run_ok(["sudo", "-n", "dnf", "remove", "-y", "--setopt=clean_requirements_on_remove=False", *added], genv,
               "dnf remove", timeout=900)
    except Refused as exc:
        raise Refused(f"{first}packages left installed by the build: {' '.join(added)}\n{exc}") from exc
    # dnf remove also takes what depends on the named packages: nothing the
    # host had may be gone.
    lost = sorted(before - rpm_names(env, genv))
    if lost:
        raise Refused(f"{first}the removal also took packages the host had: {' '.join(lost)}")


def build(env: Env, pins: Pins, tarball: str, tmp: str) -> str:
    srcdir = os.path.join(tmp, "src")
    os.mkdir(srcdir)
    try:
        with tarfile.open(tarball) as tf:
            tf.extractall(srcdir, filter="data")
    except (tarfile.TarError, OSError) as exc:
        raise Refused(f"unpacking {pins.tarball}: {exc}") from exc
    tree = os.path.join(srcdir, f"paperkey-{pins.version}")
    if not os.path.isdir(tree):
        raise Refused(f"{pins.tarball} does not unpack to paperkey-{pins.version}/")
    genv = env.child_env(tmp)
    sudo = ["sudo", "-n"]
    before = rpm_names(env, genv)
    added: list[str] = []
    problem: Exception | None = None
    try:
        try:
            say("installing gcc and make")
            run_ok([*sudo, "dnf", "install", "-y", "gcc", "make"], genv, "dnf install gcc make", timeout=900)
        finally:
            # Also a half-done transaction: what it added is found by the
            # difference, never by assuming it did nothing.
            added = sorted(rpm_names(env, genv) - before)
        for step in (["./configure"], ["make"], ["make", "check"]):
            say(" ".join(step))
            run_ok(step, genv, " ".join(step), cwd=tree, timeout=900)
        dest = os.path.join(env.bindir, "paperkey")
        run_ok([*sudo, "install", "-m", "0755", os.path.join(tree, "paperkey"), dest], genv, "install paperkey")
    except Refused as exc:
        problem = exc
    finally:
        # Also on an interrupt (Ctrl-C) or any exception; not on SIGTERM or
        # SIGHUP, which end Python without unwinding. A removal that cannot
        # happen names the packages.
        if added:
            remove_added(env, genv, before, added, problem)
    if problem:
        raise problem
    return os.path.join(env.bindir, "paperkey")


def main(argv: list[str] | None = None, env: Env | None = None, pins: Pins | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    env, pins = env or Env(), pins or Pins()
    if argv:
        say("takes no argument; see the file's docstring")
        return 2
    try:
        check_platform(env)
    except NotHere as exc:
        say(f"refused: {exc}")
        return 2
    have = installed_version(env)
    if have == pins.version:
        print(f"paperkey {have} is already installed")
        return 0
    say(f"paperkey {have or 'is not installed'}; building {pins.version}")
    tmp = tempfile.mkdtemp(prefix="paperkey-", dir=env.scratch)
    try:
        tarball = fetch_and_check(env, pins, tmp)
        exe = build(env, pins, tarball, tmp)
        got = run([exe, "--version"], env.child_env(tmp), timeout=10)
        if got.returncode != 0 or not got.stdout.startswith(f"paperkey {pins.version}"):
            raise Refused(f"{exe} --version does not say paperkey {pins.version}: {got.stdout.strip()!r}")
    except Refused as exc:
        say(f"refused: {exc}")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"paperkey {pins.version} installed in {exe}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
