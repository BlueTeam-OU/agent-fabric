---
role: "flutter-dev"
class: workflow
topic: "sweep-keeps-every-flutter-worktree"
description: "fabric-branches --sweep never removes a Flutter worktree, since a pub get leaves ignored generated files in every app; read them and remove the worktree by hand"
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "flutter-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - be7186d9c732b92a
---

## fabric-branches --sweep never removes a Flutter worktree, since a pub get leaves ignored generated files in every app; read them and remove the worktree by hand

`fabric-branches --sweep` keeps a worktree at 0 commits off main if it holds any
ignored file. Only Python bytecode is exempt. Any Flutter worktree that has seen
a `flutter pub get`, test or build holds ignored files such as
`android/local.properties`, `android/app/src/main/java/` (plugin registrants),
`ios/Flutter/Generated.xcconfig`, `flutter_export_environment.sh`, a package's
`pubspec.lock`, `.dart_tool/` and `build/`. So the sweep keeps every one of them.
On 2026-11-23 that was 13 gzapp job worktrees (about 3.3G), every one already on
main.

**How to apply:** after a sweep, read each kept gzapp worktree's ignored list:
`git -C <wt> status --porcelain --ignored | grep '^!!'`
If every path is Flutter-generated, the HEAD is an ancestor of origin/main, the
porcelain status is clean and no process's cwd is in it (`ls -l /proc/*/cwd`,
one pass; a per-pid readlink loop times out), then
`git worktree remove --force` loses nothing. A `.env`, a capture or a hand-made
file keeps it. Then `git branch -D` each local branch that is an ancestor of
origin/main. Related: [[blocked-job-notes-outlive-the-session]].

*References: blocked-job-notes-outlive-the-session*

*Anchors: `tools/fabric/branches.py::Python bytecode`*

*Observed 2026-11-23 (flutter-dev)*
