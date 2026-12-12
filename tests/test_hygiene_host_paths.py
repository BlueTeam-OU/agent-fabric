#!/usr/bin/env python3
"""policies/hygiene.json: a recorded host artifact path, under /var/tmp/, one account's ~/scratch/ or a session's
~/agent-fabric-tmp/ scratchpad (#813 F3), never reaches a
slice, skill or prompt section, while a path with a placeholder in it (a convention, /var/tmp/agent-fabric-<login>,
~/scratch/<job>/) and /var/tmp named alone do. The InterWeave drain of 2026-10-18 carried nine such paths, most of them
already gone in a wipe of the volume (review of InterWeave #302). Plain script: prints ok/FAIL, exit 1 on any failure.
Kills: dropping any of the three patterns; a pattern without the placeholder lookahead; one that matches /var/tmp alone;
one that ends a path at the comma of a brace expansion."""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
from instance_fixtures import OPERATOR, OperatorAbsent, live_json  # noqa: E402 — tests/, the script's own directory
import roots  # noqa: E402 — instance_fixtures puts tools/fabric on sys.path

LEAKS = [
    "The APK is at `/var/tmp/j94-292/j94-292-0057924e.apk`, sha256 91819bbe.",
    "evidence in /var/tmp/j88-swipe-review (README.txt)", "keep /var/tmp/agent-fabric-python-dev-02/cienv.sh", "/var/tmp/agent-fabric-user/.cache/x", "/var/tmp/agent-fabric-user/../x",
    "a backup at /var/tmp/w.bak, then", "heads under /var/tmp/review-*",
    "rebuilt into ~/scratch/j97 for later", "(~/scratch/look-compare/both.png, and", "~/scratch/j97/*.orig",
    "a patch at ~/agent-fabric-tmp/f1f3.patch and", "review: ~/agent-fabric-tmp/claude-1030/-home-x/63b6/scratchpad/r.md.",
    "in /home/legal-expert-ge/agent-fabric-tmp/claude-1030/x.md",
    # The /home/runner exemption is for CI paths; a session scratchpad under it is still one session's (j77).
    "in /home/runner/agent-fabric-tmp/claude-1001/x.md",
]
FINE = [
    "Not /var/tmp, where that decision put it.", "the old /var/tmp/agent-fabric-<login> filled it",
    "keep artifacts in ~/scratch/<job>/ so they survive",
    # A login's TMPDIR root named whole is the account, not an artifact; a file under it is one (herdr, 2026-10-19).
    "sweeping /var/tmp/agent-fabric-rust-ui-dev-02 test leftovers", "TMPDIR is /var/tmp/agent-fabric-user.", "/var/tmp/agent-fabric-user/ is the TMPDIR",
    "TMPDIR is /var/tmp/agent-fabric-user/.", "it was /var/tmp/agent-fabric-user...", "/var/tmp alone, and /var/tmpfs/x", "~/scratchpad/x and ~/scratch",
    # The scratchpad root named alone, or with a placeholder, is the convention, not an artifact.
    "the scratchpad lives under ~/agent-fabric-tmp/claude-<uid>/", "~/agent-fabric-tmp/ is wiped", "TMPDIR is ~/agent-fabric-tmp.",
    "/var/tmp/agent-fabric-tmp-old is a TMPDIR",
    # A mktemp template names how a scratch dir is made, not an artifact in one.
    "`mktemp -d ~/agent-fabric-tmp/afs.XXXX` (pruned weekly", "(`mktemp -d ~/agent-fabric-tmp/j184.XXXX`):",
]
# The path ends before a sentence's period or colon: what the slice says stays one sentence (review of #310, round 3).
REFER_AS = {"/var/tmp/x.apk was": "a host scratch path was", "~/scratch/j97 was": "a scratch path was",
            "in /var/tmp/j9/out. Next": "in a host scratch path. Next", "at ~/scratch/x: then": "at a scratch path: then",
            "(/var/tmp/review-*)": "(a host scratch path)", "at /var/tmp/j9/out: then": "at a host scratch path: then",
            "at ~/agent-fabric-tmp/f1f3.patch and": "at a session scratch path and",
            "in ~/agent-fabric-tmp/c/r.md. Next": "in a session scratch path. Next",
            # A brace expansion is one path, its comma included: stopping at the comma left ',a40}/run.log' behind
            # (InterWeave #735 F12, j79).
            "~/scratch/j229/{pixel,a40}/run.log was": "a scratch path was",
            "in /var/tmp/j9/{a,b}.log, then": "in a host scratch path, then",
            "at ~/agent-fabric-tmp/c/{a,b}. Next": "at a session scratch path. Next",
            "both ~/scratch/x/{a,b}: then": "both a scratch path: then"}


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
    host = [(re.compile(e["pattern"]), e["label"], e.get("refer_as")) for e in entries
            if e["label"].startswith(("host scratch path", "one account's scratch path", "a session scratch path"))]
    check("three patterns, each with a label and a refer_as", len(host) == 3 and all(t[1] and t[2] for t in host))
    for text in LEAKS:
        check(f"matched: {text!r}", any(t[0].search(text) for t in host))
    for text in FINE:
        check(f"not matched: {text!r}", not any(t[0].search(text) for t in host))
    for text, want in REFER_AS.items():
        got = text
        for pat, _label, refer in host:
            got = pat.sub(refer, got)
        check(f"{text!r} reads {want!r}", got == want)
    print("test_hygiene_host_paths:", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
