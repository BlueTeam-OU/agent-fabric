---
role: "python-dev"
class: solution
topic: "deaf-alarm-exit3-repost-j190"
description: "j190 #718 — gzcoord-send exit 3 may mean delivered; deaf_alarm keeps the composed file and reposts it; review traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d710a28efd9cefe7
---

## j190 #718 — gzcoord-send exit 3 may mean delivered; deaf_alarm keeps the composed file and reposts it; review traps

`gzcoord-send` exit 3 is overloaded: also "relay refused, carrier delivered (to one login)" and "outcome unknown"; the only signal is a localized stderr line. A caller that composes anew per attempt sends a second message with a new MESSAGE-ID. deaf_alarm.py (#718) now keeps the composed file under `<state>/deaf-alarm-pending/<h(account)>-<h(episode)>.txt`, reposts the same file after exit 3 (same id, reader drops the copy), removes it on exit 0, on a non-3 failure only if freshly composed, on recovery, and recomposes when its TO differs from --to.
**Why:** my first F1 fix (unlink on any non-3 exit) regressed to duplicates when a repost exited 4 after an exit 3; the re-review caught it as P2. A file that has seen exit 3 must never be dropped by a later failure.
**How to apply:** any retry of gzcoord-send from a file: keep the file, resend it, treat 3 as "maybe sent". Review mechanics: `fabric-review next` refuses when the base is not on main (name `card_base`) — brief the re-review with a range from the last posted head; `fabric-review save` each round; arm with `--defer "<head8>:F<n>" "<why>"` for carried P3s and `--basis "the owner's word, ..."` under 8 work commits. state_dir is `<AGENT_FABRIC_STATE_DIR>/agents/<login>`.

*Anchors: `tools/fabric/control/deaf_alarm.py::_post`*

*Observed 2026-11-27 (python-dev)*
