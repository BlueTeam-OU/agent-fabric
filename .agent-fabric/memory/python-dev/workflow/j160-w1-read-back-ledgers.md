---
role: "python-dev"
class: workflow
topic: "j160-w1-read-back-ledgers"
description: "j160: a read-back request asks for grep of my own gzcoord ledgers by mid; where the files are and what they showed"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d34d488e5051a03d
---

## j160: a read-back request asks for grep of my own gzcoord ledgers by mid; where the files are and what they showed

A "report your shown ledger lines" REQUEST (python-dev-03, 2026-11-17, #573 W1 real-carrier read-back) is answered by grepping the message id in gzcoord-shown.jsonl, gzcoord-arrivals.jsonl and gzcoord-acks.jsonl in `~/.local/state/agent-fabric/agents/<login>/`, pasting the lines verbatim in a REPLY (IN-REPLY-TO the request id), changing no file. Result for 01a1e879: the InterWeave copy arrived 07:47:35Z verdict ok; the relay copy arrived 08:39:20Z verdict "unauthenticated"; one shown line pair via relay (pending, then shown); ack ok. I reported the verdicts without interpreting them.

**Why:** `fabric-jobs switch` refuses to leave while a REPLY-EXPECTED request from another agent is unanswered, and it makes the queued job active in a new worktree: close it with `fabric-jobs done <id> --no-artifact "<what>"` once the reply is sent, then switch again (it also wants a memory change per job).
**How to apply:** do not wait the 15 minutes if the message was read long ago; the files are not in the repo, and the relay copy's verdict "unauthenticated" is a fact for the sender and the coordinator to judge.

*Observed 2026-11-17 (python-dev)*
