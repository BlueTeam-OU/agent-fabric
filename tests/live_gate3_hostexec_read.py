#!/usr/bin/env python3
"""NOT part of the suite (the name is not test_*): one read of fabric-ctl's carrier verb sent THROUGH hostexec to bin/fabric-op,
whatever control_carrier says. fabric-ctl itself sends a read that way only for an account the carrier did not reach (ADR-064
rule 14); gate 3's live check (tests/live_gate3.py) needs the path forced, so this builds the same signed request fabric-ctl
builds (ctl._each_by_hostexec) and prints what came back: the operator's signing key signs it, so run it as the operator.

    live_gate3_hostexec_read.py <login> [<op>]      op defaults to the carrier read (control_link.CARRIER_NAME)

Prints `backend`, the exit status of fabric-op and the answer's JSON on stdout; exit 0 when the account answered the op.
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric", "gzcoord"))

from control import breakglass, ctl  # noqa: E402
from gzcoord.carrier import control_link  # noqa: E402


def main(argv: list[str]) -> int:
    if not 1 <= len(argv) <= 2:
        print(__doc__, file=sys.stderr)
        return 2
    login = argv[0]
    op = argv[1] if len(argv) == 2 else control_link.CARRIER_NAME
    args = ctl.parse_args(["--json", login, op])
    picked = ctl.targets_of(args["targets"], ctl.placements())
    if "refused" in picked:
        print(f"refused: {picked['refused']}", file=sys.stderr)
        return 2
    who = ctl.gz_whoami()
    me = {"address": f"{who['host']}/{who['agent']}"}
    agentd = ctl._agentd()
    errs: list[str] = []
    # _each_by_hostexec keeps only the reply and discards fabric-op's exit status, which this check is for: take it from each outcome.
    exits: list[int | None] = []
    via = breakglass.via_hostexec

    def noting(*a, **kw):
        o = via(*a, **kw)
        exits.append(o.exit)
        return o

    breakglass.via_hostexec = noting
    replies, rc = ctl._each_by_hostexec(args, picked["expected"], me=me, cfg=agentd.control_config(), new_id=agentd.new_id, registry=None,
                                        err=errs.append)
    for line in errs:
        print(line, file=sys.stderr)
    if replies is None:   # no signing key: nothing was sent, so no backend answered
        return rc
    print(f"backend: hostexec -> bin/fabric-op ({picked['expected'][0]['host']}), op {op}, login {login}, fabric-op exit {exits[0] if exits else 'none'}")
    for r in replies or []:
        print(json.dumps(r, indent=1, sort_keys=True))
    return rc or (0 if replies else 3)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
