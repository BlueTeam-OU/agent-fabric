#!/usr/bin/env python3
"""runtime/provisioning/platform/build_paperkey.py: every refusal, the
already-installed path, and that the packages removed afterwards are exactly
the ones the build's own dnf transaction added. No network: the fetch is a
dict of fixtures (one case runs the real fetch against a closed loopback
port and a non-https URL); dnf, rpm, sudo and make are fakes on a PATH of
their own; gpg is the real one in a throwaway home. Plain script: prints
ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import dataclasses
import io
import os
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "runtime", "provisioning", "platform"))
import build_paperkey as bp  # noqa: E402
import hashlib  # noqa: E402

ALMA = 'ID="almalinux"\nID_LIKE="rhel centos fedora"\n'
PRE_INSTALLED = ["bash.x86_64", "glibc.x86_64", "libgcc.x86_64", "make.x86_64"]
PRE_VERSIONS = {"bash.x86_64": "5-1", "glibc.x86_64": "2.39-1", "libgcc.x86_64": "13-1", "make.x86_64": "4-1"}
# What the fake transaction adds: gcc's dependencies, a glibc upgrade (same
# name, so not an addition) and a key it imports (not a package).
ADDED = ["cpp.x86_64", "gcc.x86_64", "glibc-devel.x86_64"]
KEY = "gpg-pubkey.(none)"
AFTER_DNF = sorted(PRE_INSTALLED + [KEY])  # the key stays: it is not a package

FAKE_DNF = """#!/bin/sh
D="{d}"
echo "$*" >> "$D/dnf.log"
case "$1" in
install) printf '%s\\n' gcc.x86_64=13-1 cpp.x86_64=13-1 glibc-devel.x86_64=2.39-2 'gpg-pubkey.(none)=1-1' >> "$D/rpm-state"
         sed -i 's/^glibc.x86_64=.*/glibc.x86_64=2.39-2/' "$D/rpm-state"
         sort -u "$D/rpm-state" -o "$D/rpm-state"
         [ -e "$D/fail-install-after" ] && exit 1
         exit 0 ;;
remove) [ -e "$D/fail-remove" ] && exit 1
        [ -e "$D/remove-takes-bash" ] && {{ grep -v '^bash.x86_64=' "$D/rpm-state" > "$D/rpm-state.n"; mv "$D/rpm-state.n" "$D/rpm-state"; }}
        shift
        for a in "$@"; do case "$a" in -*) ;; *) grep -v "^$a=" "$D/rpm-state" > "$D/rpm-state.n"; mv "$D/rpm-state.n" "$D/rpm-state" ;; esac; done
        exit 0 ;;
esac
exit 3
"""
# rpm-state holds name.arch=version; --qf picks the format, as rpm's does.
FAKE_RPM = """#!/bin/sh
case "$*" in
*'%{{NAME}}.%{{ARCH}}'*) sed 's/=.*//' "{d}/rpm-state" ;;
*) sed 's/=/-/' "{d}/rpm-state" ;;
esac
"""
FAKE_MAKE = """#!/bin/sh
case "$1" in
check) [ -e "{d}/fail-check" ] && {{ echo "FAIL: checks"; exit 1; }}; exit 0 ;;
*) printf '#!/bin/sh\\necho "paperkey 1.6 (fixture)"\\n' > paperkey; chmod +x paperkey ;;
esac
"""


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    root = tempfile.mkdtemp(prefix="pk")  # short: gpg's sockets live under a homedir path
    # A PATH of symlinks to the few tools the fixtures need: the machine the
    # suite runs on may itself have a paperkey, which must not be found.
    tools = os.path.join(root, "tools")
    os.mkdir(tools)
    for tool in ("sh", "bash", "env", "install", "gpg", "gpgconf", "gpg-agent", "sort", "grep", "mv", "cat", "sed", "chmod", "rm", "mkdir", "dirname"):
        found = shutil.which(tool, path="/usr/bin:/bin")
        if found:
            os.symlink(found, os.path.join(tools, tool))
    assert shutil.which("paperkey", path=tools) is None
    base_env = {"PATH": tools, "LC_ALL": "C"}

    def gpg(home: str, *args: str, data: bytes | None = None) -> bytes:
        done = subprocess.run(["gpg", "--batch", "--no-tty", "--homedir", home, "--pinentry-mode", "loopback",
                               "--passphrase", "", *args], input=data, capture_output=True, env=base_env | {"GNUPGHOME": home},
                              timeout=120, check=False)
        if done.returncode != 0:
            raise RuntimeError(f"gpg {args}: {done.stderr.decode()}")
        return done.stdout

    class Signer:
        def __init__(self, name: str) -> None:
            self.home = tempfile.mkdtemp(prefix="gh", dir=root)
            gpg(self.home, "--quick-gen-key", f"{name} <{name}@example.invalid>", "rsa2048", "sign", "never")
            colons = gpg(self.home, "--with-colons", "--list-keys").decode().splitlines()
            self.fpr = [ln.split(":")[9] for ln in colons if ln.startswith("fpr:")][0]
            gpg(self.home, "--quick-add-key", self.fpr, "rsa2048", "sign", "never")
            colons = gpg(self.home, "--with-colons", "--list-keys").decode().splitlines()
            self.subfpr = [ln.split(":")[9] for ln in colons if ln.startswith("fpr:")][1]
            self.asc = gpg(self.home, "--armor", "--export", self.fpr)

        def sign(self, data: bytes, subkey: bool = False) -> bytes:
            who = (self.subfpr + "!") if subkey else self.fpr
            return gpg(self.home, "--local-user", who, "--detach-sign", "--output", "-", data=data)

        def close(self) -> None:
            subprocess.run(["gpgconf", "--homedir", self.home, "--kill", "all"], env=base_env, capture_output=True, timeout=30)

    def make_tarball() -> bytes:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            for name, mode, body in (("paperkey-1.6/", 0o755, None), ("paperkey-1.6/configure", 0o755, b"#!/bin/sh\nexit 0\n")):
                info = tarfile.TarInfo(name)
                info.mode = mode
                if body is None:
                    info.type = tarfile.DIRTYPE
                    tf.addfile(info)
                else:
                    info.size = len(body)
                    tf.addfile(info, io.BytesIO(body))
        return buf.getvalue()

    good = Signer("pinned")
    other = Signer("other")
    tar = make_tarball()
    sig = good.sign(tar)
    pins = dataclasses.replace(bp.Pins(), fingerprint=good.fpr)
    base = f"{pins.upstream_base}/{pins.tarball}"
    dg = f"{pins.distgit_base}/{pins.distgit_ref}/f"

    def sources(t: bytes, s: bytes) -> bytes:
        return (f"SHA512 ({pins.tarball}) = {hashlib.sha512(t).hexdigest()}\n"
                f"SHA512 ({pins.tarball}.sig) = {hashlib.sha512(s).hexdigest()}\n").encode()

    def fixtures(**over: bytes | None) -> dict[str, bytes | None]:
        fx: dict[str, bytes | None] = {base: tar, base + ".sig": sig, f"{dg}/sources": sources(tar, sig), f"{dg}/{pins.key_file}": good.asc}
        for key, val in over.items():
            fx[{"tar": base, "sig": base + ".sig", "sources": f"{dg}/sources", "key": f"{dg}/{pins.key_file}"}[key]] = val
        return fx

    class Box:
        """One host: its own PATH of fakes, scratch, bindir; a run returns exit, stdout, stderr."""

        def __init__(self, fx, *, release: str = ALMA, installed: str | None = None, euid: int = 1000, platform: str | None = None,
                     switches: tuple[str, ...] = ()) -> None:
            self.d = tempfile.mkdtemp(prefix="bx", dir=root)
            self.fake = os.path.join(self.d, "fake")
            self.scratch = os.path.join(self.d, "scratch")
            self.bindir = os.path.join(self.d, "bin")
            for p in (self.fake, self.scratch, self.bindir):
                os.mkdir(p)
            for name, body in (("dnf", FAKE_DNF.format(d=self.fake)), ("make", FAKE_MAKE.format(d=self.fake)),
                               ("rpm", FAKE_RPM.format(d=self.fake)), ("sudo", '#!/bin/sh\n[ "$1" = -n ] && shift\nexec "$@"\n')):
                with open(os.path.join(self.fake, name), "w") as fh:
                    fh.write(body)
                os.chmod(os.path.join(self.fake, name), 0o755)
            if installed:
                with open(os.path.join(self.fake, "paperkey"), "w") as fh:
                    fh.write(f'#!/bin/sh\necho "paperkey {installed} (fixture)"\n')
                os.chmod(os.path.join(self.fake, "paperkey"), 0o755)
            with open(os.path.join(self.fake, "rpm-state"), "w") as fh:
                fh.write("\n".join(f"{n}={PRE_VERSIONS[n]}" for n in PRE_INSTALLED) + "\n")
            for s in switches:
                open(os.path.join(self.fake, s), "w").close()
            with open(os.path.join(self.d, "os-release"), "w") as fh:
                fh.write(release)
            self.calls: list[str] = []

            def fetch(url: str) -> bytes:
                self.calls.append(url)
                val = fx.get(url)
                if val is None:
                    raise bp.Refused(f"{url}: unreachable (fixture)")
                return val

            environ = {"PATH": f"{self.fake}:{tools}"}
            if platform:
                environ["AGENT_FABRIC_PLATFORM"] = platform
            self.env = bp.Env(environ=environ, fetch=fetch, geteuid=lambda: euid, os_release=os.path.join(self.d, "os-release"),
                              qubes_markers=(os.path.join(self.d, "no-qubes"),), bindir=self.bindir, scratch=self.scratch)

        def go(self, argv: list[str] | None = None, p: bp.Pins = pins) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = bp.main(argv or [], self.env, p)
            return code, out.getvalue(), err.getvalue()

        def dnf_log(self) -> list[str]:
            try:
                return open(os.path.join(self.fake, "dnf.log")).read().splitlines()
            except FileNotFoundError:
                return []

        def state(self) -> list[str]:
            return sorted(ln.split("=")[0] for ln in open(os.path.join(self.fake, "rpm-state")).read().split())

        def clean(self) -> bool:
            return os.listdir(self.scratch) == []

        def nothing_built(self) -> bool:
            return (self.dnf_log() == [] and not os.path.exists(os.path.join(self.bindir, "paperkey"))
                    and self.state() == sorted(PRE_INSTALLED) and self.clean())

    try:
        print("the build, as the control the refusals are measured against")
        b = Box(fixtures())
        code, out, err = b.go()
        dest = os.path.join(b.bindir, "paperkey")
        check("a verified tarball is built and installed: exit 0, the result line on stdout",
              code == 0 and out == f"paperkey 1.6 installed in {dest}\n", f"{code} {out!r} {err}")
        check("paperkey is in bindir, mode 0755, and runs", os.path.exists(dest) and (os.stat(dest).st_mode & 0o777) == 0o755
              and subprocess.run([dest], capture_output=True, text=True).stdout.startswith("paperkey 1.6"))
        removes = [ln for ln in b.dnf_log() if ln.startswith("remove")]
        check("gcc and make go in one install transaction, then exactly one removal", b.dnf_log()[0] == "install -y gcc make"
              and len(removes) == 1, "\n".join(b.dnf_log()))
        check("the removal names exactly the packages the transaction added: not make (already there), not glibc "
              "(upgraded, not added), not the key dnf imported",
              removes and removes[0].split()[1:] == ["-y", "--setopt=clean_requirements_on_remove=False", *ADDED], str(removes))
        check("the host holds what it held before, plus the key dnf imported (a key is not a package), and the scratch is gone", b.state() == AFTER_DNF and b.clean(), str(b.state()))
        check("the four sources are fetched: tarball, sig, sources, key", b.calls == [base, base + ".sig", f"{dg}/sources", f"{dg}/{pins.key_file}"], str(b.calls))
        pg = subprocess.run(["pgrep", "-f", b.scratch], capture_output=True)
        check("no process still holds the throwaway gnupg home", pg.returncode == 1, pg.stdout.decode())
        sub_sig = good.sign(tar, subkey=True)
        sub = Box(fixtures(sig=sub_sig, sources=sources(tar, sub_sig)))
        check("a signature by a signing subkey of the pinned primary verifies", sub.go()[0] == 0)

        print("a key that has expired since it signed (Fedora's, 2022) and one that had expired when it signed")
        # Captured from gpg 2.4 verifying the real paperkey-1.6.tar.gz.sig against the key Fedora ships.
        real = ("[GNUPG:] NEWSIG\n[GNUPG:] KEYEXPIRED 1643605200\n[GNUPG:] KEY_CONSIDERED 7D92FD313AB6F3734CC59CA1DB698D7199242560 0\n"
                "[GNUPG:] KEYEXPIRED 1643605200\n[GNUPG:] SIG_ID UuLpFW29LsBHdAJWuNiEM9sffo8 2018-10-19 1539956839\n"
                "[GNUPG:] EXPKEYSIG FEA78A7AA1BC4FA4 David M. Shaw <dshaw@jabberwocky.com>\n"
                "[GNUPG:] VALIDSIG A1543829812C9EA987F14526FEA78A7AA1BC4FA4 2018-10-19 1539956839 0 4 0 1 8 00 "
                "7D92FD313AB6F3734CC59CA1DB698D7199242560\n")
        pin = bp.Pins().fingerprint
        check("the real status of the real signature is accepted (signed 2018, key expired 2022)", bp.judge_status(real, 0, pin) is None)
        check("the same signature made after the key's expiry is refused",
              bp.judge_status(real.replace("1539956839 0 4", "1739956839 0 4"), 0, pin) is not None)
        check("an expired-key signature with no expiry line to compare is refused",
              bp.judge_status(real.replace("KEYEXPIRED", "KEYEXPIREX"), 0, pin) is not None)
        goodsig = real.replace("EXPKEYSIG", "GOODSIG")
        check("a good signature is accepted, and is not when gpg also says BADSIG, EXPSIG, ERRSIG or REVKEYSIG",
              bp.judge_status(goodsig, 0, pin) is None
              and all(bp.judge_status(goodsig + f"[GNUPG:] {k} X y\n", 0, pin) is not None for k in ("BADSIG", "EXPSIG", "ERRSIG", "REVKEYSIG")))
        check("a revoked key is refused", bp.judge_status(real.replace("EXPKEYSIG", "REVKEYSIG"), 0, pin) is not None)
        check("gpg exit 2 is refused whatever it printed", bp.judge_status(real, 2, pin) is not None)
        check("another primary fingerprint is refused", bp.judge_status(real, 0, "A" * 40) is not None)
        eh = tempfile.mkdtemp(prefix="eh", dir=root)
        eg = ["gpg", "--batch", "--no-tty", "--homedir", eh, "--pinentry-mode", "loopback", "--passphrase", ""]
        ee = base_env | {"GNUPGHOME": eh}
        subprocess.run([*eg, "--faked-system-time", "20180101T120000", "--quick-gen-key", "old <old@example.invalid>", "rsa2048", "sign", "1y"],
                       capture_output=True, env=ee, timeout=120, check=True)
        ofpr = [ln.split(":")[9] for ln in subprocess.run([*eg, "--with-colons", "--list-keys"], capture_output=True, text=True, env=ee).stdout.splitlines()
                if ln.startswith("fpr:")][0]
        osig = subprocess.run([*eg, "--faked-system-time", "20180601T120000", "--detach-sign", "--output", "-"], input=tar, capture_output=True,
                              env=ee, timeout=120, check=True).stdout
        oasc = subprocess.run([*eg, "--armor", "--export", ofpr], capture_output=True, env=ee, timeout=120, check=True).stdout
        subprocess.run(["gpgconf", "--homedir", eh, "--kill", "all"], env=base_env, capture_output=True, timeout=30)
        bb = Box(fixtures(sig=osig, sources=sources(tar, osig), key=oasc))
        check("end to end: a real key that expired after it signed is accepted",
              bb.go(p=dataclasses.replace(pins, fingerprint=ofpr))[0] == 0)

        print("a source that does not check builds nothing")
        tampered = tar + b"\0"
        cases = {
            "SHA-512 of the tarball differs from dist-git's (the signature on the original is still good)":
                (fixtures(tar=tampered), "not dist-git's"),
            "SHA-512 of the tarball differs from dist-git's, the signature and the .sig's hash are good":
                (fixtures(sources=sources(tar + b"x", sig)), "not dist-git's"),
            "SHA-512 of the .sig differs from dist-git's": (fixtures(sig=sig + b"\0"), "not dist-git's"),
            "dist-git's sources has no entry for the tarball": (fixtures(sources=sources(tar, sig).splitlines(True)[1]), "0 SHA512 entries"),
            "dist-git's sources lists the tarball twice": (fixtures(sources=sources(tar, sig) + sources(tar, sig).splitlines(True)[0]), "not one"),
            "dist-git's sources is not parseable": (fixtures(sources=b"garbage\n"), "not one"),
        }
        for label, (fx, word) in cases.items():
            bb = Box(fx)
            code, out, err = bb.go()
            check(label + ": exit 1, nothing built", code == 1 and out == "" and word in err and bb.nothing_built(), f"{code} {err}\n{bb.dnf_log()}")
        bad = other.sign(tar)
        bb = Box(fixtures(sig=bad, sources=sources(tar, bad)))
        code, out, err = bb.go()
        check("bad signature (the hashes match what dist-git lists, the signer is not the pinned key): exit 1, nothing built",
              code == 1 and "does not verify" in err and bb.nothing_built(), f"{code} {err}")
        flipped = bytearray(sig)
        flipped[-5] ^= 0xFF
        bb = Box(fixtures(sig=bytes(flipped), sources=sources(tar, bytes(flipped))))
        code, out, err = bb.go()
        check("a corrupted signature with matching hashes: exit 1, nothing built", code == 1 and bb.nothing_built(), f"{code} {err}")
        osig = other.sign(tar)
        bb = Box(fixtures(sig=osig, sources=sources(tar, osig), key=other.asc))
        code, out, err = bb.go()
        check("wrong fingerprint (Fedora's file holds another key, which did sign, hashes match): exit 1, nothing built",
              code == 1 and f"not the pinned {good.fpr}" in err and bb.nothing_built(), f"{code} {err}")
        bb = Box(fixtures(key=b"not a key\n"))
        check("a key file that is no key: exit 1, nothing built", bb.go()[0] == 1 and bb.nothing_built())
        wrong_pin = dataclasses.replace(pins, fingerprint="0" * 40)
        bb = Box(fixtures())
        code, out, err = bb.go(p=wrong_pin)
        check("everything fine but the pin names another fingerprint: refused (the pin, not the data, decides)",
              code == 1 and bb.nothing_built(), f"{code} {err}")
        for label, key in (("tarball", "tar"), ("signature", "sig"), ("sources file", "sources"), ("key file", "key")):
            bb = Box(fixtures(**{key: None}))
            code, out, err = bb.go()
            check(f"unreachable {label}: exit 1, says which URL, nothing built", code == 1 and "unreachable" in err and bb.nothing_built(), f"{code} {err}")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        try:
            bp.http_fetch(f"https://127.0.0.1:{port}/x")
            refused = ""
        except bp.Refused as exc:
            refused = str(exc)
        check("the real fetch of a closed port is Refused (loopback only)", "unreachable" in refused, refused)
        try:
            bp.http_fetch("http://example.invalid/x")
            refused = ""
        except bp.Refused as exc:
            refused = str(exc)
        check("the real fetch refuses a non-https URL before any connection", "not an https URL" in refused, refused)

        print("not here, and already here")
        for label, kw in (("debian", {"release": "ID=debian\n"}), ("fedora", {"release": "ID=fedora\n"}),
                          ("AGENT_FABRIC_PLATFORM=fedora over an almalinux os-release", {"platform": "fedora"}),
                          ("no os-release", {"release": ""}), ("root", {"euid": 0})):
            bb = Box(fixtures(), **kw)
            if label == "no os-release":
                os.unlink(bb.env.os_release)
            code, out, err = bb.go()
            check(f"{label}: exit 2, no fetch, nothing built", code == 2 and bb.calls == [] and out == "" and bb.nothing_built(), f"{code} {err}")
        bb = Box(fixtures())
        os.mkdir(os.path.join(bb.d, "no-qubes"))
        check("almalinux under a Qubes marker: exit 2", bb.go()[0] == 2 and bb.calls == [])
        check("an argument: exit 2", Box(fixtures()).go(["x"])[0] == 2)
        bb = Box(fixtures(), installed="1.6")
        code, out, err = bb.go()
        check("paperkey 1.6 on PATH: said, exit 0, nothing fetched, dnf never called",
              code == 0 and out == "paperkey 1.6 is already installed\n" and bb.calls == [] and bb.dnf_log() == [], f"{code} {out!r}")
        bb = Box(fixtures(), installed="1.5")
        code, out, err = bb.go()
        check("control: another version on PATH is built over", code == 0 and bb.calls != [] and "installed in" in out, f"{code} {err}")

        print("the removal, when the build does not go through")
        bb = Box(fixtures(), switches=("fail-check",))
        code, out, err = bb.go()
        removes = [ln for ln in bb.dnf_log() if ln.startswith("remove")]
        check("make check fails: exit 1, nothing installed, the packages the transaction added are still removed",
              code == 1 and "make check failed" in err and not os.path.exists(os.path.join(bb.bindir, "paperkey"))
              and len(removes) == 1 and bb.state() == AFTER_DNF, f"{code} {err}\n{bb.dnf_log()}")
        bb = Box(fixtures(), switches=("fail-install-after",))
        code, out, err = bb.go()
        check("a dnf install that fails after adding packages: exit 1, what it added is removed, nothing built",
              code == 1 and bb.state() == AFTER_DNF and not os.path.exists(os.path.join(bb.bindir, "paperkey")), f"{code} {err}\n{bb.state()}")
        bb = Box(fixtures(), switches=("fail-remove",))
        code, out, err = bb.go()
        check("a removal that fails: exit 1, the packages left behind are named",
              code == 1 and all(p in err for p in ADDED) and "left installed" in err, f"{code} {err}")
        bb = Box(fixtures(), switches=("remove-takes-bash",))
        code, out, err = bb.go()
        check("a removal that also took a package the host had: exit 1, names it",
              code == 1 and "also took packages the host had: bash.x86_64" in err, f"{code} {err}")
        bb = Box(fixtures())
        real_run = bp.run

        def interrupted(cmd, env, **kw):
            if cmd[:2] == ["make", "check"]:
                raise KeyboardInterrupt
            return real_run(cmd, env, **kw)

        bp.run = interrupted
        try:
            try:
                bb.go()
                raised = False
            except KeyboardInterrupt:
                raised = True
        finally:
            bp.run = real_run
        check("an interrupt during make check still removes what the transaction added, and is not swallowed",
              raised and bb.state() == AFTER_DNF and any(ln.startswith("remove") for ln in bb.dnf_log()), str(bb.state()))
    finally:
        shutil.rmtree(root, ignore_errors=True)

    print("test_build_paperkey:", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
