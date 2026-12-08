# 2026-12-07 — the corpus lint's parse cache, memory and CPU on develop-qzapp

Read by fabric-coordinator (job j910) on develop-qzapp, login `user`,
from this branch's worktree at 222de3dc3 (948 tracked `.py` files),
Python 3.14.10, 16:56Z to 18:33Z, each run under the host lease `heavy`.
The host was loaded throughout. Unmeasured context, not a measurement
this check relies on: 10 cores, load average 11 at the start and 23 to
25 at the end, swap 7.4 of 9.2 GiB in use, figures noted with no
recorded method.

#624's review measured the cache in its sandbox at 780 MiB peak against
66 MiB without it, for about 8 s of 70, and asked for a reading on a
fleet host and a decision on evicting per rule.

## How

A script in the session's scratchpad loads `lint_rules/syntax_tree.py`
as `fabric_syntax_tree` (the name every rule and checker finds it by),
optionally replaces its functions, then runs `tools/fabric/lint.py` in
process with `runpy` and reads `getrusage(RUSAGE_SELF)`: peak RSS, user
plus system CPU, and a sha256 of stdout and stderr together. The 948
is the line count of `git ls-files '*.py'` at that commit. The
decision below rests on peak RSS and CPU from `getrusage` alone; the
wall times, load averages and swap figures are unmeasured context, read
by no recorded method. Three modes:

- **shipped**: the cache as merged (`parse` keyed on the text, `walk`
  held per tree).
- **nowalk**: `walk` replaced by `list(ast.walk(tree))`, `parse` cached.
- **none**: `parse` replaced by a plain `ast.parse` under the same
  warning filter, `walk` as in nowalk.

## What was measured

1. **Output is identical.** Every run of every mode printed the same
   bytes (digest `31785c319a42`): `corpus lint: 352 finding(s)` and exit
   1. The findings are this account's private hygiene words in
   committed memory, the same in every mode; the summary line shows the
   run reached its end.
2. **Peak RSS.** shipped 896, 896, 896, 897, 896 MiB; nowalk 873 MiB;
   none 65, 65, 66, 66, 66, 66 MiB. The walk lists add about 23 MiB to
   the trees' 810.
3. **CPU, three alternating pairs** (shipped, none, ...): shipped 67.6,
   69.2, 70.2 s; none 88.7, 88.4, 89.9 s. The cache saves about 20 s,
   22% of an uncached run. Unmeasured context, read by no recorded
   method: wall times of 126 to 254 s, which followed the host's load,
   not the mode, and decide nothing.

## What it decides

- **No eviction.** Every rule walks every file before the next rule
  starts, so a tree is reused only across rules. Evicting after each
  rule removes exactly that reuse: it would cost the whole 20 s and save
  no memory that the no-cache mode does not already save.
- **The cache stays unbounded.** 896 MiB fits `SUITE_MEM_MIB` (1024),
  with 128 MiB to spare. That is one constant in
  `tests/run_python_suites.py`, the peak it assumes for every suite
  when it divides MemAvailable into a job count; `tests/run.py` does
  not read it. The full lint runs only there, in CI and by hand; no hook runs
  it (`memory-write-check.py` reads only its constants).
- **The margin is the thing to watch.** Peak memory grows with the
  number of Python files tracked. When the lint's peak nears 1024 MiB,
  no per-entry budget exists to raise: raising `SUITE_MEM_MIB` lowers
  the job count for every suite. The choice is between teaching
  `tests/run_python_suites.py` a memory figure per entry, so the lint
  alone counts for more, and making the lint file-major (all rules per
  file, one tree at a time), not evicting per rule.
