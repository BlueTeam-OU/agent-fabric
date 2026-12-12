#!/usr/bin/env python3
"""policies/hygiene.json: an outside (public) IPv4 or global IPv6 address, as a connection log prints a peer, an egress
or a forward, never reaches a slice, skill or prompt section; the drain writes 'an outside address' in its place, as it
writes 'a private-network address' for a private one. Four were redacted by hand in an InterWeave drain on the owner's
word, and no pattern caught them (j191). Every special-use range, the documentation ranges, the well-known public
resolvers and a version that says so stay. The addresses below are illustrations, not any fleet host's.
Plain script: prints ok/FAIL, exit 1 on any failure.
Kills: dropping either pattern; a lookahead that lets a private, loopback, link-local, shared, multicast or
documentation address through to the outside label (a private address then draws two findings); a lookbehind that
reads a longer dotted number, a section number or a 'v' version; an IPv6 shape that reads a time of day or a MAC; a
substitution that eats the port or the sentence around the address."""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from instance_fixtures import OPERATOR, OperatorAbsent, live_json  # noqa: E402 — tests/, the script's own directory
import roots  # noqa: E402 — instance_fixtures puts tools/fabric on sys.path

LEAKS = [
    "peer connected from 5.6.7.8:47132 at 00:16", "dial /ip4/93.184.216.34/tcp/4001/p2p/x", "egress is 81.2.69.x here",
    "(public forward 46.4.12.200, any source)", "11.0.0.0/24 as the public side", "223.255.255.1 is the last of it",
    "dial [2a01:4f8:c0c:1234::1]:47100", "from 2a01:04f8:0c0c:1234:0000:0000:0000:0001 ok", "/ip6/2606:4700::6810:84e5/tcp/4001",
    "egress 3fff:1::",
    # A range's second end, and seven groups before a trailing :: (#863 r1 F2).
    "range 5.6.7.8-5.6.7.20 here", "2a01:4f8:1:2:3:4:5:: ok",
    # The hyphen lookbehind's two- and three-digit branches, and a one-digit one after a non-address (#863 round 3 F7).
    "range 93.184.216.34-93.184.216.40", "x 93.184.216.134-5.6.7.8", "1.2.3-5.6.7.8",
]
FINE = [
    # Versions and other dotted numbers.
    "version 1.10.0.1 and Version 2.0.6.1 and release 4.1.2.3", "v1.2.3.4 and go1.2.3.4 and jdk-17.0.11.9 and JDK-17.0.11.9",
    "openjdk17-17.0.11.9 and node20-20.11.1.0 and gcc-13-13.2.0.1 and x86_64-5.6.7.8 and jdk_17-17.0.11.9",
    "Release 3.10.100.256", "1.2.3.4.5 and 1.2.3", "fix the §195.1.2.3 site",
    # Every range the private patterns or the special-use registry hold.
    "10.1.2.3 and 192.168.1.1 and 172.16.0.1", "127.0.0.1 and 0.0.0.0 and 169.254.1.1 and 100.64.0.1 and 100.127.255.254",
    "224.0.0.251 and 239.255.255.250 and 255.255.255.0 and 240.0.0.1", "192.0.0.8 and 198.18.0.1 and 198.19.1.1",
    # Documentation ranges and the well-known public resolvers.
    "192.0.2.10 and 198.51.100.7 and 203.0.113.9", "8.8.8.8, 8.8.4.4, 1.1.1.1, 1.0.0.1 and 9.9.9.9",
    # IPv6 outside 2000::/3, the documentation prefix, and shapes that are no address.
    "::1 and fe80::1 and fd00::1 and ff02::fb and ::ffff:10.0.0.1", "2001:db8::1 and 2001:0db8:85a3::8a2e:370:7334",
    "at 12:30:45 and 2026-12-11T00:16:35Z", "aa:bb:cc:dd:ee:ff and 00:1a:2b:3c:4d:5e", "std::fs::read and a::b::c",
    "2026:12 and 3000:8080",
]
# The drain substitutes refer_as for the address alone: the port, the multiaddr and the sentence survive.
SUBSTITUTED = {
    "peer connected from 5.6.7.8:47132 at 00:16": "peer connected from an outside address:47132 at 00:16",
    "dial /ip4/93.184.216.34/tcp/4001": "dial /ip4/an outside address/tcp/4001",
    "Done. 2a01:4f8::1 answered.": "Done. An outside address answered.",
    "range 5.6.7.8-5.6.7.20 here": "range an outside address-an outside address here",
    "range 93.184.216.34-93.184.216.40": "range an outside address-an outside address",
    "x 93.184.216.134-5.6.7.8": "x an outside address-an outside address",
    "1.2.3-5.6.7.8": "1.2.3-an outside address",
}


def main() -> int:
    fails = 0

    def check(label: str, good: bool) -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        fails += not good

    from fabric.assembler.core import hygiene_substitute

    # Every case judges the operator's list: where the run has no operator by design, live_json has printed the
    # SKIP line naming it and the file has nothing else to run.
    try:
        entries = live_json(roots.policy("hygiene.json", root=OPERATOR))["patterns"]
    except OperatorAbsent:
        return 0
    compiled = [(re.compile(e["pattern"], re.I if e.get("flags") == "i" else 0), e["label"], e.get("refer_as")) for e in entries]
    outside = [t for t in compiled if t[1].startswith("an outside ")]
    check("two patterns, IPv4 and IPv6, each refer_as 'an outside address'",
          len(outside) == 2 and all(t[2] == "an outside address" for t in outside))
    for text in LEAKS:
        check(f"matched: {text!r}", any(t[0].search(text) for t in outside))
    for text in FINE:
        check(f"not matched: {text!r}", not any(t[0].search(text) for t in outside))
    for text, want in SUBSTITUTED.items():
        got, _ = hygiene_substitute(text, "test", outside)
        check(f"{text!r} reads {want!r}", got == want)
    # A private address is the private pattern's alone: the whole list finds it once, under its own label.
    for text in ("10.1.2.3", "192.168.9.9", "172.30.1.1"):
        hit = [t[1] for t in compiled if t[0].search(text)]
        check(f"{text} draws one finding, the private one", len(hit) == 1 and "private-network" in hit[0])
    print("test_hygiene_outside_address:", "OK" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
