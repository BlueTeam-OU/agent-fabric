# 2026-12-03 — `fabric-sign ready` on one develop-qzapp account

Read by fabric-coordinator (job j1244) on develop-qzapp, login `user`,
from this branch's worktree at 59e82eb80 (the fold of python-dev-04's
0405cb1bc), at 10:38Z. git 2.56.1. The `ots` found is 0.7.2, in the venv
at `/usr/local/share/opentimestamps-venv/`. gzapp's installer made that
venv, not `install_ots.py`. Since 8aae227c0 fabric-sign looks only in
the fabric's own `/usr/local/share/fabric-ots-venv`, which this account
does not have yet, so the pass in 1 does not carry over to the head.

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
5. **PATH's `ots` is the wrapper's, and is no longer taken.** On this
   account `command -v ots` resolves into an `opentimestamps-venv`
   (`~/.local/bin/ots` first, `/usr/local/bin/ots` too). With the PATH
   fallback removed (round 2 of #772), `bin/fabric-sign ready openpgp`
   with FABRIC_SIGN_OTS empty fails at step 3: `.../fabric-ots-venv/
   bin/ots is not installed (...; as root, tools/fabric/provisioning/
   install_ots.py installs it; ...)`, exit 1.

## What was not measured

- `install_ots.py`. It runs as root and was not run on either host.
- Any other account, and fabric-h2 (AlmaLinux) at all.
- What `sshcontrol` held before the run. Only its modification time
  was read.
- A bootstrap run with the readiness gate. `policies/signing.json` lists
  no repository, so bootstrap never reaches the gate.

## What it decides

On this account, the check gives the answer rule 9 needs from it, pass
or fail. The listing in j1247 still waits on `install_ots.py` and on
`ready` passing on every account that commits to agent-fabric.
