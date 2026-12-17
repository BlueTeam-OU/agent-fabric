---
role: "python-dev"
class: solution
topic: "splice-one-key-and-guard-store-writes-by-remote-tip"
description: Edit one key of a settings file by splicing its text, guard a store write by the remote tip (never HEAD), normalise each network figure once, and end a review loop on a moving head at the P3s
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ec2c6adcd1ceabae
---

## Edit one key of a settings file by splicing its text, guard a store write by the remote tip (never HEAD), normalise each network figure once, and end a review loop on a moving head at the P3s

- A verb that changes one key of a JSON file *splices it into the file text* (raw_decode of the top-level members), never re-serialises: that is how "every other byte kept" holds. Empty objects keep the whitespace inside the braces; NaN, a duplicate key and depth (RecursionError) refuse the file by name.
- A store write guarded by `expect_head=` takes the *remote tip*, never HEAD: bringing a store up to its remote re-signs unpushed commits, so HEAD moves with nothing new. Read templates under the lock, let go of it for network probes, retake it to write with the same tip.
- Header and field values from a network reply go through one normaliser (finite, >= 0, scaled finite, time representable, OverflowError for "0x" + 300 digits); an all-null window is no window. A free-text error from the far side is never kept: cut at 200 chars it can leave the front of a token that a whole-token scrub misses.
- A JSON reader of a path: O_NONBLOCK + fstat S_ISREG *before* fdopen, and close the fd on every refusal path (fdopen of a directory does not take ownership: one leaked fd per call in a keeper).
- A mutation that removes O_NONBLOCK hangs the test (FIFO): a mutation runner needs a per-run timeout and a finally-restore, or it dies mid-run with the source mutated.

**Review loop on a moving head.** Every push makes the earlier engines' reviews stale, and Codex refuses to post if the PR head moves while it reads: commit locally, push only when both engines are idle, stop at P3s (named in a judgement comment) after the real P1/P2. A reviewer that returns "shorter token fragment" every round is judged once (a reply can only echo a token it holds), not chased by window size. A re-review that marks unchanged paths "not read" is partial coverage and does not count; a fresh primary review of the whole range at the final head does, and its coverage paths are only the range's changed files. `fabric-review next` derives a round-2 brief over the original base..head, not the last fix commit alone.

Related: [[bounded-subprocess-three-seams]] [[post-review-pins-the-head-it-sees]] [[reading-git-objects-under-a-hostile-git-dir]]

*References: bounded-subprocess-three-seams, post-review-pins-the-head-it-sees, reading-git-objects-under-a-hostile-git-dir*

*Anchors: `tools/fabric/control/account_observe.py::set_key`, `tools/fabric/secretstore/settings.py::remote_tip`, `tools/fabric/control/ops/util.py::read_json`*

*Observed 2026-12-13 (python-dev)*
