#!/usr/bin/env python3
"""tools/fabric/hygiene-generic.json (the engine's generic hygiene patterns): a recorded host artifact path, under /var/tmp/, one account's ~/scratch/ or a session's
~/agent-fabric-tmp/ scratchpad (#813 F3, its $HOME form r2 F8) or one account's runtime dir, /run/user/<uid>/ or
$XDG_RUNTIME_DIR (#813 r2 F8, j111), never reaches a
slice, skill or prompt section, while a path with a placeholder in it (a convention, /var/tmp/agent-fabric-<login>,
~/scratch/<job>/) and /var/tmp named alone do. The InterWeave drain of 2026-10-18 carried nine such paths, most of them
already gone in a wipe of the volume (review of InterWeave #302). Plain script: prints ok/FAIL, exit 1 on any failure.
Kills: dropping any of the three patterns; a pattern without the placeholder lookahead; one that matches /var/tmp alone;
one that ends a path at the comma of a brace expansion; a runtime-dir pattern that takes a service's well-known
socket (keyring, gcr, the fabric's own) or a /.../ elision for an artifact."""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
import json  # noqa: E402
import layout  # noqa: E402 — the engine's own file, read where the loader reads it

LEAKS = [
    "The APK is at `/var/tmp/j94-292/j94-292-0057924e.apk`, sha256 91819bbe.",
    "evidence in /var/tmp/j88-swipe-review (README.txt)", "keep /var/tmp/agent-fabric-python-dev-02/cienv.sh", "/var/tmp/agent-fabric-user/.cache/x", "/var/tmp/agent-fabric-user/../x",
    "a backup at /var/tmp/w.bak, then", "heads under /var/tmp/review-*",
    "rebuilt into ~/scratch/j97 for later", "(~/scratch/look-compare/both.png, and", "~/scratch/j97/*.orig",
    "a patch at ~/agent-fabric-tmp/f1f3.patch and", "review: ~/agent-fabric-tmp/claude-1030/-home-x/63b6/scratchpad/r.md.",
    "in /home/legal-expert-ge/agent-fabric-tmp/claude-1030/x.md",
    # The /home/runner exemption is for CI paths; a session scratchpad under it is still one session's (j77).
    "in /home/runner/agent-fabric-tmp/claude-1001/x.md",
    "the result was `$HOME/agent-fabric-tmp/claude-1030/x/scratchpad/e.md` in", "in ${HOME}/agent-fabric-tmp/c/r.md",
    # A runtime dir is one account's tmpfs on one host, gone at reboot: an owner's script or a job's patch there is
    # an artifact (the 12-07 drain carried six such paths into fabric-coordinator slices and two into InterWeave's).
    "Owner script /run/user/1000/j419/install.sh (sudo", "`! /run/user/1000/store-remotes/fix.sh --apply`",
    "/run/user/1000/probecut/ is gone after reboot", "Scripts: $XDG_RUNTIME_DIR/j1244/*.sh.",
    "I set SPIKE_RAW_DIR=$XDG_RUNTIME_DIR/s38/raw. One", "a patch under `${XDG_RUNTIME_DIR}/j162/`, restore",
    "SSH_AUTH_SOCK=/run/user/1000/agent.sock", "keyring-old: /run/user/1000/keyringx/ssh",
    # Only an observed service is exempt, as for /home/runner (ADR-050 A 2026-12-12): an unobserved one is redacted until a
    # slice shows it should stay.
    "${XDG_RUNTIME_DIR}/gnupg/S.gpg-agent",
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
    # A /.../ elision names a shape, not a path anyone can open.
    "The result was `$HOME/agent-fabric-tmp/.../scratchpad$SCRATCH` in", "$HOMEDIR/agent-fabric-tmp/x is another variable",
    # The runtime dir named alone, or with a placeholder, is the convention (owner commands go there, ADR-008).
    "under $XDG_RUNTIME_DIR, mode 0700", "/run/user/1000/ is tmpfs", "`$XDG_RUNTIME_DIR/<task>/run`",
    "TMPDIR=$XDG_RUNTIME_DIR/<short>", "an owner script under /run/user/1000/<job>/.", "(`/run/user/<uid>/<job>/*.diff`)",
    "`mktemp -d $XDG_RUNTIME_DIR/j9.XXXX`", "$XDG_RUNTIME_DIR_OLD/x is another variable",
    # A service's well-known socket or directory there is a convention every host shares (fleetdeck slices).
    "SSH_AUTH_SOCK, /run/user/1000/keyring/ssh, is the dead", "`ln -sfn /run/user/1000/keyring/.ssh ~/.config`",
    "gcr-4's $XDG_RUNTIME_DIR/gcr/ssh is not", "sockets in $XDG_RUNTIME_DIR/interweave are removed",
    "at `$XDG_RUNTIME_DIR/fabric-deck/agent.sock`.", "`$XDG_RUNTIME_DIR/fabric-fleet/selection/x.json`",
    "/run/user/1000/agent-fabric/gateway/claude-subscription.token", "/run/user/1000/.../x",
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
            "both ~/scratch/x/{a,b}: then": "both a scratch path: then",
            "at $HOME/agent-fabric-tmp/c/r.md. Next": "at a session scratch path. Next",
            "Scripts: $XDG_RUNTIME_DIR/j1244/*.sh.": "Scripts: a runtime-dir path.",
            "`! /run/user/1000/store-remotes/fix.sh --apply`": "`! a runtime-dir path --apply`",
            "in /run/user/1000/j9/{a,b}.diff, then": "in a runtime-dir path, then",
            "/run/user/1000/probecut/ is gone": "a runtime-dir path is gone"}


def main() -> int:
    fails = 0

    def check(label: str, good: bool) -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        fails += not good

    # The engine's file, which ships with the code: judged with or without an operator (ADR-050 §5 rule 12).
    with open(layout.HYGIENE_GENERIC, encoding="utf-8") as fh:
        entries = json.load(fh)["patterns"]
    host = [(re.compile(e["pattern"]), e["label"], e.get("refer_as")) for e in entries
            if e["label"].startswith(("host scratch path", "one account's scratch path", "a session scratch path",
                                     "a runtime-dir path"))]
    check("four patterns, each with a label and a refer_as", len(host) == 4 and all(t[1] and t[2] for t in host))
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
