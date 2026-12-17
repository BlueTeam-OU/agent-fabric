---
role: "python-dev"
class: workflow
topic: "reflection-pass-method-w43"
description: "How a fabric-reflect pass goes when most messages are job records; empty delta is fine, but fabric-jobs switch still wants a memory change"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5a94ae961f2549ac
  - dccf0f18f9232b0f
  - df0905709f224094
  - f1a669184f66fdcf
---

## How a fabric-reflect pass goes when most messages are job records; empty delta is fine, but fabric-jobs switch still wants a memory change

`fabric-reflect > file` once, read the file by headings, check `grep -il <topic>` over
my memory dir for each candidate; close with `fabric-reflect done --through <row>`
(the row is printed on the last line, even when nothing was written).

**Why:** the W43 pass (60 messages, 28 threads) held only job records and lessons
already saved (j56–j77), so the delta was empty by RUBRIC tests 2 and 6.
`fabric-jobs switch` nevertheless refuses a done job until the memory directory
has changed, so an empty pass still needs this one-file note.

**How to apply:** do not invent a lesson to satisfy switch; record the pass method
(or a real correction) in one file, update it next pass instead of adding another.

Second W43 pass (j81, 5 messages, through row 449): #370 threads were already in
[[post-review-large-review-j79]]; two broadcast INFOs from other projects' CI (runner
image, DST test) are not python-dev lessons here (test-owns-its-clock is in the brief).
Empty delta again.

W44 pass (j99, 156 messages, 54 threads, through row 605): every thread was a job
record (j83–j100, #378–#446) already saved in its own memory; the one new rule
(arm gate 4c, open findings of any review chain) is stated in
policies/pull-requests/SKILL.md, so RUBRIC test 2 rejects it. Empty delta; the
heading list plus `grep -il` per keyword over the memory dir took minutes.

W48 pass (j191, 200 messages, 73 threads, through row 1005): threads were job records
j138–j190 (#587–#720) and drills, each already in its own memory (j139–j190); the
cross-job candidates (shell expansion in a message body, arming a boundary change
needs AUTHORIZES, review-head traps) are in j86 / j112 / j122 and the PR skill.
Empty delta. Quickest route: a python split of the dump into → blocks, print
subject plus 400 chars of body, then compare to the memory file names.

**W50 pass (j231):** fabric-reflect --max 40 printed 40 of 191 waiting messages (rows to 1045), so a backlog takes several passes. Only candidate was a devex INFO (`producer | grep -q` under pipefail reads SIGPIPE 141 as a miss): one observation and a tree check now enforces it, so RUBRIC 3 and the promote verdict drop it. Delta empty; closed through 1045.

*References: post-review-large-review-j79*

*Observed 2026-12-07 (python-dev)*
