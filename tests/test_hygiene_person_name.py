#!/usr/bin/env python3
"""policies/hygiene.json: the CEO's name never reaches a slice, skill or prompt section in any case, and neither does a
handle or account name built from it (a GitHub login, a Claude account, a key's variable). Codex found the joined
lowercase handle in a drained slice on the j553 live check, past a pattern that matched only the capitalised name with
word boundaries (j610). Plain script: prints ok/FAIL, exit 1 on any failure. Kills: dropping the case flag; a \\b that
an underscore defeats; a tail with no separator left unmatched; the name pattern running first and leaving an account's tail behind; a pattern loose enough to
eat a longer word."""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
from instance_fixtures import OPERATOR, OperatorAbsent, live_json  # noqa: E402 — tests/, the script's own directory
import roots  # noqa: E402 — instance_fixtures puts tools/fabric on sys.path

ACCOUNT, PERSON = "the CEO's account", "the CEO"


def spellings(first: str, last: str) -> tuple[list[tuple[str, str]], list[str]]:
    """The cases, built from the person-name entry's own words: no literal of the name is in the engine's tests.
    Returns (text, want) pairs and the texts that must stay unmatched."""
    f, l = first.lower(), last.lower()
    fc, lc = f.capitalize(), l.capitalize()
    up = f"{f}_{l}".upper()
    substituted = [
        (f"export POSTERS='[\"{f}{l}\"]'", f"export POSTERS='[\"{ACCOUNT}\"]'"),
        (f"running on {f}-{l}-blueteam-ge a day", f"running on {ACCOUNT} a day"),
        (f"(claude-pzhuy-8alias-com or {f}-{l}).", f"(claude-pzhuy-8alias-com or {ACCOUNT})."),
        (f"key CLAUDE_APIKEY_{up}_BLUETEAM_GE here", f"key CLAUDE_APIKEY_{ACCOUNT} here"),
        (f"asked {fc} {lc} twice", f"asked {PERSON} twice"),
        (f"asked {f} twice", f"asked {PERSON} twice"),
        (f"signed by {lc}", f"signed by {PERSON}"),
        # A suffix with no separator is an ordinary login or account form (review F1, #488 round 1).
        (f"login {f}{l}01 here", f"login {ACCOUNT} here"),
        (f"gh:{fc}{lc}2 x", f"gh:{ACCOUNT} x"),
        (f"as {fc} {lc}01 wrote", f"as {PERSON} wrote"),
        (f"user {f}1 and {l}7", f"user {PERSON} and {PERSON}"),
    ]
    fine = [f"{fc}s and {lc}ia stay", f"s{f} and {f}b and x{l}", "a CEO-owned account"]
    return substituted, fine


def main() -> int:
    fails = 0

    def check(label: str, good: bool) -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        fails += not good

    # Every case judges the operator's list: where the run has no operator by design, live_json has printed the
    # SKIP line naming it and the file has nothing else to run.
    try:
        entries = live_json(roots.policy("hygiene.json", root=OPERATOR))["patterns"]
    except OperatorAbsent:
        return 0
    # In file order, as the assembler applies them: the account pattern must
    # run before the bare name, or the name eats the first word and leaves the tail.
    named = [(re.compile(e["pattern"], re.I if "i" in (e.get("flags") or "") else 0), e["refer_as"]) for e in entries
             if e["label"].startswith(("person's name", "an account or handle built from a person's name"))]
    # The words come from the list under test: the account entry's literal is "<first> <last>".
    words = next((e["literals"][0].split() for e in entries if e["label"].startswith("an account or handle")), [])
    check("the account entry's literal is two words", len(words) == 2)
    if len(words) != 2:
        print("test_hygiene_person_name:", f"{fails} FAILED")
        return 1
    substituted, fine = spellings(*words)
    check("two patterns, each with a refer_as", len(named) == 2 and all(r for _p, r in named))

    def substitute(text: str) -> str:
        for pattern, refer_as in named:
            text = pattern.sub(refer_as, text)
        return text

    # Cases are named by number: the text is built from the person's name, and a run's log must not carry it.
    for n, (text, want) in enumerate(substituted, 1):
        check(f"case {n} is replaced by {want!r}", substitute(text) == want)
    for n, text in enumerate(fine, 1):
        check(f"not matched: case {n}", not any(p.search(text) for p, _r in named))
    print("test_hygiene_person_name:", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
