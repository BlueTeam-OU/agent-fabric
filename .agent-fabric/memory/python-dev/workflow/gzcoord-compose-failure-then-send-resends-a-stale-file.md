---
role: "python-dev"
class: workflow
topic: "gzcoord-compose-failure-then-send-resends-a-stale-file"
description: "gzcoord-compose -o onto an existing file fails but exits 0 in a && chain; the next gzcoord-send posted the old message"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - c4bf48c3df5d4ba6
---

## gzcoord-compose -o onto an existing file fails but exits 0 in a && chain; the next gzcoord-send posted the old message

`gzcoord-compose ... -o msg.txt` printed "cannot write msg.txt: File exists" and still returned 0, so my chained python edit and `gzcoord-send` re-sent an
old REPLY (a #598 message, same id: deduplicated). Use a fresh file name per message (`rm -f` first) and read compose's last line for "written to".

**Why:** a re-sent id is one message (SPEC 7.2), so no harm here, but the intended body never left.
**How to apply:** compose to a new path, check "written to", then fill and send.

*Observed 2026-11-19 (python-dev)*
