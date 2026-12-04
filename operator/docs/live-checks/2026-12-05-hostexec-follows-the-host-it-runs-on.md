# hostexec follows the host it runs on (j24, j25, j30; #780)

Measured by fabric-coordinator on 2026-12-04 at about 23:30Z (2026-12-05 at the host's +04 offset), on fabric-h2, as
operator-fabric-h2, with the
control-plane checkout fast-forwarded to 050a68728 (#780 merged). Reads back ADR-010 §2 as amended
2026-12-05 (on #786): the host the process runs on is local whatever its row says; another host with `ssh:
null` is refused.

1. `runtime/hostexec/hostexec fabric-h2 --as fabric-probe-h2 -- true`: exit 0. Before #780 the same call took
   the ssh backend for fabric-h2's own row and failed with `Permission denied (publickey)`, since the
   operator's authorized key is pinned to the coordinator's address (ADR-048). This closes j24's read-back.
2. `runtime/hostexec/hostexec develop-qzapp -- hostname`: exit 2, saying "host 'develop-qzapp' has no ssh
   route from 'fabric-h2': its registry row says ssh null, which is local on 'develop-qzapp' only". Before
   #780 the same call ran `hostname` on fabric-h2 and printed fabric-h2 (j25, the wrong diagnosis it cost on
   j8, 2026-12-04).
3. `fabric-ctl all upgrade fabric` from fabric-h2, run before this checkout was fast-forwarded: exit 3; 32
   accounts `upgraded efaa33d22 → 050a68728`, and operator-fabric-h2 `no answer`, its own upgrade still going to
   the ssh backend (`operator-fabric-h2@192.168.200.79: Permission denied (publickey).`) under the old code.
   Re-run after the fast-forward, `fabric-ctl operator-fabric-h2 upgrade fabric`: exit 0, the row
   `operator-fabric-h2     current    050a68728 (main)       running: next launch uses it` and the line
   `answered through hostexec, not InterWeave: operator-fabric-h2`: the own-account step now runs locally.
   This closes j30's re-run.

Not measured: a host with an ssh destination reached over the ssh backend after #780 (no second ssh-reached
host was asked here); the unit tests of #780 hold that path (`tests/test_hostexec_cli.py`,
`tests/test_hostexec_units.py`).
