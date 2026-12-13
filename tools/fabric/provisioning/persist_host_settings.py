#!/usr/bin/env python3
"""tools/fabric/provisioning/persist_host_settings.py — make the host settings the fabric needs, from the committed source of
their value, and make them come back after a reboot the way this platform needs. Root, via sudo, on the host; idempotent; run by
`bin/fabric-host <host> persist` after persist_accounts.py (the same rule, for the lease directory, is that step's).

    persist_host_settings.py

Four settings: the reserved ports, the firewall's admission of the roster's range, the journal's per-account storage, and the account
memory quota (below).

The reserved ports: net.ipv4.ip_local_reserved_ports must cover the roster's port_range
(the carrier's roster, carrier_install.ROSTER_REL, the only source: agent-fabric ADR-064 rules 1 and 2). An outgoing connection takes any port of the
ephemeral range as its source, and a carrier daemon cannot bind a port one took (EADDRINUSE); `fabric-ctl <login> <carrier>-start`
refuses a host whose setting does not cover the range.

Now: a live value that does not cover the range gets the range ADDED to it — a reservation someone else made is kept — and is read
back; a value that still does not cover it is a failure. A value that cannot be read or parsed is not added to (what it holds is
unknown, and writing would drop it), and is a failure.

Across a reboot: where the root does not persist (host_platform: persists_across_reboot False, a Qubes AppVM) the boot script
$AGENT_FABRIC_RC_LOCAL_D/agent-fabric-<carrier>.rc, 0755, which at boot ADDS the range to whatever the value is then; where it
does, /etc/sysctl.d/90-agent-fabric-<carrier>.conf. Each is generated from the range, rewritten only when its content or mode
differs, replaced whole (a temporary file and a rename), so a crash leaves the previous file or the new one. The other platform's
file is left alone. The sysctl.d file carries the live value with the range added, because the last file for the key wins at boot: one sorting
after ours wins over it, so whoever adds another reservation there must list the range too, and a reservation made
only after this step ran is in the file once the step runs again. A value that cannot be read gets no such file.

The firewall (agent-fabric ADR-064 rule 1, A 2026-11-27): this host's entry in the hosts registry (roots.hosts_registry in
the operator clone beside the checkout this file is in, roots.checkout_operator: run by sudo as root, it has no login's clone;
AGENT_FABRIC_HOSTS_REGISTRY first; the entry's id is the short hostname,
identity.current_host) says who the carrier's wildcard listeners may be reached by.
  neither the address nor the admit field (gzcoord.carrier.roster ADDRESS_KEY, ADMIT_KEY)   nothing to admit: one line, no
                              firewall-cmd run
  admit "any"                 the roster's port_range, TCP, as a port in the firewalld zone of the interface the default route
                              (<proc>/net/route) uses
  admit <ip|cidr>             the same range as a rich rule limited to that source (IPv4; a CIDR with host bits is refused)
Each is made live and permanent, only where it is not already (already admitted: one line, no write), then read back; a read-back
that disagrees is a failure. Never wider than the field: "any" is never added for an address. An address without
an admit, a value that is none of these, or an entry that cannot be found is a failure, not "nothing to admit".
Only firewalld is driven. A host whose firewalld is not running, whose firewall-cmd is absent or fails, or that has nftables or
iptables only, is a FAILURE with nothing changed: its profiles listen on the wildcard and its firewall state is unknown. An
admission an earlier, different range made is not removed by this step.

The journal (j196, found on fabric-h2, AlmaLinux 10, 2026-11-29: `journalctl --user` as an account said "No journal files were
opened due to insufficient permissions"; Fedora, where it works, creates /var/log/journal and RHEL's family does not): journald's
Storage=auto keeps the journal on /run only where /var/log/journal is absent, and EL does not create it. Each account's own records
(SplitMode=uid, the default, named anyway) are written to user-<uid>.journal with a read ACL for that uid only where journald can
set it on persistent storage, which is the state Fedora is in. So, on a platform whose root persists, this step writes
$AGENT_FABRIC_JOURNALD_D/90-agent-fabric-journal.conf (Storage=persistent, SplitMode=uid), makes the journal directory
(root:systemd-journal 2755: the group is the directory's owner, no account is added to it by this step; whether the host has
put members in it is not checked), and restarts systemd-journald when it wrote or made something or when journald has not opened
persistent storage for this machine-id (<dir>/<machine-id> absent: a restart that failed last time is retried, not forgotten),
then asks it to flush (`journalctl --flush`: a restart alone leaves it on /run, measured on fabric-h2 with systemd 257) and reads that
directory back. No group is given to any account.
Where the root does not persist (a Qubes AppVM, whose /etc is volatile and whose journal works) one line says it is left alone.
The cause is the likely one, not measured on the host from here: the step reads back that its file and directory are as written.

The account memory quota (agent-fabric ADR-010 §5 rule 15, A 2026-12-08, j1362): MemoryMax=<account_memory_max> on every
user-<uid>.slice, from `hosts.<this host>.account_memory_max` in host-load.json (the operator's policies/ in the clone beside this
checkout, roots.checkout_operator, as for the registry; AGENT_FABRIC_HOST_LOAD first; ADR-045), as the drop-in
$AGENT_FABRIC_SYSTEMD_D/user-.slice.d/50-agent-fabric-memory.conf: `[Slice]` and MemoryMax only. Never MemoryHigh (with swap full,
throttling stalls every process of the account, its session with the build) and never systemd-oomd (its swap rule kills a whole
harness unit): rule 15 says why, and this step neither writes the one nor touches the other. The value is `<n>`, `<n>K|M|G|T`
(systemd's units, 1024-based); anything else, "infinity" included, is a failure, not a cap.
  Across a reboot: where the root persists (host_platform) the drop-in is the persistence. Where it does not (a Qubes AppVM, /etc
  is volatile) the boot script $AGENT_FABRIC_RC_LOCAL_D/agent-fabric-memory.rc, 0755, writes the same drop-in, reloads systemd and
  runs set-property --runtime on every running account slice at boot (lingering accounts' slices run before it); the drop-in is also written now, which is what makes the setting live. Files are replaced whole and only when they differ.
  Now: the live memory.max of every running user-<uid>.slice (<AGENT_FABRIC_CGROUP_ROOT>/user.slice/user-<uid>.slice/memory.max) is
  read; a slice that does not already hold the value gets `systemctl daemon-reload`, and is read again; one that still does not gets
  `systemctl set-property --runtime user-<uid>.slice MemoryMax=<value>` (--runtime: the drop-in stays the only persistent copy), and is
  read again. A slice that does not read back as the value, or whose memory.max cannot be read, is a failure. The line says which
  of the two applied it. MEASURED: nothing on the host from here (no root in a session): whether daemon-reload alone applies a
  drop-in to a running slice is NOT measured, hence the per-slice fallback, decided by the read-back and never assumed; the owner's
  first run on develop-qzapp is the measurement, and the live-check records it. NOT measured either: a reboot with the cap persisted.
  A host without the value (no entry, or no field): one line, nothing written, and a drop-in or boot script of ours from before is
  removed, then systemd reloaded; a running slice keeps its live value until its next set-property or the reboot (not measured
  otherwise). A policy that cannot be read is a failure with nothing changed, not "no value".

CONTRACT
  argv    none; any is a usage line on stderr, exit 2
  env     AGENT_FABRIC_PROC_ROOT (/proc), AGENT_FABRIC_RC_LOCAL_D (/rw/config/rc.local.d),
          AGENT_FABRIC_SYSCTL_D (/etc/sysctl.d), AGENT_FABRIC_JOURNALD_D (/etc/systemd/journald.conf.d),
          AGENT_FABRIC_JOURNAL_DIR (/var/log/journal), AGENT_FABRIC_MACHINE_ID (/etc/machine-id), AGENT_FABRIC_PLATFORM (host_platform), AGENT_FABRIC_HOSTS_REGISTRY, AGENT_FABRIC_HOST_LOAD (the policy), AGENT_FABRIC_SYSTEMD_D (/etc/systemd/system),
          AGENT_FABRIC_CGROUP_ROOT (/sys/fs/cgroup), PATH
          (firewall-cmd, systemctl; the only variable a child gets besides LC_ALL=C)
  stdout  one line per setting: what was found and what was done
  stderr  every failure, as `persist-host-settings: <why>`
  exit    0 done (also: already so); 1 the roster or the live value cannot be read, the value is not covered after the write,
          the firewall cannot be read or set or does not read back as admitted, the journal settings cannot be written or journald not restarted, the account memory policy cannot be read, the cgroup root is not the unified hierarchy, the value is invalid, the drop-in
          cannot be written or a running slice does not read back as the value, or the boot file cannot be installed — a failed install IS counted, it is the whole point of the step (unlike
          persist_accounts' boot script); 2 usage
"""
from __future__ import annotations

import grp
import ipaddress
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Mapping

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from control import carrier_install  # noqa: E402
from gzcoord.carrier import CARRIER_NAME, roster  # noqa: E402
from provisioning import host_platform  # noqa: E402
import roots  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "runtime"))
import identity  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
KEY = "net.ipv4.ip_local_reserved_ports"
# <carrier> is gzcoord.carrier.CARRIER_NAME; the owner's hand copy of the boot script has this name, so the install replaces it.
RC_NAME = f"agent-fabric-{CARRIER_NAME}.rc"
SYSCTL_NAME = f"90-agent-fabric-{CARRIER_NAME}.conf"
FIREWALL_TIMEOUT_S = 30
DEFAULT_PATH = "/usr/sbin:/usr/bin:/sbin:/bin"


def _say(text: str) -> None:
    print(f"persist-host-settings: {text}", file=sys.stderr)


def _text(spans: list[tuple[int, int]]) -> str:
    """The kernel's text for these spans, merged: overlapping or adjacent ones are one."""
    merged: list[list[int]] = []
    for lo, hi in sorted(spans):
        if merged and lo <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    return ",".join(str(lo) if lo == hi else f"{lo}-{hi}" for lo, hi in merged)


def rc_script(low: int, high: int) -> str:
    return f"""#!/bin/sh
# agent-fabric: reserve the carrier roster's ports ({low}-{high}) away from outgoing connections, after every boot.
#
# Generated by tools/fabric/provisioning/persist_host_settings.py from the carrier roster's port_range
# (agent-fabric ADR-064 rule 1); `fabric-host <host> persist` rewrites it when the roster's range changes. A Qubes AppVM's
# /etc is volatile, so a sysctl.d file would not survive: /rw/config/rc.local.d does. The range is ADDED to whatever the value
# is at this point of the boot, never written over it.
f=/proc/sys/net/ipv4/ip_local_reserved_ports
cur=$(cat "$f") || exit 1
exec sysctl -w "{KEY}=${{cur:+$cur,}}{low}-{high}"
"""


def sysctl_conf(spans: list[tuple[int, int]]) -> str:
    """The whole value, not the range alone: systemd-sysctl applies the files in lexical order and the last one for a key wins, so
    a file of the range alone would drop what an earlier file reserved (the live value, which they made, is in `spans`)."""
    return (f"# agent-fabric: reserve the carrier roster's ports away from outgoing connections (agent-fabric ADR-064 rule 1).\n"
            f"# Generated by tools/fabric/provisioning/persist_host_settings.py from the carrier roster and the value live at the time.\n"
            f"{KEY} = {_text(spans)}\n")


def _install(path: str, content: str, mode: int) -> bool:
    """The file with this content and mode, replaced whole; True when it had to be written."""
    try:
        with open(path, encoding="utf-8") as fh:
            if fh.read() == content and (os.stat(path).st_mode & 0o7777) == mode:
                return False
    except (OSError, UnicodeDecodeError):
        pass
    os.makedirs(os.path.dirname(path), mode=0o755, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".install-", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return True


def _write_live(proc_root: str, text: str) -> None:
    with open(os.path.join(proc_root, carrier_install.RESERVED_PORTS_REL), "w", encoding="ascii") as fh:
        fh.write(text)


def _reserve(env: Mapping[str, str], low: int, high: int) -> int:
    proc_root = env.get("AGENT_FABRIC_PROC_ROOT") or "/proc"
    rcd = env.get("AGENT_FABRIC_RC_LOCAL_D") or "/rw/config/rc.local.d"
    sysctl_d = env.get("AGENT_FABRIC_SYSCTL_D") or "/etc/sysctl.d"
    prof = host_platform.profile(host_platform.detect(env))
    rc = 0
    final: list[tuple[int, int]] | None = None     # the live value once it covers the range
    try:
        spans = carrier_install.read_reserved_ports(proc_root)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        _say(f"the live {KEY} cannot be read ({e}); not written over")
        spans = None
        rc = 1
    if spans is not None:
        if carrier_install.ports_covered(spans, low, high):
            print(f"{KEY}: {low}-{high} already covered")
            final = spans
        else:
            try:
                _write_live(proc_root, _text([*spans, (low, high)]))
                after = carrier_install.read_reserved_ports(proc_root)
            except (OSError, UnicodeDecodeError, ValueError) as e:
                _say(f"{KEY} could not be set and read back ({e})")
                after = None
            if after is not None and carrier_install.ports_covered(after, low, high):
                print(f"{KEY}: {low}-{high} added, now {_text(after)}")
                final = after
            else:
                if after is not None:
                    _say(f"{KEY} does not cover {low}-{high} after the write")
                rc = 1
    if prof.persists_across_reboot:
        if final is None:
            _say(f"{os.path.join(sysctl_d, SYSCTL_NAME)} not installed: the value it would carry is not known")
            return 1
        path, content, mode = os.path.join(sysctl_d, SYSCTL_NAME), sysctl_conf(final), 0o644
    else:
        path, content, mode = os.path.join(rcd, RC_NAME), rc_script(low, high), 0o755
    try:
        wrote = _install(path, content, mode)
        print(f"{path}: {'written' if wrote else 'already as it should be'}")
    except OSError as e:
        _say(f"{path} could not be installed ({e}); the setting would not survive a reboot")
        rc = 1
    return rc


class FirewallError(Exception):
    pass


def _fw(env: Mapping[str, str], *args: str, ok: tuple[int, ...] = (0,)) -> tuple[int, str]:
    """firewall-cmd with an argument list, a bound and a minimal environment. (exit status, stdout), the status one of `ok`;
    absent, hung or any other status is a FirewallError, so a query's "no" (status 1) is never confused with a failed run."""
    try:
        r = subprocess.run(["firewall-cmd", *args], env={"PATH": env.get("PATH") or DEFAULT_PATH, "LC_ALL": "C"},
                           capture_output=True, text=True, timeout=FIREWALL_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
    except FileNotFoundError:
        raise FirewallError("firewall-cmd is not installed: only firewalld is driven (a host with nftables or iptables only is "
                            "refused, nothing changed)") from None
    except subprocess.TimeoutExpired:
        raise FirewallError(f"firewall-cmd {' '.join(args)} did not answer in {FIREWALL_TIMEOUT_S} s") from None
    except OSError as e:
        raise FirewallError(f"firewall-cmd cannot be run ({e})") from None
    if r.returncode not in ok:
        detail = (r.stderr or r.stdout).strip().splitlines()
        raise FirewallError(f"firewall-cmd {' '.join(args)} exited {r.returncode}" + (f": {detail[0]}" if detail else ""))
    return r.returncode, r.stdout.strip()


def default_route_interface(proc_root: str) -> str:
    """The interface of the default route with the lowest metric, from <proc>/net/route. Absent or unparseable is an error: the
    zone to open is then unknown."""
    path = os.path.join(proc_root, "net", "route")
    try:
        with open(path, encoding="ascii") as fh:
            rows = [line.split() for line in fh.read().splitlines()[1:] if line.strip()]
        best = [(int(r[6]), r[0]) for r in rows if r[1] == "00000000" and r[7] == "00000000" and int(r[3], 16) & 1]
    except (OSError, UnicodeDecodeError, ValueError, IndexError) as e:
        raise FirewallError(f"the default route cannot be read from {path} ({e.__class__.__name__}): the zone to open is unknown") from None
    if not best:
        raise FirewallError(f"{path} has no default route: the zone to open is unknown")
    return min(best)[1]


def _zone(env: Mapping[str, str], proc_root: str) -> str:
    iface = default_route_interface(proc_root)
    # firewalld answers an interface no zone claims with "no zone" and exit status 2 (measured on fabric-h2, firewalld 2.4.0,
    # 2026-11-28), not 0: accepting only 0 here made the default-zone branch unreachable.
    rc, zone = _fw(env, f"--get-zone-of-interface={iface}", ok=(0, 2))
    if rc == 2 or zone in ("", "no zone"):
        # An interface no zone claims is in the default zone, which is where firewalld applies its traffic.
        _, zone = _fw(env, "--get-default-zone")
    if not zone or " " in zone:
        raise FirewallError(f"the zone of {iface} is not known (firewall-cmd said {zone!r})")
    return zone


def _admission(admit: object, low: int, high: int) -> tuple[str, str]:
    """(firewall-cmd option suffix, the value): `port` or `rich-rule`, from the entry's admit field."""
    ports = str(low) if low == high else f"{low}-{high}"
    if admit == "any":
        return "port", f"{ports}/tcp"
    if isinstance(admit, str):
        try:
            net = ipaddress.IPv4Network(admit, strict=True)
        except ValueError:
            net = None
        if net is not None:
            return "rich-rule", f'rule family="ipv4" source address="{admit}" port port="{ports}" protocol="tcp" accept'
    raise FirewallError(f"{roster.ADMIT_KEY} {admit!r} is neither \"any\" nor an IPv4 address or CIDR without host bits")


def host_entry(env: Mapping[str, str], root: str, host: str) -> Mapping[str, object]:
    path = roots.hosts_registry(root=roots.checkout_operator(root, env), environ=env)
    try:
        with open(path, encoding="utf-8") as fh:
            entry = json.load(fh)["hosts"][host]
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError) as e:
        raise FirewallError(f"the entry of host {host} in the hosts registry {path} cannot be read ({e.__class__.__name__}): "
                            "whether this host admits anyone is unknown") from None
    if not isinstance(entry, dict):
        raise FirewallError(f"the entry of host {host} in {path} is not an object")
    return entry


def _admit(env: Mapping[str, str], root: str, low: int, high: int) -> int:
    proc_root = env.get("AGENT_FABRIC_PROC_ROOT") or "/proc"
    try:
        entry = host_entry(env, root, identity.current_host())
        admit, address = entry.get(roster.ADMIT_KEY), entry.get(roster.ADDRESS_KEY)
        if admit is None and address is None:
            print(f"firewall: neither {roster.ADDRESS_KEY} nor {roster.ADMIT_KEY}: nothing to admit")
            return 0
        if admit is None:
            raise FirewallError(f"{roster.ADDRESS_KEY} is set and {roster.ADMIT_KEY} is not: the profiles listen on the wildcard and "
                                "nobody is said to be admitted")
        kind, value = _admission(admit, low, high)
        _fw(env, "--state")        # 252 and every other status: firewalld is not running, which is a failure
        zone = _zone(env, proc_root)
        have = {perm: _fw(env, *(["--permanent"] if perm else []), f"--zone={zone}", f"--query-{kind}={value}", ok=(0, 1))[0] == 0
                for perm in (False, True)}
        if all(have.values()):
            print(f"firewall: {value} already admitted in zone {zone}, live and permanent")
            return 0
        for perm, there in have.items():
            if not there:
                _fw(env, *(["--permanent"] if perm else []), f"--zone={zone}", f"--add-{kind}={value}")
        for perm in (False, True):
            if _fw(env, *(["--permanent"] if perm else []), f"--zone={zone}", f"--query-{kind}={value}", ok=(0, 1))[0] != 0:
                raise FirewallError(f"{value} is not admitted in zone {zone} {'permanently' if perm else 'live'} after the write")
        print(f"firewall: {value} admitted in zone {zone}, live and permanent (from {admit})")
        return 0
    except FirewallError as e:
        _say(f"firewall: {e}")
        return 1


JOURNAL_CONF_NAME = "90-agent-fabric-journal.conf"
JOURNAL_CONF = """# agent-fabric: each account reads its own journal (j196). Generated by tools/fabric/provisioning/persist_host_settings.py.
# Storage=auto stays on /run where /var/log/journal is absent, which is every EL host until someone makes it.
[Journal]
Storage=persistent
SplitMode=uid
"""
JOURNAL_GROUP = "systemd-journal"
MACHINE_ID = re.compile(r"[0-9a-f]{32}")


def _journal_gid() -> int:
    return grp.getgrnam(JOURNAL_GROUP).gr_gid


def _journal(env: Mapping[str, str]) -> int:
    prof = host_platform.profile(host_platform.detect(env))
    if not prof.persists_across_reboot:
        print(f"journal: this platform's root does not persist ({prof.id}): left as it is")
        return 0
    conf_d = env.get("AGENT_FABRIC_JOURNALD_D") or "/etc/systemd/journald.conf.d"
    jdir = env.get("AGENT_FABRIC_JOURNAL_DIR") or "/var/log/journal"
    path = os.path.join(conf_d, JOURNAL_CONF_NAME)
    try:
        changed = _install(path, JOURNAL_CONF, 0o644)
        made = not os.path.isdir(jdir)
        if made:
            os.makedirs(jdir, mode=0o2755, exist_ok=True)
        os.chmod(jdir, 0o2755)    # makedirs' mode is masked by the umask
        os.chown(jdir, -1, _journal_gid())
    except (OSError, KeyError) as e:
        _say(f"journal: {path} or {jdir} could not be made ({e.__class__.__name__}: {e}): accounts cannot read their own journal")
        return 1
    if not os.path.isdir(jdir) or not os.path.isfile(path):
        _say(f"journal: {path} or {jdir} is not there after the write")
        return 1
    try:
        with open(env.get("AGENT_FABRIC_MACHINE_ID") or "/etc/machine-id", encoding="ascii") as fh:
            machine = fh.read().strip()
    except (OSError, UnicodeDecodeError) as e:
        _say(f"journal: the machine id cannot be read ({e.__class__.__name__}): whether journald opened its storage is unknown")
        return 1
    # machine-id(5) is 32 lowercase hex digits; a looser test let "." or ".." name an existing directory as "journald's storage".
    if not MACHINE_ID.fullmatch(machine):
        _say("journal: the machine id is empty or malformed: whether journald opened its storage is unknown")
        return 1
    opened = os.path.join(jdir, machine)
    if not (changed or made) and os.path.isdir(opened):
        print(f"journal: {path} and {jdir} already as they should be")
        return 0
    child_env = {"PATH": env.get("PATH") or DEFAULT_PATH, "LC_ALL": "C"}
    # A restart alone leaves journald on /run/log/journal (systemd 257, AlmaLinux 10, fabric-h2): it opens /var/log/journal only
    # on a flush request, which the boot-time systemd-journal-flush.service sends and a restart does not.
    for argv in (["systemctl", "restart", "systemd-journald"], ["journalctl", "--flush"]):
        try:
            r = subprocess.run(argv, env=child_env, capture_output=True, text=True, timeout=FIREWALL_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            _say(f"journal: {' '.join(argv[:2])} could not be run ({e.__class__.__name__}): the setting is live only after a restart and a flush")
            return 1
        if r.returncode != 0:
            detail = (r.stderr or r.stdout).strip().splitlines()
            _say(f"journal: {' '.join(argv)} exited {r.returncode}" + (f": {detail[0]}" if detail else ""))
            return 1
    if not os.path.isdir(opened):
        _say(f"journal: systemd-journald restarted and flushed and did not open {opened}: accounts still have no journal of their own")
        return 1
    print(f"journal: {'written ' + path + ', ' if changed else ''}{'made ' + jdir + ', ' if made else ''}systemd-journald restarted and flushed, {opened} opened")
    return 0


MEMORY_POLICY = "host-load.json"
MEMORY_DROPIN_REL = os.path.join("user-.slice.d", "50-agent-fabric-memory.conf")
MEMORY_RC_NAME = "agent-fabric-memory.rc"
MEMORY_MIN_BYTES = 1024 ** 2
MEMORY_VALUE = re.compile(r"([0-9]+)([KMGT]?)")
SLICE_DIR = re.compile(r"user-[0-9]+\.slice")
SYSTEMCTL_TIMEOUT_S = 60


class MemoryError_(Exception):
    pass


def account_memory_max(env: Mapping[str, str], root: str, host: str) -> str | None:
    """This host's account_memory_max, None when the host has no entry or no field (no cap, by the policy's own statement). A policy
    that cannot be read or is the wrong shape is an error: whether the host is capped is then unknown."""
    path = env.get("AGENT_FABRIC_HOST_LOAD") or roots.policy(MEMORY_POLICY, root=roots.checkout_operator(root, env))
    try:
        with open(path, encoding="utf-8") as fh:
            hosts = json.load(fh).get("hosts", {})
        entry = hosts.get(host, {})
        value = entry.get("account_memory_max")
    except (OSError, UnicodeDecodeError, ValueError, AttributeError) as e:
        raise MemoryError_(f"{path} cannot be read as a policy ({e.__class__.__name__}): whether {host} has an account memory cap is unknown") from None
    if value is not None and not isinstance(value, str):
        raise MemoryError_(f"account_memory_max of {host} in {path} is {json.dumps(value)}, not a string like \"12G\"")
    return value


def memory_bytes(value: str) -> int:
    m = MEMORY_VALUE.fullmatch(value)
    if m is None:
        raise MemoryError_(f"account_memory_max {value!r} is not <n> or <n>K|M|G|T (\"infinity\" is no cap, and is not written)")
    n = int(m.group(1)) * 1024 ** ("KMGT".index(m.group(2)) + 1 if m.group(2) else 0)
    # Below a page the kernel stores 0 pages, and a cap of 0 kills every process of every account; "12" for "12G" is the typo this
    # catches, and nothing an account could run in fits under 1 MiB (review of #831, F6).
    if n < MEMORY_MIN_BYTES:
        raise MemoryError_(f"account_memory_max {value!r} is {n} bytes, under the {MEMORY_MIN_BYTES} floor: a forgotten unit letter?")
    return n


def memory_dropin(value: str) -> str:
    return ("# agent-fabric: the account quota (ADR-010 §5 rule 15, A 2026-12-08). Generated by\n"
            "# tools/fabric/provisioning/persist_host_settings.py from account_memory_max in host-load.json. MemoryMax only: no MemoryHigh.\n"
            f"[Slice]\nMemoryMax={value}\n")


def memory_rc_script(value: str, dropin: str) -> str:
    # `value` is validated (digits and one unit letter) and `dropin` is a path of ours: neither can carry shell syntax.
    return f"""#!/bin/sh
# agent-fabric: the account memory quota ({value} MemoryMax per user slice), after every boot (ADR-010 §5 rule 15).
#
# Generated by tools/fabric/provisioning/persist_host_settings.py from account_memory_max in host-load.json. A Qubes AppVM's /etc
# is volatile, so the drop-in is made here, at boot; /rw/config/rc.local.d is what persists.
d='{os.path.dirname(dropin)}'
rc=0
mkdir -p "$d" || exit 1
printf '%s\\n' '[Slice]' 'MemoryMax={value}' > "$d/.50-agent-fabric-memory.tmp" || exit 1
mv "$d/.50-agent-fabric-memory.tmp" "$d/{os.path.basename(dropin)}" || exit 1
systemctl daemon-reload || exit 1
# Lingering accounts' slices are already running when this runs (agent-fabric-accounts.rc enables linger first), and whether a reload
# alone reaches a running slice is not measured: say the value to each, as persist_host_settings.py does where a read-back disagrees.
for s in /sys/fs/cgroup/user.slice/user-[0-9]*.slice; do
    [ -d "$s" ] || continue
    systemctl set-property --runtime "${{s##*/}}" 'MemoryMax={value}' || rc=1
done
exit $rc
"""


def _systemctl(env: Mapping[str, str], *args: str) -> None:
    try:
        r = subprocess.run(["systemctl", *args], env={"PATH": env.get("PATH") or DEFAULT_PATH, "LC_ALL": "C"}, capture_output=True,
                           text=True, timeout=SYSTEMCTL_TIMEOUT_S, stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise MemoryError_(f"systemctl {' '.join(args)} could not be run ({e.__class__.__name__})") from None
    if r.returncode != 0:
        detail = (r.stderr or r.stdout).strip().splitlines()
        raise MemoryError_(f"systemctl {' '.join(args)} exited {r.returncode}" + (f": {detail[0]}" if detail else ""))


def _unlink(path: str) -> bool:
    try:
        os.unlink(path)
    except FileNotFoundError:
        return False
    return True


def _slices(env: Mapping[str, str]) -> list[tuple[str, str]]:
    """(unit, memory.max path) of every running account slice."""
    root = env.get("AGENT_FABRIC_CGROUP_ROOT") or "/sys/fs/cgroup"
    # cgroup v1 and hybrid hosts keep user.slice elsewhere: a missing one there would read as "no slices", a silent pass (review of #831, F2).
    if not os.path.exists(os.path.join(root, "cgroup.controllers")):
        raise MemoryError_(f"{root} is not the unified cgroup hierarchy (no cgroup.controllers): memory.max cannot be read back")
    base = os.path.join(root, "user.slice")
    try:
        names = sorted(n for n in os.listdir(base) if SLICE_DIR.fullmatch(n))
    except FileNotFoundError:
        return []
    except OSError as e:
        raise MemoryError_(f"{base} cannot be listed ({e.__class__.__name__}): which account slices run is unknown") from None
    return [(n, os.path.join(base, n, "memory.max")) for n in names]


def _wrong(slices: list[tuple[str, str]], want: int) -> list[str]:
    """The slices whose memory.max is not `want`; one that cannot be read is an error, never a pass. The kernel keeps the limit in
    pages and shows pages * page size, so a byte count that is not a page multiple reads back rounded down (review of #831, F1)."""
    want -= want % os.sysconf("SC_PAGE_SIZE")
    bad = []
    for unit, path in slices:
        try:
            with open(path, encoding="ascii") as fh:
                have = fh.read().strip()
        except (OSError, UnicodeDecodeError) as e:
            raise MemoryError_(f"{path} cannot be read ({e.__class__.__name__}): the cap of {unit} is unknown") from None
        if have != str(want):
            bad.append(unit)
    return bad


def _memory(env: Mapping[str, str], root: str) -> int:
    prof = host_platform.profile(host_platform.detect(env))
    systemd_d = env.get("AGENT_FABRIC_SYSTEMD_D") or "/etc/systemd/system"
    rcd = env.get("AGENT_FABRIC_RC_LOCAL_D") or "/rw/config/rc.local.d"
    dropin, rc_path = os.path.join(systemd_d, MEMORY_DROPIN_REL), os.path.join(rcd, MEMORY_RC_NAME)
    try:
        value = account_memory_max(env, root, identity.current_host())
        if value is None:
            gone = [p for p in (dropin, *(() if prof.persists_across_reboot else (rc_path,))) if _unlink(p)]
            if gone:
                _systemctl(env, "daemon-reload")
            print("account memory: this host has no account_memory_max: no cap written" +
                  (f"; removed {', '.join(gone)} and reloaded systemd (a running slice keeps its live value)" if gone else ""))
            return 0
        want = memory_bytes(value)
        wrote = _install(dropin, memory_dropin(value), 0o644)
        if not prof.persists_across_reboot:
            wrote = _install(rc_path, memory_rc_script(value, dropin), 0o755) or wrote
        slices = _slices(env)
        bad = _wrong(slices, want)
        how = []
        if bad:
            _systemctl(env, "daemon-reload")
            how.append("daemon-reload")
            bad = _wrong(slices, want)
            for unit in bad:
                _systemctl(env, "set-property", "--runtime", unit, f"MemoryMax={value}")
            if bad:
                how.append(f"set-property --runtime on {len(bad)} of {len(slices)}")
            bad = _wrong(slices, want)
        if bad:
            raise MemoryError_(f"{', '.join(bad)} does not read back memory.max {want} after {' and '.join(how)}")
    except (MemoryError_, OSError) as e:
        _say(f"account memory: {e}")
        return 1
    print(f"account memory: MemoryMax={value} ({want}) on {len(slices)} running user slice(s), read back as memory.max; "
          f"{'applied by ' + ' then '.join(how) if how else 'already so'}; "
          f"{dropin}{' and ' + rc_path if not prof.persists_across_reboot else ''} {'written' if wrote else 'already as it should be'}")
    return 0


def run(environ: Mapping[str, str] | None = None, root: str = ROOT) -> int:
    """All four settings always run: a host whose ports cannot be reserved still gets its firewall admission, and the reverse."""
    env = os.environ if environ is None else environ
    try:
        low, high = carrier_install.roster_port_range(root)
    except carrier_install.InstallError as e:
        _say(str(e))
        return 1
    return max(_reserve(env, low, high), _admit(env, root, low, high), _journal(env), _memory(env, root))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        _say("usage: persist_host_settings.py (no arguments)")
        return 2
    return run()


if __name__ == "__main__":
    sys.exit(main())
