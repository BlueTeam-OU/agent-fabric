#!/usr/bin/env python3
"""A transactional job handover of bin/fabric-jobs (tools/fabric/jobsparts/handover.py and handover_verbs.py; agent-fabric ADR-037
rule 14, R11 to R13): `hand` keeps the job on the giver's list as `handing-over`, and it leaves only on the taker's word, read of the
journal wherever the blockers are refreshed. The real command and a scratch state directory and journal run, never the login's own;
the taker's REPLYs are journaled the way a carrier writes them (episodic.inbound with a verified sender), and the REPLY `accept` and
`decline` send is a fake gzcoord-send that journals what it is given, as the real one does.

Each case names the mutation it kills:
  hand refused unless queued/blocked      <- R11's from-set widened, or `hand` run from any state
  hand needs the REQUEST sent to the taker <- the journal check dropped, or the TO compared with nothing
  a REPLY from the taker closes it        <- the sender comparison dropped (anyone's ACCEPTED), or verified not required
  declined/expired is queued with a note  <- R13 sent to dropped, the note dropped, the expiry read as the REQUEST's none
  the first verdict is final              <- the journal's order reversed or the later verdict taken
  unclear stays, said once                <- a reply with no word read as accepted, or said on every look
  an unreadable journal settles nothing   <- unknown read as expired
  --stored and --cached settle nothing    <- settle_all called for every look
  next and switch never pick it           <- handing-over added to the queue's states
"""
from __future__ import annotations

import calendar
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from unittest import mock

from instance_fixtures import write_operator_projects  # noqa: E402 — tests/, the script's own directory
import jobs_world  # noqa: E402 — tests/, the script's own directory
from git_env import scrub_process_env  # noqa: E402 — tests/, the script's own directory
scrub_process_env()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JOBS = os.path.join(ROOT, "bin", "fabric-jobs")
EPISODIC = os.path.join(ROOT, "tools", "fabric", "episodic.py")
AGENT = "01a0f782-7e06-7dee-811f-0a860ed93bf3"
HOST = socket.gethostname().split(".")[0]
TAKER = "develop-qzapp/taker"
OTHER = "develop-qzapp/bystander"
GIVER_LOGIN = subprocess.run(["id", "-un"], capture_output=True, text=True).stdout.strip()
ME = f"{HOST}/{GIVER_LOGIN}"

# The carrier's own way in: a record with the sender it verified, which episodic.py's command line drops.
INBOUND = """
import json, sys
sys.path.insert(0, sys.argv[1])
import episodic
conn = episodic.connect()
rec = json.loads(sys.stdin.read())
n = episodic.inbound(conn, [rec], "interweave")
conn.close()
print(json.dumps(n))
"""

FAKE_COMPOSE = """#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
to, subject, irt, out = a[a.index("--to") + 1], a[a.index("--subject") + 1], a[a.index("--in-reply-to") + 1], a[a.index("-o") + 1]
if os.path.exists(os.path.join(os.environ["FAKE_DIR"], "compose.refuse")):
    sys.stderr.write("gzcoord-compose: refused by the fixture\\n")
    sys.exit(1)
mid = "01a12c00-0000-7000-8000-" + format(len(os.listdir(os.environ["FAKE_DIR"])), "012d")
open(out, "w").write(f"[GZCOORD/1] REPLY\\nFROM: {os.environ['FAKE_ME']}\\nROLE: x\\nTO: {to}\\nIN-REPLY-TO: {irt}\\n"
                     f"REPLY-EXPECTED: no\\nMESSAGE-ID: {mid}\\nSUBJECT: {subject}\\n\\nREPLY:\\n\\nREFERENCES:\\n")
"""
FAKE_SEND = """#!/usr/bin/env python3
import os, subprocess, sys
text = open(sys.argv[1]).read()
n = len([f for f in os.listdir(os.environ["FAKE_DIR"]) if f.startswith("sent.")])
open(os.path.join(os.environ["FAKE_DIR"], f"sent.{n}"), "w").write(text)
if os.path.exists(os.path.join(os.environ["FAKE_DIR"], "send.refuse")):
    sys.stderr.write("gzcoord-send: refused by the fixture\\n")
    sys.exit(1)
mid = [l for l in text.splitlines() if l.startswith("MESSAGE-ID:")][0].split()[1]
for step in (["gzcoord-out-pending"], ["gzcoord-out-final", mid, "--state", "accepted"]):
    subprocess.run([sys.executable, os.environ["FAKE_EPISODIC"], *step], input=text if step[0].endswith("pending") else None,
                   capture_output=True, text=True, check=True)
print("sent REPLY " + mid)
"""


FAKE_GH = """#!/usr/bin/env python3
import sys
if sys.argv[1:3] == ["pr", "list"]:
    print("[]")
    sys.exit(0)
sys.stderr.write("fake gh: unsupported: " + " ".join(sys.argv[1:]) + "\\n")
sys.exit(2)
"""


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:600]}"))
        fails += not good

    with tempfile.TemporaryDirectory(prefix="jobs-handover-") as tmp:
        fake = os.path.join(tmp, "fake")
        os.makedirs(os.path.join(fake, "bin"))
        for name, body in (("gzcoord-compose", FAKE_COMPOSE), ("gzcoord-send", FAKE_SEND), ("gh", FAKE_GH)):
            with open(os.path.join(fake, "bin", name), "w") as fh:
                fh.write(body)
            os.chmod(os.path.join(fake, "bin", name), 0o755)
        store = os.path.join(tmp, "store")
        os.makedirs(store)
        with open(os.path.join(store, ".agent-id"), "w") as fh:
            fh.write(AGENT + "\n")
        home = os.path.join(tmp, "home")
        os.makedirs(home)
        state = os.path.join(tmp, "state")
        env = {"PATH": os.path.join(fake, "bin") + os.pathsep + os.environ.get("PATH", ""), "AGENT_FABRIC_STATE_DIR": state, "AGENT_FABRIC_ROOT": ROOT, "HOME": home, "FAKE_DIR": fake,
               "AGENT_FABRIC_SECRET_STORE": store, "CLAUDE_CODE_SESSION_ID": "sess-A", "CLAUDE_BRIDGE_URL": "http://127.0.0.1:9",
               "CLAUDE_BRIDGE_AUTH_TOKEN": "tok", "AGENT_FABRIC_HOSTS_REGISTRY": os.path.join(tmp, "none.json"),
               "FAKE_ME": ME, "FAKE_EPISODIC": EPISODIC}
        env["AGENT_FABRIC_OPERATOR"] = write_operator_projects(os.path.join(tmp, "operator"), {"fixture-proj": ["git@example.org:o/fixture-proj.git"]})
        repo = jobs_world.seeded(os.path.join(tmp, "alpha"), os.path.join(tmp, "origins"))
        env.update(jobs_world.identity_env(), GH_REPO=jobs_world.GH_REPO)
        counter = [0]

        def mid() -> str:
            counter[0] += 1
            return f"01a12d00-0000-7000-8000-{counter[0]:012d}"

        def run(*argv: str) -> subprocess.CompletedProcess:
            if argv[:1] in (("next",), ("switch",)):
                jobs_world.touch_memory(home, repo)
                return jobs_world.inprocess(env, repo, *argv, quiet_sweep=True)
            return jobs_world.inprocess(env, repo, *argv)

        def jobs(*extra: str) -> list[dict]:
            return json.loads(jobs_world.listing(env, repo, "--stored", *extra))

        def job(i: str) -> dict:
            return next(j for j in jobs() if j["id"] == i)

        def sent(request: str, to: str = TAKER) -> str:
            """A REQUEST this login sent, as the send command journals it."""
            text = (f"[GZCOORD/1] REQUEST\nFROM: {ME}\nROLE: x\nTO: {to}\nMESSAGE-ID: {request}\nSUBJECT: the work\n\nREQUEST:\nx\n")
            for step, data in (("gzcoord-out-pending", text), ("gzcoord-out-final", None)):
                argv = [sys.executable, EPISODIC, step] + ([request, "--state", "accepted"] if data is None else [])
                subprocess.run(argv, env={**os.environ, **env}, input=data, capture_output=True, text=True, timeout=60, check=True)
            return request

        def answered(request: str, sender: str | None, body: str, *, verified: bool = True, kind: str = "REPLY", frm: str | None = None) -> str:
            """A message that answers `request`, journaled as a carrier does: `sender` is the address it verified (None: a claim,
            the row's sender is then the FROM in the content)."""
            reply_id = mid()
            text = (f"[GZCOORD/1] {kind}\nFROM: {frm or sender or TAKER}\nROLE: x\nTO: {ME}\nIN-REPLY-TO: {request}\nMESSAGE-ID: {reply_id}\n"
                    f"SUBJECT: s\n\n{kind}:\n{body}\n")
            # One second apart, in the order called: the journal orders by the carrier's time, and ties are not an order.
            rec = {"content": text, "seq": None, "ts": f"2026-12-09T12:{counter[0] // 60:02d}:{counter[0] % 60:02d}.000Z", "sender": sender if verified else None}
            r = subprocess.run([sys.executable, "-c", INBOUND, os.path.join(ROOT, "tools", "fabric")], env={**os.environ, **env}, input=json.dumps(rec),
                               capture_output=True, text=True, timeout=60)
            assert r.returncode == 0, r.stderr
            return reply_id

        def handed(title: str, to: str = TAKER) -> tuple[str, str]:
            """A queued job and a REQUEST sent to `to`, handed over; (job id, request id)."""
            run("add", title)
            j = jobs()[-1]["id"]
            request = sent(mid(), to)
            r = run("hand", j, "--to", to, "--request", request)
            assert r.returncode == 0, (r.stdout, r.stderr)
            return j, request

        print("hand: which job, which REQUEST")
        run("add", "first")                       # j1
        run("add", "second")                      # j2
        req = sent(mid())
        r = run("hand", "j1", "--to", TAKER, "--request", req)
        check("a queued job is handed over: its state, the record and one line", r.returncode == 0 and job("j1")["state"] == "handing-over"
              and job("j1")["handover"]["to"] == TAKER and job("j1")["handover"]["request"] == req and r.stdout.startswith("j1 "), (r.stdout, r.stderr))
        check("…the board shows it apart: its own state, the taker, the REQUEST and the time",
              f"handing over to {TAKER}, REQUEST {req}" in run("list").stdout, run("list").stdout)
        check("…and `show` says it", f"handing over: handing over to {TAKER}" in run("show", "j1").stdout, run("show", "j1").stdout)
        check("…with the 48 h default expiry stored", 47 * 3600 < calendar.timegm(time.strptime(job("j1")["handover"]["expires"], "%Y-%m-%dT%H:%M:%SZ"))
              - time.time() <= 48 * 3600 + 60, job("j1")["handover"])
        again = run("hand", "j1", "--to", TAKER, "--request", sent(mid()))
        check("a handing-over job is not handed again", again.returncode == 1 and "handing-over" in again.stderr and "hand takes a job that is queued or blocked" in again.stderr, again.stderr)
        run("add", "to be active")                # j3
        run("start", "j3")
        r = run("hand", "j3", "--to", TAKER, "--request", sent(mid()))
        check("an active job is refused, nothing changed", r.returncode == 1 and job("j3")["state"] == "active" and "handover" not in job("j3"), (r.stderr, job("j3")))
        run("done", "j3", "--no-artifact", "set aside")
        r = run("hand", "j3", "--to", TAKER, "--request", sent(mid()))
        check("…and a closed one", r.returncode == 1 and job("j3")["state"] == "done" and "closed job" in r.stderr, r.stderr)
        r = run("hand", "j2", "--to", TAKER, "--request", mid())
        check("a REQUEST the journal does not hold is refused", r.returncode == 1 and "no REQUEST" in r.stderr and job("j2")["state"] == "queued", r.stderr)
        r = run("hand", "j2", "--to", TAKER, "--request", sent(mid(), OTHER))
        check("a REQUEST sent to someone else is refused: the taker is the one it was sent to", r.returncode == 1 and job("j2")["state"] == "queued", r.stderr)
        r = run("hand", "j2", "--to", "taker", "--request", sent(mid()))
        check("a taker that is no <host>/<login> is refused", r.returncode == 1 and "<host>/<login>" in r.stderr, r.stderr)
        r = run("hand", "j2", "--to", TAKER, "--request", "not-an-id")
        check("a request that is no MESSAGE-ID is refused", r.returncode == 1 and "MESSAGE-ID" in r.stderr, r.stderr)
        for bad in ("2020-01-01T00:00:00Z", "tomorrow", "2099-02-30T00:00:00Z"):
            r = run("hand", "j2", "--to", TAKER, "--request", sent(mid()), "--expires", bad)
            check(f"--expires {bad} is refused", r.returncode == 1 and job("j2")["state"] == "queued", (r.stdout, r.stderr))
        r = run("hand", "j2", "--to", TAKER, "--request", sent(mid()), "--expires", "2099-01-01T00:00Z")
        check("a time to come is stored as given", r.returncode == 0 and job("j2")["handover"]["expires"] == "2099-01-01T00:00:00Z", (r.stderr, job("j2")))
        r = run("drop", "j1", "not any more")
        check("drop refuses a handing-over job (R10 does not take it)", r.returncode == 1 and job("j1")["state"] == "handing-over", (r.stdout, r.stderr))
        r = run("start", "j1")
        check("start refuses it", r.returncode == 1 and job("j1")["state"] == "handing-over", r.stderr)
        r = run("switch", "j1")
        check("switch <id> refuses it", r.returncode == 1 and job("j1")["state"] == "handing-over", (r.stdout, r.stderr))

        print("switch and next never pick a handing-over job")
        only = run("next")
        check("with only handing-over jobs left, next starts nothing", only.returncode == 1 and "no queued job" in only.stderr
              and job("j1")["state"] == "handing-over", (only.stdout, only.stderr))
        run("add", "queued after")                # j4
        r = run("next")
        check("…and the control: a queued job is taken, a handing-over one never", r.stdout.startswith("j4 ") and job("j1")["state"] == "handing-over"
              and job("j4")["state"] == "active", (r.stdout, r.stderr))
        run("done", "j4", "--no-artifact", "x")

        print("a blocked job can be handed over; its blockers are dropped")
        run("add", "blocked one")                 # j5
        run("block", "j5", "owner: the decision")
        rb = sent(mid())
        r = run("hand", "j5", "--to", TAKER, "--request", rb)
        check("a blocked job is handed over", r.returncode == 0 and job("j5")["state"] == "handing-over" and "blockers" not in job("j5"), (r.stderr, job("j5")))

        print("the taker's ACCEPTED closes it; nothing else does")
        j, request = handed("accepted one")
        answered(request, OTHER, "ACCEPTED j9")
        r = run("list")
        check("an ACCEPTED from someone else stays handing-over, with nothing said", job(j)["state"] == "handing-over" and "accepted" not in r.stderr, (r.stdout, r.stderr))
        answered(request, None, "ACCEPTED j9", verified=False, frm=TAKER)
        run("list")
        check("an ACCEPTED only the content claims (no verified sender) stays", job(j)["state"] == "handing-over", job(j))
        answered(request, TAKER, "ACCEPTED j9", kind="INFO")
        run("list")
        check("an INFO naming the REQUEST is no REPLY: stays", job(j)["state"] == "handing-over", job(j))
        answered(request, TAKER, "Undertaken as j9")
        r = run("list")
        check("the taker's free text is no verdict: stays, said once", job(j)["state"] == "handing-over" and "without a verdict" in r.stderr, r.stderr)
        r2 = run("list")
        check("…and not said again", "without a verdict" not in r2.stderr and job(j)["state"] == "handing-over", r2.stderr)
        before = json.dumps(job(j)["handover"], sort_keys=True)
        r = run("list", "--stored")
        check("--stored settles nothing", job(j)["state"] == "handing-over" and json.dumps(job(j)["handover"], sort_keys=True) == before, r.stderr)
        accepted = answered(request, TAKER, "ACCEPTED j9\nthe rest is mine")
        r = run("list", "--cached")
        check("--cached settles nothing either", job(j)["state"] == "handing-over", (r.stdout, r.stderr))
        r = run("list", "--json")
        done = job(j)
        check("the taker's verified ACCEPTED closes the job: dropped, the reason names the taker, the REQUEST and the reply",
              done["state"] == "dropped" and TAKER in done["reason"] and request in done["reason"] and accepted in done["reason"]
              and "handover" not in done, done)
        check("…said on stderr, and it left the open list", f"{j} handed over to {TAKER}" in r.stderr and j not in [x["id"] for x in json.loads(r.stdout)], (r.stdout, r.stderr))
        check("…its log says why", any(accepted in e.get("note", "") for e in done["log"]), done["log"])
        answered(request, TAKER, "DECLINED j9\nchanged my mind")
        run("list")
        check("a later opposite REPLY changes nothing: the verdict is final", job(j)["state"] == "dropped", job(j))

        print("DECLINED returns the job to queued with a note; the first verdict stands")
        j, request = handed("declined one")
        declined = answered(request, TAKER, "DECLINED -\nnot my lane")
        r = run("list")
        back = job(j)
        check("the taker's DECLINED puts it back to queued, a note saying why", back["state"] == "queued" and "declined" in back["log"][-1]["note"]
              and TAKER in back["log"][-1]["note"] and request in back["log"][-1]["note"] and declined in back["log"][-1]["note"], back)
        check("…the record is gone and it is said", "handover" not in back and f"{j} is queued again" in r.stderr, (back, r.stderr))
        answered(request, TAKER, "ACCEPTED j9")
        run("list")
        check("…a later ACCEPTED changes nothing: it stays queued on this list", job(j)["state"] == "queued", job(j))
        r = run("next")
        check("…and next takes it again", r.stdout.startswith(f"{j} "), (r.stdout, r.stderr))
        run("done", j, "--no-artifact", "x")
        j, request = handed("declined first, accepted after")
        answered(request, TAKER, "ACCEPTED j9")
        answered(request, TAKER, "DECLINED j9")
        run("list")
        check("ACCEPTED then DECLINED: the first, accepted, stands", job(j)["state"] == "dropped" and "accepted" in job(j)["reason"], job(j))

        print("expiry and what cannot be told")
        j, request = handed("expiring one")
        stored = job(j)["handover"]["expires"]
        r = run("list")
        check("inside the time, no answer: waiting, nothing said", job(j)["state"] == "handing-over" and r.stderr == "", r.stderr)
        blockers = sys.modules["fabric_jobs"].blockers
        late = calendar.timegm(time.strptime(stored, "%Y-%m-%dT%H:%M:%SZ")) + 1
        with mock.patch.object(blockers, "now", lambda: late):
            r = run("list")
        back = job(j)
        check("past the stored time with no answer: queued, the note says expired", back["state"] == "queued" and "expired" in back["log"][-1]["note"]
              and request in back["log"][-1]["note"], (back, r.stderr))
        j, request = handed("answered in time")
        answered(request, TAKER, "ACCEPTED j9")
        with mock.patch.object(blockers, "now", lambda: late + 10 * 86400):
            run("list")
        check("an answer that is there wins over an expiry that has passed", job(j)["state"] == "dropped", job(j))
        j, request = handed("free text, then the time runs out")
        answered(request, TAKER, "Undertaken as j9")
        run("list")
        check("the control: a free-text answer inside the time keeps it handing-over", job(j)["state"] == "handing-over", job(j))
        with mock.patch.object(blockers, "now", lambda: late + 10 * 86400):
            r = run("list")
        check("a free-text answer does not switch the expiry off: past it the job is queued, the note names the answer",
              job(j)["state"] == "queued" and "expired" in job(j)["log"][-1]["note"] and "without one" in job(j)["log"][-1]["note"], (job(j), r.stderr))
        j, request = handed("journal unreadable")
        found = [os.path.join(d, "episodic.db") for d, _, fs in os.walk(state) if "episodic.db" in fs]
        check("the control: the journal is where the test expects it", len(found) == 1, found)
        saved = open(found[0], "rb").read()
        open(found[0], "wb").write(b"this is not a database")
        with mock.patch.object(blockers, "now", lambda: late + 10 * 86400):
            r = run("list")
        check("a journal that cannot be read settles nothing, however old, and says so", job(j)["state"] == "handing-over" and "not settled" in r.stderr, (r.stderr, job(j)))
        open(found[0], "wb").write(saved)
        open(found[0], "wb").write(saved)
        gone = found[0] + ".gone"
        os.rename(found[0], gone)
        with mock.patch.object(blockers, "now", lambda: late + 10 * 86400):
            r = run("list")
        check("a journal that is gone is unreadable, not a taker that said nothing: nothing settles", job(j)["state"] == "handing-over" and "not settled" in r.stderr, (r.stderr, job(j)))
        os.rename(gone, found[0])
        with mock.patch.object(blockers, "now", lambda: late + 10 * 86400):
            run("list")
        check("…the same job is settled once the journal reads again (the positive control)", job(j)["state"] == "queued", job(j))
        j, request = handed("record damaged")
        path = [os.path.join(d, "jobs.json") for d, _, fs in os.walk(state) if "jobs.json" in fs][0]
        doc = json.load(open(path))
        for x in doc["jobs"]:
            if x["id"] == j:
                x["handover"]["expires"] = "soon"
        json.dump(doc, open(path, "w"))
        with mock.patch.object(blockers, "now", lambda: late + 10 * 86400):
            r = run("list")
        check("a damaged handover record is unknown: never settled", job(j)["state"] == "handing-over" and "no readable handover record" in r.stderr, (r.stderr, job(j)))

        print("block --on-request keeps working as it does (its clearing is tests/test_jobs_blockers.py's, run unchanged)")
        run("add", "waits on a request")
        w = jobs()[-1]["id"]
        rq = sent(mid())
        r = run("block", w, "--on-request", rq)
        check("block --on-request blocks, with the request as waits_on", r.returncode == 0 and job(w)["state"] == "blocked" and job(w)["waits_on"] == rq, (r.stderr, job(w)))

        print("accept and decline: the taker's half")
        hv = sys.modules["fabric_jobs"].handover_verbs
        with mock.patch.object(hv, "COMPOSE", os.path.join(fake, "bin", "gzcoord-compose")), mock.patch.object(hv, "SEND", os.path.join(fake, "bin", "gzcoord-send")):
            asked = mid()
            text = (f"[GZCOORD/1] REQUEST\nFROM: {TAKER.replace('taker', 'giver')}\nROLE: x\nPROJECT: fixture\nTO: {ME}\nREPLY-EXPECTED: yes\n"
                    f"MESSAGE-ID: {asked}\nSUBJECT: build the thing\n\nREQUEST:\nplease\n")
            seed = {"content": text, "seq": 71, "ts": "2026-12-09T12:00:00.000Z", "sender": TAKER.replace("taker", "giver")}
            subprocess.run([sys.executable, "-c", INBOUND, os.path.join(ROOT, "tools", "fabric")], env={**os.environ, **env}, input=json.dumps(seed),
                           capture_output=True, text=True, timeout=60, check=True)
            r = run("accept", asked)
            sent_files = sorted(f for f in os.listdir(fake) if f.startswith("sent."))
            body = open(os.path.join(fake, sent_files[0])).read() if sent_files else ""
            made = [x for x in jobs() if asked in x["title"]]
            check("accept puts the request's job on the list, then sends the REPLY: ACCEPTED, the job id, to the giver",
                  r.returncode == 0 and len(made) == 1 and made[0]["state"] == "queued" and f"REPLY:\nACCEPTED {made[0]['id']}\n" in body
                  and "TO: develop-qzapp/giver" in body and f"IN-REPLY-TO: {asked}" in body, (r.stdout, r.stderr, body))
            check("…and the message reads as ACCEPTED to the reader that settles", sys.modules["fabric_jobs"].handover.verb_of(body) == "ACCEPTED", body)
            r = run("accept", asked)
            check("accepting again keeps the one job, and sends again (harmless: the giver's first verdict stands)",
                  r.returncode == 0 and len([x for x in jobs() if asked in x["title"]]) == 1, (r.stdout, r.stderr))
            r = run("accept", mid())
            check("a message that is not in the journal is refused, nothing sent", r.returncode == 1, (r.stdout, r.stderr))
            open(os.path.join(fake, "send.refuse"), "w").close()
            fresh = mid()
            seed2 = {**seed, "content": text.replace(asked, fresh), "seq": 72}
            subprocess.run([sys.executable, "-c", INBOUND, os.path.join(ROOT, "tools", "fabric")], env={**os.environ, **env}, input=json.dumps(seed2),
                           capture_output=True, text=True, timeout=60, check=True)
            r = run("accept", fresh)
            check("a REPLY that could not be sent fails the command, said", r.returncode == 1 and "was not sent" in r.stderr, (r.stdout, r.stderr))
            os.remove(os.path.join(fake, "send.refuse"))
            r = run("decline", fresh)
            check("decline needs its reason", r.returncode == 2 or (r.returncode == 1 and "reason" in r.stderr), (r.stdout, r.stderr))
            r = run("decline", fresh, "--reason", "not my lane")
            files = sorted(f for f in os.listdir(fake) if f.startswith("sent."))
            last = open(os.path.join(fake, files[-1])).read()
            mine = [x for x in jobs() if fresh in x["title"]]
            check("decline sends DECLINED with the reason, and drops the job the request had become",
                  r.returncode == 0 and "REPLY:\nDECLINED " in last and "not my lane" in last and sys.modules["fabric_jobs"].handover.verb_of(last) == "DECLINED"
                  and mine and mine[0]["state"] == "dropped", (r.stdout, r.stderr, last, mine))
            third = mid()
            seed3 = {**seed, "content": text.replace(asked, third), "seq": 73}
            subprocess.run([sys.executable, "-c", INBOUND, os.path.join(ROOT, "tools", "fabric")], env={**os.environ, **env}, input=json.dumps(seed3),
                           capture_output=True, text=True, timeout=60, check=True)
            run("accept", third)
            tj = next(x for x in jobs() if third in x["title"])["id"]
            run("start", tj)
            n = len([f for f in os.listdir(fake) if f.startswith("sent.")])
            r = run("decline", third, "--reason", "too late")
            check("a request whose job is being worked is not declined, nothing sent", r.returncode == 1 and len([f for f in os.listdir(fake) if f.startswith("sent.")]) == n, (r.stdout, r.stderr))

        print("the real command, end to end")
        real = subprocess.run([JOBS, "hand", "--help"], capture_output=True, text=True, env={**os.environ, **env}, cwd=repo, timeout=60)
        check("fabric-jobs hand --help is the installed command's", real.returncode == 0 and "--request" in real.stdout and "--expires" in real.stdout, real.stderr)
        ghost = subprocess.run([JOBS, "hand", "j1", "--to", TAKER, "--request", mid()], capture_output=True, text=True, env={**os.environ, **env}, cwd=repo, timeout=60)
        check("…and refuses one line, no traceback, exit 1", ghost.returncode == 1 and "Traceback" not in ghost.stderr and ghost.stderr.count("\n") == 1, ghost.stderr)

    print(f"{'FAILED' if fails else 'all passed'}: {fails} failure(s)" if fails else "all passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
