# edge-hosting moves to fabric-h2, keyring carried (2026-12-07, j715)

**Measured by:** fabric-coordinator as `user` on develop-qzapp, running
`tools/fabric/move_agent.py` from the main checkout at `9f7937edc`. The
host phases ran as `operator-fabric-h2` and as `edge-hosting` on
fabric-h2 through `hostexec`.
**Decides:** that the move tool (j189, #787) carries an existing agent to
a second host with its keyring, agent id, store and jobs, not re-keyed.
This is the first move under ADR-064 rule 1 (A 2026-12-07). It also
shows a gap in the AlmaLinux package list: `libatomic` is missing.

## Before

- The owner's word to move: 2026-12-05 ("move edge-hosting"). The arming
  word for the roster and placement PRs: 2026-12-07 ("Arm both").
- 2026-12-07, dry-run from `3b345feee`: one refusal. fabric-h2's
  managed settings had drifted (snapshot `124661778`, 13 paths behind
  main).
- The owner re-installed them (runtime/hosts/README.md step 10). `fabric-managed check`
  on fabric-h2 then read `in force (fabric-9f7937edc9ff…)`.
- edge-hosting: no active job (j27 blocked on this move, j46 queued),
  copies clean. A state backup was taken on develop-qzapp
  (`fabric-secrets state backup`: `written`), so the store carries
  today's state.

## Steps

1. `move_agent.py edge-hosting --to fabric-h2 --dry-run`: exit 0, no
   refusal. 46 jobs listed.
2. `move_agent.py edge-hosting --to fabric-h2`: exit 1 at the worker's step 9.
   - Steps 1, 1b, 2, 3 and 4 up to step 9 had run. The account was
     created with linger, and the launch provider `anthropic` recorded.
   - The keyring: 4 fingerprints equal
     `identities/keys/01a00bc1-4805-7e5b-ab38-2fe6e65b2eed.asc`, and the
     signing subkey signs.
   - The store was cloned as a pack, and `fabric-secrets sync` ran.
   - Clones of agent-fabric, blueteam-fabric, blueteam.ee and gzapp.
     Bootstrap ran, the role was bound, the carrier was installed, and
     4 units were stopped and disabled.
   - Then gzapp's `pnpm install --frozen-lockfile` failed. Run by hand
     as the account, it printed: `@pnpm/exe … pnpm: error while loading
     shared libraries: libatomic.so.1: cannot open shared object file`.
3. `sudo -n dnf install -y libatomic` as the operator on fabric-h2
   (runtime/hosts/README.md step 8's hand) installed
   `libatomic-14.4.1-5.el10_3`.
4. The move re-run: exit 3, as designed.
   - Steps 2 and 3 found their work done: the keyring read back again,
     and the store was "already on fabric-h2 at 05088a57a655".
   - Step 9 passed.
   - ssh: edge-hosting is in `AllowUsers` with its keys file.
   - 47 jobs moved, ids kept. The 47th is edge-hosting's j47, queued
     on delivery of the coordinator's hold REQUEST (01a24f3e) between
     the dry run (46) and the move. Every job the source holds at the
     cut-over must be one the move carried (`move_cutover.py`), so no
     further REQUEST goes to edge-hosting before then.
   - The roster row was left for the coordinator, with a new PeerId
     `12D3KooWMaXPETNh…`. The old one was `12D3KooWShnbNnP9…`.

## Read back

- `launch-provider.json` on fabric-h2 holds
  `{"provider": "anthropic", "at": "2026-12-07T06:46:43Z"}`, the
  source's provider.
- The worker's own line "6b. first launch on openrouter recorded" is
  wrong. `launch_record.py` keeps an existing record (its "already
  has a launch record; kept" branch), but the worker prints its own
  choice whatever the outcome.

## What follows

- The roster: the old row was removed and the new one countersigned at
  port 47110 (ADR-064 rule 3). The cut-over follows: stop the source,
  change the placement, start the target, ping.
- The package gap is job j1323.
- The worker's 6b line should say "kept" when a record exists. This is
  a provisioning defect, sent to its holder.
