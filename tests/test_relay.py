#!/usr/bin/env python3
"""The parent's relay of sealed handoffs (agent-fabric ADR-076 rule 3; docs/split/sealed-handoffs.md, "The relay's
states"): secretstore/relay.py, `cycle`.

A scratch fleet (tests/grant_world.py): an operator repository, a root that is the parent with a mirror of each child, a
granter and a recipient, real gpg and real signed commits. A handoff is made by the granter's own `grant.mint` (the
fake provider's value is a marker), so the relay reads what the seal wrote; a ciphertext sealed wrongly, a record
written by hand, a commit by another writer are made by the suite's own commits in the store concerned.

The state table, one case per row: 1 relayed (and past expiry, closed and revoke-failed refused); 2 nothing; 3 and 4
and 5 finished after an interruption and past expiry or closed, never refused; 6 nothing, the recipient remote not
touched; 7 and 8 refused. The refusals of rule 9, each leaving the outbox ciphertext where it was and the recipient
store as it was: sealed to another key, to two, to the granter's own, with a symmetric packet beside; the recipient's
store on another key; a sender, recipient or entry the policy does not list; a reserved name; an entry another writer
holds, one last relayed for another sender, one relayed and since rewritten by the recipient and by the parent; a write
by the recipient between the relay's fetch and its push; a record whose agent id and login disagree; no grant record;
the bound role allowed and the lineage role not, and the converse. A cycle that never decrypts (a wrapper that fails on
--decrypt), the open-grant report until the sweep closes it, and the report's text.

Mutations each case fails on: any one check of _row1_checks or _replaceable dropped (its refusal case); the trailer
lookup taken from the message prose (the prose case); the signature check on C dropped (the unsigned C case); the bytes
compare dropped (the reuse case); a finish refused for expiry (the past-expiry cases); the push after C dropped or its
undo dropped (the race case).

Plain script: ok/FAIL, exit 1."""
from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import grant_world as gw  # noqa: E402
from secretstore import grant, grant_record, relay  # noqa: E402
from secretstore.core import StoreError  # noqa: E402

NOW = datetime.now(timezone.utc)
SCOPE = ("zone:read",)


def relay_report_equal(w, doc) -> bool:
    with w.acting(w.root):
        return relay.read_report() == doc


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:700]}"))
        fails += not good

    w = gw.make_world()
    out, err = io.StringIO(), io.StringIO()
    try:
        w.add_minting_key()

        def remote_tip(remote: str) -> str:
            return w.git(w.fixture, remote, "rev-parse", "main").stdout.strip()

        def remote_has(remote: str, path: str) -> bool:
            return w.git(w.fixture, remote, "cat-file", "-e", f"main:{path}").returncode == 0

        def remote_blob(remote: str, path: str) -> bytes:
            return subprocess.run(["git", "-C", remote, "cat-file", "blob", f"main:{path}"], capture_output=True, env=w.fixture).stdout

        def mint(**kw) -> grant.Minted:
            args = dict(entry=gw.READ, recipient="edge-hosting", scope=SCOPE, expires=NOW + timedelta(days=30),
                        reason="read the certificate status", request=gw.REQUEST, store=w.store, fabric=w.fabric)
            args.update(kw)
            w.reset_provider()
            with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
                return grant.mint(**args)

        def cycle(clock=None, env: dict | None = None, **kw) -> relay.Report:
            with w.acting({**w.root, **(env or {})}), redirect_stdout(out), redirect_stderr(err):
                return relay.cycle(fabric=w.fabric, **({"clock": clock} if clock else {}), **kw)

        def without_drop():
            """The cycle drops a mirror's commits its remote lacks before it reads the mirror (`relay._drop_unpushed`); a case that
            plants one by hand, to reach the check behind the drop, runs with the drop off and its positive control with it on."""
            import contextlib

            @contextlib.contextmanager
            def off():
                real_drop = relay._drop_unpushed
                relay._drop_unpushed = lambda mirror: None
                try:
                    yield
                finally:
                    relay._drop_unpushed = real_drop
            return off()

        def finding(rep: relay.Report, handoff: str) -> relay.Finding | None:
            return next((f for f in rep.findings if f.handoff == handoff), None)

        def granter_commit(files: dict[str, bytes | None], message: str = "agent architect-cto: by hand") -> None:
            """A commit by the granter's own writer: a file written, or removed (None), pushed."""
            with w.acting(w.granter):
                from secretstore.entries import _after_commit, _before_write
                from secretstore.lock import write_lock
                with write_lock(w.store):
                    _before_write(w.store)  # the parent's relay commits are taken first, as any write takes them
                    for rel, data in files.items():
                        if data is None:
                            w.git(w.granter, w.store, "rm", "-q", "--", rel)
                        else:
                            grant._commit_files(w.store, {rel: data}, message)
                    if any(d is None for d in files.values()):
                        grant._commit(w.store, message)
                    _after_commit(w.store)

        def outbox_entry(h: str) -> str:
            return f"outbox/{h}/{gw.READ}"

        def gpg(env: dict, *args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess:
            return subprocess.run(["gpg", "--batch", "--yes", "--no-tty", "--pinentry-mode", "loopback", "--passphrase", "", *args],
                                  env=env, input=stdin, capture_output=True)

        def key_file(aid: str) -> str:
            return os.path.join(w.fabric, "identities", "keys", f"{aid}.asc")

        def seal(value: bytes, *aids: str, symmetric: bool = False) -> bytes:
            rec = [a for aid in aids for a in ("--recipient-file", key_file(aid))]
            r = gpg(w.granter, "--trust-model", "always", "--no-encrypt-to", "--encrypt", *(["--symmetric", "--passphrase", "x"] if symmetric else []),
                    *rec, stdin=value)
            assert r.returncode == 0, r.stderr
            return r.stdout

        def hand_made(cipher: bytes, *, login: str = "edge-hosting", aid: str | None = None, entry: str = gw.READ,
                      expires: datetime | None = None, closed: datetime | None = None, revoke_failed: bool = False,
                      form: str = "mint") -> str:
            """A handoff written by the granter's own commits, as `grant.mint` would write it but for what the case changes."""
            h = grant._id(datetime.now(timezone.utc))
            rec = grant_record.GrantRecord(
                id=h, form=form, login=login, agent_id=aid or w.recipient_id, entry=entry, provider="edge", token_id="tok-hand",
                scope=SCOPE, expires=(expires or NOW + timedelta(days=30)).replace(microsecond=0), reason="by hand",
                request=gw.REQUEST, revoke_failed=revoke_failed, closed=closed)
            granter_commit({f"outbox/{h}/{entry}": cipher, f"grants/{h}.json": grant_record.dump(rec)})
            return h

        def decrypts(aid_env: dict, blob: bytes) -> bytes | None:
            r = gpg(aid_env, "--decrypt", stdin=blob)
            return r.stdout if r.returncode == 0 else None

        # ── row 1: the handoff relayed ───────────────────────────────────────────────────────────────────────
        print("row 1 — relayed")
        m = mint()
        h1 = m.handoff_id
        before_r = remote_tip(w.rremote)
        rep = cycle()
        f = finding(rep, h1)
        check("a minted handoff is relayed", f is not None and f.state == relay.RELAYED, rep)
        check("the recipient's remote has the entry, a commit of the parent's", remote_has(w.rremote, gw.READ)
              and remote_tip(w.rremote) != before_r)
        blob = remote_blob(w.rremote, gw.READ)
        check("the recipient reads the value, as sealed", decrypts(w.recipient, blob) == gw.TOKEN_MARKER, blob[:20])
        check("the granter can not read it", decrypts(w.granter, blob) is None)
        check("the root can not read it", decrypts(w.root, blob) is None)
        check("the outbox ciphertext is gone from the granter's remote", not remote_has(w.remote, outbox_entry(h1)))
        check("the grant record is kept", remote_has(w.remote, f"grants/{h1}.json"))
        check("a relay record is in the parent's store",
              subprocess.run(["git", "-C", w.root["AGENT_FABRIC_SECRET_STORE"], "cat-file", "-e",
                              f"HEAD:relays/{w.granter_id}/{h1}.json"], env=w.fixture).returncode == 0)
        msg = w.git(w.fixture, w.rremote, "log", "-1", "--format=%B", "main").stdout
        check("the relay commit carries the trailers", f"Handoff: {h1}\nHandoff-Sender: {w.granter_id}" in msg, msg)
        check("the report is written, 0600", stat.S_IMODE(os.stat(os.path.join(w.root["HOME"], ".local", "state", "agent-fabric",
                                                                              "store-relay.json")).st_mode) == 0o600)
        tip = remote_tip(w.rremote)
        rep = cycle()
        check("row 6: a finished handoff is left alone, the recipient's remote untouched",
              finding(rep, h1) is None and remote_tip(w.rremote) == tip, rep)

        # ── a policy that lists many entries, so that each case has a name of its own ───────────────────────────
        names = [f"client/gzapi/EDGE_C{i}_TOKEN.gpg" for i in range(70)]
        nxt = iter(names)
        w.write_operator(policy=w.policy(entries=(gw.READ, *names, "client/gzapi/FABRIC_TOKEN.gpg")))

        def fresh() -> str:
            return next(nxt)

        def rrow(h: str) -> str:
            return f"relays/{w.granter_id}/{h}.json"

        root_store = w.root["AGENT_FABRIC_SECRET_STORE"]

        def root_write(files: dict[str, bytes], message: str) -> None:
            """A commit in the parent's own store by hand, under its write lock, for the relay records a case plants."""
            from secretstore.lock import write_lock
            with write_lock(root_store):
                grant._commit_files(root_store, files, message)

        def root_blob(path: str) -> bytes:
            return subprocess.run(["git", "-C", root_store, "cat-file", "blob", f"HEAD:{path}"], capture_output=True,
                                  env=w.fixture).stdout

        def has_relay_record(h: str) -> bool:
            return subprocess.run(["git", "-C", root_store, "cat-file", "-e", f"HEAD:{rrow(h)}"], env=w.fixture,
                                  stderr=subprocess.DEVNULL).returncode == 0

        def in_outbox(h: str, e: str) -> bool:
            return remote_has(w.remote, f"outbox/{h}/{e}")

        def interrupted(what: str, entry: str, **kw) -> tuple[str, relay.Report]:
            """A cycle stopped at `what` (a StoreError), as a crash would."""
            h = mint(entry=entry, **kw).handoff_id
            real = getattr(relay, what)

            def stop(*a, **k):
                raise StoreError("interrupted by the suite")
            setattr(relay, what, stop)
            try:
                rep = cycle()
            finally:
                setattr(relay, what, real)
            return h, rep

        def close_record(h: str) -> None:
            from dataclasses import replace
            rec = grant_record.parse(h, remote_blob(w.remote, f"grants/{h}.json"))
            granter_commit({f"grants/{h}.json": grant_record.dump(replace(rec, closed=NOW.replace(microsecond=0)))})

        def past() -> datetime:
            return NOW + timedelta(days=40)

        # ── rows 3, 4, 5: finished after an interruption, never refused for expiry or closed ──────────────────
        for how in ("now", "past expiry", "closed"):
            e = fresh()
            h, rep = interrupted("_write_relay_record", e)
            f = finding(rep, h)
            check(f"row 3 ({how}): stopped after C, waiting, not refused", f is not None and f.state == relay.WAITING, rep)
            check(f"row 3 ({how}): C is on the recipient's remote, O still in the outbox", remote_has(w.rremote, e) and in_outbox(h, e))
            if how == "closed":
                close_record(h)
            rep = cycle(clock=past if how == "past expiry" else None)
            f = finding(rep, h)
            check(f"row 3 ({how}): finished, L written and O removed", f is not None and f.state == relay.FINISHED
                  and has_relay_record(h) and not in_outbox(h, e), rep)

        import hashlib
        for how in ("now", "past expiry", "closed"):
            e = fresh()
            h, _ = interrupted("_write_relay_record", e)
            granter_commit({f"outbox/{h}/{e}": None}, "agent architect-cto: the sweep removed the outbox")
            if how == "closed":
                close_record(h)
            rep = cycle(clock=past if how == "past expiry" else None)
            f = finding(rep, h)
            check(f"row 4 ({how}): C and no L and no O: finished by writing L from C", f is not None
                  and f.state == relay.FINISHED and has_relay_record(h), rep)
            doc = json.loads(root_blob(rrow(h)) or b"{}")
            check(f"row 4 ({how}): L holds the sha256 of C's blob", doc.get("sha256") == hashlib.sha256(remote_blob(w.rremote, e)).hexdigest(), doc)

        for how in ("now", "past expiry", "closed"):
            e = fresh()
            h, rep = interrupted("_remove_outbox", e)
            f = finding(rep, h)
            check(f"row 5 ({how}): C and L and O: waiting after the removal failed", f is not None and f.state == relay.WAITING
                  and has_relay_record(h) and in_outbox(h, e), rep)
            if how == "closed":
                close_record(h)
            rep = cycle(clock=past if how == "past expiry" else None)
            f = finding(rep, h)
            check(f"row 5 ({how}): finished, O removed", f is not None and f.state == relay.FINISHED and not in_outbox(h, e), rep)

        # ── row 6 with the clock far on, row 2 open and closed ──────────────────────────────────────────────
        e = fresh()
        h = mint(entry=e).handoff_id
        cycle()
        tip = remote_tip(w.rremote)
        rep = cycle(clock=past)
        check("row 6: L and C and no O: nothing, the recipient's remote untouched", finding(rep, h) is None
              and remote_tip(w.rremote) == tip, rep)

        e = fresh()
        h = mint(entry=e).handoff_id
        granter_commit({f"outbox/{h}/{e}": None}, "agent architect-cto: outbox removed")
        tip = remote_tip(w.rremote)
        rep = cycle()
        f = finding(rep, h)
        check("row 2: no C, no L, no O: waits, writes nothing", f is not None and f.state == relay.WAITING
              and remote_tip(w.rremote) == tip and not has_relay_record(h), rep)
        close_record(h)
        check("row 2: a closed record is no finding", finding(cycle(), h) is None)

        # ── row 1 refusals, each with its positive control ───────────────────────────────────────────────────
        print("row 1 — refused")
        e = fresh()
        h = mint(entry=e).handoff_id
        rep = cycle(clock=past)
        f = finding(rep, h)
        check("row 1 past expiry: refused", f is not None and f.state == relay.REFUSED and "expiry" in f.reason, rep)
        check("row 1 past expiry: outbox kept, nothing written into the recipient's store", in_outbox(h, e) and not remote_has(w.rremote, e))
        check("row 1: the same handoff before its expiry is relayed (positive control)", finding(cycle(), h).state == relay.RELAYED)

        def bad(label: str, cipher: bytes, says: str, **kw) -> None:
            e = kw.pop("entry", None) or fresh()
            h = hand_made(cipher, entry=e, **kw)
            tip = remote_tip(w.rremote)
            rep = cycle()
            f = finding(rep, h)
            check(f"{label}: refused", f is not None and f.state == relay.REFUSED and says in f.reason, rep)
            check(f"{label}: outbox kept, the recipient's remote untouched", in_outbox(h, e) and remote_tip(w.rremote) == tip)

        ONE = "exactly one public-key session packet"
        bad("sealed to the root's key", seal(b"v", w.root_id), ONE)
        bad("sealed to the granter's own key", seal(b"v", w.granter_id), ONE)
        bad("sealed to two keys", seal(b"v", w.recipient_id, w.granter_id), ONE)
        bad("sealed to the recipient with a symmetric packet beside", seal(b"v", w.recipient_id, symmetric=True), ONE)
        bad("a record marked revoke-failed, ciphertext beside it", seal(b"v", w.recipient_id), "revoke-failed", revoke_failed=True)
        bad("a closed record, ciphertext beside it", seal(b"v", w.recipient_id), "closed", closed=NOW)
        bad("a record whose agent id and login disagree", seal(b"v", w.recipient_id), "together", aid=w.granter_id)
        bad("a record whose entry is not one the policy lists", seal(b"v", w.recipient_id), "does not let",
            entry="client/gzapi/EDGE_UNLISTED_TOKEN.gpg")
        bad("a reserved name the policy lists", seal(b"v", w.recipient_id), "FABRIC_TOKEN", entry="client/gzapi/FABRIC_TOKEN.gpg")
        e = fresh()
        h = hand_made(seal(b"v", w.recipient_id), entry=e)
        check("the positive control for those: a well sealed hand-made handoff is relayed", finding(cycle(), h).state == relay.RELAYED)

        e = fresh()
        h = grant._id(datetime.now(timezone.utc))
        granter_commit({f"outbox/{h}/{e}": seal(b"v", w.recipient_id)})
        rep = cycle()
        f = finding(rep, h)
        check("an outbox path with no grant record: refused, 'no grant record'", f is not None and f.state == relay.REFUSED
              and f.reason == "no grant record" and in_outbox(h, e), rep)
        granter_commit({f"outbox/{h}/{e}": None})

        h = grant._id(datetime.now(timezone.utc))
        granter_commit({f"grants/{h}.json": b'{"schema": 1, "extra": 1}'})
        f = finding(cycle(), h)
        check("a grant record with an unknown key: refused, not ignored", f is not None and f.state == relay.REFUSED, f)
        granter_commit({f"grants/{h}.json": None})

        # an env/ path in a mirror built past the verifier
        from secretstore.trust import _commit
        from secretstore.lock import write_lock
        h = grant._id(datetime.now(timezone.utc))
        from secretstore import mirrors
        with w.acting(w.root):
            mirrors.refresh_mirror(w.granter_id)   # level with the remote, so the hand-made commit is only ahead of it
        env_path = os.path.join(w.mirror, "outbox", h, "env", "EDGE_ENV_TOKEN.gpg")
        os.makedirs(os.path.dirname(env_path))
        with open(env_path, "wb") as fh:
            fh.write(seal(b"v", w.recipient_id))
        with w.acting(w.root):
            subprocess.run(["git", "-C", w.mirror, "add", "-A"], env=w.root, check=True)
            with write_lock(w.mirror):
                _commit(w.mirror, "parent: an env/ path past the verifier")
        with without_drop():
            rep = cycle()
        f = finding(rep, h)
        check("an outbox env/ path in a mirror built past the verifier: refused by the relay", f is not None
              and f.state == relay.REFUSED, (rep, rep.problems))
        check("  the recipient store holds no env entry of it", not remote_has(w.rremote, "env/EDGE_ENV_TOKEN.gpg"))
        w.git(w.root, w.mirror, "reset", "-q", "--hard", "origin/main")

        # ── the recipient's store on another key than the committed one ──────────────────────────────────────
        e = fresh()
        h = mint(entry=e).handoff_id
        root_fpr = open(os.path.join(root_store, ".gpg-id")).read().split()[0]
        with open(os.path.join(w.rmirror, ".gpg-id"), "w") as fh:
            fh.write(root_fpr + "\n")
        with w.acting(w.root):
            subprocess.run(["git", "-C", w.rmirror, "add", ".gpg-id"], env=w.root, check=True)
            with write_lock(w.rmirror):
                _commit(w.rmirror, "parent: the store re-keyed by hand")
        with without_drop():
            rep = cycle()
        f = finding(rep, h)
        check("a recipient store on another key than the committed one: refused", f is not None and f.state == relay.REFUSED
              and "another key" in f.reason, (rep, rep.problems))
        rep = cycle()
        check("  with the drop on, the by-hand commit never reaches the check: the mirror is put back and the handoff relays",
              finding(rep, h) is not None and finding(rep, h).state == relay.RELAYED, rep)

        # ── policy: role derived from lineage, never the bound role ─────────────────────────────────────────
        print("policy")
        everything = (gw.READ, *names, "client/gzapi/FABRIC_TOKEN.gpg")
        e = fresh()
        h = mint(entry=e).handoff_id
        w.write_operator(policy=w.policy(entries=everything, role="python-dev"))
        f = finding(cycle(env={"AGENT_FABRIC_ROLE": "python-dev"}), h)
        check("a sender whose bound role the policy allows, lineage role not: nothing relayed", f is None
              or f.state != relay.RELAYED, f)
        check("  (the outbox is untouched)", in_outbox(h, e))
        w.write_operator(policy=w.policy(entries=everything))
        f = finding(cycle(env={"AGENT_FABRIC_ROLE": "reviewer"}), h)
        check("the converse (bound role not allowed, lineage role allowed): relayed", f is not None and f.state == relay.RELAYED, f)
        e = fresh()
        h = mint(entry=e).handoff_id
        pol = w.policy(entries=everything)
        pol["grants"][0]["recipients"][0]["role"] = "reviewer"
        w.write_operator(policy=pol)
        f = finding(cycle(), h)
        check("a recipient role the policy does not list: refused", f is not None and f.state == relay.REFUSED, f)
        w.write_operator(policy=None)
        rep = cycle()
        f = finding(rep, h)
        check("no grant policy: every handoff refused 'no grant policy'", f is not None and f.state == relay.REFUSED
              and "no grant policy" in f.reason, rep)
        w.write_operator(policy=w.policy(entries=everything))
        check("  control: the policy back, it is relayed", finding(cycle(), h).state == relay.RELAYED)

        # ── an entry another writer holds, and what was last relayed ────────────────────────────────────────
        print("replacing an entry")
        from secretstore.entries import _after_commit, _before_write
        recipient_store = w.recipient["AGENT_FABRIC_SECRET_STORE"]

        def recipient_writes(entry: str, data: bytes) -> None:
            with w.acting(w.recipient):
                with write_lock(recipient_store):
                    _before_write(recipient_store)
                    grant._commit_files(recipient_store, {entry: data}, "agent edge-hosting: by hand")
                    _after_commit(recipient_store)

        e = fresh()
        recipient_writes(e, seal(b"theirs", w.recipient_id))
        h = mint(entry=e).handoff_id
        rep = cycle()
        f = finding(rep, h)
        check("an entry the recipient's own writer holds: never replaced", f is not None and f.state == relay.REFUSED
              and "not a relay of this sender's" in f.reason, rep)
        check("  the entry is as the recipient wrote it", decrypts(w.recipient, remote_blob(w.rremote, e)) == b"theirs")

        e = fresh()
        h = mint(entry=e).handoff_id
        check("relayed once", finding(cycle(), h).state == relay.RELAYED)
        h2 = mint(entry=e).handoff_id
        f = finding(cycle(), h2)
        check("a name last relayed for this same sender is replaced (positive control)", f is not None and f.state == relay.RELAYED, f)
        recipient_writes(e, seal(b"rewritten", w.recipient_id))
        h3 = mint(entry=e).handoff_id
        f = finding(cycle(), h3)
        check("a name relayed by this sender and rewritten since by the recipient: refused", f is not None
              and f.state == relay.REFUSED, f)

        e = fresh()
        h = mint(entry=e).handoff_id
        cycle()
        w._run(w.root, "put", "edge-hosting", e.split("/")[-1][:-4], "--client", "gzapi", stdin="parent wrote")
        h2 = mint(entry=e).handoff_id
        f = finding(cycle(), h2)
        check("a name relayed by this sender and rewritten since by the parent's put: refused", f is not None
              and f.state == relay.REFUSED, f)

        e = fresh()
        h = mint(entry=e).handoff_id
        cycle()
        doc = json.loads(root_blob(rrow(h)))
        doc["sender"] = {"login": "root", "agent_id": w.root_id}
        with w.acting(w.root):
            root_write({rrow(h): json.dumps(doc).encode()}, "parent: the record rewritten to name another sender")
        h2 = mint(entry=e).handoff_id
        f = finding(cycle(), h2)
        check("a name last relayed for another sender: refused", f is not None and f.state == relay.REFUSED, f)

        # ── rows 7 and 8 ─────────────────────────────────────────────────────────────────────────────────────
        print("rows 7 and 8")
        from secretstore import identities
        e = fresh()
        h = hand_made(seal(b"v", w.recipient_id), entry=e)
        with w.acting(w.root):
            ids = {a.agent_id: a for a in identities.agents(w.fabric)}
            rr = relay.RelayRecord(ids[w.granter_id], ids[w.recipient_id], e, "a" * 40, "b" * 64)
            root_write({rrow(h): relay.dump_relay_record(rr)}, "parent: a record by hand")
        rep = cycle()
        f = finding(rep, h)
        check("row 7: a relay record with no relay commit: refused", f is not None and f.state == relay.REFUSED
              and "no relay commit" in f.reason and in_outbox(h, e), rep)

        e2 = fresh()
        h2 = mint(entry=e2).handoff_id
        cycle()
        granter_commit({f"outbox/{h2}/{e2}": seal(b"other bytes", w.recipient_id)}, "agent architect-cto: the id reused")
        f = finding(cycle(), h2)
        check("row 8: a relayed id with other bytes in the outbox: refused as reused", f is not None and f.state == relay.REFUSED
              and "reused" in f.reason, f)
        check("row 8: the relayed entry is still the first bytes", decrypts(w.recipient, remote_blob(w.rremote, e2)) == gw.TOKEN_MARKER)

        e = fresh()
        h = mint(entry=e).handoff_id
        cycle()
        doc = json.loads(root_blob(rrow(h)))
        doc["commit"] = "c" * 40
        with w.acting(w.root):
            root_write({rrow(h): json.dumps(doc).encode()}, "parent: L naming another commit")
        f = finding(cycle(), h)
        check("row 8: a relay record naming another commit: refused", f is not None and f.state == relay.REFUSED
              and "reused" in f.reason, f)

        # ── a relay commit that is not the parent's, or writes more than the entry ──────────────────────────────
        print("a relay commit by another signer, or with another file")
        e = fresh()
        cipher = seal(b"forged", w.recipient_id)
        h = hand_made(cipher, entry=e)
        with w.acting(w.recipient):
            with write_lock(recipient_store):
                _before_write(recipient_store)
                grant._commit_files(recipient_store, {e: cipher},
                                    f"agent edge-hosting: by hand\n\nHandoff: {h}\nHandoff-Sender: {w.granter_id}")
                _after_commit(recipient_store)
        rep = cycle()
        f = finding(rep, h)
        check("a relay commit signed by the recipient's own writer, same bytes: refused", f is not None
              and f.state == relay.REFUSED and not has_relay_record(h), rep)
        check("  the outbox ciphertext is where it was", in_outbox(h, e))

        e = fresh()
        real_commit = relay._commit

        def two_files(store, message):
            extra = os.path.join(store, "client", "gzapi", "EXTRA_FILE.gpg")
            os.makedirs(os.path.dirname(extra), exist_ok=True)
            with open(extra, "wb") as fh:
                fh.write(b"more")
            w.git(w.root, store, "add", "--", extra)
            real_commit(store, message)
        relay._commit = two_files
        try:
            h, stopped = interrupted("_write_relay_record", e)
        finally:
            relay._commit = real_commit
        check("the relay commit that also wrote another file was pushed (the case's setup)", remote_has(w.rremote, e)
              and remote_has(w.rremote, "client/gzapi/EXTRA_FILE.gpg"), stopped)
        f = finding(cycle(), h)
        check("a relay commit writing more than the entry: refused", f is not None and f.state == relay.REFUSED
              and "does not write exactly" in f.reason and not has_relay_record(h), f)

        # ── a write between the relay's fetch and its push ──────────────────────────────────────────────────
        print("a write between fetch and push")
        e = fresh()
        h = mint(entry=e).handoff_id
        real = relay._replaceable

        def raced(*a, **k):
            real(*a, **k)
            with w.acting(w.recipient), write_lock(recipient_store):
                _before_write(recipient_store)
                grant._commit_files(recipient_store, {"env/RACE.gpg": seal(b"x", w.recipient_id)}, "agent: race")
                _after_commit(recipient_store)
        relay._replaceable = raced
        try:
            rep = cycle()
        finally:
            relay._replaceable = real
        f = finding(rep, h)
        check("a write by the recipient between the fetch and the push: not relayed, retried later", f is not None
              and f.state == relay.WAITING and not remote_has(w.rremote, e) and remote_has(w.rremote, "env/RACE.gpg")
              and "outside its write lock" not in f.reason, rep)
        ahead = w.git(w.root, w.rmirror, "rev-list", "--count", "origin/main..HEAD").stdout.strip()
        check("  the mirror is back at its remote (the refused commit undone)", ahead == "0", ahead)
        check("  the outbox is where it was", in_outbox(h, e))
        check("  the next cycle relays it", finding(cycle(), h).state == relay.RELAYED)

        # ── a relay killed between its commit and its push ──────────────────────────────────────────────────
        print("killed between a commit and its push")
        real_after = relay._after_commit

        def killed_at(n: int):
            calls = []

            def after(store):
                calls.append(store)
                if len(calls) == n:
                    raise KeyboardInterrupt  # what a SIGKILL leaves: the commit made, the push not
                real_after(store)
            return after

        def ahead(d: str) -> int:
            return int(w.git(w.root, d, "rev-list", "--count", "origin/main..HEAD").stdout.strip())

        for n, what in ((1, "the relay commit C"), (3, "the outbox removal")):
            e = fresh()
            h = mint(entry=e).handoff_id
            relay._after_commit = killed_at(n)
            try:
                cycle()
                died = False
            except KeyboardInterrupt:
                died = True
            finally:
                relay._after_commit = real_after
            stuck = ahead(w.rmirror if n == 1 else w.mirror)
            check(f"killed after {what}: the mirror holds a commit the remote never had (the case's setup)", died and stuck == 1, (died, stuck))
            rep = cycle()
            f = finding(rep, h)
            check(f"killed after {what}: the next cycle finishes the handoff", f is not None
                  and f.state in (relay.RELAYED, relay.FINISHED), rep)
            check(f"  C is on the recipient's remote, O gone from the granter's", remote_has(w.rremote, e) and not in_outbox(h, e))
            check(f"  the mirrors hold nothing the remotes lack",
                  ahead(w.rmirror) == 0 and ahead(w.mirror) == 0)
            check(f"  the recipient reads the value", decrypts(w.recipient, remote_blob(w.rremote, e)) == gw.TOKEN_MARKER)

        # ── a remote rewound behind what the mirror took verified ─────────────────────────────────────────────
        print("a rewound remote")
        e = fresh()
        h = mint(entry=e).handoff_id
        cycle()
        held = w.git(w.root, w.rmirror, "rev-parse", "HEAD").stdout.strip()
        older = w.git(w.fixture, w.rremote, "rev-parse", "main~1").stdout.strip()
        w.git(w.fixture, w.rremote, "update-ref", "refs/heads/main", older)
        try:
            for n in (1, 2, 3):  # the second cycle is the one that reads the tracking ref the first one force-fetched
                cycle()
                now_at = w.git(w.root, w.rmirror, "rev-parse", "HEAD").stdout.strip()
                check(f"a remote rewound to an older commit, cycle {n}: the mirror keeps what it took verified, none of it dropped",
                      now_at == held and w.git(w.root, w.rmirror, "cat-file", "-e", f"HEAD:{e}").returncode == 0, (held, now_at))
        finally:
            w.git(w.fixture, w.rremote, "update-ref", "refs/heads/main", held)

        # ── a mirror with no reflog of its remote: nothing can be told apart, nothing is dropped ──────────────
        print("no reflog")
        from secretstore.lock import write_lock as _wl
        from secretstore.trust import _commit as _cm
        os.makedirs(os.path.join(w.rmirror, "client", "gzapi"), exist_ok=True)
        with open(os.path.join(w.rmirror, "client", "gzapi", "NO_REFLOG_PLANT.gpg"), "wb") as fh:
            fh.write(seal(b"p", w.recipient_id))
        with w.acting(w.root):
            subprocess.run(["git", "-C", w.rmirror, "add", "-A"], env=w.root, check=True)
            with _wl(w.rmirror):
                _cm(w.rmirror, "parent: a commit by hand, its remote-tracking reflog gone")
        planted = w.git(w.root, w.rmirror, "rev-parse", "HEAD").stdout.strip()
        reflog = os.path.join(w.rmirror, ".git", "logs", "refs", "remotes", "origin", "main")
        check("the case's setup: the mirror's remote-tracking reflog exists, then is removed", os.path.exists(reflog))
        os.unlink(reflog)
        with w.acting(w.root):
            relay._drop_unpushed(w.rmirror)
        check("no reflog: nothing is dropped, the commit by hand stays",
              w.git(w.root, w.rmirror, "rev-parse", "HEAD").stdout.strip() == planted)
        w.git(w.root, w.rmirror, "reset", "-q", "--hard", "origin/main")

        # ── a cycle that cannot run says so in the report ─────────────────────────────────────────────────────
        print("a cycle that raises")
        cycle()
        real_load = relay.handoff_policy.load

        def unreadable(*a, **k):
            raise StoreError("the policy is not readable (the suite)")
        relay.handoff_policy.load = unreadable
        try:
            try:
                cycle()
                raised = False
            except StoreError:
                raised = True
        finally:
            relay.handoff_policy.load = real_load
        with w.acting(w.root):
            doc = relay.read_report()
        check("a cycle that raises: the command's error is raised", raised)
        check("  the report is replaced, with the reason as a problem", doc is not None
              and any("could not run" in p and "not readable" in p for p in doc["problems"]), doc)
        check("  and status's text carries it", any("could not run" in ln for ln in relay.attention(doc)), doc)
        cycle()
        with w.acting(w.root):
            doc = relay.read_report()
        check("  a cycle that runs again replaces it", doc is not None and not any("could not run" in ln for ln in relay.attention(doc)), doc)

        # ── an id with two outbox paths; a granter with no mirror ────────────────────────────────────────────
        print("two outbox paths; no mirror")
        e = fresh()
        other = fresh()
        cipher = seal(b"v", w.recipient_id)
        h = hand_made(cipher, entry=e)
        granter_commit({f"outbox/{h}/{other}": cipher})
        f = finding(cycle(), h)
        check("an id with more than one outbox path: refused, naming them", f is not None and f.state == relay.REFUSED
              and "more than one outbox path" in f.reason and other in f.reason and e in f.reason, f)
        check("  nothing relayed, both left in the outbox", not remote_has(w.rremote, e) and in_outbox(h, e) and in_outbox(h, other))

        gm = w.mirror
        os.rename(gm, gm + ".away")
        try:
            rep = cycle()
        finally:
            os.rename(gm + ".away", gm)
        check("a granter whose mirror is not here is a problem in the report, not silence",
              any("architect-cto" in p and "no mirror" in p for p in rep.problems), rep.problems)

        # ── a report that is old is a relay that is not running ─────────────────────────────────────────────
        print("a stale report")
        from datetime import datetime as _dt
        at = "2027-01-02T00:00:00Z"
        then = _dt.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        check("a report of the last hour is not stale", relay.stale_line(at, then + timedelta(minutes=59)) is None)
        late = relay.stale_line(at, then + timedelta(minutes=61))
        check("a report older than an hour is a problem line naming its age", late is not None and "61 minutes" in late, late)
        check("a report time that cannot be read is said", "cannot be read" in (relay.stale_line("soon", then) or ""))
        import importlib
        kmod = importlib.import_module("control.ops.keys")
        check("the keys op's copy of the threshold is the relay's", kmod.RELAY_STALE_AFTER_S == relay.STALE_AFTER_S,
              (kmod.RELAY_STALE_AFTER_S, relay.STALE_AFTER_S))
        for minutes in (59, 61):
            rel_line = relay.stale_line(at, then + timedelta(minutes=minutes))
            key_line = kmod.stale_relay_line(at, (then + timedelta(minutes=minutes)).timestamp())
            want = [rel_line] if rel_line else []
            check(f"status and keys agree on a report {minutes} minutes old, in the same words", want == key_line, (rel_line, key_line))

        # ── a relay that never decrypts ─────────────────────────────────────────────────────────────────────
        print("no decrypt")
        bin_dir = os.path.join(w.tmp, "fake-gpg")
        os.makedirs(bin_dir)
        log = os.path.join(w.tmp, "gpg-calls.log")
        real_gpg = subprocess.run(["sh", "-c", "command -v gpg"], capture_output=True, text=True, env=w.fixture).stdout.strip()
        with open(os.path.join(bin_dir, "gpg"), "w") as fh:
            fh.write(f'#!/bin/sh\necho "$@" >> {log}\nlp=0; lo=0\nfor a in "$@"; do case "$a" in --decrypt|-d|--decrypt-files) exit 99;; '
                     f'--list-packets) lp=1;; --list-only) lo=1;; esac; done\n[ $lp = 1 ] && [ $lo = 0 ] && exit 98\nexec {real_gpg} "$@"\n')
        os.chmod(os.path.join(bin_dir, "gpg"), 0o755)
        control = subprocess.run([os.path.join(bin_dir, "gpg"), "--decrypt"], capture_output=True).returncode
        check("the fake gpg fails on --decrypt (positive control)", control == 99, control)
        control = subprocess.run([os.path.join(bin_dir, "gpg"), "--list-packets"], capture_output=True).returncode
        check("  and on --list-packets without --list-only, which gpg follows with an attempt to decrypt (positive control)",
              control == 98, control)
        os.unlink(log)
        e = fresh()
        h = mint(entry=e).handoff_id
        rep = cycle(env={"PATH": bin_dir + os.pathsep + w.root["PATH"]})
        calls = open(log).read()
        check("a cycle relays with no decrypt asked of gpg", finding(rep, h).state == relay.RELAYED and calls
              and "--decrypt" not in calls and " -d" not in calls, (finding(rep, h), calls[:300]))

        # ── the report: what is open past its expiry, until the sweep closes it ────────────────────────────
        print("the report")
        e = fresh()
        h = mint(entry=e).handoff_id
        cycle()
        rep = cycle(clock=past)
        check("a grant past its expiry and not closed is reported", any(g["id"] == h for g in rep.open_grants), rep.open_grants)
        check("  and its text says so", any(h in ln and "past its expiry" in ln for ln in relay.lines(rep)), relay.lines(rep))
        w.reset_provider()
        with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
            swept = grant.sweep(store=w.store, fabric=w.fabric, clock=past)
        check("the sweep closes it", h in swept.closed, swept)
        rep = cycle(clock=past)
        check("  and the report stops naming it", not any(g["id"] == h for g in rep.open_grants), rep.open_grants)

        e = fresh()
        h = mint(entry=e).handoff_id
        cycle()
        w.reset_provider()
        w.provider.fail.add("revoke")
        with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
            swept = grant.sweep(store=w.store, fabric=w.fabric, clock=past)
        check("a sweep whose revoke fails leaves the record open", any(r == h for r, _ in swept.open), swept)
        rep = cycle(clock=past)
        check("  and the relay reports it", any(g["id"] == h for g in rep.open_grants), rep.open_grants)
        w.reset_provider()

        e = fresh()
        h = hand_made(b"", entry=e, revoke_failed=True)
        granter_commit({f"outbox/{h}/{e}": None}, "agent: the revoke-failed shape, no ciphertext")
        rep = cycle()
        g = next((g for g in rep.open_grants if g["id"] == h), None)
        check("a revoke-failed record before its expiry is reported", g is not None and g["revoke_failed"], rep.open_grants)
        check("  and its text says revoke-failed", any(h in ln and "revoke-failed" in ln for ln in relay.lines(rep)))
        with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
            swept = grant.sweep(store=w.store, fabric=w.fabric)
        check("  and the next sweep revokes it", h in swept.closed, swept)

        # ── status and keys read the report ─────────────────────────────────────────────────────────────────
        print("status and keys")
        e = fresh()
        h = hand_made(seal(b"v", w.root_id), entry=e)   # refused: sealed to the wrong key
        cycle()
        import secrets_sync
        import importlib
        keys_ops = importlib.import_module("control.ops.keys")
        with w.acting(w.root):
            rel, rerr = secrets_sync.fetch_relay()
        check("status reads the relay's report: attention lines, no error", rerr is None and rel is not None
              and any(h in ln and "refused" in ln for ln in rel["attention"]), (rel, rerr))
        said = secrets_sync._verification_lines({"relay": rel})
        check("  and says them as RELAY: lines", any(ln.startswith("RELAY: ") and h in ln for ln in said), said)
        row = keys_ops.relay_report(w.root["HOME"])
        check("keys has a 'store relay' row in the same words", row is not None and row["state"] == "attention"
              and row["attention"] == rel["attention"], row)
        check("keys has no row on an account with no report", keys_ops.relay_report(w.granter["HOME"]) is None)
        path = os.path.join(w.root["HOME"], ".local", "state", "agent-fabric", "store-relay.json")
        good = open(path).read()
        with open(path, "w") as fh:
            fh.write("{not json")
        with w.acting(w.root):
            rel2, rerr2 = secrets_sync.fetch_relay()
        check("an unreadable report is said by status, never read as clean", rel2 is None and rerr2 is not None, (rel2, rerr2))
        check("  and by keys", keys_ops.relay_report(w.root["HOME"])["state"] == "unreadable")
        old = json.loads(good)
        old["at"] = "2020-01-01T00:00:00Z"
        with open(path, "w") as fh:
            json.dump(old, fh)
        with w.acting(w.root):
            rel3, rerr3 = secrets_sync.fetch_relay()
        check("a report a long time old is a problem line in status: the relay is not running", rerr3 is None and rel3 is not None
              and any("relay is not running" in ln for ln in rel3["attention"]), (rel3, rerr3))
        row = keys_ops.relay_report(w.root["HOME"])
        check("  and in keys", row is not None and any("relay is not running" in ln for ln in row["attention"]), row)
        with open(path, "w") as fh:
            fh.write(good)
        granter_commit({f"outbox/{h}/{e}": None, f"grants/{h}.json": None}, "agent: the refused handoff withdrawn")
        cycle()
        row = keys_ops.relay_report(w.root["HOME"])
        check("  a withdrawn handoff is no longer named", row is not None and not any(h in ln for ln in row["attention"]), row)

        # ── the command ─────────────────────────────────────────────────────────────────────────────────────
        print("the command")
        r = subprocess.run([sys.executable, gw.TOOL, "relay", "--json"], env=w.root, capture_output=True, text=True, cwd=w.tmp)
        try:
            doc = json.loads(r.stdout)
        except ValueError:
            doc = None
        check("store relay --json prints the report", doc is not None and doc.get("schema") == 1, (r.stdout[:200], r.stderr[-300:]))
        check("  and exits 1 while something is refused or open", r.returncode == 1, (r.returncode, r.stderr[-300:]))
        check("  and the stored report reads back the same", doc is not None and relay_report_equal(w, doc))
    finally:
        w.close()
    print(f"{'FAILED' if fails else 'ok'}: {fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
