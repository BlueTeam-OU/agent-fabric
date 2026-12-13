#!/usr/bin/env python3
"""tools/fabric/history.py (fabric-history) over a scratch journal seeded
through episodic.py: threads both ways, failed sends hidden, filters, the
newest within --limit, cutting, credential masking in both output forms,
the banner, and another agent's journal refused."""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "tools", "fabric", "history.py")
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import roots  # noqa: E402
SHIM = os.path.join(HERE, "bin", "fabric-history")
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
AGENT = "01a0f782-7e06-7dee-811f-0a860ed93bf3"
TOKEN = "ghp_" + "Z" * 30   # credential-shaped, built so this file carries none


def msg(mid: str, body: str, reply: str | None = None, sender: str = "develop-qzapp/peer") -> str:
    return (f"[GZCOORD/1] INFO\nFROM: {sender}\nROLE: x\nTO: develop-qzapp/me\n"
            + (f"IN-REPLY-TO: {reply}\n" if reply else "") + f"MESSAGE-ID: {mid}\nSUBJECT: s\n\nINFO:\n{body}\n")


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:600]}"))
        fails += not good

    tmp = tempfile.mkdtemp(prefix="history-")
    try:
        store = os.path.join(tmp, "store")
        os.makedirs(store)
        with open(os.path.join(store, ".agent-id"), "w") as f:
            f.write(AGENT + "\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENT_FABRIC_", "GITHUB_"))}
        env.update(AGENT_FABRIC_STATE_DIR=os.path.join(tmp, "state"), AGENT_FABRIC_SECRET_STORE=store)
        os.environ.update(AGENT_FABRIC_STATE_DIR=env["AGENT_FABRIC_STATE_DIR"], AGENT_FABRIC_SECRET_STORE=store)

        def ids(out: str) -> list[str]:
            """The MESSAGE-ID of each episode heading, oldest first (a
            heading's "(re …)" names another, so never match the text)."""
            return [m.group(1) for m in re.finditer(r"^## \S+ [←→] \S+ (\S+)", out, re.M)]

        def run(*a: str, e: dict | None = None) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, TOOL, *a], env=e or env, capture_output=True, text=True, timeout=60)

        r = run()
        check("no journal yet: said, exit 1", r.returncode == 1 and "no journal yet" in r.stderr, r.stderr)

        import episodic as ep
        conn = ep.connect()
        ins = lambda recs: ep.inbound(conn, recs, project="agent-fabric")  # noqa: E731
        ins([{"content": msg("q-1", "a question about the pin"), "seq": 1, "ts": "2026-10-01T09:00:00Z"}])
        ep.out_pending(conn, msg("a-1", "the answer", reply="q-1", sender=ep.own_address()), project="agent-fabric")
        ep.out_final(conn, "a-1", "accepted", 2)
        ins([{"content": msg("f-1", "a follow-up", reply="a-1"), "seq": 3, "ts": "2026-10-01T11:00:00Z"}])
        ins([{"content": msg("x-1", "unrelated, other project"), "seq": 4, "ts": "2026-10-01T12:00:00Z"}])
        conn.execute("UPDATE episodes SET project='gzapp' WHERE message_id='x-1'")
        ep.out_pending(conn, msg("lost-1", "never got out", sender=ep.own_address()))
        ep.out_final(conn, "lost-1", "failed")
        ins([{"content": msg("s-1", f"the token is {TOKEN} keep it"), "seq": 5, "ts": "2026-10-01T13:00:00Z"}])
        ins([{"content": msg("long-1", "x" * 2000), "seq": 6, "ts": "2026-10-01T14:00:00Z"}])
        ep.out_pending(conn, msg("hang-1", "posted, outcome never written", sender=ep.own_address()))
        ins([{"content": msg("r-1", "a reply", reply=TOKEN), "seq": 7, "ts": "2026-10-01T15:00:00Z"}])
        ins([{"content": msg(TOKEN, "y" * 2000), "seq": 8, "ts": "2026-10-01T15:30:00Z"}])
        ins([{"content": msg("v-1", "a claimed FROM"), "seq": None, "ts": "2026-09-30T09:00:00Z", "sender": "h/verified"}])
        ins([{"content": msg("v-2", "an honest FROM"), "seq": None, "ts": "2026-09-30T09:01:00Z",
              "sender": "develop-qzapp/peer"}])
        conn.close()

        # A hygiene list that cannot be read cannot mask a credential, so
        # nothing is shown at all (B6): one line, exit 1, never the body.
        broken = os.path.join(tmp, "broken-fabric")
        broken_list = roots.policy("hygiene.json", root=os.path.join(broken, "operator"), environ={})
        os.makedirs(os.path.dirname(broken_list))
        with open(broken_list, "w") as f:
            f.write("{not json")
        r = run("token", e={**env, "AGENT_FABRIC_ROOT": broken,
                      "AGENT_FABRIC_OPERATOR": os.path.join(broken, "operator")})
        check("a broken hygiene list: refused in one line, nothing unmasked shown",
              r.returncode == 1 and TOKEN not in r.stdout + r.stderr and r.stdout == ""
              and "Traceback" not in r.stderr and "hygiene" in r.stderr, (r.returncode, r.stderr[-300:]))

        r = run("--limit", "50")
        check("the banner comes first", r.returncode == 0 and r.stdout.startswith("# history, not current truth"), r.stdout[:200])
        check("a failed send is hidden by default", "lost-1" not in r.stdout and "q-1" in r.stdout)
        check("…and shown with --include-failed", "lost-1 [failed]" in run("--include-failed", "--limit", "50").stdout)
        check("a pending send is shown, tagged (review of #78)", "hang-1 [pending]" in r.stdout, r.stdout[-400:])
        heads = ids(r.stdout)
        check("oldest first", heads.index("q-1") < heads.index("f-1") < heads.index("long-1"), heads)

        t = run("--thread", "a-1").stdout
        check("a thread walks IN-REPLY-TO both ways from the middle",
              sorted(ids(t)) == ["a-1", "f-1", "q-1"] and "(re q-1)" in t, ids(t))
        check("text filter, case-insensitive", ids(run("THE PIN").stdout) == ["q-1"], ids(run("THE PIN").stdout))
        check("project filter", ids(run("--project", "gzapp").stdout) == ["x-1"])
        check("--since", "q-1" not in ids(run("--since", "2026-10-01T10:00:00Z").stdout))
        # The outbound a-1 and hang-1 are stamped with the real time, so they
        # are the newest (in one second: their order between them is free).
        lim = ids(run("--limit", "2").stdout)
        check("--limit keeps the newest", sorted(lim) == ["a-1", "hang-1"], lim)
        check("a long message is cut, and says how to see it", "more characters: --full" in run("long-1").stdout
              and "more characters" not in run("long-1", "--full").stdout)

        s, j = run("token").stdout, run("token", "--json").stdout
        check("a credential-shaped value is withheld, by kind and episode",
              TOKEN not in s and "[withheld: credential" in s, s)
        check("…in --json too", TOKEN not in j and "withheld" in json.loads(j)["episodes"][0]["content"], j[:300])
        check("--json carries the banner", json.loads(j)["banner"].startswith("history, not current truth"))
        s, j = run("a reply").stdout, run("a reply", "--json").stdout
        check("a credential-shaped header field is withheld too, in both forms (review of #78)",
              TOKEN not in s + j and "(re [withheld: credential" in s
              and json.loads(j)["episodes"][0]["in_reply_to"].startswith("[withheld"), s + j[:300])
        s = run("yyyy").stdout
        check("…and a credential-shaped MESSAGE-ID in the cut notice of a long message (re-review of #78)",
              TOKEN not in s and "more characters: --full, or --thread [withheld" in s, s[-300:])

        out = run("--thread", "v-1").stdout
        check("a verified sender that is not the FROM is said under the message (ADR-064 rule 9)",
              "verified the sender as h/verified; the FROM above, develop-qzapp/peer, is the sender's claim" in out, out)
        out = run("--thread", "v-2").stdout + run("--thread", "q-1").stdout
        check("…and nothing is said where it is the FROM, or where the sender is unverified",
              "verified the sender" not in out and "q-1" in out and "v-2" in out, out[-300:])

        eps = {e["message_id"]: e for e in json.loads(run("--json", "--limit", "50").stdout)["episodes"]}
        check("--json says a verified sender and the FROM it differs from (F1 of #425)",
              eps["v-1"]["sender"] == "h/verified" and eps["v-1"]["sender_verified"] is True
              and eps["v-1"]["claimed_from"] == "develop-qzapp/peer", eps["v-1"])
        check("…a verified sender equal to its FROM is verified with no claimed_from, an unverified one is a claim",
              eps["v-2"]["sender_verified"] is True and "claimed_from" not in eps["v-2"]
              and eps["q-1"]["sender_verified"] is False and "claimed_from" not in eps["q-1"], (eps["v-2"], eps["q-1"]))

        other = os.path.join(tmp, "other-store")
        os.makedirs(other)
        with open(os.path.join(other, ".agent-id"), "w") as f:
            f.write("01a0f7ea-15b0-7ed9-a176-6eb006592db1\n")
        r = run(e={**env, "AGENT_FABRIC_SECRET_STORE": other})
        check("another agent's journal is refused", r.returncode == 1 and "belongs to agent" in r.stderr, r.stderr)
        r = subprocess.run(["bash", SHIM, "--limit", "1"], env=env, capture_output=True, text=True, timeout=60)
        check("the shim runs it", r.returncode == 0 and "1 episode(s)" in r.stdout, r.stderr)
        check("usage: --limit 0 refused", run("--limit", "0").returncode == 2)

        # A journal schema 3 never touched: fabric-history reads it as it is, migrating nothing (F3 of #425).
        old_state = os.path.join(tmp, "old-state")
        old_db = ep.db_path().replace(env["AGENT_FABRIC_STATE_DIR"], old_state, 1)
        os.makedirs(os.path.dirname(old_db))
        src = sqlite3.connect(ep.db_path())
        src.execute("PRAGMA wal_checkpoint(FULL)")
        dst = sqlite3.connect(old_db)
        src.backup(dst)
        src.close()
        dst.execute("ALTER TABLE episodes DROP COLUMN sender_verified")
        dst.execute("UPDATE meta SET schema_version=2")
        dst.commit()
        dst.close()
        oenv = {**env, "AGENT_FABRIC_STATE_DIR": old_state}
        rt, rj = run("--thread", "v-1", e=oenv), run("--json", "--thread", "v-1", e=oenv)
        old = json.loads(rj.stdout)["episodes"] if rj.returncode == 0 else []
        check("a schema 2 journal is read in both forms: every sender a claim, nothing said of a verified one",
              rt.returncode == 0 and "v-1" in rt.stdout and "verified the sender" not in rt.stdout
              and [(e["sender_verified"], "claimed_from" in e) for e in old] == [(False, False)], (rt.stderr, rj.stderr, old))
        c = sqlite3.connect(old_db)
        check("…and left at schema 2, no column added", c.execute("SELECT schema_version FROM meta").fetchone() == (2,)
              and "sender_verified" not in [r[1] for r in c.execute("PRAGMA table_info(episodes)")])
        c.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{'all passed' if not fails else str(fails) + ' FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
