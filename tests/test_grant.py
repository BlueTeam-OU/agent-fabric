#!/usr/bin/env python3
"""The granter's side of sealed handoffs (agent-fabric ADR-076 rules 1, 2, 6, 7, 8): secretstore/grant.py — mint, widen, sweep.

A scratch fleet (tests/grant_world.py): an operator repository, a root, a granter and a recipient, each with its own keyring,
real gpg and real signed store commits, and a fake provider whose token value is a marker this suite looks for.

Refused before the provider is called, each with the provider untouched and the store as it was: no grant policy, a
granter role the policy does not list, a recipient or entry it does not list, a reserved name, a fleet (env/) name, the
granter as recipient, a store ahead of its remote, a minting key the store does not hold, an expiry in the past, an
unknown recipient. Sealed: to the recipient's committed key alone (it reads the value, the granter does not, one
session packet), and the value is in no file, no commit, no stream. A failed push after the mint: the token revoked,
the seal's own commit gone, the error naming the token; a failed revoke as well: a record-only commit marked
revoke_failed, pushed, and the next sweep closes it. A provider that returns no bytes is revoked. Widening: the
record is on the remote before the provider is asked; an unconfirmed edit leaves the record open. Sweep: an expired
mint is revoked, closed, its ciphertext removed; an unexpired one is left; an unconfirmed revoke leaves record and
ciphertext; a revoke_failed record is swept whatever its expiry; a store ahead of its remote is swept.

Mutations each case fails on: the policy check dropped or taken on the bound role (the refusal cases), the ahead check
dropped (the ahead case), `--no-encrypt-to` or the recipient file replaced by the granter's key (the sealed cases), the
packet check dropped (no case can reach it by a real gpg: read by the review), the revoke on failure dropped (the
revoke case), the local reset dropped (the reset assertion), the revoke_failed record not written or not pushed (the
revoke-fails case), the widening record written after the provider call (the order case), expiry ignored or taken as
`<` (the sweep cases), a closed record not removing its outbox (the outbox assertion), revoke_failed ignored by the sweep.

Plain script: ok/FAIL, exit 1."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import grant_world as gw  # noqa: E402
from secretstore import grant, grant_record  # noqa: E402
from secretstore.core import StoreError  # noqa: E402

NOW = datetime.now(timezone.utc)
SCOPE = ("zone:read",)


def two_grants(check) -> None:
    """Two grants of one role at one provider (projects differ, and so does the minting key): the sweep revokes with the
    key of the grant that lists the record's entry, as the mint used it, not the first grant's."""
    w = gw.make_world()
    out, err = io.StringIO(), io.StringIO()
    try:
        w.add_minting_key()
        second = "client/gzapi/EDGE_SECOND_TOKEN.gpg"
        w._run(w.root, "put", "architect-cto", "SECOND_MINTER", "--client", "gzapi", stdin="second-minting-key")
        w._run(w.granter, "set", "OWN2", stdin="o2")
        w.git(w.granter, w.store, "push", "-q", "origin", "HEAD:main")
        pol = w.policy(entries=(gw.READ,))
        # The first grant lists the same entry for another role: the entry alone does not say which key minted the token.
        pol["grants"][0]["recipients"].append({"role": "reviewer", "entries": [second]})
        pol["grants"].append({"granter_role": "architect-cto", "provider": "edge", "project": "second",
                              "minting_key": "client/gzapi/SECOND_MINTER.gpg",
                              "recipients": [{"role": "edge-hosting", "entries": [second]}]})
        w.write_operator(policy=pol, registry={"projects": {"gzapp": {"client": "gzapi"}, "second": {"client": "gzapi"}}})
        w.reset_provider()
        with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
            m2 = grant.mint(entry=second, recipient="edge-hosting", scope=SCOPE, expires=NOW + timedelta(days=30),
                            reason="second project", request=gw.REQUEST, store=w.store, fabric=w.fabric)
        check("a handoff of the second grant's entry is minted with that grant's key", w.provider.seen_key == [b"second-minting-key"],
              w.provider.seen_key)
        w.reset_provider()
        with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
            res = grant.sweep(store=w.store, fabric=w.fabric, clock=lambda: NOW + timedelta(days=90))
        check("its sweep revokes with the same key, not the first grant's", m2.handoff_id in res.closed
              and w.provider.seen_key == [b"second-minting-key"], (res, w.provider.seen_key))

        import dataclasses
        with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
            m3 = grant.mint(entry=gw.READ, recipient="edge-hosting", scope=SCOPE, expires=NOW + timedelta(days=30),
                            reason="a role lineage later cannot derive", request=gw.REQUEST, store=w.store, fabric=w.fabric)
        real_lookup = grant.identities.lookup

        def roleless(*a, **k):
            return dataclasses.replace(real_lookup(*a, **k), role=None)
        grant.identities.lookup = roleless
        w.reset_provider()
        try:
            with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
                res = grant.sweep(store=w.store, fabric=w.fabric, clock=lambda: NOW + timedelta(days=90))
        finally:
            grant.identities.lookup = real_lookup
        why = dict(res.open).get(m3.handoff_id, "")
        check("a sweep whose roles lineage cannot derive: left open, and it names the role, not the policy",
              "cannot be derived" in why and "grant policy" not in why and not w.provider.calls, (res, why))
    finally:
        w.close()


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: object = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {str(detail)[:600]}"))
        fails += not good

    w = gw.make_world()
    out, err = io.StringIO(), io.StringIO()
    try:
        w.add_minting_key()
        prov = w.provider

        def head() -> str:
            return w.git(w.granter, w.store, "rev-parse", "HEAD").stdout.strip()

        def remote_has(path: str) -> bool:
            return w.git(w.granter, w.remote, "cat-file", "-e", f"main:{path}").returncode == 0

        def mint(**kw):
            args = dict(entry=gw.READ, recipient="edge-hosting", scope=SCOPE, expires=NOW + timedelta(days=30),
                        reason="read the certificate status", request=gw.REQUEST, store=w.store, fabric=w.fabric)
            args.update(kw)
            with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
                return grant.mint(**args)

        def call(fn, **kw):
            with w.acting(w.granter), redirect_stdout(out), redirect_stderr(err):
                return fn(**kw)

        def refused(label: str, says: str, **kw) -> None:
            w.reset_provider()
            before = head()
            try:
                mint(**kw)
            except StoreError as e:
                check(label, says in str(e) and not prov.calls and head() == before
                      and not os.path.isdir(os.path.join(w.store, "outbox")), (str(e), prov.calls))
            else:
                check(label, False, "minted")

        print("refused before the provider is called")
        w.write_operator(policy=None)
        refused("no grant policy", "no grant policy")
        w.write_operator(policy=w.policy(role="reviewer"))
        refused("a granter role the policy does not list", "no grant for the role 'architect-cto'")
        w.write_operator()
        refused("an entry the policy does not list", "does not let the role", entry="client/gzapi/OTHER.gpg")
        refused("a recipient the lineage does not record", "no agent", recipient="nobody-at-all")
        refused("the granter as recipient", "recipient is the granter", recipient="architect-cto")
        refused("a fleet name", "client/<client>/<NAME>.gpg", entry="env/GH_TOKEN.gpg")
        refused("an expiry in the past", "not a UTC instant in the future", expires=NOW - timedelta(hours=1))
        refused("an expiry with no zone", "not a UTC instant in the future", expires=datetime(2099, 1, 1))
        refused("no reason", "reason", reason=" ")
        refused("a request that is no message id", "reason and the message id", request="nope")
        refused("no scope", "scope", scope=())
        w.write_operator(policy=w.policy(entries=("client/gzapi/CLAUDE_TOKEN.gpg",)))
        refused("a name the store reserves, whatever the policy lists", "managed by", entry="client/gzapi/CLAUDE_TOKEN.gpg")
        w.write_operator(policy={**w.policy(), "grants": [{**w.policy()["grants"][0], "minting_key": "client/gzapi/ABSENT.gpg"}]})
        refused("a minting key the store does not hold", "holds no minting key")
        w.write_operator()
        with open(os.path.join(w.fabric, "projects", "registry.json"), "w") as fh:
            fh.write("{not json")
        refused("a registry of reserved names that cannot be read: a refusal, not a traceback", "reserved names cannot be read")
        w.write_operator()
        w.git(w.granter, w.store, "-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
              "--allow-empty", "-m", "local only")
        refused("a store ahead of its remote", "ahead of its remote")
        w.git(w.granter, w.store, "reset", "-q", "--hard", "origin/main")
        with open(os.path.join(w.store, ".gpg-id"), "a") as fh:
            fh.write("\n")
        refused("a store with an uncommitted change to a tracked file", "uncommitted changes")
        w.git(w.granter, w.store, "checkout", "--", ".gpg-id")

        print("a mint: sealed to the recipient alone, the value nowhere else")
        w.reset_provider()
        before = head()
        out.seek(0), out.truncate(), err.seek(0), err.truncate()
        m = mint()
        check("the provider minted once, with the granter's minting key read from its own store",
              [c[0] for c in prov.calls] == ["mint"] and prov.seen_key == [gw.MINTING_KEY_VALUE.encode()], (prov.calls, prov.seen_key))
        check("the result names the handoff, token and recipient", (m.entry, m.token_id, m.recipient_login) == (gw.READ, "tok-1", "edge-hosting"), m)
        check("one commit holds the ciphertext and the record, and it is pushed",
              w.git(w.granter, w.store, "rev-list", "--count", f"{before}..HEAD").stdout.strip() == "1"
              and remote_has(f"outbox/{m.handoff_id}/{gw.READ}") and remote_has(f"grants/{m.handoff_id}.json")
              and w.git(w.granter, w.store, "rev-parse", "origin/main").stdout == w.git(w.granter, w.store, "rev-parse", "HEAD").stdout)
        cipher = os.path.join(w.store, "outbox", m.handoff_id, *gw.READ.split("/"))
        with w.acting(w.recipient):
            r = subprocess.run(["gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "", "--decrypt", cipher],
                               capture_output=True, env=w.recipient)
        check("the recipient reads the value", r.returncode == 0 and r.stdout == gw.TOKEN_MARKER, r.stderr[-200:])
        g = subprocess.run(["gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "", "--decrypt", cipher],
                           capture_output=True, env=w.granter)
        check("the granter does not: it is sealed to the recipient alone", g.returncode != 0 and gw.TOKEN_MARKER not in g.stdout, g.stderr[-200:])
        packets = subprocess.run(["gpg", "--list-packets", cipher], capture_output=True, text=True, env=w.granter).stdout
        check("one public-key session packet and no symmetric one",
              packets.count(":pubkey enc packet:") == 1 and ":symkey enc packet:" not in packets, packets[:300])
        rec = grant_record.parse(m.handoff_id, open(os.path.join(w.store, "grants", f"{m.handoff_id}.json"), "rb").read())
        check("the record names the recipient, entry, provider, token, scope, expiry, reason and request",
              (rec.login, rec.agent_id, rec.entry, rec.provider, rec.token_id, rec.scope, rec.request)
              == ("edge-hosting", w.recipient_id, gw.READ, "edge", "tok-1", SCOPE, gw.REQUEST) and rec.is_open() and not rec.revoke_failed, rec)

        print("the packet check (a real gpg makes one packet for one key, so the refusals are read from listings)")
        pk = lambda kid: f":pubkey enc packet: version 3, algo 18, keyid {kid}\n\tdata: ...\n"  # noqa: E731
        A, B = "AAAAAAAAAAAAAAAA", "BBBBBBBBBBBBBBBB"
        check("one session packet for a wanted key passes", grant.one_session_packet_for(pk(A), {A}))
        check("two session packets are refused", not grant.one_session_packet_for(pk(A) + pk(A), {A}) and not grant.one_session_packet_for(pk(A) + pk(B), {A, B}))
        check("a symmetric packet beside one is refused", not grant.one_session_packet_for(pk(A) + ":symkey enc packet: version 4\n", {A}))
        check("a packet for another key is refused", not grant.one_session_packet_for(pk(B), {A}))
        check("no session packet is refused", not grant.one_session_packet_for(":encrypted data packet:\n", {A}))

        marker = gw.TOKEN_MARKER
        hits = []
        for base, dirs, files in os.walk(w.tmp):
            # The fake provider's own source holds the marker: that is where the suite gets it from, not a leak.
            dirs[:] = [d for d in dirs if d not in ("objects", "providers")]
            for fn in files:
                try:
                    with open(os.path.join(base, fn), "rb") as fh:
                        if marker in fh.read(1 << 20):
                            hits.append(os.path.join(base, fn))
                except OSError:
                    pass
        logs = "".join(w.git(w.granter, repo, "log", "-p", "--all").stdout for repo in (w.store, w.remote, w.mirror))
        check("the value is in no file, no commit, no stream",
              not hits and marker.decode() not in logs and marker.decode() not in out.getvalue() + err.getvalue(), hits)

        print("a failed push after the mint takes the token back")
        hook = os.path.join(w.remote, "hooks", "pre-receive")
        with open(hook, "w") as fh:
            fh.write('#!/bin/sh\nwhile read old new ref; do\n  case "$old" in 0000*) continue;; esac\n'
                     '  if git diff --name-only "$old" "$new" | grep -q "^outbox/"; then echo "refused: outbox" >&2; exit 1; fi\n'
                     'done\nexit 0\n')
        os.chmod(hook, 0o755)
        w.reset_provider()
        before = head()
        try:
            mint()
            check("a refused push is an error", False, "minted")
        except StoreError as e:
            check("the token is revoked and the error names it", "tok-1" in str(e) and "was revoked" in str(e), e)
        check("the provider minted, then revoked that token", [c[0] for c in prov.calls] == ["mint", "revoke"] and prov.calls[1][1] == "tok-1", prov.calls)
        check("the seal's own commit is gone, and only it", head() == before and not any(
            d != m.handoff_id for d in os.listdir(os.path.join(w.store, "outbox"))), (head(), before))
        check("nothing of it is on the remote", not any(ln.startswith("outbox/") and m.handoff_id not in ln for ln in
              w.git(w.granter, w.remote, "ls-tree", "-r", "--name-only", "main").stdout.splitlines()))

        print("…and a revoke that fails too leaves a record, marked, pushed")
        w.reset_provider()
        prov.fail.add("revoke")
        before = head()
        try:
            mint()
            check("an unconfirmed revoke is an error", False, "minted")
        except StoreError as e:
            check("the error says the token was NOT revoked and names it", "tok-1" in str(e) and "NOT revoked" in str(e), e)
        new = [f for f in os.listdir(os.path.join(w.store, "grants")) if f[:-5] != m.handoff_id]
        check("one new record, and no ciphertext for it", len(new) == 1 and not os.path.exists(os.path.join(w.store, "outbox", new[0][:-5])), new)
        failed_id = new[0][:-5]
        failed = grant_record.parse(failed_id, open(os.path.join(w.store, "grants", new[0]), "rb").read())
        check("the record is marked revoke_failed and is on the remote", failed.revoke_failed and remote_has(f"grants/{new[0]}"), failed)

        print("a provider that returns no bytes is revoked")
        os.remove(hook)
        w.reset_provider()
        prov.fail.add("badvalue")
        before = head()
        try:
            mint()
            check("a value that is not bytes is refused", False, "minted")
        except StoreError as e:
            check("refused, revoked, and the store as it was", "no token id or no value of bytes" in str(e) and "was revoked" in str(e) and ("revoke", "tok-1") in prov.calls and head() == before, (e, prov.calls))

        print("a provider that fails to mint leaves nothing")
        w.reset_provider()
        prov.fail.add("mint")
        before = head()
        try:
            mint()
            check("an unconfirmed mint is an error", False, "minted")
        except StoreError as e:
            check("…which says so, and the store is as it was", "did not confirm a mint" in str(e) and "provider down" not in str(e)
                  and head() == before, e)

        print("a widening: the record first, then the provider")
        w.reset_provider()
        seen = []
        prov.hooks.append(lambda: seen.append([f for f in w.git(w.granter, w.remote, "ls-tree", "--name-only", "main:grants/").stdout.split()]))
        wd = call(grant.widen, entry=gw.READ, recipient="edge-hosting", permissions=("zone:read:more",), expires=NOW + timedelta(days=5),
                  reason="more", request=gw.REQUEST, store=w.store, fabric=w.fabric)
        check("the record was on the remote before the provider was asked", seen and f"{wd.handoff_id}.json" in seen[0], seen)
        check("the provider widened the token minted for that entry", ("widen", "tok-1", ("zone:read:more",)) in prov.calls, prov.calls)
        wrec = grant_record.parse(wd.handoff_id, open(os.path.join(w.store, "grants", f"{wd.handoff_id}.json"), "rb").read())
        check("the record is a widen with no ciphertext", wrec.form == "widen" and not os.path.exists(os.path.join(w.store, "outbox", wd.handoff_id)), wrec)
        w.reset_provider()
        try:
            call(grant.widen, entry="client/gzapi/OTHER.gpg", recipient="edge-hosting", permissions=("x",), expires=NOW + timedelta(days=5),
                 reason="r", request=gw.REQUEST, store=w.store, fabric=w.fabric)
            check("a widening of an entry the policy does not list is refused", False, "widened")
        except StoreError as e:
            check("a widening of an entry the policy does not list is refused", "does not let" in str(e) and not prov.calls, e)
        prov.fail.add("widen")
        try:
            call(grant.widen, entry=gw.READ, recipient="edge-hosting", permissions=("y",), expires=NOW + timedelta(days=5),
                 reason="r", request=gw.REQUEST, store=w.store, fabric=w.fabric)
            check("an unconfirmed edit is an error", False, "widened")
        except StoreError as e:
            check("…which leaves the record open for the sweep", "stays open" in str(e), e)

        print("the sweep")
        w.reset_provider()
        before_count = len(os.listdir(os.path.join(w.store, "grants")))
        res = call(grant.sweep, store=w.store, fabric=w.fabric, clock=lambda: NOW)
        check("only the revoke_failed record is due now, whatever its expiry; it is revoked and closed",
              res.closed == (failed_id,) and ("revoke", "tok-1") in prov.calls and not res.open, (res, prov.calls))
        closed = grant_record.parse(failed_id, open(os.path.join(w.store, "grants", f"{failed_id}.json"), "rb").read())
        check("the record is marked closed and pushed", not closed.is_open() and w.git(w.granter, w.store, "rev-parse", "origin/main").stdout
              == w.git(w.granter, w.store, "rev-parse", "HEAD").stdout, closed)
        check("nothing else was due: the mint and the widenings are open and the ciphertext is in place",
              os.path.isdir(os.path.join(w.store, "outbox", m.handoff_id)) and len(os.listdir(os.path.join(w.store, "grants"))) == before_count)

        later = NOW + timedelta(days=40)
        w.reset_provider()
        prov.fail.add("revoke")
        res = call(grant.sweep, store=w.store, fabric=w.fabric, clock=lambda: later)
        check("a revoke that is not confirmed leaves its record open and its ciphertext in place",
              m.handoff_id in [i for i, _ in res.open] and os.path.isdir(os.path.join(w.store, "outbox", m.handoff_id)), res)
        check("a widening is narrowed, and closed on the provider's word", any(c[0] == "narrow" for c in prov.calls) and wd.handoff_id in res.closed, (res, prov.calls))
        w.reset_provider()
        w.git(w.granter, w.store, "-c", "commit.gpgsign=false", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "ahead")
        res = call(grant.sweep, store=w.store, fabric=w.fabric, clock=lambda: later)
        check("a store ahead of its remote is swept all the same; the mint is revoked, closed, its ciphertext removed",
              m.handoff_id in res.closed and not os.path.exists(os.path.join(w.store, "outbox", m.handoff_id)), (res, prov.calls))
        res = call(grant.sweep, store=w.store, fabric=w.fabric, clock=lambda: later)
        check("a second sweep has nothing to do", not res.closed and not res.open, res)
        check("the sweep's record of the mint is closed in the remote's copy as well",
              json.loads(w.git(w.granter, w.remote, "show", f"main:grants/{m.handoff_id}.json").stdout).get("closed"))
        w.reset_provider()
        try:
            call(grant.widen, entry=gw.READ, recipient="edge-hosting", permissions=("z",), expires=NOW + timedelta(days=5),
                 reason="r", request=gw.REQUEST, store=w.store, fabric=w.fabric, clock=lambda: NOW)
            check("a widening with every grant closed is refused", False, "widened")
        except StoreError as e:
            check("a widening with every grant closed is refused, the provider not asked", "holds no open grant" in str(e) and not prov.calls, (e, prov.calls))

    finally:
        w.close()
    print("two grants of one role at one provider")
    two_grants(check)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
