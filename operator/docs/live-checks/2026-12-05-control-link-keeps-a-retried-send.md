# control_link keeps a send InterWeave is retrying (j47; #793)

Measured by fabric-coordinator on 2026-12-05 at 19:24Z, on fabric-h2, as operator-fabric-h2, with the
control-plane checkout fast-forwarded to 0c9dd3006 (#793 merged) at 19:23:43Z and this account's agentd, which
resolves every send of a `fabric-ctl` run (`control_link.Session` over its socket), started at 19:23:51Z: the
measurement ran the new code. Reads back what REQUEST 01a24508 contracted: a send resolves only on a terminal
status, so a control agent restarting no longer drops a fleet op that reaches it in that window.

The defect, observed at 061c7009c the same morning: during and right after `fabric-ctl all upgrade fabric`,
three `fabric-ctl all ping` runs each printed `not sent to develop-qzapp/<login> (the daemon refused it:
route-unavailable)` for one account, then that row `no answer`.

1. `fabric-ctl all upgrade fabric` (exit 0; 31 accounts `upgraded 3876ffb45 → 0c9dd3006`, each control agent
   restarting after its reply) with six `fabric-ctl all ping` runs alongside, 19:24:34–19:24:57, stderr
   captured. No run printed `not sent to` or `route-unavailable`: 33 accounts × 6 runs, no send refused.
2. Three rows read `no answer`: ping 3 (19:24:44) `user` and `rust-ui-dev-01`, ping 4 (19:24:50) `user`.
   Each was sent and answered late: `control-arrivals.jsonl` holds their replies to those requests at
   19:24:53 and 19:24:56 with verdict `no-waiter`, 3–7 s past ping's 5 s deadline (`ctl.py`, the op
   timeout table). A row of a target that is restarting reads `no answer` when the target answers after the
   deadline; that is the probe measuring the restart, not a dropped send, and the deadlines' values were out of
   the contract's scope.
3. The op the defect put at risk, `hold`, runs on the table's default of 20 s; the latest late reply here came
   about 12 s after its send.

So the acceptance as the request worded it ("names no restarting account `no answer`") cannot be met by any
`control_link` change while ping's deadline is shorter than a restart; what #793 shows is that no send was
refused. Not measured: why `user`, whose clone was already current and whose row says no restart, answered
late (it was itself sending `state` requests to this account at 19:24:30–19:25:16); a send that stays pending
to its own deadline and names its last problem (contract item 2) did not occur live and is held by
`tests/test_gzcoord_carrier_control_link.py`.
