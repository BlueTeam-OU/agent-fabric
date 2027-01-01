#!/usr/bin/env python3
"""tools/fabric/move_agent.py (j189): moving an existing agent to another host with its
keyring carried. The host executor is a FAKE here (a script that keeps a small two-host
world in a state file and logs every call's argv), so each refusal, the carried
fingerprint check, the idempotent re-run and the cut-over run without a second machine;
the probe script and the store clone script, which run on a host, are run for real
against real git repositories in a scratch HOME. The secret test plants a marker as the
key's bytes and fails if it reaches any file, any captured stream or any argument on
this side (with its positive control: the marker is found where it belongs, and a
scanner pointed at a tree holding it says so). Plain script: ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import signal
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import move_agent  # noqa: E402
from provisioning import move, move_keys as mk, worker_args  # noqa: E402
from provisioning.move import Env, Move, Refused  # noqa: E402
from provisioning.move_cutover import CutOver  # noqa: E402
from control.carrier_install import CARRIER_NAME, CARRIER_START_BUDGET_S, CARRIER_STOP_BUDGET_S, START_OP, STOP_OP  # noqa: E402
from provisioning.move_host import Hx  # noqa: E402

LOGIN, AID = "edge-hosting", "01a00bc1-4805-7e5b-ab38-2fe6e65b2eed"
SRC, DST = "develop-qzapp", "fabric-h2"
PRIM, SUBE, SUBS, SUBA = "A" * 40, "B" * 40, "C" * 40, "D" * 40
BYTES_MARK = "MARK-KEY-BYTES-9f3c1d7a"       # what the fake exporter prints: the marker the secret test hunts for
CARRIER = CARRIER_NAME
HEAD = "1234567890abcdef1234567890abcdef12345678"
# Everything the run makes is under this one directory, removed at the end whatever happens: the suite fails a test that leaves scratch behind.
WORK = tempfile.mkdtemp(prefix="move-agent-test-")


def colon(kind: str, fpr: str, caps: str, token: str = "", validity: str = "u") -> str:
    """A `gpg --with-colons` record and its fpr record, as gpg prints a key (field 12 caps, field 15 token)."""
    f = [""] * 20
    f[0], f[1], f[4], f[11], f[14] = kind, validity, fpr[-16:], caps, token
    return ":".join(f) + "\n" + ":".join(["fpr"] + [""] * 8 + [fpr, ""]) + ":\n"


# The shared signing key (policies/signing.json `key`, ADR-057 rule 11): not the account's own key, two keygrips, and the marker the
# fake coordinator's gpg exports as its bytes.
SHARED = "E" * 40
GRIPS = ("1" * 40, "2" * 40)
SHARED_MARK = "MARK-SHARED-KEY-BYTES-5b8e20c4"


def shared_listing(*, stub: bool = False) -> str:
    """`gpg --with-colons --with-keygrip --list-secret-keys` of the shared key: its primary and one subkey, each with a grp record."""
    tok = "#" if stub else "+"
    return colon("sec", SHARED, "scESC", tok) + f"grp:::::::::{GRIPS[0]}:\n" + colon("ssb", "F" * 40, "e", tok) + f"grp:::::::::{GRIPS[1]}:\n"


def agent_keyinfo(protection: tuple[str, str] = ("C", "C"), cached: tuple[bool, bool] = (False, False)) -> str:
    """gpg-agent's `keyinfo --list` for the two keygrips: field 5 is the cached flag, field 6 the protection (C clear, P protected)."""
    return "".join(f"S KEYINFO {g} D - - {'1' if c else '-'} {pr} - - -\n" for g, pr, c in zip(GRIPS, protection, cached)) + "OK\n"


def listing(secret: bool, *, drop: str = "", stub: str = "", extra: str = "", revoked: str = "") -> str:
    p, s = ("sec", "ssb") if secret else ("pub", "sub")
    keys = [(p, PRIM, "cC"), (s, SUBE, "e"), (s, SUBS, "s"), (s, SUBA, "a")]
    out = "".join(colon(k, f, c, "#" if f == stub else "+", "r" if f == revoked else "u") for k, f, c in keys if f != drop)
    return out + (colon(s, extra, "s", "+") if extra else "")


PROBE_CLEAN = "".join(f"move-probe\t{k}\n" for k in (
    "repo\tagent-fabric\tgit@github.com:org/agent-fabric.git", "repo\tscratch\t", "store\tpresent", f"store-head\t{HEAD}",
    "store-url\tgit@github.com:org/store.git", "store-trust\t" + "e" * 40, "store-first\t" + "f" * 40, f"store-gpgid\t{PRIM}", "done"))

# What `fabric-secrets state apply` and `state count` print (tools/fabric/secret_state.py), as the move reads them.
APPLY_OUT = ("state-apply memory restored=3 present=0 kept=0\nstate-apply plans restored=1 present=0 kept=0\n"
             "state-apply state restored=4 present=1 kept=1\nstate-apply taken 1796600000\n")
COUNTS = "state-count memory=3 plans=1 state=7\n"

FAKE_HX = r'''#!/usr/bin/env python3
import json, os, sys
SHARED, SHARED_MARK, SHARED_LISTING = os.environ["FAKE_SHARED"], os.environ["FAKE_SHARED_MARK"], os.environ["FAKE_SHARED_LISTING"]
state = os.environ["FAKE_HX_STATE"]
argv = sys.argv[1:]
w = json.load(open(os.path.join(state, "world.json")))
def save(): json.dump(w, open(os.path.join(state, "world.json"), "w"))
if argv[:1] == ["--resolve"]:
    sys.exit(0 if argv[1] in w["resolvable"] else 2)
host, rest = argv[0], argv[1:]
tty = rest[0] == "--tty"
if tty: rest = rest[1:]
login = None
if rest[0] == "--as": login, rest = rest[1], rest[2:]
assert rest[0] == "--", argv
cmd = rest[1:]
with open(os.path.join(state, "calls.log"), "a") as fh:
    fh.write(json.dumps({"host": host, "as": login, "argv": cmd, "tty": tty}) + "\n")
if cmd[:1] == ["env"] and cmd[1].startswith("TERM="): cmd = cmd[2:]      # hostexec's `env -i` is put back by the caller; the fake just runs what follows
def out(s="", rc=0): sys.stdout.write(s); sys.exit(rc)
def err(s, rc): sys.stderr.write(s + "\n"); sys.exit(rc)
if cmd[0] in w.get("fail", {}).get(host, {}) or " ".join(cmd[:2]) in w.get("fail", {}).get(host, {}):
    key = cmd[0] if cmd[0] in w["fail"][host] else " ".join(cmd[:2])
    err(f"fake: {key} failed (injected)", w["fail"][host][key])
if cmd[0].endswith("new-agent-worker.sh"):
    if cmd[1] == "host-check":
        out(host + "\n" + ("account: present\n" if host in w["accounts"] else ""))
    w["accounts"].append(host) if host not in w["accounts"] else None
    save()
    sys.exit(w.get("finish_rc", 0) if cmd[1] == "finish" else 0)
if cmd[0].endswith("fabric-managed"):
    out("managed settings: in force\n" if w["managed"].get(host) else "managed settings: missing\n", 0 if w["managed"].get(host) else 1)
if cmd[0].endswith("fabric-jobs"):
    if cmd[1] == "list": out(json.dumps(w["jobs"].get(host, [])))
    if cmd[1] == "export": out(json.dumps({"format": "fabric-jobs-export", "jobs": w["jobs"][host]}))
    if cmd[1] == "import":
        w["jobs"][host] = json.loads(sys.stdin.read())["jobs"]; save(); sys.exit(0)
if cmd[0].endswith("fabric-role"): out("role python-dev\n")
if cmd[0].endswith("fabric-secrets"):
    if cmd[1:3] == ["store", "id"]: out(w["store_id"] + "\n")
    if cmd[1] == "sync": sys.exit(w.get("sync_rc", 0))
    if cmd[1:3] == ["state", "apply"]:
        if w.get("apply_rc"): err("fabric-secrets state: the store holds no backup of this login at " + cmd[4][:12], w["apply_rc"])
        sys.stderr.write(w.get("apply_err", "")); out(w["apply_out"])
    if cmd[1:3] == ["state", "count"]: out(w["counts"][host])
if cmd[0] == "sh" and "for d in" in cmd[2] and "move-probe" in cmd[2]: out(w["probe"])
if cmd[0] == "sh" and "launch-provider.json" in cmd[2]:
    if host not in w.get("launch", {}): err("cat: launch-provider.json: No such file or directory", 1)
    out(w["launch"][host])
if cmd[0] == "sh" and "launch_record.py" in cmd[2]:
    w.setdefault("launch_written", {})[host] = cmd[-1]; save(); sys.exit(0)
if cmd[0] == "sh" and "merge -q --ff-only" in cmd[2]:
    if w.get("ff_fail"): err("fatal: Not possible to fast-forward, aborting.", 128)
    w["store"][host] = w["store"][w["source"]]; save(); sys.exit(0)
if cmd[0] == "sh" and "rev-parse HEAD 2>/dev/null || echo none" in cmd[2]: out((w["store"].get(host) or "none") + "\n")
if cmd[0] == "sh" and "pack-objects" in cmd[2]: out("PACK-OF-CIPHERTEXT")
if cmd[0] == "sh" and "index-pack" in cmd[2]:
    sys.stdin.read(); w["store"][host] = w["store"][w["source"]]; w["clone_args"] = cmd[4:]; save(); sys.exit(0)
if cmd[0] == "gpg" and "--list-secret-keys" in cmd and cmd[-1] == SHARED:
    if w.get("shared_list_rc"): err("gpg: keyring unreadable (injected)", w["shared_list_rc"])
    if not w["shared_has"].get(host): err("gpg: error reading key: No secret key", 2)
    out(SHARED_LISTING)
if cmd[0].endswith("fabric-sign") or (cmd[0] == "sh" and "ready openpgp" in cmd[2]):
    if w.get("ready_rc"): err("fabric-sign ready: step 3 sign and timestamp: no calendar answered (injected)", w["ready_rc"])
    out("ready openpgp\n")
if cmd[0] == "gpg":
    if "--list-secret-keys" in cmd:
        if w["keyring"].get(host) is None: err("gpg: no secret key", 2)
        out(w["listing"].get(host, w["listing"]["default"]))
    if "--export-secret-keys" in cmd: out(w["keyring"][host])
    if "--import" in cmd:
        data = sys.stdin.read()
        if SHARED_MARK in data:
            if w.get("shared_import_rc"): err("gpg: import failed (injected)", w["shared_import_rc"])
            w["shared_has"][host] = True; save()
            os.makedirs(os.path.join(state, "dest"), exist_ok=True)
            open(os.path.join(state, "dest", host + ".shared"), "w").write(data)   # the legitimate destination of the shared key
            sys.exit(0)
        w["keyring"][host] = data; save()
        os.makedirs(os.path.join(state, "dest"), exist_ok=True)
        open(os.path.join(state, "dest", host + ".keyring"), "w").write(data)   # the legitimate destination
        sys.exit(0)
    if "--import-ownertrust" in cmd: sys.stdin.read(); sys.exit(0)
    if "--detach-sign" in cmd:
        sys.stdin.read(); out("signature", 0 if w.get("sign_ok", True) else 2)
if cmd[0] == "id": out("1001\n")
if cmd[0] == "sudo":
    i = cmd.index("systemctl"); verb = cmd[i + 2]; unit = cmd[-1]; flags = cmd[i + 3:-1]
    units = w["units"].setdefault(host, {})
    u = units.setdefault(unit, {"enabled": False, "active": False})
    if verb in ("list-units", "list-unit-files"): units.pop(unit)
    if verb == "is-active": out(("active" if u["active"] else "inactive") + "\n", 0 if u["active"] else 3)
    if verb == "is-enabled" and w.get("show_garbage"): out("masked-by-magic\n", 1)
    if verb == "is-enabled": out(("enabled" if u["enabled"] else "disabled") + "\n", 0 if u["enabled"] else 1)
    if verb == "list-units":
        import fnmatch
        out("".join(f"{n} loaded {'active' if v['active'] else 'inactive'} running x\n" for n, v in units.items() if fnmatch.fnmatch(n, unit)))
    if verb == "list-unit-files":
        import fnmatch
        rows = "".join(f"{n} {'enabled' if v['enabled'] else 'disabled'}\n" for n, v in units.items()
                       if (v["enabled"] or "--state=enabled" not in flags) and fnmatch.fnmatch(n, unit))
        if w.get("list_bus_fail") and "--state=enabled" in flags: err("Failed to connect to user scope bus via local transport: No such file or directory", 1)
        out(rows, 0 if rows else 1)         # systemd exits 1 and prints nothing when no unit matches
    if verb == "enable": u["enabled"] = True
    if verb == "disable": u["enabled"] = False
    if "--now" in flags and verb == "enable": u["active"] = True
    if "--now" in flags and verb == "disable" and unit not in w.get("sticky", []): u["active"] = False
    if verb == "start": u["active"] = True
    if verb in ("stop", "disable") and unit in w.get("sticky", []): json.dump(w, open(os.path.join(state, "world.json"), "w")); sys.exit(0)
    if verb == "stop": u["active"] = False
    json.dump(w, open(os.path.join(state, "world.json"), "w")); sys.exit(0)
err("fake hostexec: unhandled " + json.dumps(cmd), 99)
'''

# The coordinator's gpg: the committed key's listing for the preflight, the shared key's keygrip listing, or its bytes.
FAKE_GPG = r'''#!/bin/sh
case "$*" in
  *--export-secret-keys*)
    [ -z "$FAKE_GPG_EXPORT_RC" ] || { echo "gpg: exporting failed (injected)" >&2; exit "$FAKE_GPG_EXPORT_RC"; }
    printf %s "$FAKE_SHARED_MARK" ;;
  *--with-keygrip*)
    [ -z "$FAKE_GPG_SECRET_RC" ] || { echo "gpg: error reading key: No secret key" >&2; exit "$FAKE_GPG_SECRET_RC"; }
    cat "$FAKE_GPG_SECRET" ;;
  *) cat "$FAKE_GPG_LISTING" ;;
esac
'''
FAKE_AGENT = '#!/bin/sh\n[ "$1" = "keyinfo --list" ] || exit 2\ncat "$FAKE_AGENT_OUT"\n'
FAKE_CTL = r'''#!/usr/bin/env python3
import json, os, sys
state = os.environ["FAKE_HX_STATE"]
w = json.load(open(os.path.join(state, "world.json")))
open(os.path.join(state, "ctl.log"), "a").write(json.dumps({"argv": sys.argv[1:], "units": w["units"]}) + "\n")
if sys.argv[2] == "ping" and "--via" in sys.argv: sys.stderr.write("fabric-ctl: --via hostexec goes with an action op only (ping is a read)\n"); sys.exit(2)
op = sys.argv[2]
n = w.setdefault("ctl_calls", {}).setdefault(op, 0) + 1
w["ctl_calls"][op] = n
json.dump(w, open(os.path.join(state, "world.json"), "w"))
sys.exit(w.get("ctl_rc", {}).get(op, 0) if not (op == "ping" and n <= w.get("ping_fail_first", 0)) else 1)
'''


class Lab:
    """A scratch fabric: the fake host executor and its world, the registries, the committed key's directory."""

    def __init__(self, tmp: str, placed: str = SRC, **world):
        self.tmp = tmp
        self.state = os.path.join(tmp, "state")
        os.makedirs(self.state)
        self.hx = os.path.join(tmp, "hostexec")
        self.write(self.hx, FAKE_HX, 0o755)
        self.gpg = os.path.join(tmp, "gpg")
        self.write(self.gpg, FAKE_GPG, 0o755)
        self.ctl = os.path.join(tmp, "fabric-ctl")
        self.write(self.ctl, FAKE_CTL, 0o755)
        self.agent = os.path.join(tmp, "gpg-connect-agent")
        self.write(self.agent, FAKE_AGENT, 0o755)
        self.agent_out = os.path.join(tmp, "agent.out")
        self.write(self.agent_out, agent_keyinfo(), 0o644)
        self.secret = os.path.join(tmp, "shared.colons")
        self.write(self.secret, shared_listing(), 0o644)
        self.policy = os.path.join(tmp, "signing.json")
        self.write(self.policy, json.dumps({"default": {"format": "openpgp", "since": None, "key": SHARED}}), 0o644)
        self.terminal = False
        self.extra_env: dict[str, str] = {}
        committed = os.path.join(tmp, "committed.colons")
        self.write(committed, listing(False), 0o644)
        self.keys = os.path.join(tmp, "keys")
        os.makedirs(self.keys)
        json.dump({AID: {"login": LOGIN, "parent": None}}, open(os.path.join(self.keys, "lineage.json"), "w"))
        open(os.path.join(self.keys, AID + ".asc"), "w").write("-----BEGIN PGP PUBLIC KEY BLOCK-----\n")
        self.registry = os.path.join(tmp, "registry.json")
        self.set_placement(placed)
        self.world = {"resolvable": [SRC, DST], "accounts": [SRC], "managed": {DST: True, SRC: True}, "probe": PROBE_CLEAN,
                      "jobs": {SRC: [{"id": "j1", "state": "done", "title": "t"}, {"id": "j2", "state": "queued", "title": "u"}], DST: []},
                      "launch": {SRC: json.dumps({"provider": "anthropic", "at": "2026-12-01T00:00:00Z"})}, "keyring": {SRC: BYTES_MARK, DST: None}, "shared_has": {SRC: True, DST: False}, "listing": {"default": listing(True)}, "store": {SRC: HEAD, DST: None},
                      "apply_out": APPLY_OUT, "counts": {SRC: COUNTS, DST: COUNTS},
                      "store_id": AID, "source": SRC, "units": {SRC: {"agent-fabric-agentd.service": {"enabled": True, "active": True},
                                                                      "agent-fabric-tidy.timer": {"enabled": True, "active": True},
                                                                      CARRIER + "-daemon@p.service": {"enabled": True, "active": True},
                                                                      CARRIER + "-client@p.service": {"enabled": True, "active": True}},
                                                               DST: {"agent-fabric-agentd.service": {"enabled": False, "active": False},
                                                                     "agent-fabric-state-backup.timer": {"enabled": False, "active": False},
                                                                     "agent-fabric-harness.service": {"enabled": False, "active": False},
                                                                     "agent-fabric-state-backup.service": {"enabled": False, "active": False}}},
                      **world}
        self.save()
        self.env_vars = {**os.environ, "FAKE_HX_STATE": self.state, "FAKE_GPG_LISTING": committed, **self.fake_env()}
        self.lines: list[str] = []

    def fake_env(self) -> dict[str, str]:
        """What the fakes read: the shared key's fingerprint, marker and listings, the agent's answer, and the injected faults."""
        return {"FAKE_SHARED": SHARED, "FAKE_SHARED_MARK": SHARED_MARK, "FAKE_SHARED_LISTING": shared_listing(), "FAKE_GPG_SECRET": self.secret,
                "FAKE_AGENT_OUT": self.agent_out, **self.extra_env}

    @staticmethod
    def write(path: str, text: str, mode: int) -> None:
        with open(path, "w") as fh:
            fh.write(text)
        os.chmod(path, mode)

    def set_placement(self, host: str) -> None:
        reg = {"hosts": {SRC: {"ssh": None}, DST: {"ssh": "op@fabric-h2"}}, "placement": {LOGIN: host} if host else {}}
        json.dump(reg, open(self.registry, "w"))

    def save(self) -> None:
        json.dump(self.world, open(os.path.join(self.state, "world.json"), "w"))

    def load(self) -> dict:
        return json.load(open(os.path.join(self.state, "world.json")))

    def calls(self) -> list[dict]:
        try:
            return [json.loads(ln) for ln in open(os.path.join(self.state, "calls.log"))]
        except OSError:
            return []

    def env(self, **kw) -> Env:
        remote = lambda pid: f"git@github.com:org/{pid}.git" if pid in ("agent-fabric", "gzapp") else None   # noqa: E731
        return Env(hx=Hx(self.hx, self.env_vars), worker="@fabric/runtime/provisioning/new-agent-worker.sh", fabric_ctl=self.ctl,
                   hosts_path=self.registry, keys_dir=self.keys, remote_of=remote, canonical=lambda p: p, gpg=self.gpg,
                   say=self.lines.append, sleep=lambda s: None, policy_path=self.policy, agent=self.agent,
                   terminal=lambda: self.terminal, **kw)

    def move(self, target: str = DST, dry: bool = False) -> tuple[int, str]:
        """The move in this process, its stderr captured too (the worker phases print there); (status, all that was said)."""
        err = io.StringIO()
        saved = os.environ.copy()
        os.environ.update({"FAKE_HX_STATE": self.state, "FAKE_GPG_LISTING": os.path.join(self.tmp, "committed.colons"), **self.fake_env()})
        try:
            with contextlib.redirect_stderr(err):
                try:
                    rc = Move(self.env(), LOGIN, target, dry=dry).run()
                except Refused as exc:
                    self.lines.append(str(exc))
                    rc = 1
        finally:
            os.environ.clear()
            os.environ.update(saved)
        return rc, "\n".join(self.lines) + err.getvalue()


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
        fails += not good

    def fresh(placed: str = SRC, **world) -> Lab:
        return Lab(tempfile.mkdtemp(prefix="move-agent-test-", dir=WORK), placed, **world)

    def mutating(calls: list[dict]) -> list[str]:
        """The calls that change a host: the worker phases without --dry-run, an import, a clone, a sync, a unit verb."""
        out = []
        for c in calls:
            a = c["argv"]
            if a[0].endswith("new-agent-worker.sh") and a[1] in ("prepare", "finish") and "--dry-run" not in a:
                out.append(" ".join(a[:2]))
            elif a[0] == "gpg" and ("--import" in a or "--export-secret-keys" in a):
                out.append("gpg " + a[-1])
            elif a[0] == "sh" and ("index-pack" in a[2] or "pack-objects" in a[2]):
                out.append("store")
            elif a[0].endswith("fabric-secrets") and a[1] == "sync" or a[0].endswith("fabric-jobs") and a[1] in ("import", "export"):
                out.append(a[-1])
        return out

    # ---- the whole move, against the fake -------------------------------------------------------------------------------
    print("the move, end to end")
    lab = fresh()
    rc, said = lab.move()
    calls, world = lab.calls(), lab.load()
    check("a clean move ends 0", rc == 0, (rc, said))
    check("the account is made on the target by the worker (prepare, then finish --moved)",
          [c["argv"][1] for c in calls if c["argv"][0].endswith("new-agent-worker.sh") and c["host"] == DST and c["argv"][1] != "host-check"] == ["prepare", "finish"]
          and any("--moved" in c["argv"] for c in calls), said)
    check("finish carries --clone for the registry project it found, not for the unregistered scratch copy",
          any(c["argv"][1:2] == ["finish"] and "--clone" in c["argv"] and "agent-fabric=git@github.com:org/agent-fabric.git" in c["argv"]
              and not any("scratch" in x for x in c["argv"]) for c in calls), [c["argv"] for c in calls if c["argv"][1:2] == ["finish"]])
    check("the unregistered working copy is said as not carried", "not carried: ~/projects/scratch" in said, said)
    check("the keyring reached the target and equals the source's", world["keyring"][DST] == BYTES_MARK)
    check("the store reached the target at the source's head, and the clone script was given the source's remote and anchors",
          world["store"][DST] == HEAD and world["clone_args"] == ["git@github.com:org/store.git", "e" * 40, "f" * 40, HEAD], world.get("clone_args"))
    check("sync ran on the target, as the account", any(c["argv"][1:2] == ["sync"] and c["host"] == DST and c["as"] == LOGIN for c in calls))
    check("the jobs moved with their ids", [j["id"] for j in world["jobs"][DST]] == ["j1", "j2"], world["jobs"])
    flat = [" ".join(c["argv"]) for c in calls]
    check("no identity or store key is made: no quick-gen-key, no store init, no enrolment, no gpg keygen",
          not any(w in line for line in flat for w in ("quick-gen-key", "store init", "store_enroll", "gen-key", "enroll")), flat)
    check("the keyring export runs on the source and the import on the target, both as the account",
          any(c["argv"][:2] == ["gpg", "--batch"] and "--export-secret-keys" in c["argv"] and c["host"] == SRC and c["as"] == LOGIN for c in calls)
          and any("--import" in c["argv"] and c["host"] == DST and c["as"] == LOGIN for c in calls))
    check("the transport and control keys are not carried: nothing here names them",
          not any("transport" in line or "identity-keys" in line or "fabric-control" in line for line in flat))

    print("re-running a finished move changes nothing")
    before = len(lab.calls())
    lab.lines.clear()
    rc2, said2 = lab.move()
    again = lab.calls()[before:]
    check("exit 0 again", rc2 == 0, said2)
    check("no export, import, clone or job transfer on the re-run (only the worker phases and sync, which are idempotent)",
          [m for m in mutating(again) if not m.startswith("@fabric/") and m != "--no-pull"] == [], mutating(again))
    check("it says the keyring, store and jobs were already there",
          all(w in said2 for w in ("already on", "already on", "job(s) are already")), said2)

    print("exit 3 while the coordinator's part is open")
    lab3 = fresh(finish_rc=3)
    rc3, said3 = lab3.move()
    check("a finish that left the row to the coordinator ends 3, after the jobs still moved", rc3 == 3 and [j["id"] for j in lab3.load()["jobs"][DST]] == ["j1", "j2"], (rc3, said3))

    # ---- ADR-057 rule 11: the shared signing key, step 2b --------------------------------------------------------------------
    print("step 2b: the shared signing key, from the coordinator's keyring")
    shared_dest = os.path.join(lab.state, "dest", DST + ".shared")
    order = [(c["argv"][0], c["host"]) for c in calls]
    ready_at = next((i for i, c in enumerate(calls) if c["argv"][0].endswith("fabric-sign")), -1)
    pack_at = next((i for i, c in enumerate(calls) if c["argv"][0] == "sh" and "index-pack" in c["argv"][2]), -1)
    own_import_at = next((i for i, c in enumerate(calls) if "--import" in c["argv"] and c["host"] == DST), -1)
    check("absent on the target: carried, the coordinator's bytes reach the account's keyring", world["shared_has"][DST]
          and os.path.exists(shared_dest) and open(shared_dest).read() == SHARED_MARK, world["shared_has"])
    check("…ownertrust 6 for the shared key, then fabric-sign ready openpgp as the account on the target, after the account's own key and before the store",
          any("--import-ownertrust" in c["argv"] and c["host"] == DST for c in calls) and 0 <= own_import_at < ready_at < pack_at
          and calls[ready_at]["argv"][1:] == ["ready", "openpgp", SHARED] and calls[ready_at]["as"] == LOGIN and calls[ready_at]["host"] == DST
          and calls[ready_at]["argv"][0] == "projects/agent-fabric/bin/fabric-sign", (own_import_at, ready_at, pack_at, calls[ready_at]))
    check("…said as 2b, with the key's last 16 digits", f"2b. the shared signing key {SHARED[-16:]} is in {LOGIN}'s keyring on {DST}" in said, said)
    check("the plan names step 2b", any("2b. the shared signing key" in ln for ln in move.Move(lab.env(), LOGIN, DST, dry=True).plan()))
    check("the shared key is never asked of the source's account: its export is not a host call", not any(c["argv"][:1] == ["gpg"] and "--export-secret-keys" in c["argv"] and SHARED in c["argv"] for c in calls))

    lab2 = fresh(accounts=[SRC, DST], shared_has={SRC: True, DST: True})
    lab2.write(lab2.agent_out, agent_keyinfo(("P", "P")), 0o644)
    rc2b, said2b = lab2.move()
    calls2b = lab2.calls()
    check("already on the target: no export, no import of the shared key, and the protection is not even asked; ownertrust and ready still run",
          rc2b == 0 and not os.path.exists(os.path.join(lab2.state, "dest", DST + ".shared")) and "already in" in said2b and "the shared signing key" in said2b
          and any(c["argv"][0].endswith("fabric-sign") for c in calls2b), (rc2b, said2b))

    owner_line = f"python3 tools/fabric/move_agent.py {LOGIN} --to {DST}"
    for label, answer in (("one keygrip protected", agent_keyinfo(("C", "P"))), ("the other keygrip protected", agent_keyinfo(("P", "C"))),
                          ("both protected", agent_keyinfo(("P", "P"))),
                          ("protected but cached (the reading of `1 P` as usable that this replaces)", agent_keyinfo(("P", "P"), (True, True))),
                          ("protected, one cached, one not", agent_keyinfo(("P", "C"), (True, False)))):
        lab2 = fresh()
        lab2.write(lab2.agent_out, answer, 0o644)
        rc2b, said2b = lab2.move()
        check(f"{label}, no terminal: refused before any account is made, naming the owner's terminal line",
              rc2b == 1 and "no terminal for pinentry" in said2b and owner_line in said2b and "stored with a passphrase" in said2b
              and not any(c["argv"][1:2] == ["prepare"] for c in lab2.calls()) and mutating(lab2.calls()) == [], said2b)
    lab2 = fresh()
    lab2.write(lab2.agent_out, agent_keyinfo(("C", "P")), 0o644)
    rc2b, said2b = lab2.move()
    check("…and only the protected keygrip is named", GRIPS[1][:8] in said2b and GRIPS[0][:8] not in said2b.split("keygrip(s)")[1].split(" of the key")[0], said2b)
    lab2 = fresh()
    lab2.write(lab2.agent_out, "OK\n", 0o644)
    rc2b, said2b = lab2.move()
    check("a keygrip the agent does not list is not clear", rc2b == 1 and "stored with a passphrase (or unknown to gpg-agent)" in said2b and mutating(lab2.calls()) == [], said2b)
    lab2 = fresh()
    lab2.write(lab2.agent_out, agent_keyinfo(("C", "C"), (False, False)), 0o644)
    rc2b, said2b = lab2.move()
    check("positive control: both keygrips clear, never cached, no terminal: carried (the cached column is not read)", rc2b == 0 and lab2.load()["shared_has"][DST], said2b)
    lab2 = fresh()
    lab2.write(lab2.agent_out, "ERR 67109139 Unknown IPC command\n", 0o644)
    rc2b, said2b = lab2.move()
    check("an agent that does not answer keyinfo refuses: unknown is not clear", rc2b == 1 and "did not answer keyinfo" in said2b and mutating(lab2.calls()) == [], said2b)
    lab2 = fresh()
    lab2.write(lab2.agent_out, agent_keyinfo(("P", "P")), 0o644)
    lab2.terminal = True
    rc2b, said2b = lab2.move()
    check("positive control: protected keygrips with a terminal present go on (pinentry asks there), and carry", rc2b == 0 and lab2.load()["shared_has"][DST]
          and "pinentry asks" in said2b, said2b)
    lab2 = fresh(); lab2.extra_env = {"FAKE_GPG_SECRET_RC": "2"}
    rc2b, said2b = lab2.move()
    check("the coordinator's keyring without the key's secret is refused first, before any account is made", rc2b == 1 and "cannot be carried" in said2b
          and "holds no secret key" in said2b and mutating(lab2.calls()) == [], said2b)
    lab2 = fresh(); lab2.write(lab2.policy, json.dumps({"default": {"format": "openpgp", "since": None, "key": "not-a-fingerprint"}}), 0o644)
    rc2b, said2b = lab2.move()
    check("a policy whose key is no fingerprint is refused, not read as no key", rc2b == 1 and "not a full uppercase 40-hex OpenPGP fingerprint" in said2b and mutating(lab2.calls()) == [], said2b)
    lab2 = fresh(); os.remove(lab2.policy)
    rc2b, said2b = lab2.move()
    check("an unreadable policy is refused, not read as no key", rc2b == 1 and "could not be read from the policy" in said2b and mutating(lab2.calls()) == [], said2b)
    lab2 = fresh(); lab2.write(lab2.policy, json.dumps({"default": {"format": "openpgp", "since": None, "key": "E" * 41}}), 0o644)
    rc2b, said2b = lab2.move()
    check("a 41-digit key is refused as the policy's one reader refuses it", rc2b == 1 and "40-hex" in said2b and mutating(lab2.calls()) == [], said2b)
    lab2 = fresh(); lab2.write(lab2.policy, json.dumps({"default": {"format": "openpgp", "since": None}}), 0o644)
    rc2b, said2b = lab2.move()
    check("a policy that names no key carries none, and says so", rc2b == 0 and "the policy names none" in said2b and not lab2.load()["shared_has"][DST]
          and not any(c["argv"][0].endswith("fabric-sign") for c in lab2.calls()), said2b)
    lab2 = fresh(shared_list_rc=2, accounts=[SRC, DST])
    rc2b, said2b = lab2.move()
    check("a listing of the target's keyring that fails with status 2 but not gpg's 'No secret key' is a refusal, never absence", rc2b == 1 and "could not be read for the shared signing key" in said2b
          and mutating(lab2.calls()) == [], said2b)
    lab2 = fresh(); lab2.extra_env = {"FAKE_GPG_EXPORT_RC": "2"}
    rc2b, said2b = lab2.move()
    check("an export that fails is refused, naming the export side; nothing after it ran", rc2b == 1 and "the export here: gpg: exporting failed (injected)" in said2b
          and not lab2.load()["shared_has"][DST] and not any(c["argv"][1:2] == ["finish"] for c in lab2.calls()) and not any(c["argv"][0].endswith("fabric-secrets") for c in lab2.calls()), said2b)
    lab2 = fresh(shared_import_rc=2)
    rc2b, said2b = lab2.move()
    check("an import that fails is refused, naming the import side and the account", rc2b == 1 and f"the import as {LOGIN}: gpg: import failed (injected)" in said2b
          and not any(c["argv"][0].endswith("fabric-secrets") for c in lab2.calls()), said2b)
    lab2 = fresh(); lab2.terminal = True
    saved_term = os.environ.get("TERM")
    os.environ["TERM"] = "xterm-256color"
    try:
        rc2b, said2b = lab2.move()
    finally:
        if saved_term is None:
            os.environ.pop("TERM", None)
        else:
            os.environ["TERM"] = saved_term
    tty_calls = [c for c in lab2.calls() if "sh" in c["argv"] and any("ready openpgp" in a for a in c["argv"])]
    tty_script = lambda c: c["argv"][c["argv"].index("-c") + 1]           # noqa: E731
    check("with a terminal, the account's ready runs through the person's terminal (hostexec --tty), naming its pty for gpg and taking the key as an argument; without one it does not",
          rc2b == 0 and [c["tty"] for c in tty_calls] == [True] and "GPG_TTY=" in tty_script(tty_calls[0]) and tty_calls[0]["argv"][-1] == SHARED
          and SHARED not in tty_script(tty_calls[0]) and tty_calls[0]["argv"][:2] == ["env", "TERM=xterm-256color"] and [c["tty"] for c in calls if c["argv"][0].endswith("fabric-sign")] == [False], [c["tty"] for c in tty_calls])
    # Hx.through's stdin with --tty: the fake hostexec cannot see a pty, so the seam is read directly. A hostexec that reads its stdin
    # exits 0 only when the person's own stdin (a pipe with a marker, here) reached it; without --tty it must read the devnull.
    spy = os.path.join(WORK, "stdin-spy")
    with open(spy, "w") as fh:
        fh.write("#!/bin/sh\n[ \"$(cat)\" = person-typed ]\n")
    os.chmod(spy, 0o755)
    r_fd, w_fd = os.pipe()
    os.write(w_fd, b"person-typed")
    os.close(w_fd)
    saved_fd0 = os.dup(0)
    os.dup2(r_fd, 0)
    try:
        got_tty = Hx(spy, {}).through("h", ["x"], tty=True)
    finally:
        os.dup2(saved_fd0, 0)
        os.close(saved_fd0)
        os.close(r_fd)
    r_fd, w_fd = os.pipe()
    os.write(w_fd, b"person-typed")
    os.close(w_fd)
    saved_fd0 = os.dup(0)
    os.dup2(r_fd, 0)
    try:
        got_plain = Hx(spy, {}).through("h", ["x"])
    finally:
        os.dup2(saved_fd0, 0)
        os.close(saved_fd0)
        os.close(r_fd)
    check("Hx.through with tty inherits the person's stdin (ssh allocates a pty only then); without it the command reads the devnull",
          got_tty == 0 and got_plain != 0, (got_tty, got_plain))
    lab2 = fresh(ready_rc=1, )
    lab2.terminal = True
    rc2b, said2b = lab2.move()
    check("…a ready that fails on the terminal is the same refusal, exit 1, its status named", rc2b == 1 and f"{LOGIN} cannot sign on {DST}" in said2b and "exit 1, above" in said2b, said2b)
    lab2 = fresh(ready_rc=1)
    rc2b, said2b = lab2.move()
    check("a ready that fails after the carry is refused: the account cannot sign", rc2b == 1 and f"{LOGIN} cannot sign on {DST}" in said2b
          and "no calendar answered" in said2b and not any(c["argv"][0].endswith("fabric-secrets") for c in lab2.calls()), said2b)
    lab2 = fresh()
    rc2b, said2b = lab2.move(dry=True)
    check("the dry run plans 2b and carries nothing", rc2b == 0 and "would: 2b. the shared signing key" in said2b and not lab2.load()["shared_has"][DST], said2b)

    # ---- j199: the working state, restored after the jobs ------------------------------------------------------------------
    print("the working state (step 5b), restored after the jobs, at the store revision carried")

    def secrets_state(c: dict) -> bool:
        return c["argv"][0].endswith("fabric-secrets") and c["argv"][1:2] == ["state"]
    names = [(i, c) for i, c in enumerate(calls)]
    imp = [i for i, c in names if c["argv"][0].endswith("fabric-jobs") and c["argv"][1] == "import" and c["host"] == DST]
    app = [i for i, c in names if secrets_state(c) and c["argv"][2] == "apply"]
    check("the restore runs once, on the target, as the moved account, after the jobs are imported",
          len(app) == 1 and imp and app[0] > imp[0] and calls[app[0]]["host"] == DST and calls[app[0]]["as"] == LOGIN, (imp, app))
    check("it takes the store revision the move carried (the probe's head), not the latest, and leaves the jobs to their own step",
          app and calls[app[0]]["argv"][3:] == ["--rev", HEAD, "--except", "state/jobs.json"], calls[app[0]]["argv"] if app else None)
    cnt = [(c["host"], c["as"]) for c in calls if secrets_state(c) and c["argv"][2] == "count"]
    check("the counts are read after the restore, on the source and on the target, as the account",
          cnt == [(SRC, LOGIN), (DST, LOGIN)] and max(i for i, c in names if secrets_state(c) and c["argv"][2] == "count") > app[0], cnt)
    check("it prints what the restore did per class, the kept files, and the date of the backup",
          "5b. working state: the backup of 2026-" in said and "memory: 3 restored, 0 already there, 0 kept" in said
          and "state: 4 restored, 1 already there, 1 kept" in said, said)
    check("it prints the read-back, files per class, source against target, equal here",
          "5b. read-back, files per class (develop-qzapp -> fabric-h2): memory 3 -> 3, plans 1 -> 1, state 7 -> 7; equal; 1 file(s) kept as newer on fabric-h2" in said, said)
    lab = fresh(counts={SRC: COUNTS, DST: "state-count memory=2 plans=1 state=7\n"})
    rc, said = lab.move()
    check("a class whose counts differ is named as differing, the move still ends 0",
          rc == 0 and "memory 3 -> 2, plans 1 -> 1, state 7 -> 7; memory differ" in said, (rc, said))
    lab = fresh(apply_err="fabric-secrets state: kept /home/edge-hosting/.local/state/agent-fabric/agents/edge-hosting/gzcoord-sent.jsonl (changed after the backup was taken)\n")
    rc, said = lab.move()
    check("a file kept as newer is named in the move's output", rc == 0 and "gzcoord-sent.jsonl (changed after the backup was taken)" in said, said)
    lab = fresh(apply_rc=1)
    rc, said = lab.move()
    check("a restore the target refuses ends 1, names the revision, and the jobs had moved before it",
          rc == 1 and f"from the store revision {HEAD[:12]}" in said and [j["id"] for j in lab.load()["jobs"][DST]] == ["j1", "j2"], (rc, said))
    for label, bad in (("an answer that is not its counts", "hello\n"), ("a bare taken line", APPLY_OUT.replace("state-apply taken 1796600000\n", "state-apply taken \n")), ("a class missing from it", APPLY_OUT.replace("state-apply plans restored=1 present=0 kept=0\n", "")),
                       ("a class twice", APPLY_OUT + "state-apply plans restored=1 present=0 kept=0\n"), ("no date of the backup", APPLY_OUT.replace("state-apply taken 1796600000\n", "")),
                       ("a count that is not a number", APPLY_OUT.replace("restored=3", "restored=x"))):
        lab = fresh(apply_out=bad)
        rc, said = lab.move()
        check(f"{label} is a refusal, never zero files", rc == 1 and "answered something else than its counts" in said, (rc, said))
    for label, bad in (("not counts", "nothing\n"), ("a class missing", "state-count memory=3 plans=1\n"), ("a class unknown", "state-count memory=3 plans=1 state=7 extra=1\n")):
        lab = fresh(counts={SRC: COUNTS, DST: bad})
        rc, said = lab.move()
        check(f"counts of the target that are {label} are refused, not compared", rc == 1 and "could not be counted on fabric-h2" in said, (rc, said))
    lab = fresh()
    rc, said = lab.move(dry=True)
    check("a dry run says the step and runs neither the restore nor a count",
          "would: 5b. working state" in said and not any(secrets_state(c) for c in lab.calls()), said)
    lab = fresh()
    lab.move()
    n = len(lab.calls())
    rc, said = lab.move()
    check("a re-run restores again, as many times as it is run: the jobs step does nothing, the restore is asked the same",
          rc == 0 and len([c for c in lab.calls()[n:] if secrets_state(c) and c["argv"][2] == "apply"]) == 1, said)

    print("the restore itself, on files (statecopy.state_apply), the committed copy at a revision")
    from unittest import mock
    sys.path.insert(0, os.path.join(ROOT, "runtime"))
    from secretstore import statecopy as sc  # noqa: E402
    from secretstore.core import StoreError  # noqa: E402
    check("the move's class names are the statecopy's, in its order (the two sides parse each other's lines)",
          move.STATE_CLASSES == sc.CLASSES and move.JOBS_MEMBER in sc._STATE_NAMES, (move.STATE_CLASSES, sc.CLASSES))
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        sdir, cdir = os.path.join(t, "state"), os.path.join(t, "claude")
        taken, old, new = 1_000_000_000, 900_000_000, 2_000_000_000

        def put(root: str, rel: str, data: bytes, mtime: int | None = None) -> str:
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(data)
            if mtime is not None:
                os.utime(path, (mtime, mtime))
            return path

        def read(path: str) -> bytes | None:
            try:
                return open(path, "rb").read()
            except FileNotFoundError:
                return None
        tarball = sc.make_tar({"state/jobs.json": b"STALE-JOBS", "state/role-history.jsonl": b"from-backup\n", "state/gzcoord-sent.jsonl": b"sent\n",
                               "state/episodic.db": b"DB", "state/reviews/r1/note.md": b"review\n",
                               "claude/projects/p/memory/m.md": b"memory\n", "claude/projects/p/memory/n.md": b"same\n", "claude/plans/plan.md": b"plan\n"})
        put(sdir, "role-history.jsonl", b"written-on-target\n", new)          # changed after the backup: kept
        put(sdir, "gzcoord-sent.jsonl", b"older\n", old)                      # older and different: replaced
        put(cdir, "projects/p/memory/n.md", b"same\n", new)                   # the same bytes: present, whatever its time
        put(sdir, "jobs.json", b"IMPORTED-JOBS", new)
        with mock.patch.object(sc, "backup_at", lambda rev, aid=None: (b"sealed", taken)), mock.patch.object(sc, "_decrypt", lambda sealed: tarball):
            r = sc.state_apply(sdir, cdir, HEAD, (move.JOBS_MEMBER,))
        check("the role history the target wrote itself is merged: the backup's lines, then the target's, none lost",
              read(os.path.join(sdir, "role-history.jsonl")) == b"from-backup\nwritten-on-target\n" and r["kept"] == [], (r, read(os.path.join(sdir, "role-history.jsonl"))))
        check("…an older file that differs is replaced, an absent one laid, an identical one left",
              read(os.path.join(sdir, "gzcoord-sent.jsonl")) == b"sent\n" and read(os.path.join(sdir, "episodic.db")) == b"DB"
              and read(os.path.join(sdir, "reviews", "r1", "note.md")) == b"review\n" and read(os.path.join(cdir, "plans", "plan.md")) == b"plan\n"
              and read(os.path.join(cdir, "projects", "p", "memory", "m.md")) == b"memory\n", r)
        check("…the jobs member is skipped: the imported file is untouched", read(os.path.join(sdir, "jobs.json")) == b"IMPORTED-JOBS", r)
        check("…counts per class: restored, present, kept",
              r["memory"] == {"restored": 1, "present": 1, "kept": 0} and r["plans"] == {"restored": 1, "present": 0, "kept": 0}
              and r["state"] == {"restored": 4, "present": 0, "kept": 0} and r["taken"] == taken, r)
        check("…files laid are 0600 and no temporary file is left behind",
              os.stat(os.path.join(sdir, "episodic.db")).st_mode & 0o777 == 0o600
              and not [f for d, _, fs in os.walk(t) for f in fs if f.startswith(".restore-")])
        with mock.patch.object(sc, "backup_at", lambda rev, aid=None: (b"sealed", taken)), mock.patch.object(sc, "_decrypt", lambda sealed: tarball):
            again = sc.state_apply(sdir, cdir, HEAD, (move.JOBS_MEMBER,))
        check("a repeat changes nothing: every file is present or kept",
              all(again[c]["restored"] == 0 for c in sc.CLASSES) and sum(again[c]["present"] for c in sc.CLASSES) == 7 and again["state"]["kept"] == 0
              and read(os.path.join(sdir, "role-history.jsonl")) == b"from-backup\nwritten-on-target\n", again)
        keep = put(sdir, "gzcoord-sent.jsonl", b"newer-than-backup\n", new)
        with mock.patch.object(sc, "backup_at", lambda rev, aid=None: (b"sealed", taken)), mock.patch.object(sc, "_decrypt", lambda sealed: tarball):
            rk = sc.state_apply(sdir, cdir, HEAD, (move.JOBS_MEMBER,))
        check("any other file changed after the backup was taken is kept, whole, and named", read(keep) == b"newer-than-backup\n" and rk["kept"] == [keep], (rk, read(keep)))
        # Failure classes of the home paths: each a refusal in one line, never a traceback, nothing laid.
        def apply_to(sd: str, cd: str, rev: str = HEAD) -> str:
            with mock.patch.object(sc, "backup_at", lambda r, aid=None: (b"sealed", taken)), mock.patch.object(sc, "_decrypt", lambda sealed: tarball):
                try:
                    sc.state_apply(sd, cd, rev)
                except StoreError as exc:
                    return str(exc)
            return ""
        if os.geteuid() != 0:
            put(os.path.join(t, "s4"), "role-history.jsonl", b"x\n", new)
            os.chmod(os.path.join(t, "s4", "role-history.jsonl"), 0)
            said = apply_to(os.path.join(t, "s4"), os.path.join(t, "c4"))
            check("a home file that cannot be read is a refusal worded for a restore, nothing laid",
                  "Permission denied" in said and "nothing was restored" in said and not os.path.exists(os.path.join(t, "c4")), said)
            os.chmod(os.path.join(t, "s4", "role-history.jsonl"), 0o600)
            unreadable = os.path.join(t, "sealed-unreadable")
            open(unreadable, "wb").close()
            os.chmod(unreadable, 0)
            try:
                sc.state_restore(os.path.join(t, "r5"), unreadable)
                said = ""
            except StoreError as exc:
                said = str(exc)
            check("state restore of an unreadable --from file is the one-line decrypt refusal, as before", "could not be decrypted" in said, said)
        put(os.path.join(t, "s6"), "reviews", b"a file where a directory goes")
        said = apply_to(os.path.join(t, "s6"), os.path.join(t, "c6"))
        check("a home path whose parent is a file is a refusal, not a traceback", said != "" and "nothing was restored" in said or "the restore stopped here" in said, said)
        put(os.path.join(t, "s7"), "episodic.db-wal", b"stale")
        said = apply_to(os.path.join(t, "s7"), os.path.join(t, "c7"))
        check("a journal to be laid beside a stale write-ahead log is refused before any write: neither the journal nor the memory and plans",
              "write-ahead log" in said and not os.path.exists(os.path.join(t, "s7", "episodic.db")) and not os.path.exists(os.path.join(t, "c7")), said)
        calls_to_git = []
        with mock.patch.object(sc, "backup_at", lambda r, aid=None: calls_to_git.append(r) or (b"", 0)):
            try:
                sc.state_apply(os.path.join(t, "s8"), os.path.join(t, "c8"), "--output=x")
                said = ""
            except StoreError as exc:
                said = str(exc)
        check("a revision that is not a full commit id is refused before the store is asked", "not a full commit id" in said and calls_to_git == [], (said, calls_to_git))
        # What a tar may hold: only what collect() produces, and nothing is written when one member is not that.
        stray = sc.make_tar({"state/jobs.json": b"1", "state/binding.json": b"X", "claude/settings.json": b"Y"})
        empty_s, empty_c = os.path.join(t, "s2"), os.path.join(t, "c2")
        with mock.patch.object(sc, "backup_at", lambda rev, aid=None: (b"sealed", taken)), mock.patch.object(sc, "_decrypt", lambda sealed: stray):
            try:
                sc.state_apply(empty_s, empty_c, HEAD)
                said = ""
            except StoreError as exc:
                said = str(exc)
        check("…the refusal names the member and nothing was laid", "not a file of the working-state set" in said and not os.path.exists(empty_s), said)
        # A link below the root is not written through.
        elsewhere = os.path.join(t, "elsewhere")
        os.makedirs(elsewhere)
        os.makedirs(os.path.join(t, "s3"))
        os.symlink(elsewhere, os.path.join(t, "s3", "reviews"))
        with mock.patch.object(sc, "backup_at", lambda rev, aid=None: (b"sealed", taken)), mock.patch.object(sc, "_decrypt", lambda sealed: tarball):
            try:
                sc.state_apply(os.path.join(t, "s3"), os.path.join(t, "c3"), HEAD)
                said = ""
            except StoreError as exc:
                said = str(exc)
        check("a directory of the home that is a link is refused, nothing written through it", "is a link" in said and os.listdir(elsewhere) == [], (said, os.listdir(elsewhere)))
        check("a full commit id passes the revision pattern", sc.REV.fullmatch(HEAD) is not None)
        # The counts are the collect set's, per class.
        put(sdir, "interweave/inbox.jsonl", b"never")
        counts = sc.class_counts(["state/jobs.json", "state/reviews/a/b", "claude/plans/p.md", "claude/projects/x/memory/a/b.md", "claude/projects/x/other.jsonl", "state/binding.json"])
        check("class_counts: memory under projects/*/memory, plans, state; what collect never produces counts nowhere",
              counts == {"memory": 1, "plans": 1, "state": 2}, counts)
    # The copy is the one COMMITTED at the revision, whatever the store holds now: a real store, git only.
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        store = os.path.join(t, "store")
        genv = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x"}
        os.makedirs(os.path.join(store, "state"))
        subprocess.run(["git", "init", "-q", "-b", "main", store], check=True, env=genv)
        open(os.path.join(store, ".agent-id"), "w").write(AID + "\n")
        revs = []
        for n, ts in ((1, 1_000_000_000), (2, 1_500_000_000)):
            open(os.path.join(store, "state", f"{AID}.tar.gpg"), "wb").write(f"SEALED-{n}".encode())
            subprocess.run(["git", "-C", store, "add", "-A"], check=True, env=genv)
            subprocess.run(["git", "-C", store, "commit", "-q", "-m", f"b{n}"], check=True, env={**genv, "GIT_COMMITTER_DATE": f"{ts} +0000", "GIT_AUTHOR_DATE": f"{ts} +0000"})
            revs.append(subprocess.run(["git", "-C", store, "rev-parse", "HEAD"], check=True, capture_output=True, text=True, env=genv).stdout.strip())
        open(os.path.join(store, ".gitignore"), "w").write("x\n")                   # a later commit that does not touch the copy
        subprocess.run(["git", "-C", store, "add", "-A"], check=True, env=genv)
        subprocess.run(["git", "-C", store, "commit", "-q", "-m", "later"], check=True, env={**genv, "GIT_COMMITTER_DATE": "1700000000 +0000"})
        later = subprocess.run(["git", "-C", store, "rev-parse", "HEAD"], check=True, capture_output=True, text=True, env=genv).stdout.strip()
        saved_env = os.environ.get("AGENT_FABRIC_SECRET_STORE")
        os.environ["AGENT_FABRIC_SECRET_STORE"] = store
        try:
            first, second, third = sc.backup_at(revs[0]), sc.backup_at(revs[1]), sc.backup_at(later)
            try:
                sc.backup_at("0" * 40)
                gone = ""
            except StoreError as exc:
                gone = str(exc)
        finally:
            if saved_env is None:
                os.environ.pop("AGENT_FABRIC_SECRET_STORE")
            else:
                os.environ["AGENT_FABRIC_SECRET_STORE"] = saved_env
        check("backup_at reads the copy as committed at the revision, with the time of the commit that took it, not the working tree's",
              first == (b"SEALED-1", 1_000_000_000) and second == (b"SEALED-2", 1_500_000_000), (first, second))
        check("…a later commit that left the copy alone gives the copy's own time, not the later one's", third == (b"SEALED-2", 1_500_000_000), third)
        check("…a revision the store does not hold is a refusal naming it", "no backup of this login at 000000000000" in gone, gone)

    # ---- item 1: each refusal, named ------------------------------------------------------------------------------------------
    print("refusals (item 1), each named, nothing made")

    def refused(label: str, needle: str, placed: str = SRC, target: str = DST, **world) -> None:
        lab = fresh(placed, **world)
        rc, said = lab.move(target)
        check(f"{label}: exit 1 naming it", rc == 1 and needle in said, said)
        check(f"{label}: no host is changed", mutating(lab.calls()) == [], mutating(lab.calls()))

    refused("a login placed nowhere", "is not placed on any host", placed="")
    refused("a login already placed on the target", "already placed on fabric-h2", placed=DST)
    refused("a target the registry does not hold", "is not registered", target="no-such-host")
    refused("a target that cannot be reached by hostexec", "has no route", resolvable=[SRC])
    refused("a target whose managed settings are not in force", "managed settings are not in force on fabric-h2", managed={DST: False, SRC: True})
    refused("a source with an active job", "has an active job: j9",
            jobs={SRC: [{"id": "j9", "state": "active", "title": "x"}], DST: []})
    refused("a source whose jobs cannot be read", "job list could not be read", fail={SRC: {"projects/agent-fabric/bin/fabric-jobs": 1}})
    refused("a dirty working copy", "working copy ~/projects/agent-fabric on develop-qzapp is not clean",
            probe=PROBE_CLEAN.replace("move-probe\trepo", "move-probe\tdirty\tagent-fabric\nmove-probe\trepo", 1))
    refused("an unpushed branch", "branch feat/x of ~/projects/agent-fabric on develop-qzapp has commits on no remote",
            probe=PROBE_CLEAN.replace("move-probe\trepo", "move-probe\tunpushed\tagent-fabric\tfeat/x\nmove-probe\trepo", 1))
    refused("an unreadable working copy", "could not be read", probe=PROBE_CLEAN.replace("move-probe\trepo", "move-probe\tunreadable\tagent-fabric\nmove-probe\trepo", 1))
    refused("a probe that never reached its end (unknown is not clean)", "could not be read on develop-qzapp", probe=PROBE_CLEAN.replace("move-probe\tdone\n", ""))
    refused("a store with commits not on its remote", "has commits not on its remote", probe=PROBE_CLEAN.replace("move-probe\tstore-head", "move-probe\tstore-unpushed\nmove-probe\tstore-head", 1))
    refused("a store encrypted to another key", "is encrypted to " + "9" * 40, probe=PROBE_CLEAN.replace(f"store-gpgid\t{PRIM}", "store-gpgid\t" + "9" * 40))
    refused("a store with no trust anchor to carry", "has no trust to carry", probe=PROBE_CLEAN.replace("store-trust\t" + "e" * 40, "store-trust\t"))
    refused("a store with no remote to carry", "has no url to carry", probe=PROBE_CLEAN.replace("store-url\tgit@github.com:org/store.git", "store-url\t"))
    refused("a source key that is not the committed one", "is not the committed one", listing={"default": listing(True, drop=SUBS)})
    refused("a source with no secret key", "holds no secret key", keyring={SRC: None, DST: None})
    lab = fresh(probe=PROBE_CLEAN.replace("move-probe\trepo", "move-probe\tdirty\tagent-fabric\nmove-probe\trepo", 1), managed={DST: False, SRC: True},
               jobs={SRC: [{"id": "j9", "state": "active", "title": "x"}], DST: []})
    rc, said = lab.move()
    check("every failure is said in one run, not one per attempt", said.count("refused:") == 3, said)

    # ---- the carried key: the fingerprints read back --------------------------------------------------------------------------
    print("the carried key is read back against the committed one (item 3)")
    lab = fresh(listing={"default": listing(True), DST: listing(True, extra="E" * 40)})
    rc, said = lab.move()
    check("a target holding a subkey the committed key lacks is refused", rc == 1 and "not in the committed key" in said, said)
    check("and nothing after the key was done: no store clone, no sync, no jobs", [m for m in mutating(lab.calls()) if m in ("store", "--no-pull", "import")] == [], mutating(lab.calls()))
    lab = fresh()
    rc, said = lab.move()
    check("the source's launch provider is recorded on the target before finish (never left to --no-claude-account's openrouter)",
          rc in (0, 3) and lab.load().get("launch_written", {}).get(DST) == "anthropic", (rc, said))
    order = [c["argv"][1] if c["argv"][0].endswith("new-agent-worker.sh") else ("launch" if "launch_record.py" in " ".join(c["argv"]) else "") for c in lab.calls()]
    check("and it is recorded after prepare and before finish", [o for o in order if o in ("prepare", "launch", "finish")] == ["prepare", "launch", "finish"], order)
    lab = fresh(jobs={SRC: [{"id": "j1", "state": "active", "title": "TITLE-OF-THE-JOB"}], DST: []})
    rc, said = lab.move()
    check("an active job is refused by its id; its title (job text) is in no message", rc == 1 and "active job: j1" in said and "TITLE-OF-THE-JOB" not in said, said)
    lab = fresh(launch={})
    try:
        rc, said = lab.move()
    except Exception as exc:
        rc, said = -1, repr(exc)
    check("a source with no readable launch record is refused: a move does not guess what it ran on", rc == 1 and "launch provider could not be read" in said
          and not mutating(lab.calls()), said)
    lab = fresh(launch={SRC: json.dumps({"provider": "elsewhere"})})
    try:
        rc, said = lab.move()
    except Exception as exc:      # a check that is missing must show as a failed case, not a crashed suite
        rc, said = -1, repr(exc)
    check("a launch record naming a provider the fabric does not know is refused", rc == 1 and "launch provider could not be read" in said, said)
    lab = fresh(probe=PROBE_CLEAN.replace(f"move-probe\tstore-gpgid\t{PRIM}\n", ""))
    rc, said = lab.move()
    check("a store whose .gpg-id could not be read is refused at the preflight", rc == 1 and "has no gpgid to carry" in said and not mutating(lab.calls()), said)
    from provisioning.move_host import Result
    from provisioning import move_host
    r_fd, w_fd = os.pipe()
    os.write(w_fd, b"first line\n" + b"x" * 9000 + b"\nthe last line\n")
    os.close(w_fd)
    kept_err: list[bytes] = []
    move_host._drain(os.fdopen(r_fd, "rb"), kept_err)
    check("a flood of stderr keeps its last bytes, so the refusal quotes the last line said",
          Result(1, "", b"".join(kept_err).decode()).why() == "the last line" and len(b"".join(kept_err)) < 4096 + 4096, b"".join(kept_err)[-30:])
    check("a pipe whose importer failed and whose exporter died of the broken pipe names the importer first",
          move.pipe_failure("the store carry", "a", "b", Result(141, "", "fatal: write error: Broken pipe"), Result(3, "", "x already exists on this host"))
          .startswith("the store carry on b failed: x already exists on this host"))
    check("an exporter that failed alone is named", move.pipe_failure("c", "a", "b", Result(2, "", "gpg: no key"), Result(0, "", "")) == "c on a failed: gpg: no key")
    check("a clean pipe is no failure", move.pipe_failure("c", "a", "b", Result(0, "", ""), Result(0, "", "")) is None)
    lab = fresh()
    open(os.path.join(lab.tmp, "committed.colons"), "w").write(listing(False).replace(PRIM, "G" * 40))
    rc, said = lab.move()
    check("a committed fingerprint that is not hexadecimal is refused before anything reaches a command line", rc == 1 and "not hexadecimal" in said
          and not [c for c in lab.calls() if "--export-secret-keys" in c["argv"]], said)
    lab = fresh(listing={"default": listing(True), DST: listing(True, drop=SUBS)})
    rc, said = lab.move()
    check("a target missing the signing subkey is refused", rc == 1 and "is not on the target" in said, said)
    lab = fresh(listing={"default": listing(True), DST: listing(True, stub=SUBS)})
    rc, said = lab.move()
    check("a signing subkey that is only a stub (its secret elsewhere) is refused", rc == 1 and "without its secret" in said, said)
    lab = fresh(listing={"default": listing(True), DST: listing(True, stub=PRIM)})
    rc, said = lab.move()
    check("a primary key that is only a stub is refused", rc == 1 and "primary key" in said and "without its secret" in said, said)
    lab = fresh(sign_ok=False)
    rc, said = lab.move()
    check("a signing subkey that cannot sign is refused after the read-back", rc == 1 and "test signature" in said, said)
    lab = fresh(fail={SRC: {"gpg": 2}}, keyring={SRC: BYTES_MARK, DST: None})
    rc, said = lab.move()
    check("a source gpg that fails is a refusal at preflight, not a transfer", rc == 1 and mutating(lab.calls()) == [], said)
    check("mk.mismatches: equal keys, no lines; a revoked committed subkey is not required",
          mk.mismatches(mk.parse_keys(listing(False)), mk.parse_keys(listing(True))) == []
          and mk.mismatches(mk.parse_keys(listing(False)), mk.parse_keys(listing(True, drop=SUBE))) != [])
    revoked = listing(False, revoked=SUBE)
    check("a revoked committed subkey need not be on the target", mk.mismatches(mk.parse_keys(revoked), mk.parse_keys(listing(True, drop=SUBE))) == [],
          mk.mismatches(mk.parse_keys(revoked), mk.parse_keys(listing(True, drop=SUBE))))

    # ---- the secret never lands -----------------------------------------------------------------------------------------------
    print("no key byte reaches a file, a stream or an argument on this side (item 3)")

    def leaks_of(root: str, mark: str) -> list[str]:
        return [os.path.join(dp, fn) for dp, _dn, fns in os.walk(root) for fn in fns
                if mark.encode() in open(os.path.join(dp, fn), "rb").read()]

    def leaks(root: str, skip: set[str]) -> list[str]:
        found = []
        for dp, _dn, fns in os.walk(root):
            for fn in fns:
                p = os.path.join(dp, fn)
                if p in skip:
                    continue
                try:
                    if BYTES_MARK.encode() in open(p, "rb").read():
                        found.append(p)
                except OSError:
                    pass
        return found

    lab = fresh()
    scratch = os.path.join(lab.tmp, "scratch-home")
    os.makedirs(scratch)
    cwd, old_tmp = os.getcwd(), tempfile.tempdir
    os.chdir(scratch)
    tempfile.tempdir = scratch
    home_before = os.environ.get("HOME")
    os.environ["HOME"] = scratch
    try:
        rc, said = lab.move()
    finally:
        os.chdir(cwd)
        tempfile.tempdir = old_tmp
        if home_before is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = home_before
    dest = os.path.join(lab.state, "dest", DST + ".keyring")
    world_json = os.path.join(lab.state, "world.json")    # the fake's own database: it IS the target's keyring, by design
    check("the move succeeded (so the scan below looked at a real run)", rc == 0, said)
    check("positive control: the marker is at its destination, the target's keyring", BYTES_MARK in open(dest).read())
    check("no file under the coordinator's scratch HOME, temp dir or the fixture holds the marker, but the target's keyring",
          leaks(lab.tmp, {dest, world_json}) == [], leaks(lab.tmp, {dest, world_json}))
    check("the marker is in no stream this process wrote", BYTES_MARK not in said)
    check("the marker is in no argument of any host call", not any(BYTES_MARK in " ".join(c["argv"]) for c in lab.calls()))
    shared_dest = os.path.join(lab.state, "dest", DST + ".shared")
    check("positive control: the shared key's marker is at its destination, and only there (no file, stream or argument holds it)",
          SHARED_MARK in open(shared_dest).read() and SHARED_MARK not in said and not any(SHARED_MARK in " ".join(c["argv"]) for c in lab.calls())
          and not [p for p in leaks_of(lab.tmp, SHARED_MARK) if p not in (shared_dest, world_json)], leaks_of(lab.tmp, SHARED_MARK))
    plant = os.path.join(lab.tmp, "planted")
    open(plant, "w").write("x" + BYTES_MARK)
    check("the scan itself finds a leak when one is planted", leaks(lab.tmp, {dest, world_json}) == [plant], leaks(lab.tmp, {dest, world_json}))

    # ---- the store, jobs and the dry run -------------------------------------------------------------------------------------------
    print("the store and the jobs on a target that already holds something")
    lab = fresh(store={SRC: HEAD, DST: "9" * 40}, ff_fail=True)
    rc, said = lab.move()
    check("a store on the target that cannot be fast-forwarded to the source's is not replaced", rc == 1 and "is not replaced" in said and "store" not in mutating(lab.calls()), said)
    lab = fresh(store={SRC: HEAD, DST: "9" * 40})
    rc, said = lab.move()
    check("a target store that is only behind (the source's moved on while the roster waited) is fast-forwarded from its remote, and the move goes on",
          rc in (0, 3) and "fast-forwarded" in said and lab.load()["store"][DST] == HEAD, (rc, said))
    lab = fresh(store_id="01a00bc1-0000-7000-8000-000000000000")
    rc, said = lab.move()
    check("a store that answers another agent id is refused", rc == 1 and "answers agent id" in said, said)
    lab = fresh(jobs={SRC: [{"id": "j1", "state": "done", "title": "t"}], DST: [{"id": "j77", "state": "queued", "title": "z"}]})
    rc, said = lab.move()
    check("a target job list that is not the source's is not merged, and the refusal says how to reset the unused one", rc == 1 and "not merged" not in said and "remove" in said and "jobs.json" in said, said)
    lab = fresh(jobs={SRC: [{"id": "j1", "state": "paused", "title": "t"}], DST: [{"id": "j1", "state": "done", "title": "t"}]})
    rc, said = lab.move()
    check("the same ids in another state are not 'already carried'", rc == 1 and "ids or states differ" in said, said)
    lab = fresh(jobs={SRC: [], DST: []})
    rc, said = lab.move()
    check("no jobs: said, nothing piped", rc == 0 and "the source has none" in said and not any(c["argv"][0].endswith("fabric-jobs") and c["argv"][1] in ("export", "import") for c in lab.calls()), said)
    lab = fresh(sync_rc=1)
    rc, said = lab.move()
    check("a sync that fails stops the move before the second worker phase", rc == 1 and "fabric-secrets sync" in said
          and not any(c["argv"][1:2] == ["finish"] for c in lab.calls()), said)

    print("--dry-run")
    lab = fresh()
    rc, said = lab.move(dry=True)
    check("a dry run of a clean move ends 0 and prints every step", rc == 0 and all(f"would: {n}." in said for n in "123456"), said)
    check("no key, store or job is moved and no real worker phase runs", mutating(lab.calls()) == [], mutating(lab.calls()))
    check("the worker phases it did call were dry", all("--dry-run" in c["argv"] for c in lab.calls() if c["argv"][0].endswith("new-agent-worker.sh") and c["argv"][1] != "host-check"))
    check("the dry run changed nothing in the world", lab.load()["keyring"][DST] is None and lab.load()["jobs"][DST] == [])
    lab = fresh(managed={DST: False, SRC: True})
    rc, said = lab.move(dry=True)
    check("a dry run says the refusals and still prints the plan", rc == 1 and "refused:" in said and "would: 2." in said, said)

    # ---- the probe and the clone scripts, run for real ------------------------------------------------------------------------------
    print("the probe script, against real repositories")
    home = tempfile.mkdtemp(prefix="move-agent-home-", dir=WORK)
    env = {"PATH": os.environ["PATH"], "HOME": home, "LANG": "C.UTF-8", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}

    def git(cwd: str, *args: str) -> str:
        r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.strip()

    def repo(name: str, remote: bool = True) -> str:
        d = os.path.join(home, "projects", name)
        os.makedirs(d)
        git(d, "init", "-q", "-b", "main")
        open(os.path.join(d, "f"), "w").write("1")
        git(d, "add", "f")
        git(d, "commit", "-qm", "one")
        if remote:
            bare = os.path.join(home, "remotes", name + ".git")
            subprocess.run(["git", "init", "-q", "--bare", bare], env=env, check=True)
            git(d, "remote", "add", "origin", bare)
            git(d, "push", "-q", "origin", "main")
            git(d, "fetch", "-q", "origin")
        return d
    repo("clean")
    open(os.path.join(repo("dirty"), "g"), "w").write("2")                       # untracked
    c = repo("ahead"); open(os.path.join(c, "f"), "w").write("2"); git(c, "commit", "-qam", "two")
    c = repo("otherbranch"); git(c, "checkout", "-qb", "feat/y"); open(os.path.join(c, "f"), "w").write("3"); git(c, "commit", "-qam", "three")
    git(c, "checkout", "-q", "main")
    c = repo("detached"); open(os.path.join(c, "f"), "w").write("4"); git(c, "commit", "-qam", "four"); git(c, "checkout", "-q", "--detach")
    repo("noremote", remote=False)
    c = repo("pushedother"); git(c, "checkout", "-qb", "renamed"); git(c, "push", "-q", "origin", "renamed:elsewhere"); git(c, "fetch", "-q", "origin")
    os.makedirs(os.path.join(home, "projects", "plain-dir"))
    store = os.path.join(home, move.STORE_REL)
    os.makedirs(store)
    git(store, "init", "-q", "-b", "main")
    open(os.path.join(store, ".gpg-id"), "w").write(PRIM + "\n")
    git(store, "add", ".gpg-id"); git(store, "commit", "-qm", "init")
    git(store, "remote", "add", "origin", "git@example.com:org/store.git")
    git(store, "config", move.TRUST_KEY, git(store, "rev-parse", "HEAD"))
    pr = subprocess.run(["sh", "-c", move.PROBE, "_"], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
    p = move.parse_probe(pr.stdout)
    check("it runs to its end (the `done` tag)", pr.returncode == 0 and p.done, (pr.returncode, pr.stderr, pr.stdout))
    check("an untracked file is dirt", p.dirty == ["dirty"], p.dirty)
    check("a commit on a checked-out branch, a branch other than the checked-out one, a detached HEAD and a repo with no remote are all unpushed",
          {("ahead", "main"), ("ahead", "HEAD"), ("otherbranch", "feat/y"), ("detached", "HEAD"), ("noremote", "main"), ("noremote", "HEAD")} <= set(p.unpushed)
          and not any(n in ("clean", "dirty", "pushedother") for n, _ in p.unpushed), p.unpushed)
    check("a branch pushed under another name is pushed", not any(n == "pushedother" for n, _ in p.unpushed), p.unpushed)
    check("a clean pushed clone is neither dirty nor unpushed, and only real clones are listed as repos", "clean" not in p.dirty and not any(n == "clean" for n, _ in p.unpushed)
          and sorted(p.repos) == sorted(["clean", "dirty", "ahead", "otherbranch", "detached", "noremote", "pushedother"]), p.repos)
    check("the store is read: present, its head, url, trust anchor and key id; its commits are not on an origin/main it does not have, so it is unreadable",
          p.store.get("presence") == "present" and len(p.store.get("head", "")) == 40 and p.store.get("url") == "git@example.com:org/store.git"
          and p.store.get("gpgid") == PRIM and "store-unreadable" in p.flags, (p.store, p.flags))
    git(store, "update-ref", "refs/remotes/origin/main", "HEAD")
    p2 = move.parse_probe(subprocess.run(["sh", "-c", move.PROBE, "_"], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL).stdout)
    check("with its commits on origin/main the store is neither unpushed nor unreadable", not ({"store-unpushed", "store-unreadable", "store-dirty"} & p2.flags), p2.flags)
    open(os.path.join(store, "new"), "w").write("x"); git(store, "add", "new"); git(store, "commit", "-qm", "local")
    p3 = move.parse_probe(subprocess.run(["sh", "-c", move.PROBE, "_"], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL).stdout)
    check("a store commit not on origin/main is store-unpushed", "store-unpushed" in p3.flags, p3.flags)
    open(os.path.join(store, "new"), "w").write("changed")
    p4 = move.parse_probe(subprocess.run(["sh", "-c", move.PROBE, "_"], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL).stdout)
    check("a modified tracked file of the store is store-dirty", "store-dirty" in p4.flags, p4.flags)
    noise = subprocess.run(["sh", "-c", "echo 'profile says hello'; " + move.PROBE, "_"], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL).stdout
    check("a line a profile prints is not a tag", move.parse_probe(noise).done and "profile" not in str(move.parse_probe(noise).__dict__))

    print("the store carry, against a real pack stream")

    def git_in(repo, genv, *a):
        return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, env=genv).stdout.strip()

    git(store, "reset", "-q", "--hard", "refs/remotes/origin/main")
    src_head = git(store, "rev-parse", "HEAD")
    git(store, "branch", "-f", "side", "HEAD~1" if git(store, "rev-list", "--count", "HEAD") != "1" else "HEAD")
    bundle = subprocess.run(["sh", "-c", move.STORE_PACK, "_", src_head], capture_output=True, env=env, stdin=subprocess.DEVNULL)
    check("the pack is made on stdout", bundle.returncode == 0 and bundle.stdout.startswith(b"PACK"), bundle.stderr)
    dest = tempfile.mkdtemp(prefix="move-agent-dest-", dir=WORK)
    denv = {**env, "HOME": dest}
    cl = subprocess.run(["sh", "-c", move.CLONE, "_", "git@github.com:org/store.git", src_head, "f" * 40, src_head], input=bundle.stdout, capture_output=True, env=denv)
    dstore = os.path.join(dest, move.STORE_REL)
    check("the clone is in place at the source's head, with the remote and anchors set", cl.returncode == 0 and subprocess.run(
        ["git", "-C", dstore, "rev-parse", "HEAD"], capture_output=True, text=True, env=denv).stdout.strip() == src_head
        and subprocess.run(["git", "-C", dstore, "config", "--get", move.TRUST_KEY], capture_output=True, text=True, env=denv).stdout.strip() == src_head
        and subprocess.run(["git", "-C", dstore, "config", "--get", "remote.origin.url"], capture_output=True, text=True, env=denv).stdout.strip() == "git@github.com:org/store.git"
        and subprocess.run(["git", "-C", dstore, "config", "--get", move.FIRST_CONTACT_KEY], capture_output=True, text=True, env=denv).stdout.strip() == "f" * 40, cl.stderr)
    check("the scratch directory is gone", [n for n in os.listdir(dest) if n.startswith(".move-store")] == [], os.listdir(dest))
    check("the clone's refs are set as a clone of a bundle would: origin/main and main's upstream, and no other branch",
          git_in(dstore, denv, "rev-parse", "refs/remotes/origin/main") == src_head and git_in(dstore, denv, "config", "branch.main.merge") == "refs/heads/main"
          and git_in(dstore, denv, "for-each-ref", "--format=%(refname)") == "refs/heads/main\nrefs/remotes/origin/main"
          and git_in(dstore, denv, "status", "--porcelain") == "", git_in(dstore, denv, "for-each-ref"))
    check("the store carry is a pack only: no bundle file is written anywhere in the account's home",
          not [f for _, _, fs in os.walk(dest) for f in fs if f.endswith(".bundle")] and "store.bundle" not in move.CLONE)
    cl2 = subprocess.run(["sh", "-c", move.CLONE, "_", "u", "t", "", src_head], input=bundle.stdout, capture_output=True, env=denv)
    check("a store already there is never overwritten (exit 3, nothing changed)", cl2.returncode == 3 and b"already exists" in cl2.stderr, cl2.stderr)
    dest2 = tempfile.mkdtemp(prefix="move-agent-dest-", dir=WORK)
    cl3 = subprocess.run(["sh", "-c", move.CLONE, "_", "u", "t", "", src_head], input=b"not a pack", capture_output=True, env={**env, "HOME": dest2})
    check("a bad pack leaves no half store and no scratch directory", cl3.returncode != 0 and not os.path.exists(os.path.join(dest2, ".local")) and
          [n for n in os.listdir(dest2) if n.startswith(".move-store")] == [], (cl3.stderr, os.listdir(dest2)))
    dest4 = tempfile.mkdtemp(prefix="move-agent-dest-", dir=WORK)
    cl4 = subprocess.run(["sh", "-c", move.CLONE, "_", "u", "t", "", src_head], input=bundle.stdout[:len(bundle.stdout) // 2], capture_output=True, env={**env, "HOME": dest4})
    check("a pack cut short is refused and leaves no store and no scratch directory", cl4.returncode != 0 and not os.path.exists(os.path.join(dest4, ".local"))
          and [n for n in os.listdir(dest4) if n.startswith(".move-store")] == [], (cl4.stderr, os.listdir(dest4)))
    dest5 = tempfile.mkdtemp(prefix="move-agent-dest-", dir=WORK)
    cl5 = subprocess.run(["sh", "-c", move.CLONE, "_", "u", "t", "", "0" * 40], input=bundle.stdout, capture_output=True, env={**env, "HOME": dest5})
    check("a pack that does not hold the commit named is refused, nothing left", cl5.returncode != 0 and not os.path.exists(os.path.join(dest5, ".local"))
          and [n for n in os.listdir(dest5) if n.startswith(".move-store")] == [], (cl5.stderr, os.listdir(dest5)))
    dest6 = tempfile.mkdtemp(prefix="move-agent-dest-", dir=WORK)
    # Every object of the tip but its older commits: update-ref and checkout succeed, only a walk of the history finds what is missing.
    two = os.path.join(WORK, "two-commits")
    subprocess.run(["git", "clone", "-q", store, two], capture_output=True, env=env, check=True)
    open(os.path.join(two, "more"), "w").write("x")
    subprocess.run(["git", "-C", two, "add", "more"], capture_output=True, env=env, check=True)
    subprocess.run(["git", "-C", two, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "more"], capture_output=True, env=env, check=True)
    tip_head = git_in(two, env, "rev-parse", "HEAD")
    older = set(git_in(two, env, "rev-list", tip_head + "~1").split())
    every = [ln.split()[0] for ln in git_in(two, env, "rev-list", "--objects", tip_head).splitlines()]
    tip = subprocess.run(["git", "-C", two, "pack-objects", "-q", "--stdout"], input="".join(o + "\n" for o in every if o not in older).encode(), capture_output=True, env=env)
    cl6 = subprocess.run(["sh", "-c", move.CLONE, "_", "u", "t", "", tip_head], input=tip.stdout, capture_output=True, env={**env, "HOME": dest6})
    check("positive control: the tip-only pack is a well-formed pack", tip.returncode == 0 and tip.stdout.startswith(b"PACK"), tip.stderr)
    check("a pack holding the commit but not its history is refused, nothing left", cl6.returncode != 0 and not os.path.exists(os.path.join(dest6, ".local"))
          and [n for n in os.listdir(dest6) if n.startswith(".move-store")] == [], (cl6.stderr, os.listdir(dest6)))
    dest3 = tempfile.mkdtemp(prefix="move-agent-dest-", dir=WORK)
    hung = subprocess.Popen(["sh", "-c", move.CLONE, "_", "u", "t", "", src_head], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            env={**env, "HOME": dest3}, start_new_session=True)
    for _ in range(100):
        # The store inside is made by git init, after the sh has its traps: the directory alone appears before them.
        if any(os.path.isdir(os.path.join(dest3, n, "store")) for n in os.listdir(dest3) if n.startswith(".move-store")):
            break
        time.sleep(0.05)
    made = [n for n in os.listdir(dest3) if n.startswith(".move-store")]
    os.killpg(hung.pid, signal.SIGHUP)       # what a dropped ssh session does to the account's processes
    hung.wait(timeout=30)
    check("positive control: the scratch directory exists while the clone waits for its pack", len(made) == 1, os.listdir(dest3))
    check("a hangup mid-carry removes the scratch directory holding the half-built store (on a sh whose EXIT trap does not run for a signal, which this host's sh is not, the named signals do it)",
          [n for n in os.listdir(dest3) if n.startswith(".move-store")] == [], os.listdir(dest3))
    # The race itself, made deterministic: a mktemp that hangs up its own session at the instant a dropped connection would have to
    # hit, once after it answered and once between making the directory and answering (where mktemp itself is what the hangup kills).
    real_mktemp = shutil.which("mktemp")
    for when, body in (("after mktemp answers", 'echo "$d"\nkill -HUP 0\nsleep 5\n'),
                       ("while mktemp is between making the directory and naming it", 'kill -HUP 0\necho "$d"\nsleep 5\n')):
        dest7 = tempfile.mkdtemp(prefix="move-agent-dest-", dir=WORK)
        fakebin = tempfile.mkdtemp(prefix="move-agent-bin-", dir=WORK)
        with open(os.path.join(fakebin, "mktemp"), "w") as fh:
            fh.write(f'#!/bin/sh\nd=$({real_mktemp} "$@") || exit 1\n' + body)
        os.chmod(os.path.join(fakebin, "mktemp"), 0o755)
        race = subprocess.run(["sh", "-c", move.CLONE, "_", "u", "t", "", src_head], stdin=subprocess.DEVNULL, capture_output=True, timeout=30,
                              env={**env, "HOME": dest7, "PATH": fakebin + os.pathsep + env.get("PATH", "")}, start_new_session=True)
        check(f"a hangup {when} still removes the scratch directory", race.returncode != 0
              and [n for n in os.listdir(dest7) if n.startswith(".move-store")] == [], (race.returncode, race.stderr, os.listdir(dest7)))
    sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    from secretstore import core, mirrors, trust  # noqa: E402
    # store_dir() answers AGENT_FABRIC_SECRET_STORE before HOME: a session that exports it would compare the override, not the default.
    os.environ["HOME"], saved_home = dest, os.environ.get("HOME")
    saved_store = os.environ.pop("AGENT_FABRIC_SECRET_STORE", None)
    try:
        want, got = os.path.join(dest, move.STORE_REL), core.store_dir()
        check("STORE_REL is secretstore's store_dir()", want == got, f"STORE_REL gives {want!r}, store_dir() gives {got!r}")
    finally:
        os.environ["HOME"] = saved_home or ""
        if saved_store is not None:
            os.environ["AGENT_FABRIC_SECRET_STORE"] = saved_store
    check("the two anchor names are the store's own", move.TRUST_KEY == trust.TRUST_KEY and move.FIRST_CONTACT_KEY == mirrors.FIRST_CONTACT_KEY)

    # ---- the cut-over verb ---------------------------------------------------------------------------------------------------------
    print("the cut-over verb")

    def cut(lab: Lab, sync: bool = True, **kw) -> tuple[int, str]:
        if sync:     # the jobs the move carried: the target holds the source's
            world = lab.load()
            world["jobs"][DST] = world["jobs"][SRC]
            json.dump(world, open(os.path.join(lab.state, "world.json"), "w"))
        saved = os.environ.copy()
        os.environ.update({"FAKE_HX_STATE": lab.state})
        try:
            try:
                rc = CutOver(lab.env(), LOGIN, DST, **kw).run()
            except Refused as exc:
                lab.lines.append(str(exc))
                rc = 1
        finally:
            os.environ.clear()
            os.environ.update(saved)
        return rc, "\n".join(lab.lines)

    def ctl_ops(lab: Lab) -> list[str]:
        try:
            return [json.loads(ln)["argv"][1] for ln in open(os.path.join(lab.state, "ctl.log"))]
        except OSError:
            return []

    lab = fresh()
    rc, said = cut(lab)
    w = lab.load()
    ctl = ctl_ops(lab)
    check("while the registry still places the login on the source: the source is stopped, then exit 3 naming the placement", rc == 3 and "waiting on the placement change" in said, (rc, said))
    check("the carrier stop op ran, and every enabled agent-fabric unit of the source is disabled and inactive", ctl == [STOP_OP]
          and all(not u["enabled"] and not u["active"] for u in w["units"][SRC].values()), (ctl, w["units"][SRC]))
    check("the target is not started while the source's stop is the only thing done", not w["units"][DST]["agent-fabric-agentd.service"]["active"])
    lab.set_placement(DST)
    rc, said = cut(lab, source=SRC)
    w = lab.load()
    check("after the placement change: exit 0, the target's agentd enabled and active, the carrier start op then ping asked", rc == 0
          and w["units"][DST]["agent-fabric-agentd.service"]["enabled"] and w["units"][DST]["agent-fabric-agentd.service"]["active"], (rc, said))
    check("the target's timers and harness, which the move left off, are started with its control agent",
          all(w["units"][DST][n]["enabled"] and w["units"][DST][n]["active"] for n in ("agent-fabric-state-backup.timer", "agent-fabric-harness.service"))
          and not w["units"][DST]["agent-fabric-state-backup.service"]["enabled"], w["units"][DST])
    ctl = ctl_ops(lab)
    check("in the order stop(source) by fabric-ctl, then, once placed on the target, start and ping: the stop with --from goes by unit name, "
          "never by fabric-ctl, which would address the target", ctl == [STOP_OP, START_OP, "ping"], ctl)
    given = {json.loads(ln)["argv"][1]: json.loads(ln)["argv"][json.loads(ln)["argv"].index("--timeout") + 1] for ln in open(os.path.join(lab.state, "ctl.log"))}
    check("the carrier stop and start are given their own budgets, not the cut-over's 120 s default (a render alone may take longer)",
          given[STOP_OP] == str(CARRIER_STOP_BUDGET_S) and given[START_OP] == str(CARRIER_START_BUDGET_S) and given["ping"] == "30", given)
    check("the source's units, its carrier units among them, were all stopped when the target started (the ctl log records each call's unit table)",
          all(not u["active"] for u in json.loads(open(os.path.join(lab.state, "ctl.log")).read().splitlines()[1])["units"][SRC].values()))
    lab = fresh(placed=DST)
    rc, said = cut(lab)
    check("once placed on the target, without --from the verb refuses: an unchecked source is not a stopped one, and nothing on the target starts",
          rc == 1 and "--from" in said and not lab.load()["units"][DST]["agent-fabric-agentd.service"]["active"]
          and lab.load()["units"][SRC]["agent-fabric-agentd.service"]["active"] and ctl_ops(lab) == [], said)
    lab = fresh(placed=DST)
    rc, said = cut(lab, source=SRC)
    w = lab.load()
    check("placed on the target with --from: the source's carrier units and control agent are stopped by name, ctl never asked to stop",
          rc == 0 and all(not u["active"] for u in w["units"][SRC].values()) and ctl_ops(lab) == [START_OP, "ping"], (rc, said, ctl_ops(lab)))
    lab = fresh(ping_fail_first=2)
    cut(lab)
    lab.set_placement(DST)
    rc, said = cut(lab, source=SRC)
    check("a ping that does not answer at first is asked again", rc == 0 and lab.load()["ctl_calls"]["ping"] == 3, (rc, said))
    lab = fresh(ping_fail_first=99)
    cut(lab)
    lab.set_placement(DST)
    rc, said = cut(lab, source=SRC)
    check("a ping that never answers is a failure naming it", rc == 1 and "did not answer" in said, said)
    lab = fresh(ctl_rc={STOP_OP: 1})
    rc, said = cut(lab)
    check("a failed carrier stop stops the verb before any unit is touched", rc == 1 and STOP_OP in said and lab.load()["units"][SRC]["agent-fabric-agentd.service"]["active"], said)
    lab = fresh(sticky=["agent-fabric-agentd.service"])
    rc, said = cut(lab)
    check("a unit that is still active after its stop is refused, and the target is not started", rc == 1 and "after the stop" in said
          and not lab.load()["units"][DST]["agent-fabric-agentd.service"]["active"], said)
    lab = fresh()
    rc, said = cut(lab, sync=False)
    check("a cut-over whose source jobs are not the ones carried is refused before anything is stopped", rc == 1 and "changed since the move" in said
          and lab.load()["units"][SRC]["agent-fabric-agentd.service"]["active"] and ctl_ops(lab) == [], said)
    lab = fresh(placed=DST)
    world = lab.load()
    world["units"][DST]["agent-fabric-agentd.service"].update(enabled=True, active=True)
    world["jobs"][DST] = [{"id": "j1", "state": "active", "title": "t"}]       # the target has been running: its jobs moved on
    json.dump(world, open(os.path.join(lab.state, "world.json"), "w"))
    rc, said = cut(lab, sync=False, source=SRC)
    check("a re-run after the target has started does not compare job lists (they moved on), and converges", rc == 0 and "changed since the move" not in said, (rc, said))
    lab = fresh(jobs={SRC: {"leak": "TEXT-OF-A-JOB"}, DST: []})
    rc, said = cut(lab, sync=False)
    check("a job list that is not a list is refused without quoting its text", rc == 1 and "could not be read" in said and "TEXT-OF-A-JOB" not in said, said)
    lab = fresh()
    rc, said = cut(lab, sync=False)
    check("a refusal on drifted jobs says what it read: the target's control agent is still disabled", "disabled (read just now" in said, said)
    lab = fresh(placed=DST)
    world = lab.load()
    world["units"][DST]["agent-fabric-agentd.service"].update(enabled=True, active=False)      # it was started, then died
    world["jobs"][DST] = [{"id": "j1", "state": "active", "title": "t"}]
    json.dump(world, open(os.path.join(lab.state, "world.json"), "w"))
    rc, said = cut(lab, sync=False, source=SRC)
    check("a target that was started but does not read active is still a started target: its jobs are not compared, and nobody says to delete them",
          rc == 0 and "jobs.json" not in said, (rc, said))
    lab = fresh(list_bus_fail=True)
    rc, said = cut(lab)
    check("an exit 1 with a reason on stderr (the bus, sudo, a timeout) is not 'nothing enabled': the verb refuses and the target is not started",
          rc == 1 and "could not be listed" in said and "scope bus" in said
          and lab.load()["units"][SRC]["agent-fabric-tidy.timer"]["enabled"], (rc, said))
    lab = fresh(placed=DST)
    world = lab.load()
    world["units"][DST]["agent-fabric-agentd.service"].update(enabled=False, active=True)     # started, not enabled
    world["jobs"][DST] = [{"id": "j1", "state": "active", "title": "t"}]
    json.dump(world, open(os.path.join(lab.state, "world.json"), "w"))
    rc, said = cut(lab, sync=False, source=SRC)
    check("a target agentd that is running but not enabled counts as started: its jobs are not compared", rc == 0 and "jobs.json" not in said, (rc, said))
    lab = fresh(show_garbage=True)
    rc, said = cut(lab)
    check("an answer to 'is it enabled' that is neither enabled nor disabled is a refusal, never 'it is not'", rc == 1 and "could not be read" in said and ctl_ops(lab) == [], said)
    lab = fresh()
    world = lab.load()
    world["units"][DST]["agent-fabric-agentd.service"].update(enabled=True, active=True)
    json.dump(world, open(os.path.join(lab.state, "world.json"), "w"))
    rc, said = cut(lab)
    check("a target that is running while the registry still places the login on the source is refused: two hosts would answer",
          rc == 1 and "already started" in said and world["units"][SRC]["agent-fabric-agentd.service"]["active"] and ctl_ops(lab) == [], said)
    lab = fresh()
    world = lab.load()
    world["units"][DST]["agent-fabric-agentd.service"].update(enabled=False, active=True)
    json.dump(world, open(os.path.join(lab.state, "world.json"), "w"))
    rc, said = cut(lab)
    check("a target running without being enabled is refused as started, and the text does not call it enabled",
          rc == 1 and "already started" in said and "running without being enabled" in said and ctl_ops(lab) == [], said)
    lab = fresh(jobs={SRC: [{"id": "j1", "state": "active", "title": "t"}], DST: [{"id": "j1", "state": "active", "title": "t"}]})
    rc, said = cut(lab)
    check("a job that went active on the source after the move is refused, naming it", rc == 1 and "active job" in said and "j1" in said
          and lab.load()["units"][SRC]["agent-fabric-agentd.service"]["active"], said)
    lab = fresh(placed="")
    rc, said = cut(lab, source=SRC)
    check("a login placed nowhere is refused with --from too, saying so", rc == 1 and "placed nowhere" in said and ctl_ops(lab) == [], said)
    lab = fresh(placed="")
    rc, said = cut(lab)
    check("a login placed nowhere, with no --from, is refused (no stop is planned on host '')", rc == 1 and "placed nowhere" in said and ctl_ops(lab) == [], said)
    lab = fresh(placed="somewhere-else")
    rc, said = cut(lab)
    check("a login placed on a host the registry does not hold is refused", rc == 1 and "not a registered host" in said, said)
    lab = fresh()
    lab.set_placement(DST)
    rc, said = cut(lab, source=DST)
    check("--from equal to the target is refused", rc == 1, said)

    # ---- the entry point -----------------------------------------------------------------------------------------------------------------
    print("the command line")
    check("--help prints on stdout, exit 0", subprocess.run([sys.executable, os.path.join(ROOT, "tools", "fabric", "move_agent.py"), "--help"], capture_output=True, text=True,
                                                          env={**os.environ, "AGENT_FABRIC_PYTHON": sys.executable}).stdout.startswith("usage:"))
    for argv, why in (([], "no login"), (["x"], "no --to"), (["x", "--to"], "--to without a value"), (["x", "--to", "h", "--from", "y"], "--from without --cut-over"),
                      (["x", "y", "--to", "h"], "a second login"), (["x", "--to", "h", "--bogus"], "an unknown flag")):
        try:
            move_agent.parse(argv)
            check(f"{why}: usage error", False)
        except move_agent.UsageError:
            check(f"{why}: usage error", True)
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = move_agent.main([])
    check("main answers a usage error with exit 2 and the usage", rc == 2 and "usage:" in err.getvalue())
    o = move_agent.parse(["--to=h", "x", "--cut-over", "--from", "g", "--dry-run"])
    check("both spellings of a value, flags anywhere", o == {"login": "x", "to": "h", "from": "g", "cut": True, "dry": True, "help": False}, o)

    print("the worker half")
    wa = worker_args.parse_args(["finish", LOGIN, "python-dev", "--moved", "--no-claude-account"])
    check("finish takes --moved", wa.moved is True and wa.role == "python-dev")
    for argv, why in ((["prepare", LOGIN, "python-dev", "--moved"], "prepare"), (["finish", LOGIN, "--human", "--moved"], "a human")):
        try:
            worker_args.parse_args(argv)
            check(f"--moved is refused for {why}", False)
        except worker_args.Exit as exc:
            check(f"--moved is refused for {why} (exit 2)", exc.code == 2)
    check("without --moved nothing changes", worker_args.parse_args(["finish", LOGIN, "python-dev", "--no-claude-account"]).moved is False)

    print("the worker's carrier step for a moved account")
    from provisioning import carrier_step  # noqa: E402

    STATE_ENV: dict[str, str] = {}

    class Args:
        def __init__(self, moved: bool, dry: bool = False):
            self.login, self.moved, self.dry = LOGIN, moved, dry

    class Worker:
        """The few things carrier_step asks of the worker, recording every command it runs as the account."""
        def __init__(self, moved: bool, roster_rows: list, *, dry: bool = False, manager: bool = True, render_rc: int = 0):
            self.a, self.home, self.py, self.env = Args(moved, dry), "/home/" + LOGIN, "/usr/bin/python3", STATE_ENV
            self.rows, self.manager, self.render_rc, self.ran, self.said = roster_rows, manager, render_rc, [], []
            self.unit_files = "agent-fabric-state-backup.timer enabled\nagent-fabric-agentd.service enabled\nagent-fabric-tidy.timer enabled\n"

        def say(self, text: str) -> None:
            self.said.append(text)

        def die(self, text: str) -> None:
            raise AssertionError(text)

        def sudo_test(self, flag: str, path: str) -> bool:
            return self.manager

        def as_login(self, argv, **kw):
            self.ran.append(list(argv))
            last = argv[-1]
            row = {"agent_id": AID, "login": LOGIN, "peer_id": "12D3NEW", "endpoint": "gzcoord"}
            out, rc = "", 0
            if last == "render-config":
                rc = self.render_rc
            elif last == "roster-row":
                out = json.dumps(row)
            elif argv[:3] == ["systemctl", "--user", "list-unit-files"]:
                out, rc = self.unit_files, (0 if self.unit_files else 1)       # systemd: exit 1, no output, when nothing matches
            elif argv[0] == "cat":
                out = json.dumps({"rows": self.rows})
            return subprocess.CompletedProcess(argv, rc, out, "")

    carrier_state = tempfile.mkdtemp(prefix="move-agent-state-", dir=WORK)
    STATE_ENV["XDG_STATE_HOME"] = carrier_state
    saved = (carrier_step.placement_host, carrier_step.uid_of)
    carrier_step.placement_host = lambda w: DST
    carrier_step.uid_of = lambda login: 1001
    old_row = {"agent_id": AID, "peer_id": "12D3OLD"}
    try:
        w = Worker(True, [old_row])
        open_ = carrier_step.roster_row(w)
        written = carrier_step.row_file(w)
        check("a moved account whose clone roster still holds the OLD host's row gets its new row written, with host, and is left open",
              len(open_) == 1 and os.path.exists(written) and json.load(open(written)).get("host") == DST and json.load(open(written))["peer_id"] == "12D3NEW", (open_, w.ran))
        check("render-config, which the old row would satisfy, is not what decides it", not any(a[-1] == "render-config" for a in w.ran), w.ran)
        os.remove(written)
        w = Worker(True, [old_row, {"agent_id": AID, "peer_id": "12D3NEW", "host": DST}])
        check("once the roster holds this host's PeerId with this host, the row is valid and no file is written",
              carrier_step.roster_row(w) == [] and not os.path.exists(written), w.said)
        w = Worker(True, [{"agent_id": AID, "peer_id": "12D3NEW"}])
        check("the same PeerId without the host is not it", len(carrier_step.roster_row(w)) == 1)
        os.remove(written)
        w = Worker(True, [{"agent_id": AID, "peer_id": "12D3OLD", "host": DST}])
        check("the host with another PeerId is not it either", len(carrier_step.roster_row(w)) == 1)
        os.remove(written)
        w = Worker(False, [old_row])
        check("an account that is not moved keeps the render-config shortcut", carrier_step.roster_row(w) == [] and w.ran == [[w.home + "/projects/agent-fabric/bin/gzcoord-carrier", "render-config"]], w.ran)
        w = Worker(True, [{"agent_id": AID, "peer_id": "12D3NEW", "host": DST}])
        carrier_step.carrier_steps(w)
        check("a moved account's carrier step installs, leaves agentd disabled and stopped, and never starts the carrier",
              any(a[:3] == ["systemctl", "--user", "disable"] and "--now" in a for a in w.ran) and not any(a[-1] == "start" or "enable" in a for a in w.ran), w.ran)
        w = Worker(True, [{"agent_id": AID, "peer_id": "12D3NEW", "host": DST}])
        carrier_step.carrier_steps(w)
        stopped = [a[-1] for a in w.ran if a[:3] == ["systemctl", "--user", "disable"]]
        check("a moved account is left with every enabled agent-fabric unit off, the state-backup timer included (it would push into the shared store)",
              {"agent-fabric-state-backup.timer", "agent-fabric-tidy.timer", "agent-fabric-agentd.service"} <= set(stopped), stopped)
        w = Worker(True, [{"agent_id": AID, "peer_id": "12D3NEW", "host": DST}])
        carrier_step.ensure_dormant(w)
        n1 = len(w.ran)
        w.dormant_done = True
        carrier_step.ensure_dormant(w)
        check("ensure_dormant turns the units off for a moved account, and does nothing twice", n1 > 0 and len(w.ran) == n1, (n1, len(w.ran)))
        w = Worker(False, [])
        carrier_step.ensure_dormant(w)
        check("ensure_dormant does nothing for an account that is not moved", w.ran == [], w.ran)
        from provisioning import worker as worker_mod
        seen: list[str] = []

        class FW:
            def __init__(self):
                self.a = Args(True)
                self.a.projects, self.a.fabric_remote, self.a.remote = [], "", {}
                self.home, self.root = "/home/" + LOGIN, ROOT
            def settle_home(self): pass
            def path_kinds(self, paths): return {p: "none" for p in paths}
            def say(self, t): seen.append(t)

        patched = {n: getattr(worker_mod, n) for n in ("operator_checkout_step", "record_launch_provider", "bootstrap_and_bind")}
        orig_ed = carrier_step.ensure_dormant
        worker_mod.operator_checkout_step = lambda w, kind: None
        worker_mod.record_launch_provider = lambda w: None

        def failing(w):
            raise worker_mod.Stop(1)
        worker_mod.bootstrap_and_bind = failing
        carrier_step.ensure_dormant = lambda w: seen.append("ensure_dormant")
        fw = FW()
        fw.a.human = False
        try:
            try:
                worker_mod.finish(fw)
                stopped = False
            except worker_mod.Stop:
                stopped = True
        finally:
            for n, f in patched.items():
                setattr(worker_mod, n, f)
            carrier_step.ensure_dormant = orig_ed
        check("a finish whose step after bootstrap fails still makes the moved account dormant (the units bootstrap started)", stopped and "ensure_dormant" in seen, seen)
        w = Worker(True, [{"agent_id": AID, "peer_id": "12D3NEW", "host": DST}])
        w.unit_files = "agent-fabric-tidy.timer enabled\n"
        carrier_step.carrier_steps(w)
        check("a control agent whose unit file bootstrap never installed is not disabled (nothing to stop; the real failure stays the reported one)",
              not any(a[-1] == "agent-fabric-agentd.service" for a in w.ran if a[:3] == ["systemctl", "--user", "disable"])
              and any(a[-1] == "agent-fabric-tidy.timer" for a in w.ran if a[:3] == ["systemctl", "--user", "disable"]), w.ran)
        w = Worker(True, [{"agent_id": AID, "peer_id": "12D3NEW", "host": DST}])
        w.unit_files = ""
        try:
            carrier_step.carrier_steps(w)
        except Exception as exc:      # a dormancy step that dies here must show as a failed case
            w.said.append(f"raised {exc!r}")
        check("bootstrap that failed before enabling or installing anything leaves nothing to stop, and that is not a failed step",
              not any(a[:3] == ["systemctl", "--user", "disable"] for a in w.ran) and any("none installed" in t for t in w.said), (w.ran, w.said))
        w = Worker(True, [{"agent_id": AID, "peer_id": "12D3NEW", "host": DST}], manager=False)
        carrier_step.carrier_steps(w)
        check("with no user manager nothing was started, so nothing is stopped, and it says so",
              not any(a[0] == "systemctl" for a in w.ran) and any("nothing was started" in t for t in w.said), (w.ran, w.said))
        w = Worker(True, [], dry=True)
        carrier_step.carrier_steps(w)
        check("a dry run runs nothing as the account", w.ran == [] and any("would" in t for t in w.said), (w.ran, w.said))
        w = Worker(False, [{"agent_id": AID, "peer_id": "12D3NEW", "host": DST}])
        carrier_step.carrier_steps(w)
        check("an account that is not moved still has its units enabled and started (new_agent.py unchanged)",
              any(a[:3] == ["systemctl", "--user", "enable"] for a in w.ran), w.ran)
    finally:
        carrier_step.placement_host, carrier_step.uid_of = saved
    return 1 if fails else 0


if __name__ == "__main__":
    try:
        status = main()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    sys.exit(status)
