---
role: "fabric-coordinator"
class: solution
topic: "control-child-store-scan-hot"
description: "fabric-ctl fan-outs fail with \"no answer from the child\"/\"did not drain its input\": check the control child's CPU and /proc io before blaming host load"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0fcdf7d36dcd1622
---

## fabric-ctl fan-outs fail with "no answer from the child"/"did not drain its input": check the control child's CPU and /proc io before blaming host load

On 2026-12-06 (j1296), fleet control on InterWeave failed: `fabric-ctl all deaf` got 7 of 33 answers, and deaf alarms fired for most accounts. This was not caused by host load or by the 434149ba1 upgrade. The coordinator's control child (`interweave-human … listen --json --input --consume --endpoint fabric-control`, 0.4.0+1b285844952b) sat at 72-79% CPU from its first seconds. Every other account's child was at about 1%. In /proc/<pid>/io, rchar was 11.9 GB after 83 s. strace showed almost every read was pread64 on profiles/gzcoord/human/human.sqlite (5.1 MB, encrypted, unreadable with sqlite3): about 28 full passes of the store a second. The child stops draining its stdin, agentd (control_link.py WRITE_WAIT_S 5 s) kills it as wedged, and the restarted child is hot again at once. agentd's per-hour wedges grew from 0 to 23 starting 12-05 23:00 CET, while the pin had been unchanged since 11-26, which fits a store that grows.

How to check: `ps -C interweave-human -o pid,pcpu,etimes --sort=-pcpu`, then the top pid's /proc io, then `strace -f -p <pid> -e trace=pread64` for 3 s. Find the slow peer before reading a fan-out's "0 s" entries: once one send has used up the shared deadline, the rest show 0 s. gzcoord-send's presence check rides the same child, so `--force` once ps shows the addressee's session.

Reported to the InterWeave human-client holder in OBSERVATION 01a24996-786f-7dc5-be8c-41309a59f5b2 (rust-ui-dev-02). Do not touch the store without that holder's word.

Update 12-06 05:35Z: the owning role found a separate defect. `listen --consume` drains the unread backlog without polling its stdin, and anything past about 250 rows is over 5 s. The coordinator's store, however, held only 2 unread rows and **1962 pending outbound sends**. All of them were to the retired fabric-probe-h2 peer (12D3KooWQ4dg…, roster row removed in #795), even though agentd sends with "pending": false. `status --json` shows it; `store health --json` refuses ("more rows than this accessor materializes"). Read these with agentd stopped (`systemctl --user stop agent-fabric-agentd`, then start it again): the store holds a lock. Lesson: retiring a peer leaves its pending sends in every sender's store.

Stop-gap applied 12-06 06:2xZ on the owning role's word: with agentd stopped, `interweave-human --profile gzcoord cancel <id> --json` for each pending id (taken from `messages <peer>/fabric-control --json`, ids starting with "p"). 1962 runs took 1415 s, all exit 0, and pending went to 0. The child dropped to 2% CPU and fabric-ctl all deaf answered 30/33, against 7. The cause, per the owning role: the first 25 rows were needs-attention (the peer no longer trusted), a mark held only in memory, so the retry pass re-read the whole pending table every tick and started from row 1 after each restart. agentd's "pending": false had never been read by `listen --input` (InterWeave j224 will honour it; agentd is to send wait_ms, j1299).

Update 12-06 08:2xZ: InterWeave#847 merged as e89fdb767. After the next pin, `listen --input` refuses (does not send) any line whose "wait_ms" is not an int in 0..86400000, or whose "pending" is not a boolean. agentd's wait_ms change is therefore routed to python-dev-01 (REQUEST 01a24a72, j1299), with a clamp. The pin move is j1301 and needs a release that carries #847 and #845.

Update 12-06 13:50Z (j1301): #845 merged as 1b6b34bd0 (08:57Z). Neither #847 nor #845 is in a release: the latest is still v0.4.0 (11-18), so the pin cannot move yet. I asked architect-cto who cuts the next release and whether the needs-attention mark now survives a restart (QUESTION 01a24b64-f5fe-708b-8958-801a801be4b6). j1301 is blocked until that answer or a new tag.
Answer 12-06 (architect-cto-01, REPLY 01a24b65-d57c-7332-b27d-362cd2d2705f): the only planned release is v0.5.0. The owner closes Stage 22, then p2p-network-dev makes the version commit, then the owner signs the tag by hand (ADR-0066). v0.5.0 is not a drop-in: a v0.4.0 node and a v0.5.0 node exchange no direct message, the human store migrates 13 to 16 with no way back, and `transportctl endpoint adopt` must run once. So the fleet moves together. No v0.4.1 is planned. A patch release is an owner decision, asked by REQUEST to architect-cto with its fleet cost. #845 does NOT persist the needs-attention mark (still memory-only, not planned). Putting it on the plan needs a measurement of what a restart costs after #845.

*Anchors: `tools/fabric/gzcoord/carrier/control_link.py::WRITE_WAIT_S`, `interweave:apps/human-cli/src/verbs.rs::struct Drain`*

*Observed 2026-12-06 (fabric-coordinator)*
