#!/usr/bin/env python3
"""Two facts about the operator's own data, read as it is: the committed
operator keys parse as the daemons read them, and every language-culture
locale other than the default carries its reminder. Both are checked on
purpose against the operator tree's live files, so a stripped run
(tests/stripped_run.py) reports this file as red on purpose
(tests/test_tests_read_fixtures.py STRIPPED_RED); the readers' behaviour
is tested on fixtures in tests/test_hosts_registry.py and
tests/test_gzcoord_i18n.py.

Why each is not a lint finding: lint admits an operator_key by its shape
(an ed25519: prefix and 59 base64 characters), which a key publicKeyFrom
refuses can match, and treats a locale's reminder as optional."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
from instance_fixtures import OPERATOR, OperatorAbsent, live, live_json, skip_line  # noqa: E402 — tests/, the script's own directory
import roots  # noqa: E402 — instance_fixtures puts tools/fabric on sys.path


def key_differences(keys: dict[str, bytes], expected: dict[str, bytes]) -> list[str]:
    """One line per address whose key differs between the daemon's map and the registry text. A fingerprint, never the key: the
    two lists of addresses alone read identical when the same addresses carry different bytes."""
    def fp(k: bytes | None) -> str:
        return "absent" if k is None else "sha256:" + hashlib.sha256(k).hexdigest()[:12]
    return [f"{a}: daemon {fp(keys.get(a))}, registry {fp(expected.get(a))}"
            for a in sorted(set(keys) | set(expected)) if keys.get(a) != expected.get(a)]


def test_the_committed_key_parses_as_a_daemon_reads_it() -> None:
    """A key the schema admitted but publicKeyFrom refused would disable
    every action with a refusal that blames the signature, not the registry."""
    from control import agentd  # the daemons' own parser (sign.public_key_from)
    # environ={}: an exported AGENT_FABRIC_HOSTS_REGISTRY would outrank root= and name another file than the operator's.
    registry = live(roots.hosts_registry(root=OPERATOR, environ={}))
    keys = agentd.operator_keys(registry)
    reg = live_json(registry)
    # The expected value is read from the registry text, key bytes included: the daemon keeps a coordinator's key under a host
    # operator's address when that host's own key did not parse, and an address list alone would not tell the two keys apart.
    expected = {f"{h}/{e.get('operator', 'user')}": base64.b64decode(e["operator_key"].removeprefix("ed25519:"))
                for h, e in reg["hosts"].items() if e.get("operator_key")}
    # ADR-009 rule 10: the coordinator's key counts too, unless its address is already a host operator (that host's key is the one kept).
    coord = reg.get("coordinator")
    if isinstance(coord, dict) and coord.get("key") and coord.get("address") not in expected:
        expected[coord["address"]] = base64.b64decode(coord["key"].removeprefix("ed25519:"))
    assert expected, "no host carries an operator_key: this case would compare two empty maps and exercise no parser"
    assert keys == expected, "operator keys differ at: " + "; ".join(key_differences(keys, expected))


def test_a_key_mismatch_names_exactly_the_differing_address() -> None:
    """The positive control of the check above: a seeded difference on one address is named, the equal ones are not."""
    a, b = b"\x01" * 32, b"\x02" * 32
    same = {"h1/user": a, "h2/user": a, "h3/user": a}
    assert key_differences(same, dict(same)) == []
    got = key_differences(same, {**same, "h2/user": b})
    assert len(got) == 1 and got[0].startswith("h2/user: ") and "daemon" in got[0] and "registry" in got[0], got
    assert key_differences({"h1/user": a}, {"h1/user": a, "h9/user": b})[0].startswith("h9/user: daemon absent, registry sha256:")


def test_every_language_culture_locale_carries_its_reminder() -> None:
    base = live(os.path.join(roots.role_dir("language-culture", root=OPERATOR), "locale"))
    locales = sorted(d for d in os.listdir(base) if d != "en" and os.path.isdir(os.path.join(base, d)))
    assert locales, f"no locale besides the default in {base}: this case would check nothing"
    for s in locales:
        with open(os.path.join(base, s, "locale.json"), encoding="utf-8") as fh:
            r = json.load(fh).get("reminder")
        assert isinstance(r, str) and r.startswith(" - ") and any(ord(c) > 0x24F for c in r), (s, r)


def main() -> int:
    fails = passed = skipped = 0
    for name, fn in sorted((n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)):
        try:
            fn()
            passed += 1
            print(f"  ok   {name}")
        except OperatorAbsent as e:
            skipped += 1
            print(skip_line(name, e))
        except Exception as e:  # noqa: BLE001 — a failed check is reported, the next runs
            fails += 1
            print(f"  FAIL {name}: {type(e).__name__}: {e}")
    # The last line counts what was skipped: "all passed" over skipped cases reads as checked (#875 F3).
    print(f"\n{'FAILED' if fails else 'all passed' if not skipped else f'{passed} passed, {skipped} skipped'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
