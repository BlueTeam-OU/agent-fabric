---
role: "fabric-coordinator"
class: workflow
topic: "deck-build-distribution-is-owners-command"
description: "how a merged herdr fleet-deck change reaches the operator deck: ff the shared checkout and run its fleet-deck/install, the owner's command from a terminal"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric-fleetdeck"
    working_copy: herdr
  - agent: user
    host: "develop-qzapp"
    project: herdr
    working_copy: herdr
derived_from:
  - 116bc21375d69b87
  - 6facc597ac38f5cc
---

## how a merged herdr fleet-deck change reaches the operator deck: ff the shared checkout and run its fleet-deck/install, the owner's command from a terminal

The operator deck's `~/.local/bin/fleet-deck` links into the shared checkout `~/projects/herdr` (master), not a job worktree, so a merged deck change reaches it by fast-forwarding that checkout and running `~/projects/herdr/fleet-deck/install` there (builds `agent-fabric-fleetdeck`, installs by rename, live-handoff of the running server; never stops a pane).

From a job session the ff is refused by the job-copy guard (agent-fabric ADR-037 rule 3: a `git merge` outside the job's working copy), and the installer must run from an ordinary terminal, not a pane (`server.socket_access = "outside_panes"`). So the coordinator checks it (shared checkout clean, `merge-base --is-ancestor`, `install --dry-run` from the worktree, which also passes the Zig version check) and hands the owner one line: `! git -C ~/projects/herdr pull --ff-only && ~/projects/herdr/fleet-deck/install`. Done this way for j539 (herdr #60, 2026-11-01). See [[deck-live-readback-recipe]].

Correction 2026-12-05 (j1215, herdr #68): the owner ran that same line as `!` inside a coordinator session (a harness pane) and the live handoff completed (old server pid 67761 exited, new one 1431819 started with `--handoff-import`), so "not from a pane" did not hold for this deck. A build after an upstream merge can take ~22 min on 4 jobs and may auto-install a new rustup toolchain (1.96.1); it outlives the 120 s foreground call and moves to the background on its own. Read back with `ps -eo pid,lstart,args | grep '\.local/bin/agent-fabric-fleetdeck'` (the `/usr/local/bin` servers are the harness sessions, not the operator deck) and the tail of `~/.config/agent-fabric-fleetdeck/herdr-server.log`.

A change only to the Python controller (`fleet-deck/fabric_deck.py`, run by `fleet-deck/fabric-deck` from the shared checkout) needs no install: the owner's line is `! git -C ~/projects/herdr pull --ff-only && fleet-deck restart`, and the new controller's start time is read with `ps -eo pid,lstart,args | grep fleet-deck/fabric-deck`. Done this way for j1266 (herdr #66, 7c7160f3 -> a093be15, controller pid 2655035 started 2026-12-05T01:20:15Z). Check `git diff --stat <installed>..origin/master` first to see whether Rust changed.

*References: deck-live-readback-recipe*

*Anchors: `herdr:fleet-deck/install`, `herdr:fleet-deck/README.md`*

*Observed 2026-12-05 (fabric-coordinator)*
