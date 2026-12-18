---
role: "fabric-coordinator"
class: workflow
topic: "request-job-may-be-done-before-launch"
description: "a fresh session launched for an AUTHORIZES/arm REQUEST may find it already authorized, merged and distributed — read the job's blocker, the PR state and the fleet head first"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d6bbe3eb5544e63a
  - e00f89d7e04981df
---

## a fresh session launched for an AUTHORIZES/arm REQUEST may find it already authorized, merged and distributed — read the job's blocker, the PR state and the fleet head first

j1248 (2026-12-03): launched fresh for python-dev-01's REQUEST to authorize
BlueTeam-OU/agent-fabric#775. The job's `blocked on` already said
"authorized (REPLY 01a23c06); distribute after merge"; #775 had merged
(a2bfa2f4) and every account's fabric column showed b61aaed24, which contains
it (`git merge-base --is-ancestor`). The only work left was closing the job.

Check in this order before acting: `fabric-jobs show <id>` (blocker line),
`fabric-pr gate <N>` (MERGED?), `fabric-ctl all status` fabric column vs the
merge commit. A later merge distributed by someone's upgrade counts as the
distribution.

Also grep the queue for a defect job the same PR fixes: j1200 was the
red-locally report that #775 fixed. A queued job cannot be `done`; use
`fabric-jobs drop <id> "<why, with the PR and a local pass>"`.
Related: [[queue-sweep-merged-pr-not-stale]].

Same for a scheduled-red job: j1252 (2026-12-03, stripped-nightly red in
test_session_start) was already contracted (REQUEST 01a23d8e to
python-dev-01) and fixed on open #777. `gh run list -w <workflow>` shows the
holder's PR run on the fix branch — check it before reading logs; then
`fabric-jobs block <id> --on pr:<owner/repo>#N`.

j1199 (2026-12-03): python-dev-02's arm REQUEST for #745 (carrier accept-thread
race) had been answered on 12-01 (my AUTHORIZES REPLY 01a2314f) and #745 merged
(6b202edc) the same minute, yet the job stayed active for two days. The queue
also held j1098, an older report of the same flake case on #706, which needed a
late REPLY (01a23df4) before `drop` would take it: drop refuses a job whose
REQUEST this login never answered. Grep the queue for the fixed test's name.

j701 (2026-12-05): a "supply needed" REPLY job from 11-09 (python-dev-01's j216:
identity.py patch for status.py) sat queued four weeks after the supply landed.
The message body is not in the state dir (arrivals/acks hold only ids); find the
work by `git log origin/main --grep=<their job id>` and by the message id in my
own commit bodies — 7603ee55b named "REPLY 01a1c00e" and was merged by its
requester in #525 the same day. A supply's `for/` branch merged by the requester
is the answer; close with `fabric-jobs done <id> <repo>#N commit:<sha>`.
When I deliver a supply, close the job that asked for it in the same turn.

j736 (2026-12-05): a self-job (teach `done <id> <artifact>` in the agent-jobs
skill) was launched fresh three weeks after I had done it myself: e99826bd5
(11-17) names "j736" in its body and merged in #637, but nothing closed the
job. Before writing, `git log origin/main --grep=<job id>` and `git log -S'<the
text the job asks for>'` on the named file; a commit that cites a job id
should close it in the same turn (deliver/done), or the queue re-launches it.

j812 (2026-12-06): a third self-job relaunched fresh after its work had landed:
cf5398d2d (11-21, body names "j812, j813") fixed the README/schema, ADR-053
was amended 11-26 (b3da718e4, 8a261a650), and the fleet head 4d47d01e0
contains both #577 and #578, so the "distribute" leg was met by later
upgrades. `git log origin/main -3 -- <the named files>` found it in one call.
Pattern now seen three times (j736, j701, j812): a commit citing a job id
leaves the job open. When a commit body names "jNNN", run
`fabric-jobs done jNNN <sha>` in the same turn — for every job id it names.

j882 (2026-12-06): fourth case, and `--grep=<my job id>` would have missed it.
The job was to commit python-dev-01's never-list patch
(`~/.local/state/agent-fabric/agents/user/patches/j242-…diff`); `git apply
--check` failed, which looked like drift but meant "already applied".
eb318b22d (11-14, on main) carried it, its body naming the *peer's* job and
message ("j242, REPLY 01a1da2c"), not j882. So grep for every id in the job
title — the peer's jNNN and the message id too — and `git log -S'<a + line
of the patch>'` before reading an apply failure as a rebase task.

Also before *sending* an ask: j1190 (2026-12-07) asked rust-ui-dev-02 for a sweep read-back it had already
sent on 12-05 (01a248b0, its job j212 — named in the live-check's "Not measured" line). A peer job gone from
its list has ended (done or dropped), so look for its reply: replay my arrivals since the blocker began (`gzcoord-inbox --replay <mid>` per
arrival to a scratch file, grep `FROM:`), then ask. Cost: a withdrawal and a dropped job on their side.

j1211 + j1212 (2026-12-07): launched fresh on j1211 whose `blocked on` still named the delegating REQUEST
(01a24b33); the session-start jobs line said "blocker cleared: job:python-dev-01/j296" for j1212. The
peer's work was already merged: `git log origin/main -S'process_time' -- <test file>` found f59acc558
(both test files), merged in #805. A "blocker cleared: job:<peer>/jN" line means look for the peer's PR
before writing anything. `done` refuses a blocked job: `fabric-jobs start <id>` then `done <id> <pr> <sha>`.

j1250 (2026-12-07): third job off the same delegating REQUEST 01a24b33 relaunched fresh with its `blocked on`
still naming it. The comment's under-count line was already on main: 4dd318c24 (python-dev-02, j211), #801.
`git log origin/main -S'<the phrase the job asks for>' -- <file>` answered it in one call; the job title's
path was stale (`control/` is `tools/fabric/control/`), so grep the symbol across the tree first. Every job
delegated by one REQUEST: close them all when the first is found landed (`fabric-jobs list | grep 01a24b33`).
j1222 closed the same turn on the same commit (it touched session.py too): `git show <sha> --stat` lists every file a delegated fix carried — match each against the queue.

j1268 (2026-12-07): fourth job off REQUEST 01a24b33, launched fresh with `blocked on: job:user/j715` (an unrelated
own job that had just ended). python-dev-03's j227 had landed it two hours earlier in #808 (03a451f8b); the PR
title on `git log --oneline -8 origin/main` named the fix outright. Read main's last merges against the job title
first: one call, before any memory_find or code read.

j1299 (2026-12-07): launched fresh with `blocked on: routed to python-dev-01 (REQUEST 01a24a72); … pin move
waits a release`. #802 (3efb654ad, python-dev-01 j295) had merged the code; the remaining "pin move" leg was
already its own job j1301 (clock-blocked on InterWeave v0.5.0). A blocker line that lists a downstream leg:
`fabric-jobs list | grep <the leg's key term>` before carrying it — if a job holds it, close this one on the PR.

j1309 (2026-12-07): launched fresh on a self-job whose `blocked on` read "remit fix a1f06d227 rides #807"; #807
had merged at 03:47Z, nine hours earlier, and `git merge-base --is-ancestor a1f06d227 origin/main` said yes. A
blocker line that names a commit or PR is answered by that check plus `gh pr view N --json state` — two
calls, then `done <id> <repo>#N`. The OBSERVATION's sender already had my ack (gzcoord-sent.jsonl, 16 s after
arrival), so no second message. When a fix rides another PR, block the job `--on pr:<repo>#N` instead of
prose, so `fabric-jobs sweep` closes it on merge and no session is spent on it.

j1204 (2026-12-07): launched on a `job:python-dev-04/j194` blocker that had cleared because j194 went
*delivered* — its PR #809 was still OPEN (being armed under their j197). A `job:<peer>/jN` blocker clears at
the peer's deliver, not at merge: once the peer names its PR, re-block `--on pr:<repo>#N`. The job's other
half (blueteam-fabric default branch a for/ branch) had resolved itself: `gh repo view <repo> --json
defaultBranchRef` said main — check each half of a two-part title separately before carrying either.

j893 (2026-12-07): a self-job titled with a review round ("#612 fix round, 1d6d87fa") relaunched fresh three
weeks after 6c7e34646 (11-17, merged in #637) had fixed it; the commit named the round, not "j893". The
fixing docstring quotes the round tag verbatim, so `grep -rn '<round tag from the title>' <named file>` plus
`git log -S'<that tag>'` found it in one call. Grep a job title's review-round/finding tag, not only its jNNN.

2026-12-09 (owner's "delegate jobs to python devs"):
- Batch-delegating six queued jobs, I skipped this check.
- j1330 had been fixed two days earlier by #815 (python-dev-03 j234), and the REQUEST cost that holder a turn to say so.
- Before a batch of REQUESTs, run `git log origin/main --oneline -S<symbol>` or `gh pr list --search <topic> --state merged` for each job.

*References: queue-sweep-merged-pr-not-stale*

*Anchors: `tools/fabric/jobs.py::drop`, `tests/test_drift.py::test_the_real_command_prints_both_lines_and_the_json_carries_them`*

*Observed 2026-12-03 (fabric-coordinator)*
