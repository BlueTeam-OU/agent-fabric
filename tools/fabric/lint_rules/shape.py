"""tools/fabric/lint_rules/shape.py — the repository's shape: bash size, the host registry and the candidate roles.
A part of tools/fabric/lint.py, the entry point."""
from __future__ import annotations

import ipaddress
import json
import os
import re
import sys
from typing import Any

from .base import _git, _tracked, lint_environ, roots
from .schema import load_schema, validate_json


# Retired by ADR-040 A 2026-10-11 ("the 150-line threshold is gone"); kept for the
# importers that still name it.
BASH_LINE_LIMIT = 160
# An engine list beside its checker, not instance data: it stays when policies/ moves (ADR-045, move-plan §1).
ALLOWLIST = "tools/fabric/bash-allowlist.json"
ALLOWLIST_BEFORE_STEP_A = "policies/bash-allowlist.json"


BASH_SHEBANG = re.compile(r"^#!.*\b(bash|sh)\b")


def _is_bash(path: str) -> bool:
    if path.endswith((".sh", ".bash")):
        return True
    try:
        with open(path, "rb") as fh:
            first = fh.readline(200).decode("utf-8", "replace")
    except OSError:
        return False
    return bool(BASH_SHEBANG.match(first))


FORWARDER_CODE_LINES = 12
# A compound command starts a line, follows an operator (; & | ( { !) or a
# reserved word that takes a command list (then, else, elif, do, time).
_LEAD = r"(?:^|[;&|({!]\s*|\b(?:then|else|elif|do|time)\s+)"
_LOOP = re.compile(_LEAD + r"(?:for|while|until)\s")
_CASE = re.compile(_LEAD + r"case\s")
SECTIONS = ("stays", "ports")


def forwarder_shape(path: str) -> tuple[bool, str]:
    """ADR-040 §5 rule 1's forwarder by its shape: at most 12 lines of code
    (comments, blank lines and the shebang not counted), no loop and no
    case. (True, "") or (False, what it has instead)."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        code = [l.strip() for l in fh if l.strip() and not l.lstrip().startswith("#")]
    why = []
    if len(code) > FORWARDER_CODE_LINES:
        why.append(f"{len(code)} lines of code")
    if any(_LOOP.search(l) for l in code):
        why.append("a loop")
    if any(_CASE.search(l) for l in code):
        why.append("a case")
    return (not why, ", ".join(why))


def _sections(doc: dict) -> dict[str, dict]:
    return {s: (doc.get(s) or {}) if isinstance(doc.get(s) or {}, dict) else {} for s in SECTIONS}


def bash_shape_findings(root: str, base_ref: str = "origin/main") -> list[str]:
    """ADR-040 §5 rule 2 (A 2026-10-11): a tracked bash file (.sh, .bash, or
    a first line naming bash or sh) is either a forwarder by rule 1's shape
    or on tools/fabric/bash-allowlist.json: `stays`, the closed pre-Python list,
    each entry with its reason, whose every addition is a finding; or
    `ports`, the files not yet ported, each naming its batch, which only
    shrinks. An entry whose file is gone or no longer bash is stale; a
    `ports` entry whose file now has the forwarder's shape is ported.
    Additions are judged against the list as the branch forked from it; a
    base without the list, or without that section, judges none (the
    commit that introduces it)."""
    listed_path = os.path.join(root, ALLOWLIST)
    try:
        doc = json.load(open(listed_path, encoding="utf-8"))
    except FileNotFoundError:
        doc = {}
    except ValueError as e:
        return [f"{ALLOWLIST}: not JSON ({e})"]
    findings = []
    if "scripts" in doc:
        findings.append(f"{ALLOWLIST}: `scripts` is the retired 160-line list; the sections are "
                        "`stays` and `ports` (ADR-040 §5 rule 2)")
    sec = _sections(doc)
    for name, entries in sec.items():
        for rel, why in sorted(entries.items()):
            if not (isinstance(why, str) and why.strip()):
                findings.append(f"{ALLOWLIST}: {name} entry {rel} gives no "
                                f"{'reason' if name == 'stays' else 'batch'}")
    bash = {}
    for rel in _tracked(root):
        full = os.path.join(root, rel)
        if os.path.isfile(full) and not os.path.islink(full) and _is_bash(full):
            bash[rel] = forwarder_shape(full)
    for rel, (ok, why) in sorted(bash.items()):
        if ok or rel in sec["stays"] or rel in sec["ports"]:
            continue
        findings.append(f"{rel}: bash that is not a forwarder ({why}) and not on {ALLOWLIST} — "
                        f"write it in Python, or as a forwarder of at most {FORWARDER_CODE_LINES} lines of code with "
                        "no loop and no case (ADR-040 §5 rules 1, 2)")
    for name in SECTIONS:
        for rel in sorted(sec[name]):
            if rel not in bash:
                findings.append(f"{ALLOWLIST}: {name} entry {rel} is gone or not bash — remove it")
            elif name == "ports" and bash[rel][0]:
                findings.append(f"{ALLOWLIST}: {rel} has the forwarder's shape now — it is "
                                "ported; remove its ports entry")
    # The list as the branch forked from it, not as the base stands now: a
    # branch behind main still lists what main has since ported away, and
    # against main's tip those read as additions (review of #70). Without
    # a merge base (a ref with no common history) the ref itself.
    mb = _git().run(root, "merge-base", "HEAD", base_ref, check=False, timeout=60)
    since = mb.stdout.strip() if mb.returncode == 0 and mb.stdout.strip() else base_ref
    # A base from before ADR-045 step A holds the list at its old path.
    for at in (ALLOWLIST, ALLOWLIST_BEFORE_STEP_A):
        base = _git().run(root, "show", f"{since}:{at}", check=False, timeout=60)
        if base.returncode == 0:
            break
    if base.returncode == 0:
        try:
            before_doc = json.loads(base.stdout)
        except ValueError:
            before_doc = None
        if isinstance(before_doc, dict):
            for name in SECTIONS:
                if name not in before_doc:
                    continue
                before = set(_sections(before_doc)[name])
                for rel in sorted(set(sec[name]) - before):
                    rule = ("the pre-Python list is closed" if name == "stays" else "the ports list only shrinks")
                    findings.append(f"{ALLOWLIST}: {name} entry {rel} is added; {rule} "
                                    "(ADR-040 §5 rule 2)")
    return findings


# The name lint.py and older callers import (ADR-040's first, 160-line form).
bash_size_findings = bash_shape_findings


def host_registry_findings(root: str) -> list[str]:
    """runtime/hosts/registry.json: a host id is its short hostname, so ids
    are unique by construction and an ssh destination reaches one host;
    exactly one host is the coordinator's (ssh null); hostexec reaches the host it runs on directly, and refuses
    another whose ssh is null (ADR-010 §2, A 2026-12-05); a
    placement names a known host. Placement is where an account is, never
    who it is — the schema forbids anything else in a host entry."""
    findings: list[str] = []
    path = roots.hosts_registry(environ=lint_environ())
    if not os.path.exists(path):
        return findings
    where = "runtime/hosts/registry.json"
    try:
        reg = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{where}: does not parse ({exc})"]
    schema = load_schema(root, os.path.join("runtime", "hosts", "schema"), "hosts")
    if schema:
        findings += validate_json(schema, reg, where)
        if findings:
            return findings
    hosts = reg.get("hosts") or {}
    local = [h for h, e in hosts.items() if e.get("ssh") is None]
    if len(local) != 1:
        findings.append(f"{where}: exactly one host has ssh null (the coordinator's host); found {len(local)}: {', '.join(sorted(local)) or 'none'}")
    seen: dict[str, str] = {}
    for hid, e in sorted(hosts.items()):
        dest = e.get("ssh")
        if dest is None:
            continue
        if dest in seen:
            findings.append(f"{where}: hosts {seen[dest]} and {hid} share the ssh destination {dest!r}; one destination is one host")
        seen[dest] = hid
    findings += one_operator_findings(where, reg)
    findings += coordinator_findings(where, reg)
    # Two hosts pinned at one sshd address would put two hosts' keys on one
    # known_hosts pattern, and ssh would accept either for both (ADR-048).
    at: dict[str, str] = {}
    for hid, e in sorted(hosts.items()):
        sshd = e.get("sshd")
        if not isinstance(sshd, dict):
            continue
        addr = f"{sshd.get('address')}:{sshd.get('port')}"
        if addr in at:
            findings.append(f"{where}: hosts {at[addr]} and {hid} share the sshd address {addr}; one known_hosts pattern is one host")
        at[addr] = hid
    # The schema's pattern only shapes the field; persist_host_settings.py opens the firewall from it and refuses what
    # IPv4Network(strict=True) refuses, so lint holds the same reading. A /0 admits every source: it is spelled "any",
    # where the owner's word for it is recorded (ADR-064 rule 1), never as an address that looks narrower than it is.
    # The key is the carrier roster module's, as persist_host_settings reads it: a generic file names no managed project.
    # By path, the module alone: importing it runs the carrier package's __init__, which is not fenced, so lint would
    # execute a contributor's code (#941 review §2 item 1); roster.py itself is on CONTRIBUTOR_NEVER.
    import importlib.util  # noqa: PLC0415 — only this check needs the carrier's roster
    spec = importlib.util.spec_from_file_location(
        "fabric_lint_carrier_roster",
        os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "gzcoord", "carrier", "roster.py"))
    roster = sys.modules.get(spec.name)
    if roster is None:
        roster = importlib.util.module_from_spec(spec)
        # Registered before it runs: its dataclasses look their module up there.
        sys.modules[spec.name] = roster
        try:
            spec.loader.exec_module(roster)
        except BaseException:
            del sys.modules[spec.name]
            raise
    admit_key = roster.ADMIT_KEY
    for hid, e in sorted(hosts.items()):
        admit = e.get(admit_key)
        if not isinstance(admit, str) or admit == "any":
            continue
        try:
            net = ipaddress.IPv4Network(admit, strict=True)
        except ValueError as exc:
            findings.append(f"{where}: host {hid}'s {admit_key} {admit!r} is not an IPv4 address or a CIDR without host bits ({exc})")
            continue
        if net.prefixlen == 0:
            findings.append(f"{where}: host {hid}'s {admit_key} {admit!r} admits every source; write \"any\" (ADR-064 rule 1)")
    placement = reg.get("placement") or {}
    for login, hid in sorted(placement.items()):
        if hid not in hosts:
            findings.append(f"{where}: placement of {login!r} names host {hid!r}, which is not registered")
    # A login's kind (ADR-044 §5 rule 1): human or agent, and only for a placed login.
    kinds = reg.get("kinds", {})
    if not isinstance(kinds, dict):
        findings.append(f"{where}: kinds is not an object of login -> kind")
        kinds = {}
    for login, kind in sorted(kinds.items()):
        if kind not in ("agent", "human"):
            findings.append(f"{where}: kinds[{login!r}] is {kind!r}; a kind is agent or human")
        if login not in placement:
            findings.append(f"{where}: kinds names {login!r}, which is not placed")
    return findings


def agentd_unit_findings(root: str) -> list[str]:
    """runtime/control/agent-fabric-agentd.service (ADR-040 Wave 8, s8):
    bootstrap installs it as it is on every account, so a file with no
    ExecStart, two, or one that does not run the control agent is refused
    here first, where one commit can fix it."""
    import agentd_unit  # tools/fabric, on the path lint.py set
    where = os.path.join("runtime", "control", "agent-fabric-agentd.service")
    try:
        text = open(os.path.join(root, where), encoding="utf-8").read()
    except FileNotFoundError:
        # Required, not optional: bootstrap exits 1 without the unit.
        return [f"{where}: is missing (bootstrap installs it on every account)"]
    except (OSError, ValueError) as exc:
        return [f"{where}: cannot be read ({exc})"]
    starts = [ln for ln in text.splitlines() if ln.startswith("ExecStart=")]
    if len(starts) != 1:
        return [f"{where}: has {len(starts)} ExecStart lines, not one"]
    if agentd_unit.implementation_of(text) != "python":
        return [f"{where}: ExecStart does not run tools/fabric/control/agentd.py ({starts[0][:80]})"]
    return []


def candidate_role_findings(catalog: dict[str, Any] | None,
                            taxonomy_roles: dict[str, set[str]]) -> list[str]:
    """`candidate: true` in the catalogue means the role has not yet proved
    it carries its own weight. The proof is structural, not remembered
    (architect-cto's proposal, narrowed by the owner, 2026-09-18): a
    project's taxonomy binds the role AND a login named for it is placed
    on a host (runtime/hosts/registry.json). Such a role is not a
    candidate; the flag must go in the same change that made it true."""
    if not catalog:
        return []
    path = roots.hosts_registry(environ=lint_environ())
    try:
        placement = (json.load(open(path, encoding="utf-8")).get("placement") or {})
    except (OSError, ValueError):
        return []
    bound: dict[str, list[str]] = {}
    for pid, roles in taxonomy_roles.items():
        for rid in roles:
            bound.setdefault(rid, []).append(pid)
    out: list[str] = []
    for r in catalog.get("roles", []) or []:
        if not isinstance(r, dict) or not r.get("candidate"):
            continue
        rid = r.get("id") or ""
        logins = sorted(l for l in placement if l == rid or l.startswith(rid + "-"))
        if rid in bound and logins:
            out.append(f"identities/roles/catalog.json: role {rid!r} is a candidate, yet "
                       f"{', '.join(sorted(bound[rid]))} binds it and {', '.join(logins)} holds it — "
                       "a proved role; drop `candidate`")
    return out


def operator_shim_findings(root: str) -> list[str]:
    """Every symlink at an instance-data path the move left behind (ADR-045 step B) points at that path under
    operator/ and nowhere else. Old-path readers and the arm boundary trust the link, so a retargeted one
    would read foreign data as the operator's. Read from the index, never the filesystem: a link in the
    checkout that is not committed is not what main will hold."""
    r = _git().run(root, "ls-files", "-s", "-z", check=False, timeout=60)
    if r.returncode != 0:
        return []
    entries = [e.split("\t", 1) for e in r.stdout.split("\0") if "\t" in e]
    if not any(path.startswith("operator/") for _, path in entries):
        return []   # a fixture laid out as the old layout: no shim to hold
    moving = {"/".join(item) for item in roots._MOVING}
    # Held: the move list, the projects/<id> links, and any other link whose operator/ twin is in the index
    # (identities/agents: the move left it a link though the list names only its README, #692 F19). The
    # index, not the list, says what the move left behind.
    stored = {path for _, path in entries if path.startswith("operator/")}
    twins = stored | {"/".join(p.split("/")[:i]) for p in stored for i in range(2, p.count("/") + 1)}
    out: list[str] = []
    for meta, path in entries:
        mode, sha = meta.split()[:2]
        parts = path.split("/")
        held = path in moving or (parts[0] == "projects" and len(parts) == 2) or f"operator/{path}" in twins
        if mode != "120000" or path.startswith("operator/") or not held:
            continue
        want = "../" * (len(parts) - 1) + "operator/" + path
        target = _git().run(root, "cat-file", "blob", sha, check=False, timeout=60).stdout
        if target != want:
            out.append(f"{path}: a symlink to {target!r}, where it must point at {want!r} (the operator's copy)")
    return out


# A host that holds more than one agent has exactly one operator, an agent of its own named operator-<host id>
# (the owner, 2026-12-02; ADR-010 rule 14). The registry's one `operator` string already makes it one; this holds
# the "own agent" half. A host listed here keeps its present operator until its own agent replaces it, and its entry
# goes in the commit that names that agent: an entry for a registered host that no longer needs it (down to one agent,
# or already compliant) is a finding, so none outlives its need there. Nothing here stops an entry being added; that
# is a reviewed commit to this file like any other.
# Empty since develop-qzapp's operator became operator-develop-qzapp (j1218); fabric-h2's had already (#757).
OPERATOR_TRANSITION: dict[str, str] = {}


def coordinator_findings(where: str, reg: dict) -> list[str]:
    """The `coordinator` entry (ADR-009 rule 10): the schema holds the address's and the key's shape; here the address's host
    is a registered host, and an address that is also a host's operator carries that host's key, because one sender
    verifies against one key (agentd.operator_keys)."""
    entry = reg.get("coordinator")
    if not isinstance(entry, dict):
        return []
    hosts = reg.get("hosts") or {}
    address = entry.get("address")
    if not isinstance(address, str) or "/" not in address:
        return []
    host, login = address.split("/", 1)
    if host not in hosts:
        return [f"{where}: coordinator {address!r} names host {host!r}, which is not registered"]
    own = hosts[host]
    operator = own.get("operator", "user")
    if operator == login and own.get("operator_key") not in (None, entry.get("key")):
        return [f"{where}: coordinator {address!r} is also host {host}'s operator with another operator_key; one address verifies against one key"]
    return []


def one_operator_findings(where: str, reg: dict, transition: dict[str, str] | None = None) -> list[str]:
    transition = OPERATOR_TRANSITION if transition is None else transition
    findings: list[str] = []
    # A placed person (kinds: human, ADR-044) is not an agent and does not make a host multi-agent.
    kinds = reg.get("kinds") or {}
    placed: dict[str, int] = {}
    for login, host in (reg.get("placement") or {}).items():
        if kinds.get(login) != "human":
            placed[host] = placed.get(host, 0) + 1
    # A listed host absent from the registry is not taken as stale: the list is engine code and another deployment's
    # registry (ADR-045) has none of these hosts, so absence says nothing about this one's.
    for hid, e in sorted((reg.get("hosts") or {}).items()):
        operator, own = e.get("operator"), f"operator-{hid}"
        if operator == own:
            if hid in transition:
                findings.append(f"{where}: host {hid}'s operator is {own} now; drop its OPERATOR_TRANSITION entry (lint_rules/shape.py)")
            continue
        if placed.get(hid, 0) < 2:
            if hid in transition:
                findings.append(f"{where}: host {hid} holds {placed.get(hid, 0)} agent(s), so rule 14 does not reach it; drop its "
                                f"OPERATOR_TRANSITION entry (lint_rules/shape.py)")
            continue
        if transition.get(hid) == operator:
            continue
        findings.append(f"{where}: host {hid} holds {placed[hid]} agents, so its operator is an agent of its own named "
                        f"{own}, not {operator!r} (ADR-010 rule 14)")
    return findings
