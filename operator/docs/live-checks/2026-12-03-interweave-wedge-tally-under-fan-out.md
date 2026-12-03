# The InterWeave child is no longer ended as wedged under fan-out (j1243)

Measured by fabric-coordinator, 2026-12-03, on develop-qzapp, from the operator's own agentd journal
(`journalctl --user -u agent-fabric-agentd`, times below in UTC). Fix: agent-fabric #771 (python-dev-01, j287,
REQUEST 01a23ab2), merged 09:50Z as e65ca0d44.

## Before: the old code under fan-out

agentd pid 3894710 was still running the code from before #771. Between 09:54Z and 10:01Z it logged three episodes
of `interweave: the child exited 0; restarting`. Each was followed by `reply … not sent: the child ended` for the
fan-out's in-flight replies: 5 replies at 09:54Z, 1 at 10:00Z and 2 at 10:01Z, sent to develop-qzapp's architect, rust-ui,
p2p and fabric-h2's operator. The two later episodes are preceded by
`the child answered nothing for 3 sends: ended as wedged`: the tally counted sends that timed out while the child was
answering other accounts, the defect #771 fixes.

## After: the merged code

At 10:04Z the agentd logged `source changed; exiting for systemd to restart on the new code`. pid 2643251 has run
e65ca0d44 since 10:05:06Z. Every account reports `fabric e65ca0d44`; the managed snapshot is reported DRIFTED, which is
a separate matter.

Two `fabric-ctl all status` runs at about 10:20Z and 10:25Z each answered 33 of 33 accounts `ok` (31 develop-qzapp,
2 fabric-h2). Neither output contains `the child ended`. From 10:05:06Z to 10:26Z the journal has 206 answers
`via interweave`, 166 of them `status` or `state`, and 0 lines matching `child ended`, `wedged` or `child exited`.

## What this decides

j1243's acceptance is met: the fleet runs #771, and a live fan-out ends no InterWeave child. No distribution step was
needed, because every account was already on e65ca0d44 when this was read. What was not measured: a fan-out with an
account's child genuinely unresponsive. The suite's j287 cases cover that path, and this record does not.
