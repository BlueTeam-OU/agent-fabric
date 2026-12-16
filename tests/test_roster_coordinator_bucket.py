#!/usr/bin/env python3
"""ADR-064 §5 rule 2 (A 2026-12-15): a fabric-coordinator holder's profile renders the daemon-wide direct bucket,
`global_per_minute` and `global_burst` only, sized to its peers; every other profile renders what it always did.
render_config reads no signature, so the rows here are plain dicts. The holders list is read by GitMainKeys from
committed policies/authority.json, as the charter guard reads it."""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
from gzcoord.carrier import main as carrier_main  # noqa: E402
from gzcoord.carrier import roster as R  # noqa: E402
from gzcoord import paths  # noqa: E402

fails = 0


def check(name: str, ok: bool, detail: object = "") -> None:
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))
    fails += 0 if ok else 1


def rows(n: int) -> list[dict]:
    return [{"agent_id": f"00000000-0000-7000-8000-{i:012d}", "login": f"login{i}", "peer_id": f"peer{i}",
             "endpoint": "gzcoord", "port": 47100 + i} for i in range(n)]


def render(n_rows: int, holders=frozenset(), me: int = 0) -> str:
    good = rows(n_rows)
    ros = R.Roster("gzcoord", "gzcoord", (47100, 47999), tuple(good))
    return R.render_config(ros, good, good[me]["agent_id"], own_host="h", coordinator_holders=holders)


def pair(text: str) -> tuple[int, int] | None:
    m = re.search(r"direct: \{ inbound_rate_limit: \{ global_per_minute: (\d+), global_burst: (\d+) \} \}", text)
    return (int(m.group(1)), int(m.group(2))) if m else None


GOLDEN_TRANSPORT = 'transport: { listen: { addresses: ["/ip4/127.0.0.1/tcp/47100"] } }\n'


def authority_repo(tmp: str, name: str, authority: str | None, prefix: str) -> str:
    path = os.path.join(tmp, name)
    os.makedirs(os.path.join(path, prefix, "policies"))
    os.makedirs(os.path.join(path, prefix, "identities", "keys"))
    with open(os.path.join(path, prefix, "identities", "keys", "lineage.json"), "w") as f:
        f.write("{}")
    if authority is not None:
        with open(os.path.join(path, prefix, "policies", "authority.json"), "w") as f:
            f.write(authority)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "AGENT_FABRIC_"))}
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
    g = ["git", "-C", path, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "a"],
                 ["update-ref", "refs/remotes/origin/main", "HEAD"]):
        subprocess.run(g + args, check=True, env=env, capture_output=True)
    return path


def holders_error(root: str) -> str:
    try:
        R.GitMainKeys(root).coordinator_holders()
    except R.RosterError as e:
        return str(e)
    return ""


def role_doc(holders, role: str = "fabric-coordinator") -> str:
    return json.dumps({"role_definitions": {"role": role, "holders": holders}})


def main() -> int:
    # --- the render ---------------------------------------------------------------------------------------
    one = frozenset({"login0"})
    holder32 = render(33, one)  # 32 other valid rows
    check("a holder's render carries 3840/1024 at 32 peers (the amendment's figure)", pair(holder32) == (3840, 1024), pair(holder32))
    check("...and 3960/1056 at 33 peers", pair(render(34, one)) == (3960, 1056), pair(render(34, one)))
    check("only the two global keys sit under direct, inside the transport map, nothing else",
          'transport: { listen: { addresses: ["/ip4/127.0.0.1/tcp/47100"] }, direct: { inbound_rate_limit: '
          '{ global_per_minute: 3840, global_burst: 1024 } } }\n' in holder32
          and not re.search(r"per_peer|max_inflight|timeout_ms", holder32))
    check("a holder's render differs from a non-holder's only in that transport line",
          [l for l in holder32.splitlines() if not l.startswith("transport:")]
          == [l for l in render(33).splitlines() if not l.startswith("transport:")])
    check("the burst cap binds from 65 peers",
          pair(render(66, one)) == (7800, 2048) and pair(render(65, one)) == (7680, 2048) and pair(render(64, one)) == (7560, 2016),
          [pair(render(n, one)) for n in (64, 65, 66)])
    check("the rate cap binds from 500 peers",
          pair(render(501, one)) == (60000, 2048) and pair(render(1000, one)) == (60000, 2048) and pair(render(500, one)) == (59880, 2048),
          [pair(render(n, one)) for n in (500, 501, 1000)])
    check("a holder with no other row keeps the defaults: no zero-sized bucket", pair(render(1, one)) is None and "direct: {" not in render(1, one))
    non = render(33)
    check("a non-holder's render is today's, byte for byte: the plain transport line, no direct",
          non == render(33, frozenset()) and non.endswith(GOLDEN_TRANSPORT + "observability: { log_level: info }\n") and "direct: {" not in non)
    check("a holders set naming only other logins adds nothing", render(33, frozenset({"login5", "root"})) == non)
    check("the match is the rendered login's own: a peer's login in the set raises only that peer's profile",
          pair(render(33, frozenset({"login3"}), me=0)) is None and pair(render(33, frozenset({"login3"}), me=3)) == (3840, 1024))

    # --- the reader ---------------------------------------------------------------------------------------
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("AGENT_FABRIC_")}
    try:
        with tempfile.TemporaryDirectory(prefix="gzb-") as tmp:
            good = role_doc(["user", "ops"])
            check("the holders are read at operator/policies/authority.json on origin/main",
                  R.GitMainKeys(authority_repo(tmp, "nested", good, "operator")).coordinator_holders() == frozenset({"user", "ops"}))
            check("...and at the operator repository's own policies/authority.json",
                  R.GitMainKeys(authority_repo(tmp, "flat", good, "")).coordinator_holders() == frozenset({"user", "ops"}))
            check("an empty holders list is readable: it names nobody",
                  R.GitMainKeys(authority_repo(tmp, "empty", role_doc([]), "operator")).coordinator_holders() == frozenset())
            for n, text in enumerate((json.dumps({"role_definitions": {"holders": ["user"]}}),
                                      json.dumps({"role_definitions": {"role": "", "holders": ["user"]}}))):
                check(f"a role_definitions with no role is the default role's, as the charter guard reads it ({n})",
                      R.GitMainKeys(authority_repo(tmp, f"norole{n}", text, "operator")).coordinator_holders() == frozenset({"user"}))
            bad_cases = (
                ("missing file", None), ("not JSON", "{"), ("no role_definitions", "{}"),
                ("holders not a list", role_doc("user")),
                ("holders without the key", json.dumps({"role_definitions": {"role": "fabric-coordinator"}})),
                ("a holder that is not a string", role_doc(["user", 7])),
                ("an empty login among the holders", role_doc(["user", ""])),
                ("a role other than fabric-coordinator", role_doc(["user"], role="other")),
                ("role_definitions a list", json.dumps({"role_definitions": [{"role": "fabric-coordinator", "holders": ["user"]}]})),
            )
            for n, (label, text) in enumerate(bad_cases):
                msg = holders_error(authority_repo(tmp, f"bad{n}", text, "operator"))
                check(f"unreadable holders refuse, never render as none or as some: {label}", "no holder can be named" in msg, msg)

            # --- the real command: render-config reads the holders; a holder's stdout carries the pair ---------------
            good_rows = rows(34)
            ros = R.Roster("gzcoord", "gzcoord", (47100, 47999), tuple(good_rows))

            class Me:
                agent_id, address = good_rows[0]["agent_id"], "h/x"

            def run_cmd(root: str) -> tuple[int, str]:
                real = (carrier_main.verified_roster, carrier_main.make_me, paths.operator_root, sys.stderr)
                carrier_main.verified_roster, carrier_main.make_me, paths.operator_root = (
                    lambda: (ros, good_rows), lambda: Me, lambda *a, **k: root)
                out = io.StringIO()
                sys.stderr = io.StringIO()
                try:
                    with redirect_stdout(out):
                        code = carrier_main.cmd_render(None)
                finally:
                    carrier_main.verified_roster, carrier_main.make_me, paths.operator_root, sys.stderr = real
                return code, out.getvalue()
            code, text = run_cmd(authority_repo(tmp, "cmd-holder", role_doc(["login0"]), "operator"))
            check("render-config for a holder prints the pair", code == 0 and pair(text) == (3960, 1056), (code, pair(text)))
            code, text = run_cmd(authority_repo(tmp, "cmd-other", good, "operator"))
            check("render-config for a non-holder prints no direct block", code == 0 and "direct: {" not in text and "transport:" in text, code)
            code, text = run_cmd(authority_repo(tmp, "cmd-broken", "{", "operator"))
            check("render-config with holders it cannot read refuses and prints no config", code != 0 and text == "", (code, text))
    finally:
        os.environ.update(saved)
    print(f"\n{fails} failed" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
