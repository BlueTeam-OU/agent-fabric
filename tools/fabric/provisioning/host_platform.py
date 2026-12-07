"""tools/fabric/provisioning/host_platform.py — the platform profile of the
machine provisioning runs on: what runtime/provisioning/platform/{detect,
packages,debian,fedora,fedora-qubes,debian-qubes}.sh held (agent-fabric
ADR-040 Wave 5, off shell). /etc/os-release decides the distribution, a
Qubes marker the deployment; $AGENT_FABRIC_PLATFORM names one explicitly (a
test, or a host the detection misreads).

CONTRACT, frozen from the shell
  detect(environ, os_release, qubes_markers) -> a profile name, or ""
      AGENT_FABRIC_PLATFORM wins, whatever it says; else ID and ID_LIKE of
      /etc/os-release: fedora* is fedora, almalinux* is almalinux, debian*,
      *debian* and ubuntu* are debian, anything else (or no file) is none
      (Rocky, RHEL and the rest of ID_LIKE=rhel included: one platform at a
      time, the owner's word of 2026-11-11); a Qubes marker (a
      /usr/share/qubes directory, QUBES_ENV_SOURCED set non-empty, a
      readable /etc/qubes-release) adds "-qubes" to fedora and debian; there
      is no almalinux-qubes profile, so AlmaLinux under a marker is none, not
      a plain almalinux that claims a root which persists. A name with no profile
      (AGENT_FABRIC_PLATFORM=x) is the unknown profile.
  profile(name) -> Profile(id, persists_across_reboot, pkg_install_hint,
      global_bashrc, sudo_group_note, packages)
  pkg_for(profile, tool) -> the package providing a tool of the fabric's
      host contract; a tool with no entry is its own name, and so is every
      tool on an unknown platform
  packages(profile) -> the sorted, de-duplicated package list the contract
      needs, less the tools the platform has no package for (no_package:
      almalinux has none for paperkey, measured on almalinux:10.2 against
      BaseOS, AppStream, CRB and EPEL 10; the host audit names it missing): what `packages.sh [platform]` printed, one per line (CI installs
      it before any Python runs it, so CI keeps asking a shell for it; see
      `python3 host_platform.py packages [platform]`)
  operator_packages(profile) -> the sorted packages of FABRIC_OPERATOR_TOOLS
      (what the operator's desktop needs on the host the deck is attached
      from: kitty, whose graphics protocol the deck draws the agents' avatars
      with; Ptyxis/VTE cannot). Not the host contract: no account's script
      calls them, and CI installs only the host list.
  operator_line(profile, template) -> what `packages --operator` prints:
      the ONE line the owner pastes in the template VM at first run
      (`<install command> <host packages> <operator packages>`), headed, in
      a Qubes AppVM, by the TemplateVM to paste it in (qubesdb-read
      /qubes-base-template when /type is AppVM); a template that cannot be
      read leaves the line alone, and says so on stderr

CLI  python3 host_platform.py detect                  print the profile name ("" is a blank line)
     python3 host_platform.py packages [platform]     one package per line; exit 2, with the
                                                 shell's message, on an unknown platform
     python3 host_platform.py packages --operator [platform]   the operator line instead
"""
from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field

# The fabric's host contract: what its hooks, scripts and provisioning call.
FABRIC_HOST_TOOLS = ("bash", "sudo", "ssh", "getent", "pgrep", "timeout", "flock", "stat", "sha256sum", "cmp", "useradd",
                     "usermod", "shred", "install", "curl", "python3", "node", "npm", "git", "gh", "jq", "gpg", "paperkey",
                     "openssl", "bwrap")
# bwrap is called by no hook or script of the fabric: review_check's sandbox (ADR-065 rule 3, review_mcp/sandbox.py) refuses every
# check without it, so a host lacking it is told at provisioning, not by a review that ran nothing.
# What the operator's desktop needs on the host the deck is attached from:
# kitty, for the graphics protocol the deck shows the agents' avatars with. Kept
# out of FABRIC_HOST_TOOLS on purpose: no account calls it, and CI installs
# that whole list in its containers.
FABRIC_OPERATOR_TOOLS = ("kitty",)
# A shared library the host contract needs, by the key its package map names it under -> the soname it must load. Not in
# FABRIC_HOST_TOOLS: CI proves that list with `command -v`, which a library has no answer to. pnpm 11's @pnpm/exe links
# libatomic.so.1, which AlmaLinux 10's plain install lacks (seen on the first real move, 2026-12-07: step 9 stopped).
FABRIC_HOST_LIBRARIES = {"libatomic": "libatomic.so.1"}
QUBESDB_TIMEOUT_S = 10


@dataclass(frozen=True)
class Profile:
    id: str
    persists_across_reboot: bool
    pkg_install_hint: str
    global_bashrc: str
    sudo_group_note: str
    install_cmd: str = ""
    packages: Mapping[str, str] = field(default_factory=dict)
    no_package: tuple[str, ...] = ()

    def pkg_for(self, tool: str) -> str:
        return self.packages.get(tool, tool)


UNKNOWN = Profile("unknown", True, "install with the distribution's package manager", "/etc/bashrc", "sudo: unknown platform")

# Fedora, a plain install.
FEDORA = Profile("fedora", True, "sudo dnf install", "/etc/bashrc", "sudo is the wheel group's", "sudo dnf install -y", {
    "git": "git-core", "node": "nodejs", "npm": "nodejs-npm", "gpg": "gnupg2", "ssh": "openssh-clients",
    "getent": "shadow-utils", "useradd": "shadow-utils", "usermod": "shadow-utils", "pgrep": "procps-ng",
    "timeout": "coreutils", "stat": "coreutils", "sha256sum": "coreutils", "shred": "coreutils", "install": "coreutils",
    "flock": "util-linux", "cmp": "diffutils", "bwrap": "bubblewrap"})

# AlmaLinux 10, a plain install (measured on almalinux:10.2, 2026-11-11). dnf
# and the Fedora names hold, but gh is in EPEL, not in BaseOS or AppStream, and
# so is kitty (the operator's): EPEL has to be enabled first, which is why the
# install command is two. paperkey is in no repository of the release: the
# contract lists it, the platform cannot install it, and the map says so
# rather than name a package dnf would refuse. python3 is 3.12 there; that
# is no floor: provisioning checks the pin, not the host's python3 (the owner's word, 2026-11-11).
ALMALINUX = Profile("almalinux", True, "sudo dnf install -y epel-release && sudo dnf install", "/etc/bashrc",
                    "sudo is the wheel group's", "sudo dnf install -y epel-release && sudo dnf install -y",
                    FEDORA.packages, ("paperkey",))

# Debian, and a derivative that says so in ID_LIKE.
DEBIAN = Profile("debian", True, "sudo apt-get install --no-install-recommends", "/etc/bash.bashrc",
                 "sudo is the sudo group's", "sudo apt-get install -y", {
    "node": "nodejs", "gpg": "gnupg", "ssh": "openssh-client", "getent": "libc-bin", "useradd": "passwd",
    "usermod": "passwd", "pgrep": "procps", "timeout": "coreutils", "stat": "coreutils", "sha256sum": "coreutils",
    "shred": "coreutils", "install": "coreutils", "flock": "util-linux", "cmp": "diffutils", "bwrap": "bubblewrap",
    "libatomic": "libatomic1"})

# A TemplateVM's AppVM under Qubes OS: only /home, /rw and /usr/local survive
# a reboot, so a package is installed in the TemplateVM, never here, and sudo
# reaches the operator through the `qubes` group (which role accounts are not
# in). The account records themselves (/etc/passwd and its siblings) and the
# linger flag are on the volatile root: persist-accounts snapshots them under
# /rw/config/agent-fabric/ and platform/qubes/agent-fabric-accounts.rc re-adds
# them at boot from /rw/config/rc.local.d (found 2026-09-17: fifteen accounts
# that had never met a reboot).
_QUBES_NOTE = "sudo is the qubes group's; role accounts are not in it (runtime/provisioning/moveto/README.md)"
PROFILES: dict[str, Profile] = {
    "fedora": FEDORA,
    "almalinux": ALMALINUX,
    "debian": DEBIAN,
    "fedora-qubes": Profile("fedora-qubes", False, "in the TemplateVM: sudo dnf install", FEDORA.global_bashrc,
                            _QUBES_NOTE, FEDORA.install_cmd, FEDORA.packages),
    "debian-qubes": Profile("debian-qubes", False, "in the TemplateVM: sudo apt-get install --no-install-recommends",
                            DEBIAN.global_bashrc, _QUBES_NOTE, DEBIAN.install_cmd, DEBIAN.packages),
}


def _os_release(path: str) -> tuple[str, str]:
    """ID and ID_LIKE of an os-release file; both empty when it cannot be read."""
    values = {"ID": "", "ID_LIKE": ""}
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                key, sep, rest = line.strip().partition("=")
                if sep and key in values:
                    values[key] = rest.strip().strip("\"'")
    except OSError:
        pass
    return values["ID"], values["ID_LIKE"]


def qubes_marker(environ: Mapping[str, str] | None = None, qubes_dir: str = "/usr/share/qubes",
                 qubes_release: str = "/etc/qubes-release") -> bool:
    """Whether the machine is a Qubes qube, from the markers alone, whatever distribution it is."""
    env = os.environ if environ is None else environ
    return bool(os.path.isdir(qubes_dir) or env.get("QUBES_ENV_SOURCED") or os.access(qubes_release, os.R_OK))


def detect(environ: Mapping[str, str] | None = None, *, os_release: str = "/etc/os-release",
           qubes_dir: str = "/usr/share/qubes", qubes_release: str = "/etc/qubes-release") -> str:
    env = os.environ if environ is None else environ
    if env.get("AGENT_FABRIC_PLATFORM"):
        return env["AGENT_FABRIC_PLATFORM"]
    ident, like = _os_release(os_release)
    qubes = "-qubes" if qubes_marker(env, qubes_dir, qubes_release) else ""
    text = f"{ident} {like}"
    if text.startswith("fedora"):
        return "fedora" + qubes
    if text.startswith("almalinux"):
        return "" if qubes else "almalinux"
    if text.startswith(("debian", "ubuntu")) or "debian" in text:
        return "debian" + qubes
    return ""


def profile(name: str) -> Profile:
    return PROFILES.get(name, UNKNOWN)


def packages(prof: Profile) -> list[str]:
    return sorted({prof.pkg_for(t) for t in (*FABRIC_HOST_TOOLS, *FABRIC_HOST_LIBRARIES) if t not in prof.no_package})


def absent_libraries() -> list[str]:
    """The keys of FABRIC_HOST_LIBRARIES this host cannot load: asked of the dynamic loader itself, the only
    answer that is what pnpm will get (a file under /usr/lib64 is not)."""
    import ctypes
    absent = []
    for key, soname in FABRIC_HOST_LIBRARIES.items():
        try:
            ctypes.CDLL(soname)
        except OSError:
            absent.append(key)
    return absent


def split_missing(prof: Profile, absent: list[str]) -> tuple[list[str], list[str]]:
    """The absent tools as (the sorted packages to install, the tools the
    platform has no package for): dnf is never asked for what it lacks."""
    return (sorted({prof.pkg_for(t) for t in absent if t not in prof.no_package}),
            [t for t in absent if t in prof.no_package])


def operator_packages(prof: Profile) -> list[str]:
    return sorted({prof.pkg_for(t) for t in FABRIC_OPERATOR_TOOLS})


def _qubesdb(key: str) -> str:
    """One qubesdb key; empty when the command is missing, slow, or fails —
    unknown stays unknown, never a guessed template."""
    try:
        r = subprocess.run(["qubesdb-read", key], capture_output=True, text=True, timeout=QUBESDB_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def template_name(prof: Profile) -> str:
    """The TemplateVM this AppVM is built from; empty outside a Qubes AppVM
    (and where Qubes will not say)."""
    if not prof.id.endswith("-qubes") or _qubesdb("/type") != "AppVM":
        return ""
    return _qubesdb("/qubes-base-template")


def operator_line(prof: Profile, template: str = "") -> str:
    line = " ".join([prof.install_cmd, *packages(prof), *operator_packages(prof)])
    if not template:
        return line + "\n"
    return (f"In the TemplateVM {template} (Qubes menu: {template} > Terminal), paste once, then shut it down and restart this qube:\n"
            f"  {line}\n")


def main(argv: list[str] | None = None, environ: Mapping[str, str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    env = dict(os.environ if environ is None else environ)
    if argv[:1] == ["detect"]:
        print(detect(env))
        return 0
    if argv[:1] == ["packages"]:
        operator = argv[1:2] == ["--operator"]
        rest = argv[2:] if operator else argv[1:]
        if rest and rest[0]:
            env["AGENT_FABRIC_PLATFORM"] = rest[0]
        prof = profile(detect(env))
        if prof.id == "unknown":
            print("packages.sh: unknown platform (AGENT_FABRIC_PLATFORM=fedora|fedora-qubes|almalinux|debian|debian-qubes)", file=sys.stderr)
            return 2
        if operator:
            template = template_name(prof)
            if prof.id.endswith("-qubes") and not template:
                print("packages.sh: no TemplateVM name from qubesdb (not an AppVM here, or qubesdb-read failed): the line alone",
                      file=sys.stderr)
            print(operator_line(prof, template), end="")
            return 0
        print("\n".join(packages(prof)))
        return 0
    print("usage: host_platform.py detect | packages [--operator] [platform]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
