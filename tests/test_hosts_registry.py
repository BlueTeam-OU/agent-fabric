#!/usr/bin/env python3
"""The hosts registry's schema admits what the fabric writes into it.

`fabric-ctl keygen` writes a host's `operator_key`; the schema had no such
property, so the first real key failed lint on the commit that registered
it (2026-09-25). This builds a scratch registry with a key the real
generator makes, and one that is malformed, and runs lint's own check.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import lint  # noqa: E402
import roots  # noqa: E402
from control import agentd, ctl, sign  # noqa: E402
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
own_instance_tree()


def host_findings(root: str) -> list[str]:
    # lint reads the operator's registry, which these fixtures keep at <root>/operator
    saved = os.environ.get(roots.ENV_OPERATOR)
    os.environ[roots.ENV_OPERATOR] = os.path.join(root, "operator")
    try:
        return lint.host_registry_findings(root)
    finally:
        if saved is None:
            os.environ.pop(roots.ENV_OPERATOR, None)
        else:
            os.environ[roots.ENV_OPERATOR] = saved


def generated_key() -> str:
    return sign.generate_operator_key()["publicKeySpec"]


def findings_for(tmp: str, host_extra: dict, top_extra: dict | None = None) -> list[str]:
    root = os.path.join(tmp, "fabric")
    shutil.copytree(os.path.join(ROOT, "runtime", "hosts", "schema"), os.path.join(root, "runtime", "hosts", "schema"))
    reg = {"version": 1, "description": "fixture", "placement": {"user": "h"},
           "hosts": {"h": {"platform": "fedora", "ssh": None, "operator": "user", "fabric": "~/projects/agent-fabric", **host_extra}},
           **(top_extra or {})}
    registry = roots.hosts_registry(root=os.path.join(root, "operator"))
    os.makedirs(os.path.dirname(registry), exist_ok=True)
    with open(registry, "w", encoding="utf-8") as fh:
        json.dump(reg, fh)
    return host_findings(root)


def test_a_generated_operator_key_is_admitted() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        key = generated_key()
        assert key.startswith("ed25519:"), key
        assert findings_for(tmp, {"operator_key": key}) == [], "keygen's own output must pass the schema"


def test_a_host_without_a_key_is_admitted() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        assert findings_for(tmp, {}) == [], "the key is optional: read ops need none"


def test_a_malformed_key_is_refused() -> None:
    good = generated_key()
    truncated = good[:len("ed25519:") + 47] + "="   # the shape a hand-pasted, cut-short key takes: base64, but not an SPKI
    for bad in ("ed25519:####", "rsa:AAAA", "MCowBQYDK2VwAyEA", truncated, good[:-1]):
        with tempfile.TemporaryDirectory() as tmp:
            f = findings_for(tmp, {"operator_key": bad})
            assert f and "operator_key" in " ".join(f), (bad, f)


def test_a_registered_key_parses_as_a_daemon_reads_it() -> None:
    """A registry's key, through the same parser the daemons use: a key the
    schema admitted but publicKeyFrom refused would disable every action with
    a refusal that blames the signature, not the registry. The registry is a
    fixture holding keys the generator makes; the committed one is read by
    tests/test_operator_data.py, as lint admits a key by its shape only."""
    with tempfile.TemporaryDirectory() as tmp:
        reg = os.path.join(tmp, "registry.json")
        with open(reg, "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "placement": {}, "hosts": {"h1": {"operator": "boss", "operator_key": generated_key()},
                                                                "h2": {}, "h3": {"operator_key": generated_key()}}}, fh)
        assert sorted(agentd.operator_keys(reg)) == ["h1/boss", "h3/user"], sorted(agentd.operator_keys(reg))


def test_keygen_writes_a_registry_the_schema_admits() -> None:
    """keygen's own output, not a hand-made fixture: the first real key
    failed lint because nothing had put the writer's output through the
    schema. The store is faked; the registry keygen writes is then linted."""
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "fabric")
        shutil.copytree(os.path.join(ROOT, "runtime", "hosts", "schema"), os.path.join(root, "runtime", "hosts", "schema"))
        reg_path = roots.hosts_registry(root=os.path.join(root, "operator"))
        os.makedirs(os.path.dirname(reg_path), exist_ok=True)
        with open(reg_path, "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "description": "fixture", "placement": {"user": "h"},
                       "hosts": {"h": {"platform": "fedora", "ssh": None, "operator": "user", "fabric": "~/projects/agent-fabric"}}}, fh)
        made = []
        rc = ctl.keygen({"force": False}, registry=reg_path, who={"host": "h", "agent": "user"},
                        run=lambda argv, **kw: made.append(kw.get("input")) or None, out=lambda _m: None, err=lambda _m: None)
        assert rc == 0 and made and made[0].startswith("ed25519-pkcs8:"), (rc, made)
        assert json.load(open(reg_path, encoding="utf-8"))["hosts"]["h"].get("operator_key", "").startswith("ed25519:")
        assert host_findings(root) == [], host_findings(root)


def test_interweave_admit_is_required_with_the_address() -> None:
    """A host whose profiles listen on the wildcard (interweave_address) must say who its firewall admits; with neither field the
    profiles are on loopback and nothing is admitted (ADR-064 rule 1, A 2026-11-27)."""
    with tempfile.TemporaryDirectory() as tmp:
        f = findings_for(tmp, {"interweave_address": "195.69.140.18"})
        assert f and "interweave_admit" in " ".join(f), f
    with tempfile.TemporaryDirectory() as tmp:
        assert findings_for(tmp, {}) == [], "positive control: neither field is admitted"


def test_interweave_admit_takes_any_an_address_or_a_cidr_and_nothing_else() -> None:
    for good in ("any", "203.0.113.7", "203.0.113.0/24"):
        with tempfile.TemporaryDirectory() as tmp:
            assert findings_for(tmp, {"interweave_address": "195.69.140.18", "interweave_admit": good}) == [], good
    # The last four pass the schema's pattern: lint holds persist_host_settings' IPv4Network(strict=True) reading, and a /0 is "any".
    for bad in ("everyone", "ANY", "", "203.0.113", "203.0.113.0/", "2001:db8::1", "any/24", 7, None,
                "999.1.1.1/99", "203.0.113.7/24", "10.0.0.0/33", "0.0.0.0/0"):
        with tempfile.TemporaryDirectory() as tmp:
            f = findings_for(tmp, {"interweave_address": "195.69.140.18", "interweave_admit": bad})
            assert f and "interweave_admit" in " ".join(f), (bad, f)


def test_a_multi_agent_host_has_its_own_operator() -> None:
    from lint_rules.shape import one_operator_findings
    def reg(operator: str, placed: int) -> dict:
        return {"placement": {f"a{i}": "h" for i in range(placed)},
                "hosts": {"h": {"ssh": None, "operator": operator}}}
    assert one_operator_findings("r", reg("user", 1), {}) == [], "one agent needs no operator of its own"
    assert one_operator_findings("r", reg("operator-h", 3), {}) == []
    people = {**reg("user", 2), "kinds": {"a1": "human"}}
    assert one_operator_findings("r", people, {}) == [], "a placed person is not an agent"
    found = one_operator_findings("r", reg("user", 2), {})
    assert len(found) == 1 and "operator-h" in found[0], found
    assert one_operator_findings("r", reg("user", 2), {"h": "user"}) == [], "a listed transition is admitted"
    assert one_operator_findings("r", reg("op", 2), {"h": "user"}) != [], "a transition names its one login"
    stale = one_operator_findings("r", reg("operator-h", 2), {"h": "user"})
    assert len(stale) == 1 and "OPERATOR_TRANSITION" in stale[0], stale
    assert one_operator_findings("r", reg("operator-h", 2), {"h2": "op"}) == [], "another deployment's host is not stale here"
    alone = one_operator_findings("r", reg("op", 1), {"h": "op"})
    assert len(alone) == 1 and "OPERATOR_TRANSITION" in alone[0], alone


def test_lint_refuses_a_multi_agent_host_without_its_own_operator() -> None:
    # Through lint's own entry point, so a rule that is no longer called fails here (PR 753 review, F4).
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, "fabric")
        shutil.copytree(os.path.join(ROOT, "runtime", "hosts", "schema"), os.path.join(root, "runtime", "hosts", "schema"))
        registry = roots.hosts_registry(root=os.path.join(root, "operator"))
        os.makedirs(os.path.dirname(registry), exist_ok=True)
        entry = {"platform": "fedora", "ssh": None, "fabric": "~/projects/agent-fabric"}
        for operator, refused in (("op", True), ("operator-lone", False)):
            with open(registry, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "description": "fixture", "placement": {"a": "lone", "b": "lone"},
                           "hosts": {"lone": {**entry, "operator": operator}}}, fh)
            found = [f for f in host_findings(root) if "ADR-010 rule 14" in f]
            assert bool(found) == refused, (operator, host_findings(root))


def test_the_coordinator_entry_is_optional_and_lint_holds_its_shape_and_host() -> None:
    key = generated_key()
    other = generated_key()
    with tempfile.TemporaryDirectory() as tmp:
        assert findings_for(tmp, {}, {"coordinator": {"address": "h/user", "key": key}}) == [], "operator_key absent: any key is the coordinator's"
    with tempfile.TemporaryDirectory() as tmp:
        assert findings_for(tmp, {"operator_key": key}, {"coordinator": {"address": "h/user", "key": key}}) == [], "the same key moved into the entry"
    with tempfile.TemporaryDirectory() as tmp:
        assert findings_for(tmp, {}, {"coordinator": {"address": "h/coordinator", "key": key}}) == []
    for bad in ({"address": "h/user"}, {"key": key}, {"address": "user", "key": key}, {"address": "H/user", "key": key},
                {"address": "h/user", "key": "ed25519:####"}, {"address": "h/user", "key": key[:-1]}, {"address": "h/user", "key": key, "x": 1}):
        with tempfile.TemporaryDirectory() as tmp:
            assert findings_for(tmp, {}, {"coordinator": bad}), bad
    with tempfile.TemporaryDirectory() as tmp:
        f = findings_for(tmp, {}, {"coordinator": {"address": "elsewhere/user", "key": key}})
        assert any("elsewhere" in x and "not registered" in x for x in f), f
    with tempfile.TemporaryDirectory() as tmp:
        f = findings_for(tmp, {"operator_key": other}, {"coordinator": {"address": "h/user", "key": key}})
        assert any("another operator_key" in x for x in f), f


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  ok   {t.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"  FAIL {t.__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
