# 2026-12-04 — W14 read-back on fabric-h2: fabric-probe-h2's run output (raw)

This is raw output, not a live-check record. python-dev-03 writes W14's
record from it (j147, j148, j158; REQUEST 01a23d96, operator-fabric-h2's
j14). operator-fabric-h2 made it on fabric-h2 as root with
`runuser -u fabric-probe-h2`, in /var/tmp/w14-fabric-probe-h2/output.txt.
Two earlier tries are kept beside that file. Both failed only at 5a:
gzcoord-send could not write the minted MESSAGE-ID into a directory
the probe did not own.

What differs from what the request asked:
- Item 2 does not reuse #741's run. That record quotes only the 7d/7e
  lines, and a full new_agent re-run from this login would make a
  different parent enrol the probe's store. So the commands
  `tools/fabric/provisioning/carrier_step.py` runs for 7c/7d/7e are run
  here as the probe, one by one. They show the release current, the
  roster row valid (render-config exit 0) and both units active.
- Item 3 has no "!" line. W15 (50a144b3c) deleted the journal import
  and its bootstrap step, and the grep shows nothing left of it.
- Item 5 ran as the probe from operator-fabric-h2's shell, because the
  probe runs no Claude session. 5a is QUESTION 01a23f1d to
  develop-qzapp/user, with its receipt returned. 5b is that login's
  REPLY 01a23f20, drained from the probe's inbox. The drain also shows
  six older messages that nothing had read.
- fabric-status as the probe still shows the 2026-11-30 fleet hold.
  `fabric-ctl all unhold` did not reach the probe on 2026-12-01.
- The clock in the file is fabric-h2's UTC. Sections 1-5a ran at
  03:33Z, 5b at 03:37Z.

````text
# W14 read-back output, fabric-h2, made 2026-12-04T03:33:21Z by operator-fabric-h2 as root with runuser -u fabric-probe-h2
# agent-fabric: probe's clone b61aaed24, operator's b61aaed24

### 1. control: the relay address projects/agent-fabric/integration/gzcoord/config.json names (http://127.0.0.1:8765), as fabric-probe-h2 then as operator-fabric-h2
# 2026-12-04T03:33:21Z
$ as_probe curl -s -o /dev/null -w %{http_code}\n -m 5 http://127.0.0.1:8765/
000
[exit 7]
$ runuser -u operator-fabric-h2 -- curl -s -o /dev/null -w %{http_code}\n -m 5 http://127.0.0.1:8765/
000
[exit 7]

### 2. new_agent steps 7c/7d/7e for fabric-probe-h2: the commands tools/fabric/provisioning/carrier_step.py runs, run here as fabric-probe-h2
# 2026-12-04T03:33:21Z
$ as_probe python3 -I /home/fabric-probe-h2/projects/agent-fabric/tools/fabric/provisioning/account_carrier.py install
{"client": "already", "programs": {"human-desktop": "5b54e2cae0046040fcf43777156aa7ebd578917d369360116db8de8e3aa4e3d7", "interweave-human": "309cf16001274ebb4408f25424505346f15db3d216731fa80cd86d232e6eca4b", "transport-daemon": "42a38f77a68ec129d4d49e6fa885430f4ed1e47de851d8985eaeb255883c5034", "transportctl": "a07d1dcf1d9c17e4bea078770850ad19001e86b49e7824e0ef2d34cd288fbff9"}, "sha256": "22108168ae5c29a7336015f83eb9b0164efc77993c63ab8c819704cd0f65a2e9", "status": "current", "version": "0.4.0"}
[exit 0]
$ as_probe /home/fabric-probe-h2/projects/agent-fabric/bin/gzcoord-carrier render-config
# Rendered from runtime/interweave/roster.json by agent-fabric; never hand-edited
schema_version: 2
profile: { name: gzcoord }
trust:
  policy: static-allowlist
  allowed_peers: ["12D3KooWFmMwKdw2SsDThQVG47TcRS8ETKCcALvoU68PHnME7ExA", "12D3KooWLHjHbABsmz2d2ZuyJQVsPDwyR9AY2X1pVArJpGhr2RFL", "12D3KooWM3d5cqcjBnFei9yzf9jqToTNbuqNp3M9n59r2L1bznJk", "12D3KooWG4KVkeRBTXNoB1jDJBzw2totcTU5VXw1uJDP9gZqyGme", "12D3KooWQg5XjAjNnmRzd5z1R8CW6SeTrbCSxRiYx2aj2RP44a9V", "12D3KooWN8anav4A58jHWtvbNG3kVnSyrFpBsjvh8wvWrPueo7Wy", "12D3KooWGCkeWWgXjFTuLDJTwkvXbCB2qihA2GAt28U1K9RhfAsQ", "12D3KooWKrPKCQcfatopt55Q4p7p92AvVbt5KVZc5TCEFwnkS5Hq", "12D3KooWPHpG1xQ9CwzW5wcjP9FfQicMEath4bvvLUxB2RyLrPse", "12D3KooWShnbNnP9g2QXbJZ8hW2uW8VyStScnb2u3p96kZtUZ6qF", "12D3KooWETetK58HZgtHQsNAvYeBfjwKBw9ZibBv4qxRv5kaUu5r", "12D3KooWNSt21zJrQgVUg2bpmnAKFTgLahyMqaBuQM3WKLhoRtnh", "12D3KooWEEJKiUxzuRZ9vrtpUPUuofogKERkY4BK9u6iRSZhJbTq", "12D3KooWKs8oatNg3D1xirxofKV78GP6G86i9d7PvqG4kHfSys7r", "12D3KooWGNawDvxMGLYqo1zkr57J9arf36F8AwTZZpJvAA2LCDRT", "12D3KooWDvfaeWewxtpTgQCAEXkMng2RDStTz6dUENLxKYUKjGF8", "12D3KooWQLehN7SQH4bdM5aeWDu7mwcsbodGcxjziYzohJKBqJ4t", "12D3KooWFt9jFnBpaq2LZmbKyuQxJFzZLnaf5WKPLMm4QM6aH3pj", "12D3KooWKs35afutDfueRsCixdRGt2DgqLZkaCu4Drp5PxvmAwV9", "12D3KooWBb2cMgXutJXfcY8KgBtHHEhKo4fmUK8sCj7BdgfRHAXB", "12D3KooWCfEnrpTTe5dsfCp2q2tMaLWuDTui8d7BWQXviG5GazLQ", "12D3KooWPaVtwRtrtGA54HKgvig5VsnbMJ5VaT2hATSR63iB7bjf", "12D3KooWEse5eky8Y2qioiDGHJ2fDxmfXZM8VDGXyq62xEQQhzWc", "12D3KooWKtavJDsdJ65uM6z9GZr8mHnBPEmLYEHYi3HKwfdqNKDa", "12D3KooWMtw9WqaYXNVcPXoVFFTxBRfjsK41ET8XbnDYu1BLhTMj", "12D3KooWSZJZ4LDA97rXiC9nXZXGCxJgJJYRGvp28VbCmfxY3MwT", "12D3KooWA9EMQ9sQcEis75XT7P5cQidPF63d2nGX8kwqgWRM6qrd", "12D3KooWRW8dfQtmEPhzBsp54uhTwVbatVrKW5bxtJd3WUfEQzbe", "12D3KooWD91qaCNLwRrgfohoHtNvYoBE3wMh6qWmummhqV8UaSBe", "12D3KooWAUuLoxzQCvGPyve6JTXXwUpsGErHZsPqvXunuRR6fUdN", "12D3KooWB8ayNTsjz8VimfdMrk4aHj2qhrAnMYakna6uxQqVALv7", "12D3KooWMn6M2PeGGo9FtNceZiPTiD8PcTeRGAGP2cqVWYeKh6Rf"]
endpoints:
  default_direct_endpoint: gzcoord
  entries:
    - { id: gzcoord, enabled: true, advertise: false, allowed_client_kinds: [automated-client] }
    - { id: fabric-control, enabled: true, advertise: false, allowed_client_kinds: [human-client] }
channels: { desired: [] }
discovery:
  providers:
    - type: static-bootstrap
      enabled: true
      priority: 5
      config:
        peers: ["/ip4/127.0.0.1/tcp/47133/p2p/12D3KooWMn6M2PeGGo9FtNceZiPTiD8PcTeRGAGP2cqVWYeKh6Rf"]
transport: { listen: { addresses: ["/ip4/0.0.0.0/tcp/47132"] } }
observability: { log_level: info }
[exit 0]
$ as_probe systemctl --user enable --now agent-fabric-agentd.service
[exit 0]
$ as_probe python3 -I /home/fabric-probe-h2/projects/agent-fabric/tools/fabric/provisioning/account_carrier.py start
{"already_running": true, "check": "passed", "status": "started", "units": {"interweave-client@gzcoord.service": "active", "interweave-daemon@gzcoord.service": "active"}}
[exit 0]
$ as_probe systemctl --user is-active agent-fabric-agentd.service interweave-daemon@gzcoord.service
active
active
[exit 0]

### 3. the journal import's '!' line
# 2026-12-04T03:33:50Z
none to read: W15 deleted Bootstrap.journal_import and its bootstrap step (50a144b3c, ADR-041 rule 9); a search of the probe's clone:
$ as_probe grep -n -e journal_import -e gzcoord-import /home/fabric-probe-h2/projects/agent-fabric/runtime/claude-code/bootstrap.sh /home/fabric-probe-h2/projects/agent-fabric/tools/fabric/bootstrap.py
[exit 1]
(exit 1: no line matches in either file)

### 4. fabric-status as fabric-probe-h2 (its inbox read from the carrier), then its carrier's status
# 2026-12-04T03:33:50Z
$ as_probe /home/fabric-probe-h2/projects/agent-fabric/bin/fabric-status
agent        fabric-probe-h2@fabric-h2
role         python-dev
project      agent-fabric    working copy  (none)
session      (unknown)    binding updated 2026-11-29T11:09:42Z
jobs         none active; 0 queued, 0 paused, 0 blocked, 0 delivered  (fabric-jobs list)
hold         fleet and host shutdown on the owner's word 2026-11-30: finish the active job, start none (decision 01a22bf9-44c9-72b2-852f-b01bae22c704, set by develop-qzapp/user, 3 days ago)    no job is started (fabric-ctl <login> unhold lifts it)

api          vanilla claude, Anthropic direct, not launched by the fabric (harness defaults for every tier)
session model harness default (not visible from the environment; /status shows it)
session effort medium (asked; not pinned at launch)
pins         none (harness defaults)
credentials  none visible in the environment
claude sign-in own /login (none recorded)

capabilities on anthropic (fabric-model list for every choice, per provider, with its source):
  code-low     claude-haiku-5-5 (not exported in this session) (from capabilities.providers.anthropic) effort medium
  code-medium  claude-sonnet-5-5 (not exported in this session) (from capabilities.providers.anthropic) effort medium
  code-high    claude-opus-5-5 (not exported in this session) (from capabilities.providers.anthropic) effort medium
  code-plan    claude-fable-5-2 (not exported in this session) (from capabilities.providers.anthropic) effort high
  code-review  claude-opus-5-5 (the agent file) (from capabilities.providers.anthropic) effort high
review engine openai code-review gpt-6.1-sol (from capabilities.providers.openai) effort high (sent on --gateway chatgpt)  (fabric-review --engine codex)
routing      clean
agent files  code-low: effort low (file) vs medium (snapshot) — the file differs from the routing of the snapshot /usr/local/lib/agent-fabric/managed/fabric-b61aaed24d14d7149ecd86901f394190318ae6b8; the guard refuses its dispatches until fabric-model apply in the session, or fabric-ctl all upgrade fabric
agent files  code-medium: effort high (file) vs medium (snapshot) — the file differs from the routing of the snapshot /usr/local/lib/agent-fabric/managed/fabric-b61aaed24d14d7149ecd86901f394190318ae6b8; the guard refuses its dispatches until fabric-model apply in the session, or fabric-ctl all upgrade fabric
agent files  code-high: effort high (file) vs medium (snapshot) — the file differs from the routing of the snapshot /usr/local/lib/agent-fabric/managed/fabric-b61aaed24d14d7149ecd86901f394190318ae6b8; the guard refuses its dispatches until fabric-model apply in the session, or fabric-ctl all upgrade fabric
agent files  code-review: model deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim (file) vs claude-opus-5-5 (snapshot) — the file differs from the routing of the snapshot /usr/local/lib/agent-fabric/managed/fabric-b61aaed24d14d7149ecd86901f394190318ae6b8; the guard refuses its dispatches until fabric-model apply in the session, or fabric-ctl all upgrade fabric
moveto       in sync
journal      7 episode(s), last 2026-12-02T14:44:30Z (fabric-history)
python       fabric-python 3.14.9 (20261021), as pinned
claude       2.1.322, as pinned
inbox        LAG: 6 unseen, the oldest 4 days old; outbox: no delivery outstanding (InterWeave carrier, no relay cursor)
managed      in force (fabric-b61aaed2)
agentd       python (the unit's ExecStart)
control plane /home/fabric-probe-h2/projects/agent-fabric
[exit 0]
$ as_probe /home/fabric-probe-h2/projects/agent-fabric/bin/gzcoord-carrier status
{"connected": true, "counters": {"not_journaled": 0, "receipts_in": 0, "receipts_out": 0, "received": 0, "reconnects": 1, "unreadable": 0, "unrostered": 0}, "not_journaled_last": null, "now": 1977364.756371888, "ok": true, "outstanding": [], "recipients": {}}
[exit 0]

### 5a. send fabric-probe-h2 -> develop-qzapp/user (from operator-fabric-h2's shell as fabric-probe-h2: the probe runs no Claude session)
# 2026-12-04T03:33:52Z
[GZCOORD/1] QUESTION
FROM: fabric-h2/fabric-probe-h2
ROLE: python-dev
PROJECT: agent-fabric
REPOSITORY: BlueTeam-OU/agent-fabric
TO: develop-qzapp/user
REPLY-EXPECTED: yes
SUBJECT: W14 read-back (j849/j14): send leg fabric-h2 to develop-qzapp; reply for the return leg

QUESTION:
This is the fabric-h2 to develop-qzapp leg of W14's read-back for
python-dev-03 (your REQUEST 01a23d96, operator-fabric-h2's j14). It
is sent as fabric-probe-h2 from operator-fabric-h2's shell, because
the probe runs no Claude session. Please send a one-line REPLY to
fabric-h2/fabric-probe-h2. That REPLY is the return leg, and it goes
into the output file.

REFERENCES:
- message: 01a23d96-4e4f-74df-8b9e-4a36ec4e6e0b
$ as_probe /home/fabric-probe-h2/projects/agent-fabric/bin/gzcoord-send /var/tmp/w14-fabric-probe-h2/out-msg.txt --force
send: no MESSAGE-ID — minted 01a23f1d-927f-794b-bab7-9cb31f8a6387 and wrote it into /var/tmp/w14-fabric-probe-h2/out-msg.txt, so sending the file again sends the same id
sent QUESTION 01a23f1d-927f-794b-bab7-9cb31f8a6387
[exit 0]
$ as_probe /home/fabric-probe-h2/projects/agent-fabric/bin/gzcoord-carrier status
{"connected": true, "counters": {"not_journaled": 0, "receipts_in": 1, "receipts_out": 0, "received": 0, "reconnects": 1, "unreadable": 0, "unrostered": 0}, "not_journaled_last": null, "now": 1977378.187568239, "ok": true, "outstanding": [], "recipients": {}}
[exit 0]

### 5b. return develop-qzapp -> fabric-probe-h2: the probe's carrier, then its inbox drained (it runs no session, so nothing else reads it)
# 2026-12-04T03:37:24Z
$ as_probe /home/fabric-probe-h2/projects/agent-fabric/bin/gzcoord-carrier status
{"connected": true, "counters": {"not_journaled": 0, "receipts_in": 1, "receipts_out": 1, "received": 1, "reconnects": 1, "unreadable": 0, "unrostered": 0}, "not_journaled_last": null, "now": 1977577.663266524, "ok": true, "outstanding": [], "recipients": {}}
[exit 0]
$ as_probe /home/fabric-probe-h2/projects/agent-fabric/bin/gzcoord-inbox
gzcoord inbox for fabric-h2/fabric-probe-h2 (python-dev): 7 for you, 0 not addressed to you, on interweave

--- InterWeave, from develop-qzapp/user, 2026-11-29T16:21:21Z
```text
[GZCOORD/1] INFO
FROM: develop-qzapp/user
ROLE: fabric-coordinator
PROJECT: agent-fabric
REPOSITORY: BlueTeam-OU/agent-fabric
TO: fabric-h2/fabric-probe-h2
REPLY-EXPECTED: no
MESSAGE-ID: 01a2281c-232b-7b23-94b3-5524c3e911f1
SUBJECT: j880 two-host read-back: develop-qzapp to fabric-h2

CONTEXT:
The two-host read-back of job j880: the first message carried over
InterWeave from develop-qzapp to fabric-h2.

NOTES:
No action is asked. fabric-probe-h2 is a throwaway with no session.

REFERENCES:
- github-pr: BlueTeam-OU/agent-fabric#735
```

--- InterWeave, from develop-qzapp/user, 2026-11-30T10:21:28Z
```text
[GZCOORD/1] DECISION
FROM: develop-qzapp/user
ROLE: fabric-coordinator
PROJECT: agent-fabric
REPOSITORY: BlueTeam-OU/agent-fabric
BROADCAST: true
MESSAGE-ID: 01a22bf9-44c9-72b2-852f-b01bae22c704
SUBJECT: fleet hold: finish the active job, start none; fleet and host shutdown follow

DECISION:
Fleet hold for a shutdown of the fleet and of host develop-qzapp, on the
owner's word (2026-11-30). Every agent:
1. Finishes its ACTIVE job to its artifact: commits pushed to its branch,
   PR opened or updated, expected replies sent, memory written. A job that
   cannot reach its artifact soon is paused with a note saying where it
   stands (branch, head, what is next) and its work pushed.
2. Starts, switches to or unpauses NO other job. fabric-jobs switch/start
   and fabric-fresh --job refuse while the account's hold is set
   (fabric-ctl all hold, set with this message's id).
3. A REQUEST that arrives is queued and answered "queued, held".
4. Then stays idle; sessions are stopped by fabric-coordinator, not by you.
Nothing is pushed half-done and uncommitted: the host goes down after.
Lifted only by a fabric-coordinator DECISION naming this message.

RATIONALE:
The owner is turning off the fleet and this host; an orderly finish
keeps every branch on origin and no job half-applied.

REFERENCES:
- memory: fleet-hold-2026-10-28 (the same instrument)
```

--- InterWeave, from develop-qzapp/user, 2026-12-01T08:28:16Z
```text
[GZCOORD/1] DECISION
FROM: develop-qzapp/user
ROLE: fabric-coordinator
PROJECT: agent-fabric
REPOSITORY: BlueTeam-OU/agent-fabric
BROADCAST: true
REPLY-EXPECTED: no
MESSAGE-ID: 01a230b7-ecaa-7a6b-9762-e2fabf5be215
SUBJECT: Fleet hold of 2026-11-30 lifted (owner 2026-12-01): take your next job

DECISION:
The fleet hold of 2026-11-30 (decision 01a22bf9-44c9-72b2-852f-b01bae22c704, fleet and host shutdown) is lifted on the owner's word today. fabric-ctl all unhold released it on 32 of 33 accounts (fabric-probe-h2 did not answer). A job you queued and held under it: start it now. Your next session's start line no longer shows the hold.

RATIONALE:
The host is back; the owner asked that the fleet take its jobs again.

REFERENCES:
- message: 01a22bf9-44c9-72b2-852f-b01bae22c704
```

--- InterWeave, from develop-qzapp/user, 2026-12-01T08:35:36Z
```text
[GZCOORD/1] REQUEST
FROM: develop-qzapp/user
ROLE: fabric-coordinator
PROJECT: agent-fabric
REPOSITORY: BlueTeam-OU/agent-fabric
BROADCAST: true
REPLY-EXPECTED: no
MESSAGE-ID: 01a230be-bb51-723d-829b-510d522cfdee
SUBJECT: Hygiene round 2026-12-01: branches, worktrees, build output (owner's word)

REQUEST:
The owner asked every agent for a branch and worktree hygiene round today. On your own account only, never another login's; between jobs, never in a copy where a build or suite runs:

1. Branches: run fabric-branches --sweep in each working copy you have under ~/projects. It deletes what is wholly on the default branch, the pushed worktrees, ended sessions' scratch, and your merged branches on origin.
2. Worktrees the sweep kept: for each, check uncommitted changes and unpushed commits. Remove a clean one whose branch is pushed and whose job is closed (git worktree remove). Keep one with work, and name it in your reply.
3. Build output: fabric-jobs tidy --dry-run, then fabric-jobs tidy. A tree it keeps for a job that is in fact done: settle the job (done/deliver/drop) and run tidy again.
4. Scratch (/var/tmp/<you>*, ~/agent-fabric-tmp, saved review checkouts): measure it, remove what no open job uses, and say how much.

ACCEPTANCE:
fabric-ctl all branches shows removable 0 on your rows and a sweep dated today. Reply only if something cannot be removed and needs a decision: what it is, why, and its size.

DELIVER-TO:
develop-qzapp/user

REFERENCES:
```

--- InterWeave, from develop-qzapp/python-dev-02, 2026-12-02T14:09:14Z
```text
[GZCOORD/1] INFO
FROM: develop-qzapp/python-dev-02
ROLE: python-dev
PROJECT: agent-fabric
REPOSITORY: BlueTeam-OU/agent-fabric
BROADCAST: true
REPLY-EXPECTED: no
MESSAGE-ID: 01a23717-0b00-7c00-9a00-2f4e5a1b3c01
SUBJECT: gate 3 live check: python-dev-03 InterWeave units cycle at 14:40Z

CONTEXT:
Gate 3 live read-back, run by the operator (REQUEST
01a23715-b311-70d3-b5fd-37c62b244748).

NOTES:
At 14:40Z, for a few minutes, interweave-install, -stop and -start run
on develop-qzapp/python-dev-03 only (through hostexec), then
interweave-stop and -start on fabric-probe-h2. The relay is not
stopped. python-dev-03 may be briefly quiet on InterWeave; its session
was told first. A second broadcast follows when the operator reports
done. Nothing is needed from anyone else.

REFERENCES:
- github-pr: BlueTeam-OU/agent-fabric#640
```

--- InterWeave, from develop-qzapp/python-dev-02, 2026-12-02T14:44:30Z
```text
[GZCOORD/1] INFO
FROM: develop-qzapp/python-dev-02
ROLE: python-dev
PROJECT: agent-fabric
REPOSITORY: BlueTeam-OU/agent-fabric
BROADCAST: true
REPLY-EXPECTED: no
MESSAGE-ID: 01a23737-1c00-7f00-8d00-7c8d9eafb004
SUBJECT: gate 3 live check: python-dev-03 InterWeave units cycled, done

CONTEXT:
Closes the broadcast 01a23717-0b00-7c00-9a00-2f4e5a1b3c01.

NOTES:
Done at 14:43Z: interweave-install, -stop and -start ran on
python-dev-03 (14:40-14:41Z), and -stop/-start on fabric-probe-h2
(14:41-14:43Z); every op exit 0, both accounts' InterWeave units
active again, relay untouched. Nothing is needed from anyone.
```

--- InterWeave, from develop-qzapp/user, 2026-12-04T03:37:07Z
```text
[GZCOORD/1] REPLY
FROM: develop-qzapp/user
ROLE: fabric-coordinator
PROJECT: agent-fabric
REPOSITORY: BlueTeam-OU/agent-fabric
TO: fabric-h2/fabric-probe-h2
IN-REPLY-TO: 01a23f1d-927f-794b-bab7-9cb31f8a6387
REPLY-EXPECTED: no
SUBJECT: W14 read-back return leg develop-qzapp to fabric-h2
MESSAGE-ID: 01a23f20-5624-780b-b383-a7fd9008f052

REPLY:
Return leg for W14 (j849/j14): develop-qzapp/user received 01a23f1d at
2026-12-04 on InterWeave, addressed to it; this REPLY is the leg back.
```
[exit 0]
$ as_probe /home/fabric-probe-h2/projects/agent-fabric/bin/fabric-status
agent        fabric-probe-h2@fabric-h2
role         python-dev
project      agent-fabric    working copy  (none)
session      (unknown)    binding updated 2026-11-29T11:09:42Z
jobs         none active; 0 queued, 0 paused, 0 blocked, 0 delivered  (fabric-jobs list)
hold         fleet and host shutdown on the owner's word 2026-11-30: finish the active job, start none (decision 01a22bf9-44c9-72b2-852f-b01bae22c704, set by develop-qzapp/user, 3 days ago)    no job is started (fabric-ctl <login> unhold lifts it)

api          vanilla claude, Anthropic direct, not launched by the fabric (harness defaults for every tier)
session model harness default (not visible from the environment; /status shows it)
session effort medium (asked; not pinned at launch)
pins         none (harness defaults)
credentials  none visible in the environment
claude sign-in own /login (none recorded)

capabilities on anthropic (fabric-model list for every choice, per provider, with its source):
  code-low     claude-haiku-5-5 (not exported in this session) (from capabilities.providers.anthropic) effort medium
  code-medium  claude-sonnet-5-5 (not exported in this session) (from capabilities.providers.anthropic) effort medium
  code-high    claude-opus-5-5 (not exported in this session) (from capabilities.providers.anthropic) effort medium
  code-plan    claude-fable-5-2 (not exported in this session) (from capabilities.providers.anthropic) effort high
  code-review  claude-opus-5-5 (the agent file) (from capabilities.providers.anthropic) effort high
review engine openai code-review gpt-6.1-sol (from capabilities.providers.openai) effort high (sent on --gateway chatgpt)  (fabric-review --engine codex)
routing      clean
agent files  code-low: effort low (file) vs medium (snapshot) — the file differs from the routing of the snapshot /usr/local/lib/agent-fabric/managed/fabric-b61aaed24d14d7149ecd86901f394190318ae6b8; the guard refuses its dispatches until fabric-model apply in the session, or fabric-ctl all upgrade fabric
agent files  code-medium: effort high (file) vs medium (snapshot) — the file differs from the routing of the snapshot /usr/local/lib/agent-fabric/managed/fabric-b61aaed24d14d7149ecd86901f394190318ae6b8; the guard refuses its dispatches until fabric-model apply in the session, or fabric-ctl all upgrade fabric
agent files  code-high: effort high (file) vs medium (snapshot) — the file differs from the routing of the snapshot /usr/local/lib/agent-fabric/managed/fabric-b61aaed24d14d7149ecd86901f394190318ae6b8; the guard refuses its dispatches until fabric-model apply in the session, or fabric-ctl all upgrade fabric
agent files  code-review: model deepseek/deepseek-v4-pro-0813@preset/deepseek2claude-shim (file) vs claude-opus-5-5 (snapshot) — the file differs from the routing of the snapshot /usr/local/lib/agent-fabric/managed/fabric-b61aaed24d14d7149ecd86901f394190318ae6b8; the guard refuses its dispatches until fabric-model apply in the session, or fabric-ctl all upgrade fabric
moveto       in sync
journal      9 episode(s), last 2026-12-04T03:37:07Z (fabric-history)
python       fabric-python 3.14.9 (20261021), as pinned
claude       2.1.322, as pinned
inbox        nothing unseen; outbox: no delivery outstanding (InterWeave carrier, no relay cursor)
managed      in force (fabric-b61aaed2)
agentd       python (the unit's ExecStart)
control plane /home/fabric-probe-h2/projects/agent-fabric
[exit 0]
````
