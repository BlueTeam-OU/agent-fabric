#!/usr/bin/env python3
"""tools/fabric/provisioning/host_platform.py: the detection and the package
lists the platform/*.sh scripts held (their differential check against the
shell, 0 differences over the first four platforms and the unknown one, is the
source of the literal lists below; while the shell stays for CI's bare
container and ssh-operator.sh, the last case here keeps the two together). Plain script: prints ok/FAIL, exit 1
on any failure."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from provisioning import host_platform as hp  # noqa: E402

TOOL = os.path.join(HERE, "tools", "fabric", "provisioning", "host_platform.py")
FEDORA = ("bash bubblewrap coreutils curl diffutils gh git-core gnupg2 jq libatomic nodejs nodejs-npm openssh-clients openssl paperkey procps-ng "
          "python3 shadow-utils sudo util-linux").split()
# gh is EPEL's, paperkey has no package on EL10 (measured on almalinux:10.2): left out, not guessed.
ALMALINUX = [p for p in FEDORA if p != "paperkey"]
DEBIAN = ("bash bubblewrap coreutils curl diffutils gh git gnupg jq libatomic1 libc-bin nodejs npm openssh-client openssl paperkey passwd procps "
          "python3 sudo util-linux").split()


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    with tempfile.TemporaryDirectory() as t:
        none = os.path.join(t, "no-qubes")

        def det(release: str | None, env: dict | None = None, qubes: bool = False) -> str:
            path = os.path.join(t, "os-release")
            if release is None:
                path = os.path.join(t, "absent")
            else:
                with open(path, "w") as fh:
                    fh.write(release)
            marker = t if qubes else none
            return hp.detect(env or {}, os_release=path, qubes_dir=marker, qubes_release=os.path.join(t, "no-release"))

        print("detect")
        check("fedora", det('ID=fedora\n') == "fedora")
        check("debian, ubuntu, and a derivative that says it is like debian",
              det('ID=debian\n') == "debian" and det('ID=ubuntu\nID_LIKE=debian\n') == "debian"
              and det('ID=mint\nID_LIKE="ubuntu debian"\n') == "debian")
        check("almalinux, from the os-release of AlmaLinux 10.2 as H2 reads it",
              det('ID="almalinux"\nID_LIKE="rhel centos fedora"\n') == "almalinux" and det('ID=almalinux\n') == "almalinux")
        check("Rocky, RHEL and CentOS (ID_LIKE=rhel) stay unknown: one platform at a time",
              det('ID="rocky"\nID_LIKE="rhel centos fedora"\n') == "" and det('ID="rhel"\nID_LIKE="fedora"\n') == ""
              and det('ID="centos"\nID_LIKE="rhel fedora"\n') == "")
        check("AlmaLinux under a Qubes marker is unknown, not a plain almalinux that persists",
              det('ID=almalinux\n', qubes=True) == "" and det('ID=almalinux\n', {"QUBES_ENV_SOURCED": "1"}) == "")
        check("a distribution the fabric has no profile for is blank, and so is no file", det('ID=arch\n') == "" and det(None) == "")
        check("a Qubes marker adds -qubes (the directory)", det('ID=fedora\n', qubes=True) == "fedora-qubes"
              and det('ID=debian\n', qubes=True) == "debian-qubes")
        check("…QUBES_ENV_SOURCED set non-empty is one, set empty is not",
              det('ID=fedora\n', {"QUBES_ENV_SOURCED": "1"}) == "fedora-qubes" and det('ID=fedora\n', {"QUBES_ENV_SOURCED": ""}) == "fedora")
        check("AGENT_FABRIC_PLATFORM wins, whatever it says", det('ID=fedora\n', {"AGENT_FABRIC_PLATFORM": "debian"}) == "debian"
              and det('ID=fedora\n', {"AGENT_FABRIC_PLATFORM": "x"}) == "x")
        al = hp.profile("almalinux")
        check("the almalinux profile: dnf, /etc/bashrc, wheel, persists, two-step EPEL install",
              al.id == "almalinux" and al.persists_across_reboot and al.global_bashrc == "/etc/bashrc" and "wheel" in al.sudo_group_note
              and al.install_cmd == "sudo dnf install -y epel-release && sudo dnf install -y")
        check("every profile's install hint is a command prefix the audit can print before the packages (no prose)",
              all("(" not in pr.pkg_install_hint for pr in hp.PROFILES.values()) and al.pkg_install_hint.endswith("&& sudo dnf install"))
        miss = hp.split_missing(al, ["gh", "paperkey", "git"])
        check("a tool with no package is split from the packages to install; other profiles split nothing",
              miss == (["gh", "git-core"], ["paperkey"])
              and hp.split_missing(hp.profile("fedora"), ["paperkey"]) == (["paperkey"], []))
        # bwrap is review_check's sandbox (ADR-065 rule 3); the control is paperkey above, which an almalinux host cannot install.
        check("bwrap is in the host contract and every profile installs it as bubblewrap",
              "bwrap" in hp.FABRIC_HOST_TOOLS and all(pr.pkg_for("bwrap") == "bubblewrap" and "bwrap" not in pr.no_package
                                                      for pr in hp.PROFILES.values() if pr.id != "unknown")
              and hp.split_missing(al, ["bwrap"]) == (["bubblewrap"], []))
        # libatomic: pnpm 11 needs it, AlmaLinux 10 lacks it; a library is checked by loading it, never by `command -v`.
        check("libatomic is a library of the contract, packaged per platform, and not a tool CI asks `command -v` of",
              hp.FABRIC_HOST_LIBRARIES == {"libatomic": "libatomic.so.1"} and "libatomic" not in hp.FABRIC_HOST_TOOLS
              and "libatomic" in hp.packages(al) and "libatomic1" in hp.packages(hp.profile("debian"))
              and hp.split_missing(al, ["libatomic"]) == (["libatomic"], []))
        saved = hp.FABRIC_HOST_LIBRARIES
        try:
            hp.FABRIC_HOST_LIBRARIES = {"libc": "libc.so.6", "nolib": "libfabric-no-such-library.so.9"}
            check("a library the loader cannot load is absent, one it can is not (positive control: libc)",
                  hp.absent_libraries() == ["nolib"])
        finally:
            hp.FABRIC_HOST_LIBRARIES = saved
        import importlib
        hs = importlib.import_module("provisioning.host_steps")
        one = hs.audit("almalinux", "1", al.pkg_install_hint, "24", [], unpackaged=["paperkey"])
        both = hs.audit("almalinux", "1", al.pkg_install_hint, "24", ["gh"], unpackaged=["paperkey"])
        check("the audit never says 'present' while a tool is missing, and asks dnf only for packages",
              "present" not in one and "lacks paperkey" in one and "dnf" not in one
              and "lacks gh: sudo dnf install -y epel-release && sudo dnf install gh\n" in both and "no package provides paperkey" in both
              and "present" in hs.audit("fedora", "1", "x", "24", []))
        rooted = hs.audit("almalinux", "1", al.pkg_install_hint, "24", [], unpackaged=["paperkey"], root="/srv/af/")
        check("a tool with no package is told to the operator as the build command, with the checkout's path where the worker has it",
              "build it: /usr/local/bin/fabric-python -I runtime/provisioning/platform/build_paperkey.py\n" in one
              and "build it: /usr/local/bin/fabric-python -I /srv/af/runtime/provisioning/platform/build_paperkey.py\n" in rooted
              and "by hand" not in one and "build it: /usr/local/bin/fabric-python -I" in both
              and os.path.isfile(os.path.join(HERE, hs.UNPACKAGED_BUILD["paperkey"])))
        check("an unpackaged tool with no build script is still 'install … by hand'",
              "install foo by hand" in hs.audit("almalinux", "1", "x", "24", [], unpackaged=["foo"]))
        check("a name with no profile is the unknown profile", hp.profile("x").id == "unknown")

        def sh_det(release: str, env: dict) -> str:
            path = os.path.join(t, "sh-os-release")
            with open(path, "w") as fh:
                fh.write(release)
            r = subprocess.run(["bash", "-c", '. "$1"; echo "$PLATFORM"', "_", os.path.join(HERE, "runtime", "provisioning", "platform", "detect.sh")],
                               capture_output=True, text=True, timeout=60, env={"PATH": os.environ.get("PATH", ""), "AGENT_FABRIC_OS_RELEASE": path, **env})
            return r.stdout.strip()
        alma = 'ID="almalinux"\nID_LIKE="rhel centos fedora"\n'
        check("the shell detection agrees: almalinux under a marker and Rocky are unknown, fedora is fedora (QUBES_ENV_SOURCED, the same mark)",
              sh_det(alma, {"QUBES_ENV_SOURCED": "1"}) == "" and sh_det('ID=rocky\nID_LIKE="rhel fedora"\n', {}) == ""
              and sh_det('ID=fedora\n', {"QUBES_ENV_SOURCED": "1"}) == "fedora-qubes")
        if not os.path.isdir("/usr/share/qubes") and not os.access("/etc/qubes-release", os.R_OK):
            check("…and without a marker almalinux is almalinux", sh_det(alma, {}) == "almalinux")
        else:
            print("  skip …and without a marker almalinux is almalinux (this machine carries a Qubes marker; CI runs it)")

        print("packages")
        for name, want in (("fedora", FEDORA), ("fedora-qubes", FEDORA), ("almalinux", ALMALINUX), ("debian", DEBIAN), ("debian-qubes", DEBIAN)):
            r = subprocess.run([sys.executable, "-I", TOOL, "packages", name], capture_output=True, text=True, timeout=60)
            check(f"{name}: the sorted list, one per line", r.returncode == 0 and r.stdout.split("\n")[:-1] == want, r.stdout + r.stderr)
        for name in ("fedora", "fedora-qubes", "almalinux", "debian", "debian-qubes"):
            sh = subprocess.run(["bash", os.path.join(HERE, "runtime", "provisioning", "platform", "packages.sh"), name],
                                capture_output=True, text=True, timeout=60, env={"PATH": os.environ.get("PATH", "")})
            py = subprocess.run([sys.executable, "-I", TOOL, "packages", name], capture_output=True, text=True, timeout=60)
            check(f"{name}: the shell CI still asks (packages.sh, before any Python exists there) prints the same list",
                  sh.returncode == 0 and sh.stdout == py.stdout, sh.stdout + sh.stderr)
        print("packages --operator")
        sh_tool = os.path.join(HERE, "runtime", "provisioning", "platform", "packages.sh")
        stub = os.path.join(t, "bin")
        os.makedirs(stub)
        for tag, key_type, template in (("ok", "AppVM", "fedora-43-develop"), ("tmpl", "TemplateVM", "x")):
            os.makedirs(os.path.join(stub, tag))
            qdb = os.path.join(stub, tag, "qubesdb-read")
            with open(qdb, "w") as fh:
                fh.write(f'#!/bin/sh\ncase "$1" in /type) echo {key_type};; /qubes-base-template) echo {template};; *) exit 1;; esac\n')
            os.chmod(qdb, 0o755)
        empty = os.path.join(t, "empty")
        os.makedirs(empty)
        # Only what packages.sh calls, so a real qubesdb-read on the machine running the suite is not found.
        for tool in ("bash", "timeout", "sort", "awk", "tr", "dirname", "readlink", "env", "cat"):
            os.symlink(shutil.which(tool), os.path.join(empty, tool))

        def both(args: list[str], path: str) -> tuple[subprocess.CompletedProcess, subprocess.CompletedProcess]:
            env = {"PATH": f"{path}:{empty}"}
            return (subprocess.run(["bash", sh_tool, "--operator", *args], capture_output=True, text=True, timeout=60, env=env),
                    subprocess.run([sys.executable, "-I", TOOL, "packages", "--operator", *args], capture_output=True, text=True,
                                   timeout=60, env=env))
        for name, want, cmd in (("fedora", FEDORA, "sudo dnf install -y"),
                                  ("almalinux", ALMALINUX, "sudo dnf install -y epel-release && sudo dnf install -y"), ("debian", DEBIAN, "sudo apt-get install -y")):
            sh, py = both([name], empty)
            line = f"{cmd} {' '.join(want)} kitty\n"
            check(f"{name}: one line, the install command, the host list, then the operator's (shell and Python agree)",
                  sh.stdout == line and py.stdout == line and sh.returncode == py.returncode == 0 and sh.stderr == py.stderr == "",
                  sh.stdout + sh.stderr + py.stdout + py.stderr)
        sh, py = both(["fedora-qubes"], os.path.join(stub, "ok"))
        want = ("In the TemplateVM fedora-43-develop (Qubes menu: fedora-43-develop > Terminal), paste once, then shut it down "
                f"and restart this qube:\n  sudo dnf install -y {' '.join(FEDORA)} kitty\n")
        check("an AppVM: the TemplateVM named, the line under it", sh.stdout == want and py.stdout == want, sh.stdout + py.stdout + sh.stderr)
        sh, py = both(["debian-qubes"], os.path.join(stub, "tmpl"))
        line = f"sudo apt-get install -y {' '.join(DEBIAN)} kitty\n"
        check("a Qubes platform that is not an AppVM, or whose template cannot be read: the line alone, said on stderr",
              sh.stdout == line == py.stdout and "no TemplateVM name" in sh.stderr and "no TemplateVM name" in py.stderr,
              sh.stdout + sh.stderr + py.stderr)
        sh, py = both(["fedora-qubes"], empty)
        check("…the same with qubesdb-read absent",
              sh.stdout.endswith(" kitty\n") and sh.stdout.count("\n") == 1 and sh.stdout == py.stdout and sh.returncode == py.returncode == 0,
              sh.stdout + sh.stderr)
        sh, py = both(["nope"], empty)
        check("an unknown platform under --operator: exit 2, nothing on stdout",
              sh.returncode == py.returncode == 2 and sh.stdout == py.stdout == "")
        default = subprocess.run([sys.executable, "-I", TOOL, "packages", "fedora"], capture_output=True, text=True, timeout=60)
        check("without --operator the output is unchanged: no kitty, one package per line",
              "kitty" not in default.stdout and default.stdout.split("\n")[:-1] == FEDORA)
        check("the operator list is not the host contract (CI installs the host list whole)",
              "kitty" not in hp.FABRIC_HOST_TOOLS and hp.FABRIC_OPERATOR_TOOLS == ("kitty",)
              and hp.operator_packages(hp.profile("fedora")) == ["kitty"] and hp.operator_packages(hp.profile("debian-qubes")) == ["kitty"])
        r = subprocess.run([sys.executable, "-I", TOOL, "packages", "nope"], capture_output=True, text=True, timeout=60)
        check("an unknown platform: exit 2, nothing on stdout, the choices on stderr",
              r.returncode == 2 and r.stdout == "" and "unknown platform" in r.stderr and "almalinux" in r.stderr, r.stderr)
        r = subprocess.run([sys.executable, "-I", TOOL, "frob"], capture_output=True, text=True, timeout=60)
        check("an unknown command: usage, exit 2", r.returncode == 2 and "usage:" in r.stderr, r.stderr)
        r = subprocess.run([sys.executable, "-I", TOOL, "detect"], capture_output=True, text=True, timeout=60,
                           env={"AGENT_FABRIC_PLATFORM": "fedora-qubes", "PATH": os.environ.get("PATH", "")})
        check("detect on the command line prints the name", r.returncode == 0 and r.stdout == "fedora-qubes\n", r.stdout + r.stderr)

    print("test_host_platform:", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
