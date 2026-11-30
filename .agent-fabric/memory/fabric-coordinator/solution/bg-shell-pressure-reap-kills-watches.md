---
role: "fabric-coordinator"
class: solution
topic: "bg-shell-pressure-reap-kills-watches"
description: "Fleet inbox watches gone with no end event in gzcoord-watch.jsonl: Claude Code 2.1.322 reaps background shells under memory pressure, then tells the model to wait to be asked"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 1edd2ea3ca07040c
---

## Fleet inbox watches gone with no end event in gzcoord-watch.jsonl: Claude Code 2.1.322 reaps background shells under memory pressure, then tells the model to wait to be asked

2026-11-23 ~07:48Z: 17 of 30 develop-qzapp sessions lost their `gzcoord-inbox --until-delivery`
watch at once. Their pane read "Background command "gzcoord inbox wait" was stopped because the
system is running low on memory" (swap 8/8 GB full, PSI full avg10 ~1). The harness text says not
to restart until the user asks, and it beat the session-start / watch-on-stop "re-arm" nudge.
python-dev-01 said so outright: "A hook told me to re-arm it, but the harness says to wait". Some
10 sessions re-armed and 17 stayed deaf (python-dev-03 had simply not re-armed after a 07:09 delivery; rust-ui-dev-02 has no watch lines at all). The reap kills the process, so the watch log
(`gzcoord-watch.jsonl`) has a `start` and **no `end`** line. That is how this case differs from an
exit 5 ([[fleet-upgrade-kills-watches]]).

Opt-out, verified in the 2.1.322 bundle: `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1` in the
session's environment. Since e4f1c6127 (#693, merged 2026-11-23T20:21Z) launch.py exports it on every path. 2026-11-27 (j1052): read live in my session's /proc environ; all 30 sessions started after the merge; every account on 2be440957.

Reap conditions in the 2.1.322 bundle (all must hold): a critical memoryPressure event; 30 min with no terminal input; no turn or delegated agent running; MemAvailable under 10 % of MemTotal and under 4 GiB; not within 30 min of an earlier reap. Record: operator/docs/live-checks/2026-11-27-bg-shell-pressure-reap-switch-and-deaf-alarm.md (on #720). Outside restart decided 2026-11-27 (j1061): ADR-029 rule 20 / ADR-022 rule 13 on branch develop-qzapp/user/feat/j1061-owner-2026-11-23-both-after (8ad800688); code contracted to python-dev-03 j192 (REQUEST 01a21df3): an idle gate from the session's own transcript (a pending tool_use is not idle), ledger before restart, once per episode, at most 2 per 24 h. Why the gate: 11-27 16:58Z the alarm reported rust-ui-dev-02 deaf while it was held at the dispatch guard's code-high prompt, so deaf is not idle.

Detection: `fabric-ctl all interweave-evidence --since … --until … --out <dir>` → each
`<login>/watch.jsonl` last line, against `ps -eo user,args | grep "[g]zcoord-inbox --until"`;
then a pane read (`agent-fabric-fleetdeck pane read <id> --source recent`) to confirm the cause.
Reading another login's home directly is refused by auto mode, so use the signed read.
Related: [[deaf-after-relay-drill]], [[stuck-agent-read-its-pane]].

*References: deaf-after-relay-drill, fleet-upgrade-kills-watches, stuck-agent-read-its-pane*

*Anchors: `runtime/claude-code/hooks/session-start.py::WATCH_MISSING`, `runtime/claude-code/hooks/watch-on-stop.py`*

*Observed 2026-11-23 (fabric-coordinator)*
