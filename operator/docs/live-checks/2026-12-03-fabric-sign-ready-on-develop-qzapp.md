# 2026-12-03 — `fabric-sign ready` on one develop-qzapp account

Read by fabric-coordinator (job j1244) on develop-qzapp, login `user`,
from this branch's worktree at 59e82eb80 (the fold of python-dev-04's
0405cb1bc), at 10:38Z. git 2.56.1. The `ots` found is 0.7.2, in the venv
at `/usr/local/share/opentimestamps-venv/`. gzapp's installer made that
venv, not `install_ots.py`. 8aae227c0 moved fabric-sign's default to
the fabric's own `/usr/local/share/fabric-ots-venv`, and b0346d07d
removed its fallback to an `ots` on PATH; since b0346d07d it looks only
there, which this account does not have yet, so the pass in 1 does not
carry over to the head. Items 1-4 were read at 59e82eb80; item 5 and
the fabric-h2 section each name their own tree.

## What was measured

1. **Both formats pass.** `bin/fabric-sign ready openpgp` and
   `bin/fabric-sign ready ssh` each print `fabric-sign ready: <format>:
   signed and timestamped a test commit` and exit 0. Each one asked the
   public calendars for a stamp.
2. **Control: a missing client fails at step 3.**
   `FABRIC_SIGN_OTS=/nonexistent/ots bin/fabric-sign ready openpgp`
   prints `fabric-sign ready: step 3 sign and timestamp: cannot
   timestamp: /nonexistent/ots is not installed (...); the commit is not
   signed` and exits 1. So the pass in 1 depends on the client being
   there.
3. **No scratch is left behind.** After the three runs, no
   `fabric-sign-ready-*` directory remains in `$TMPDIR`.
4. **`ready ssh` writes outside git.** gpg-agent's `sshcontrol` was
   modified at 10:38:01Z, during the run. Its content was not read;
   `gpg_agent_ssh_env` appends the key's keygrip there when it is not
   listed, the account-level write any ssh signing makes. At 59e82eb80
   bootstrap also ran `ready` in a dry run; 11110819d removed that.
5. **PATH's `ots` is the wrapper's, and is no longer taken.** Read at
   about 12:15Z on this worktree with b0346d07d's change uncommitted
   (committed 20 s after, unchanged). On this account `command -v ots` resolves into an `opentimestamps-venv`
   (`~/.local/bin/ots` first, `/usr/local/bin/ots` too). With the PATH
   fallback removed (round 2 of #772), `bin/fabric-sign ready openpgp`
   with FABRIC_SIGN_OTS empty fails at step 3: `.../fabric-ots-venv/
   bin/ots is not installed (...; as root, tools/fabric/provisioning/
   install_ots.py installs it; ...)`, exit 1.

## On fabric-h2, 2026-12-03 (its `bin/ots` dated 17:39, fabric-h2's local time)

Done by fabric-coordinator at the owner's request, over `ssh -T` to
operator-fabric-h2 (its `sudo -n` needs no password):

6. **The shared key in both fabric-h2 accounts.** The owner's key
   6E760A4C55CBA02F was exported here, piped to a 0600 temporary file on
   fabric-h2, imported into operator-fabric-h2 and, through `sudo -u`,
   fabric-probe-h2, then shredded, with ownertrust 6 set. As both
   accounts, `gpg -u <fingerprint>! --clearsign` succeeds. Before the
   import, each held only its own agent key.
7. **`install_ots.py` as root, real wheels.** The installer, taken from
   b0346d07d with `git show` and run twice with `sudo` under umask 022
   on fabric-h2's fleet Python 3.14.9 (AlmaLinux), printed
   `opentimestamps-client 0.7.2 installed to
   /usr/local/share/fabric-ots-venv` and then `... already in place`.
   `bin/ots` is mode 0755, owned by root, and `ots --version` prints
   `v0.7.2`. This is the first run of the pinned wheels and `pip check`
   on any host.

## What was not measured

- `install_ots.py` on develop-qzapp. It has not run here.
- `fabric-sign ready` on fabric-h2: the shared key's primary-key
  signing is not in fabric-sign yet at b0346d07d.
- Any account other than `user` here and the two fabric-h2 accounts.
- What `sshcontrol` held before the run. Only its modification time
  was read.
- A bootstrap run with the readiness gate. At 59e82eb80 signing.json
  listed no repository, so bootstrap never reached the gate; a bootstrap
  run with the gate is still not measured.

## What it decides

ADR-057 rule 9, as amended 2026-12-03, stages the rollout by host: a
host's working copies switch once root ran `install_ots.py` there and
the account passes `fabric-sign ready`; fabric-h2 and
BlueTeam-OU/InterWeave go first. What this record shows toward that:
`ready` gives a pass and a fail that follow the client (items 1, 2),
here it failed at b0346d07d, with no policy key, for want of the client (item 5), and
`install_ots.py` ran as root on fabric-h2 (item 7). No account has been
shown to pass `ready` after `install_ots.py`; that is the measurement
each host still owes before its copies switch.
