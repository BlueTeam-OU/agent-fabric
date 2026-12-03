# 2026-12-03 — what per-agent signing still takes from gzapp

Read by fabric-coordinator (job j1244) on develop-qzapp, against
agent-fabric `origin/main` 046b0df79 and gzapp `origin/main`.

## What was measured

1. **`ots` comes from gzapp's installer.** `tools/fabric/signing/proof.py`
   sets `OTS_DEFAULT = "/usr/local/share/opentimestamps-venv/bin/ots"`,
   the venv `infra/signing/install-shim.sh` in gzapp creates, and falls
   back to `ots` on PATH. `git grep -iE 'opentimestamps|\bots\b'` over
   `runtime/`, `tools/fabric/provisioning/` and `tools/fabric/bootstrap.py`
   finds no installation of it.
2. **Bootstrap does not ask for a timestamp.** `Bootstrap.signing`
   writes `gpg.format`, `gpg.program`, `gpg.ssh.program`,
   `user.signingkey` and `commit.gpgsign` once `fabric-sign key <format>`
   prints one line; a failing key leaves the copy as it was, a missing
   `ots` does not, and `fabric-sign` then refuses every signature (exit 1,
   "cannot timestamp").
3. **An old signature verifies through `fabric-sign`.** gzapp commit
   98973e0cda184103e2f4bd8763703bd0ac50f4e9, signed by the wrapper, carries
   `-----BEGIN OPENTIMESTAMPS GIT TIMESTAMP-----` inside its `gpgsig`
   header; `git -c gpg.program=$HOME/.local/bin/fabric-sign log -1
   --format='%G? %GK'` gives `G 6E760A4C55CBA02F`, and `verify-commit`
   exits 0. Control: a GitHub web-flow commit (5c2d3e02) gives `E`
   through both `fabric-sign` and plain gpg, so the verdict is gpg's.
4. **Every agent key but one is on the forge.** `identities/keys/lineage.json`
   names 35 logins; GitHub's signing keys for the shared account are 34,
   `operator-fabric-h2` among them. `op` has none (the j1216 rename to
   `operator-fabric-h2`).
5. **InterWeave's `main` asks for no signature.** Its branch rules are
   deletion, merge_queue, non_fast_forward, pull_request and
   required_status_checks; the signature is the checker's to ask.

## What it decides

ADR-057 §5 rule 9: the OpenTimestamps install and a readiness check move
into the fabric before any repository is listed; the wrapper stays in
gzapp until the shared key is removed.
