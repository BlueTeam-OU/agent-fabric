#!/usr/bin/env python3
"""tools/fabric/gzcoord/carrier/roster.py (ADR-064 rules 1-3) with real
OpenPGP keys made in scratch homes (tests/signing_fixture.py): a row counts
only when its login signed what `identity show` printed with the signing
subkey of the committed key AND the lineage's root countersigned the row;
every other shape renders nothing; the rendered config.yaml allowlists the
other valid rows and nothing else. Plain script: prints ok/FAIL, exit 1 on
any failure."""
from __future__ import annotations

import collections
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from gzcoord.carrier import roster as R  # noqa: E402
from signing_fixture import drop_key, make_agent_key, make_key  # noqa: E402

fails = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n{detail}"))
    fails += 0 if ok else 1


def b58(raw: bytes) -> str:
    n, out = int.from_bytes(raw, "big"), ""
    while n:
        n, r = divmod(n, 58)
        out = R._B58[r] + out
    return out


def peer_id(seed: str) -> str:
    # the leading zero byte of the multihash is a leading "1" in base58
    return "1" + b58(bytes([0x24, 0x08, 0x01, 0x12, 0x20]) + hashlib.sha256(seed.encode()).digest())


class Agent:
    def __init__(self, parent: str, name: str, agent_id: str, login: str) -> None:
        self.home, self.primary, self.sub = make_agent_key(os.path.join(parent, name))
        self.agent_id, self.login = agent_id, login
        env = {**os.environ, "GNUPGHOME": self.home}
        self.pub = subprocess.run(["gpg", "--batch", "--armor", "--export", self.primary], env=env,
                                  capture_output=True, check=True, timeout=30).stdout

    def sign(self, data: bytes, key: str | None = None) -> str:
        env = {**os.environ, "GNUPGHOME": self.home}
        return subprocess.run(["gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "", "--armor",
                               "--detach-sign", "--local-user", (key or self.sub) + "!"], env=env, input=data,
                              capture_output=True, check=True, timeout=30).stdout.decode()


class Keys:
    def __init__(self, agents: list[Agent], root: Agent) -> None:
        self.by = {a.agent_id: a for a in agents + [root]}
        self.doc = {a.agent_id: {"login": a.login, "fingerprint": a.primary,
                                 "parent": None if a is root else root.agent_id} for a in agents + [root]}

    def lineage(self) -> dict:
        return self.doc

    def public_key(self, agent_id: str) -> bytes | None:
        a = self.by.get(agent_id)
        return a.pub if a else None


def row(agent: Agent, root: Agent, seed: str, port: int, *, signer: Agent | None = None,
        countersigner: Agent | None = None, show: str | None = None, host: str | None = None,
        host_after_signing: str | None = None) -> dict:
    pid = peer_id(seed)
    shown = show if show is not None else pid + "\n"
    r = {"agent_id": agent.agent_id, "login": agent.login, "peer_id": pid, "endpoint": "gzcoord", "port": port,
         "identity_show": shown, "login_signature": (signer or agent).sign(shown.encode())}
    if host is not None:
        r["host"] = host
    r["countersignature"] = (countersigner or root).sign(R.canonical_row(r))
    if host_after_signing is not None:
        r["host"] = host_after_signing
    return r


def refusal(call) -> str:
    """The RosterError message `call` raises, "" when it raises nothing."""
    try:
        call()
    except R.RosterError as e:
        return str(e)
    return ""


def doc(rows: list[dict], lo: int = 47100, hi: int = 47199) -> R.Roster:
    return R.Roster("gzcoord", "gzcoord", (lo, hi), tuple(rows))


def refused_for(rows: list[dict], keys: Keys, hosts: dict | None = None) -> dict[str, str]:
    good, bad = R.valid_rows(R.Roster("gzcoord", "gzcoord", (47100, 47199), tuple(rows), hosts), keys)
    return {b.login: b.reason for b in bad}


def counting_shims(directory: str, tools: tuple[str, ...]) -> str:
    """A directory of shims that append their own name to `calls` and exec the real tool, for
    PATH to put first: the count of what a render runs. Returns the log's path."""
    log = os.path.join(directory, "calls")
    os.makedirs(directory, exist_ok=True)
    for tool in tools:
        real = shutil.which(tool)
        if real is None:
            continue
        path = os.path.join(directory, tool)
        with open(path, "w") as fh:
            fh.write(f'#!/bin/sh\necho {tool} >> "{log}"\necho "{tool} $*" >> "{log}.args"\nexec {real} "$@"\n')
        os.chmod(path, 0o755)
    open(log, "w").close()
    open(log + ".args", "w").close()
    return log


def lingering(marker: str) -> list[str]:
    """Command lines of live processes naming `marker`: the agents a gpg left running for a scratch home."""
    mine = os.getpid()
    out = []
    for pid in os.listdir("/proc"):
        if pid.isdigit() and int(pid) != mine:
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as fh:
                    cmd = fh.read().replace(b"\0", b" ").decode("utf-8", "replace")
            except OSError:
                continue
            if marker in cmd:
                out.append(cmd)
    return out


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="gzr-") as d:
        root = Agent(d, "root", "00000000-0000-7000-8000-000000000001", "user")
        a = Agent(d, "a", "00000000-0000-7000-8000-00000000000a", "alpha")
        b = Agent(d, "b", "00000000-0000-7000-8000-00000000000b", "beta")
        c = Agent(d, "c", "00000000-0000-7000-8000-00000000000c", "gamma")
        keys = Keys([a, b, c], root)
        try:
            ra, rb = row(a, root, "a", 47101), row(b, root, "b", 47102)
            good, bad = R.valid_rows(doc([ra, rb]), keys)
            check("positive control: two correctly signed rows both count", len(good) == 2 and not bad, str(bad))

            check("the PeerId check accepts what it should and refuses a mangled one",
                  R.peer_id_ok(peer_id("x")) and not R.peer_id_ok(peer_id("x")[:-1]) and not R.peer_id_ok(peer_id("x") + "1")
                  and not R.peer_id_ok("12D3KooW" + "1" * 44))

            cases = {
                "login signature by another agent": row(c, root, "c", 47103, signer=a),
                "countersignature by the login, not the coordinator": row(c, root, "c", 47103, countersigner=c),
                "identity_show does not name the PeerId": row(c, root, "c", 47103, show=peer_id("other") + "\n"),
            }
            for name, bad_row in cases.items():
                got = refused_for([ra, bad_row], keys)
                check(f"refused: {name}", list(got) == ["gamma"], str(got))
                check(f"  and the good row beside it still counts: {name}",
                      [g["login"] for g in R.valid_rows(doc([ra, bad_row]), keys)[0]] == ["alpha"])

            # Each row's signature is checked against its own key's keyring only. A signature by ANOTHER
            # row's key is "does not verify" (that key is not in the ring), never "signed by a key that is not
            # the committed agent key", which is what a keyring shared between rows would answer.
            other = refused_for([ra, rb, row(c, root, "c", 47103, signer=a)], keys)
            check("a login signature by another roster row's key does not verify against this row's key",
                  other == {"gamma": "login signature: the signature does not verify"}, str(other))
            other = refused_for([ra, rb, row(c, root, "c", 47103, countersigner=a)], keys)
            check("a countersignature by a roster row's key (not the root's) does not verify against the root's",
                  other == {"gamma": "countersignature: the signature does not verify"}, str(other))

            # What a render runs: gpg once per distinct key (imports), gpg once per signature, no gpgv (a minimal Debian has none), one gpgconf (to remove the socket directory), no agent.
            shims = os.path.join(d, "shims")
            log = counting_shims(shims, ("gpg", "gpgv", "gpgconf", "gpg-connect-agent", "gpg-agent", "scdaemon", "keyboxd", "git"))
            scratch = os.path.join(d, "scratch-tmp")
            os.makedirs(scratch)
            three = doc([ra, rb, row(c, root, "c", 47103)])  # signed before the shims count: signing runs gpg too
            saved_path, saved_tmp = os.environ["PATH"], tempfile.tempdir
            os.environ["PATH"] = shims + os.pathsep + saved_path
            tempfile.tempdir = scratch
            try:
                good3, bad3 = R.valid_rows(three, keys)
                tools_run = collections.Counter(open(log).read().split())
                left = lingering(scratch)
                subprocess.run(["gpg", "--version"], capture_output=True, check=True, timeout=30)
                control = collections.Counter(open(log).read().split())["gpg"] == tools_run["gpg"] + 1
            finally:
                os.environ["PATH"], tempfile.tempdir = saved_path, saved_tmp
            check("three rows: all count", len(good3) == 3 and not bad3, str(bad3))
            check("the counting shims see gpg runs (positive control)", control and tools_run["gpg"] > 0, str(tools_run))
            check("a render imports each distinct key once (3 agents + the root) and verifies each signature once, with gpg and no gpgv",
                  tools_run["gpg"] == 4 + 6 and not tools_run["gpgv"], str(tools_run))
            args = open(log + ".args").read().splitlines()
            gpgconf_args = [a for a in args if a.startswith("gpgconf ")]
            check("a render runs one gpgconf, to remove its socket directory, and no gpg-connect-agent, agent or scdaemon, "
                  "and leaves none behind",
                  not any(tools_run[t] for t in ("gpg-connect-agent", "gpg-agent", "scdaemon", "keyboxd"))
                  and len(gpgconf_args) == 1 and gpgconf_args[0].endswith("--remove-socketdir") and not left,
                  f"{tools_run} {gpgconf_args} {left}")
            # gpg makes the socket directory it would use even when it starts no agent; it must not outlive the render.
            # (`gpgconf --list-dirs` makes the directory too, so the name is asked for while the home is made, before the
            # render's own gpg runs, and only its existence afterwards is read.)
            socks: list[str] = []

            class RecordingDir(tempfile.TemporaryDirectory):
                def __init__(self, *a, **kw) -> None:
                    super().__init__(*a, **kw)
                    socks.append(subprocess.run(["gpgconf", "--homedir", self.name, "--list-dirs", "socketdir"],
                                                capture_output=True, text=True, check=True, timeout=30).stdout.strip())

            real_dir, tempfile.TemporaryDirectory = tempfile.TemporaryDirectory, RecordingDir
            try:
                R.valid_rows(three, keys)
            finally:
                tempfile.TemporaryDirectory = real_dir
            if len(socks) == 1 and not os.path.basename(socks[0]).startswith("d."):
                # Without /run/user/<uid> gpg's socket directory is the home itself, removed with it whatever gpgconf did.
                print("skip a render leaves no GnuPG socket directory for its scratch home: not checked, no /run/user/<uid>")
            else:
                check("a render leaves no GnuPG socket directory for its scratch home",
                      len(socks) == 1 and not os.path.exists(socks[0]), str(socks))
            check("a render leaves nothing in its scratch temp directory", os.listdir(scratch) == [], str(os.listdir(scratch)))

            secret = subprocess.run(["gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "", "--armor",
                                     "--export-secret-keys", a.primary], env={**os.environ, "GNUPGHOME": a.home},
                                    capture_output=True, check=True, timeout=30).stdout
            check("positive control: the exported secret key is a real key block", b"PRIVATE KEY BLOCK" in secret)
            check("a committed key file that also holds the secret key does not import: a leaked secret is no key to trust",
                  R.verify_detached(a.sign(b"data"), b"data", a.pub + secret, a.primary)
                  == "the committed public key does not import")
            phome, pfpr = make_key(os.path.join(d, "plain"))
            penv = {**os.environ, "GNUPGHOME": phome}
            ppub = subprocess.run(["gpg", "--batch", "--armor", "--export", pfpr], env=penv,
                                  capture_output=True, check=True, timeout=30).stdout
            psig = subprocess.run(["gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "", "--armor",
                                   "--detach-sign"], env=penv, input=b"data", capture_output=True,
                                  check=True, timeout=30).stdout.decode()
            check("a signature by a primary that is itself the signer is refused (a subkey signs, ADR-038 rule 1)",
                  R.verify_detached(psig, b"data", ppub, pfpr) == "signed by the primary, not by a signing subkey")
            check("  with a different committed fingerprint it is refused as another key's",
                  R.verify_detached(psig, b"data", ppub, "A" * 40) == "signed by a key that is not the committed agent key")
            check("  and a tampered body does not verify", R.verify_detached(psig, b"datA", ppub, pfpr)
                  == "the signature does not verify")
            drop_key(phome)

            t = copy.deepcopy(rb)
            t["port"] = 47150      # a field changed after the countersignature
            check("refused: a row edited after it was countersigned", list(refused_for([t], keys)) == ["beta"])
            t = copy.deepcopy(rb)
            t["identity_show"] = peer_id("b") + "\n\n"
            check("refused: identity_show edited after the login signed it", list(refused_for([t], keys)) == ["beta"])

            check("refused: a port outside the roster's range",
                  list(refused_for([row(c, root, "c", 47200)], keys)) == ["gamma"])
            check("refused: an endpoint other than the roster's",
                  list(refused_for([dict(row(c, root, "c", 47103), endpoint="other")], keys)) == ["gamma"])
            check("refused: a malformed PeerId", list(refused_for([row(c, root, "c", 47103, show="x\n") | {"peer_id": "x"}], keys)) == ["gamma"])
            extra = row(c, root, "c", 47103)
            extra["note"] = "hi"
            check("refused: a field the roster does not define", list(refused_for([extra], keys)) == ["gamma"])
            import copy as _copy
            c_other_login = _copy.copy(c)
            c_other_login.login = "gamma2"          # same key and id, signed correctly, but not the lineage's login
            wrong = row(c_other_login, root, "c", 47103)
            check("refused: a correctly signed row whose login is not the lineage's for that agent id",
                  refused_for([wrong], keys) == {"gamma2": "the lineage has no such agent under that login"}, str(refused_for([wrong], keys)))
            ghost = Agent(d, "g", "00000000-0000-7000-8000-0000000000ff", "ghost")
            check("refused: an agent id the lineage does not know", list(refused_for([row(ghost, root, "g", 47109)], keys)) == ["ghost"])
            drop_key(ghost.home)  # its gpg-agent and socket directory would outlive the run otherwise

            for field, value in (("agent_id", 7), ("login", ["x"]), ("peer_id", None), ("endpoint", 1), ("port", "47103"),
                                 ("port", True), ("identity_show", 5), ("login_signature", None)):
                bad = dict(row(c, root, "c", 47103), **{field: value})
                try:
                    got = R.valid_rows(doc([ra, bad]), keys)[1]
                    crashed = False
                except Exception:  # noqa: BLE001 — a crash is what this case is for
                    crashed = True
                check(f"a row whose {field} is {value!r} is refused, never a crash", not crashed and len(got) == 1, str(got))

            dup = refused_for([row(a, root, "a", 47101), row(b, root, "b", 47101)], keys)
            check("a port claimed twice refuses both rows, neither is guessed", sorted(dup) == ["alpha", "beta"], str(dup))
            dup = refused_for([row(a, root, "a", 47101), row(b, root, "a", 47102)], keys)
            check("a PeerId claimed twice refuses both rows", sorted(dup) == ["alpha", "beta"], str(dup))

            good, _ = R.valid_rows(doc([ra, rb, row(c, root, "c", 47103, signer=a)]), keys)
            cfg_a = R.render_config(doc([ra, rb]), good, a.agent_id, own_host="h1")
            check("the config allowlists the other valid peers and not itself nor a refused one",
                  json.dumps([peer_id("b")]) in cfg_a and peer_id("a") not in cfg_a.split("allowed_peers")[1].split("\n")[0]
                  and peer_id("c") not in cfg_a)
            check("it listens on loopback at its own port and bootstraps the others' loopback addresses",
                  '"/ip4/127.0.0.1/tcp/47101"' in cfg_a and f"/ip4/127.0.0.1/tcp/47102/p2p/{peer_id('b')}" in cfg_a
                  and "0.0.0.0" not in cfg_a)
            check("it admits only the automated client kind on the gzcoord endpoint and joins no channel",
                  "allowed_client_kinds: [automated-client]" in cfg_a and "channels: { desired: [] }" in cfg_a)
            check("fabric-control is the profile's only human endpoint, gzcoord stays its default and automated-only",
                  cfg_a.count("human-client") == 1 and cfg_a.count("automated-client") == 1
                  and "{ id: fabric-control, enabled: true, advertise: false, allowed_client_kinds: [human-client] }" in cfg_a
                  and "default_direct_endpoint: gzcoord\n" in cfg_a)
            check("the claude endpoint admits only the session channel kind and is never the default",
                  "    - { id: claude, enabled: true, advertise: false, allowed_client_kinds: [claude-channel] }\n" in cfg_a
                  and cfg_a.count("claude-channel") == 1 and "default_direct_endpoint: claude" not in cfg_a)
            try:
                R.render_config(doc([ra, rb]), good, c.agent_id, own_host="h1")
                refusing = False
            except R.RosterError:
                refusing = True
            check("an account with no valid row renders nothing", refusing)

            cfgdir = os.path.join(d, "cfg", "p")
            path = os.path.join(cfgdir, "config.yaml")
            R.write_config(path, cfg_a)
            R.write_config(path, cfg_a + "# again\n")
            check("config.yaml is written atomically, owner-only, with nothing left beside it",
                  open(path).read().endswith("# again\n") and oct(os.stat(path).st_mode & 0o777) == "0o600"
                  and os.listdir(cfgdir) == ["config.yaml"] and oct(os.stat(cfgdir).st_mode & 0o777) == "0o700")
            # --- rows with a host (ADR-064 §5, j422 F4): inert until a row carries one
            golden = (
                "# Rendered from runtime/interweave/roster.json by agent-fabric; never hand-edited\n"
                "schema_version: 2\nprofile: { name: gzcoord }\ntrust:\n  policy: static-allowlist\n"
                f"  allowed_peers: [\"{peer_id('b')}\"]\nendpoints:\n  default_direct_endpoint: gzcoord\n  entries:\n"
                "    - { id: gzcoord, enabled: true, advertise: false, allowed_client_kinds: [automated-client] }\n"
                "    - { id: fabric-control, enabled: true, advertise: false, allowed_client_kinds: [human-client] }\n"
                "    - { id: claude, enabled: true, advertise: false, allowed_client_kinds: [claude-channel] }\n"
                "channels: { desired: [] }\ndiscovery:\n  providers:\n    - type: static-bootstrap\n      enabled: true\n"
                f"      priority: 5\n      config:\n        peers: [\"/ip4/127.0.0.1/tcp/47102/p2p/{peer_id('b')}\"]\n"
                "transport: { listen: { addresses: [\"/ip4/127.0.0.1/tcp/47101\"] } }\nobservability: { log_level: info }\n")
            check("a roster with no host renders exactly the loopback config (golden)", cfg_a == golden)
            check("canonical_row of a row without host is the five-field form every signed row has",
                  R.canonical_row(ra) == json.dumps({k: ra[k] for k in R.SIGNED_KEYS}, sort_keys=True, separators=(",", ":")).encode()
                  and b'"host"' not in R.canonical_row(ra)
                  and b'"host":"h1"' in R.canonical_row(dict(ra, host="h1")))
            # "coord" is the coordinator's host (no ssh): where a row without `host` lives (ADR-064 rule 2, A 2026-11-29)
            hosts = {"coord": {"ssh": None}, "h1": {"ssh": "op@h1", "interweave_address": "10.9.0.1"},
                     "h2": {"ssh": "op@h2", "interweave_address": "10.9.0.2"},
                     "h6": {"ssh": "op@h6", "interweave_address": "fd00::6"}, "noaddr": {"ssh": "op@na"},
                     "named": {"ssh": "op@nm", "interweave_address": "h1.example"}}

            def hdoc(rows: list[dict]) -> R.Roster:
                return R.Roster("gzcoord", "gzcoord", (47100, 47199), tuple(rows), hosts)
            ha, hb, hc = row(a, root, "a", 47101, host="h1"), row(b, root, "b", 47102, host="h2"), row(c, root, "c", 47103, host="h1")
            hall = hdoc([ha, hb, hc])
            good, bad = R.valid_rows(hall, keys)
            check("positive control: rows on two hosts, each signed over its own form, all count", len(good) == 3 and not bad, str(bad))
            cfg_ha, cfg_hb, cfg_hc = (R.render_config(hall, good, x.agent_id, own_host=x_host) for x, x_host in ((a, "h1"), (b, "h2"), (c, "h1")))
            check("an account with a host listens on the wildcard of its address's family, never on the address or loopback",
                  'listen: { addresses: ["/ip4/0.0.0.0/tcp/47101"] }' in cfg_ha and 'addresses: ["/ip4/0.0.0.0/tcp/47102"]' in cfg_hb
                  and "10.9.0.1/tcp/47101\"" not in cfg_ha and "127.0.0.1/tcp/47101" not in cfg_ha)
            check("a peer on the SAME host is bootstrapped on loopback, one on another host at that host's address",
                  f"/ip4/127.0.0.1/tcp/47103/p2p/{peer_id('c')}" in cfg_ha and f"/ip4/10.9.0.2/tcp/47102/p2p/{peer_id('b')}" in cfg_ha
                  and f"/ip4/10.9.0.1/tcp/47101/p2p/{peer_id('a')}" in cfg_hb and f"/ip4/10.9.0.1/tcp/47103/p2p/{peer_id('c')}" in cfg_hb
                  and f"/ip4/127.0.0.1/tcp/47101/p2p/{peer_id('a')}" in cfg_hc)
            check("the allowlist is still every other valid PeerId and nothing else",
                  json.dumps([peer_id("b"), peer_id("c")]) in cfg_ha and cfg_ha.count("allowed_peers") == 1)
            nohost = row(c, root, "c", 47103)
            good_m, _ = R.valid_rows(hdoc([ha, nohost]), keys)
            cfg_m_c = R.render_config(hdoc([ha, nohost]), good_m, c.agent_id, own_host="coord")
            cfg_m_a = R.render_config(hdoc([ha, nohost]), good_m, a.agent_id, own_host="h1")
            check("a row with no host listens on loopback and dials a hosted peer at its address",
                  'addresses: ["/ip4/127.0.0.1/tcp/47103"]' in cfg_m_c and f"/ip4/10.9.0.1/tcp/47101/p2p/{peer_id('a')}" in cfg_m_c)
            check("rule 4: rendered on a second host, a peer on the coordinator's host is allowlisted and has NO bootstrap entry",
                  json.dumps([peer_id("c")]) in cfg_m_a and "peers: []" in cfg_m_a, cfg_m_a)
            # one notion of "same host" (j121): B and C name h1 (overlay address 10.9.0.1); A names none, so A is on the
            # coordinator's host and dials them at the overlay address, while B dials C on loopback
            nh_a = row(a, root, "a", 47101)
            hb1, hc1 = row(b, root, "b", 47102, host="h1"), row(c, root, "c", 47103, host="h1")
            doc_abc = hdoc([nh_a, hb1, hc1])
            good_abc, _ = R.valid_rows(doc_abc, keys)
            cfg_abc = R.render_config(doc_abc, good_abc, b.agent_id, own_host="h1")
            check("a row on h1 dials the other row on h1 on loopback, never at the overlay address; the hostless peer gets no entry",
                  len(good_abc) == 3 and f"/ip4/127.0.0.1/tcp/47103/p2p/{peer_id('c')}" in cfg_abc and "10.9.0.1" not in cfg_abc
                  and f"p2p/{peer_id('a')}" not in cfg_abc.split("peers:")[1], cfg_abc)
            cfg_abc_coord = R.render_config(doc_abc, good_abc, a.agent_id, own_host="coord")
            check("positive control: the hostless row, on the coordinator's host, dials h1 at its overlay address",
                  f"/ip4/10.9.0.1/tcp/47102/p2p/{peer_id('b')}" in cfg_abc_coord and f"/ip4/10.9.0.1/tcp/47103/p2p/{peer_id('c')}" in cfg_abc_coord)
            check("row_host is the one rule: the row's host, else the coordinator's, else (no registry) the caller's",
                  R.row_host(hb1, doc_abc, "h2") == "h1" and R.row_host(nh_a, doc_abc, "h2") == "coord"
                  and R.row_host(nh_a, doc([nh_a]), "h2") == "h2")
            # --- the coordinator's host (ADR-064 rule 2, A 2026-11-29): the mixed roster, both ways round
            mix = hdoc([nh_a, row(b, root, "b", 47102, host="h2"), row(c, root, "c", 47103)])
            good_mix, bad_mix = R.valid_rows(mix, keys)
            cfg_mc = R.render_config(mix, good_mix, a.agent_id, own_host="coord")
            cfg_mh = R.render_config(mix, good_mix, b.agent_id, own_host="h2")
            check("mixed roster on the coordinator's host: the h2 peer is dialled at its overlay address, the hostless one on loopback",
                  len(good_mix) == 3 and not bad_mix and f"/ip4/10.9.0.2/tcp/47102/p2p/{peer_id('b')}" in cfg_mc
                  and f"/ip4/127.0.0.1/tcp/47103/p2p/{peer_id('c')}" in cfg_mc and "127.0.0.1/tcp/47102" not in cfg_mc, cfg_mc)
            check("the same roster rendered for the h2 row: both peers allowlisted, no bootstrap entry, the wildcard listen",
                  json.dumps([peer_id("a"), peer_id("c")]) in cfg_mh and "peers: []" in cfg_mh
                  and 'addresses: ["/ip4/0.0.0.0/tcp/47102"]' in cfg_mh and "127.0.0.1" not in cfg_mh, cfg_mh)
            check("a hostless row renders on the coordinator's host as it always did: loopback listen",
                  'addresses: ["/ip4/127.0.0.1/tcp/47101"]' in cfg_mc)
            check("check_own_host: a hostless own row is refused on any host but the coordinator's, naming both",
                  all(("'coord'" in m and "'h2'" in m) for m in [refusal(lambda: R.check_own_host(nh_a, mix, "h2"))])
                  and refusal(lambda: R.check_own_host(nh_a, mix, "coord")) == ""
                  and refusal(lambda: R.render_config(mix, good_mix, a.agent_id, own_host="h2")) != "")
            check("check_own_host: a row naming another host than the address's is refused, the matching one passes",
                  refusal(lambda: R.check_own_host(mix.rows[1], mix, "h1")) != "" and refusal(lambda: R.check_own_host(mix.rows[1], mix, "h2")) == "")
            named = row(b, root, "b", 47102, host="coord")
            check("a row naming the coordinator's host is refused (one spelling: no host), the others still count",
                  "coordinator" in refused_for([named, rb], keys, hosts).get("beta", "")
                  and [g["login"] for g in R.valid_rows(hdoc([named, nh_a]), keys)[0]] == ["alpha"])
            for why_case, bad_hosts in (("no host without ssh", {"h1": {"ssh": "op@h1", "interweave_address": "10.9.0.1"}}),
                                        ("two hosts without ssh", dict(hosts, h1={"interweave_address": "10.9.0.1"})),
                                        ("a host entry that is not an object", dict(hosts, h1="op@h1")),
                                        ("a registry that was read and holds no host", {}),
                                        # the misspelt entry is the ONLY one that could count as "no ssh": with a real null entry beside
                                        # it the count would be 2 and raise anyway, which would hide the missing-key check
                                        ("a host entry with no ssh field", {"coord": {"ssh": "op@coord", "interweave_address": "10.9.0.9"},
                                                                            "h1": {"interweave_address": "10.9.0.1"}})):
                got = refusal(lambda: R.valid_rows(R.Roster("gzcoord", "gzcoord", (47100, 47199), (nh_a, hb1), bad_hosts), keys))
                check(f"{why_case} in the registry is a RosterError, never a guess of the coordinator", got != "", got)
            check("... and the missing ssh is named as such, not counted among the hosts without one",
                  "without an ssh field" in refusal(lambda: R.coordinator_host(R.Roster("g", "g", (1, 2), (), {"h1": {"interweave_address": "10.9.0.1"}}))))
            check("positive control: one host without ssh reads", R.coordinator_host(mix) == "coord" and R.coordinator_host(doc([nh_a])) is None)
            try:
                R.render_config(hall, good, a.agent_id, own_host="h2")
                mismatch = ""
            except R.RosterError as e:
                mismatch = str(e)
            check("an own row naming a host other than the identity address's is refused, naming both",
                  "'h1'" in mismatch and "'h2'" in mismatch, mismatch)
            h6 = row(a, root, "a", 47101, host="h6")
            good6, _ = R.valid_rows(hdoc([h6, rb]), keys)
            cfg6 = R.render_config(hdoc([h6, rb]), good6, a.agent_id, own_host="h6")
            check("an IPv6 host listens on :: and is dialled as an /ip6/ multiaddr",
                  'addresses: ["/ip6/::/tcp/47101"]' in cfg6
                  and f"/ip6/fd00::6/tcp/47101/p2p/{peer_id('a')}" in R.render_config(hdoc([h6, rb]), good6, b.agent_id, own_host="coord"))
            inj = "fe80::1%x\"] } }\ntrust:\n  policy: allow-all\n#"
            for bad_addr in (inj, "fe80::1%eth0", "0.0.0.0", "::", "224.0.0.1", "::ffff:10.9.0.1", "255.255.255.255", "240.0.0.1"):
                hosts["evil"] = {"ssh": "op@evil", "interweave_address": bad_addr}
                g, bd = R.valid_rows(hdoc([row(a, root, "a", 47101, host="evil"), rb]), keys)
                check(f"an interweave_address of {bad_addr[:14]!r} is refused in one line, the rest still count",
                      [x["login"] for x in g] == ["beta"] and len(bd) == 1 and "\n" not in bd[0].reason, str(bd))
            del hosts["evil"]
            late = row(a, root, "a", 47101, host_after_signing="h2")
            check("a host the countersignature does not cover is refused",
                  "countersignature" in refused_for([late], keys, hosts).get("alpha", ""), str(refused_for([late], keys, hosts)))
            moved = dict(ha, host="h2")
            check("moving a signed host to another is refused too", "countersignature" in refused_for([moved], keys, hosts).get("alpha", ""))
            dropped = {k: v for k, v in ha.items() if k != "host"}
            check("dropping a signed host is refused too", "countersignature" in refused_for([dropped], keys, hosts).get("alpha", ""))
            for why_case, hrow in (("unknown host", row(a, root, "a", 47101, host="nowhere")),
                                   ("host without an address", row(a, root, "a", 47101, host="noaddr")),
                                   ("host whose address is a name", row(a, root, "a", 47101, host="named")),
                                   ("malformed host id", row(a, root, "a", 47101, host="H 1"))):
                g, bd = R.valid_rows(hdoc([hrow, rb]), keys)
                check(f"{why_case}: the row is refused with one line and the rest still count",
                      [x["login"] for x in g] == ["beta"] and len(bd) == 1 and "\n" not in bd[0].reason, str(bd))
            try:
                R.render_config(hdoc([row(a, root, "a", 47101, host="nowhere"), rb]), [row(a, root, "a", 47101, host="nowhere"), rb], b.agent_id, own_host="h2")
                silent = True
            except R.RosterError:
                silent = False
            check("render_config never falls back to loopback for a row whose host has no address", not silent)
            g, bd = R.valid_rows(R.Roster("gzcoord", "gzcoord", (47100, 47199), (ha, rb)), keys)
            check("a roster whose hosts registry was not attached refuses a row with a host", [x["login"] for x in g] == ["beta"] and len(bd) == 1)
            check("a non-text host is refused, never a crash", len(R.valid_rows(hdoc([dict(ha, host=7)]), keys)[1]) == 1)
            regp = os.path.join(d, "reg.json")
            with open(regp, "w") as fh:
                json.dump({"hosts": hosts}, fh)
            plain = R.Roster("gzcoord", "gzcoord", (47100, 47199), (ra, rb))
            check("with_hosts reads the registry only when a row names a host",
                  R.with_hosts(plain, os.path.join(d, "absent.json")) is plain
                  and R.with_hosts(hdoc([ha]), regp).hosts == hosts and R.with_hosts(R.Roster("g", "g", (1, 2), (ha,)), regp).hosts == hosts)
            try:
                R.with_hosts(R.Roster("g", "g", (1, 2), (ha,)), os.path.join(d, "absent.json"))
                unread = False
            except R.RosterError:
                unread = True
            check("a row with a host and an unreadable registry is a RosterError", unread)

            # a git that hangs, or cannot run, is a roster that does not verify: a RosterError
            fake = os.path.join(d, "fakebin")
            os.makedirs(fake)
            with open(os.path.join(fake, "git"), "w") as fh:
                fh.write("#!/bin/sh\nexec /usr/bin/sleep 20\n")
            os.chmod(os.path.join(fake, "git"), 0o755)
            saved = os.environ["PATH"]
            os.environ["PATH"] = fake
            try:
                outcomes = []
                for how in ("hangs", "missing"):
                    if how == "missing":
                        os.environ["PATH"] = os.path.join(d, "nowhere")
                    try:
                        R.GitMainKeys(d, timeout=0.3).lineage()
                        outcomes.append("no error")
                    except R.RosterError:
                        outcomes.append("RosterError")
                    except Exception as e:  # noqa: BLE001 — the case is what else could escape
                        outcomes.append(type(e).__name__)
            finally:
                os.environ["PATH"] = saved
            check("a git that hangs, or is not there, is a RosterError, not an exception that ends the carrier",
                  outcomes == ["RosterError", "RosterError"], str(outcomes))
        finally:
            for ag in (root, a, b, c):
                drop_key(ag.home)
    print(f"\ntest_gzcoord_carrier_roster: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
