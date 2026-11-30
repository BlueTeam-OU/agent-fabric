---
role: "devex-tooling"
class: domain
topic: "grep-q-pipefail-silent-pass"
description: "producer | grep -q under pipefail reads a match as a miss; the slice did not stop it recurring (tools/host/android, 2026-11-26), so InterWeave now enforces it with check_no_grep_q_pipe.sh; gzapp and agent-fabric have no such check"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 24fb427fe468ce57
  - 7eba9bbb347d205d
  - ad20527e8ea89349
---

## producer | grep -q under pipefail reads a match as a miss; the slice did not stop it recurring (tools/host/android, 2026-11-26), so InterWeave now enforces it with check_no_grep_q_pipe.sh; gzapp and agent-fabric have no such check

`producer | grep -q PAT` under `set -o pipefail`: grep exits at its first match, the producer
dies of SIGPIPE (141), and the pipeline reports 141, so a match reads as a miss. It is
size- and load-dependent. Measured 2026-11-26: 50 misses in 50 runs on 300 KB with the match on
line one. A two-line stub can also lose the race on a loaded host: InterWeave's
test_rust-android.sh failed once in a full `cargo xtask ci`, but passed 40 of 40 runs alone.

The slice learned this on 2026-10-04 (check_rustc_pin.sh). Seven weeks later it was back in my
own tools/host/android/rust-android.sh: five `grep -q` pipelines under `set -uo pipefail`, plus
one in test_android-toolchain.sh. A slice did not prevent it, so the rule is now executable.
Since 5cba78a2c (InterWeave #780), tree checks and `cargo xtask checks` run
tools/checks/check_no_grep_q_pipe.sh. It fails any tracked .sh/.bash file that sets pipefail and
ends a pipeline in a quiet grep, and names path:line. It does not scan spikes/ or
third_party/, and its --help lists the spellings it can miss.

Fix shapes: `out="$(cmd)"; grep -q PAT <<<"$out"`. Where pipefail was also catching the
command's own failure, keep that too: `out="$(cmd)"; rc=$?; [ "$rc" -eq 0 ] && grep -q PAT
<<<"$out"`. A self-test proves the fix with a loud stub that writes past the pipe buffer after
the match. It fails the old shape on every run, not by chance.

**How to apply:** InterWeave now refuses the pattern. gzapp and agent-fabric have no such check
(nothing in either tree's origin/main is named for it, 2026-11-27). In their shell, review every
`| grep -q` by hand. Porting the check there is the promotion still open, and a candidate job
for the next shell guard I touch in gzapp.

*Observed 2026-11-27 (devex-tooling)*
