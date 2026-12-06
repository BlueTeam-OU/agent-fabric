# fabric-h2: build_paperkey.py from main builds, installs and cleans up (2026-12-06, j26)

**Measured by:** fabric-coordinator as `operator-fabric-h2` on fabric-h2,
fabric-h2's operator login, with `build_paperkey.py` identical to
`origin/main` at 2a38b0be1 (#784 merged).
**Decides:** that `runtime/hosts/README.md` step 8 builds paperkey on
AlmaLinux with one command and no hand steps. The script replaces the
hand build of `2026-12-04-fabric-h2-paperkey-recovery-copy.md`.

## Before

- `/usr/local/bin/paperkey` was the 2026-12-04 hand build
  (`paperkey 1.6 (linux-gnu)`, sha256 `3c5a500d…565b4c`), copied aside
  to the session's scratchpad.
- `rpm -q gcc make`: neither installed. Last dnf transaction: 9
  (bubblewrap, 2026-12-05).
- `sudo -n true` succeeded.

## Steps

1. The full path. The installed copy was hidden from the script's
   idempotence check by running it with `PATH=/usr/bin:/bin`, in
   `runtime/provisioning/platform`:
   `env PATH=/usr/bin:/bin /usr/local/bin/fabric-python -I build_paperkey.py`.
   It ran 06:04:15Z to 06:04:56Z and exited 0. stdout:
   `paperkey 1.6 installed in /usr/local/bin/paperkey`. stderr, whole:
   - `paperkey is not installed; building 1.6`
   - `the SHA-512 of the tarball and its signature equal Fedora dist-git's`
   - `the signature verifies against 7D92FD313AB6F3734CC59CA1DB698D7199242560`
   - `installing gcc and make`, `./configure`, `make`, `make check`
   - `removing what the transaction added:` 13 packages, binutils
     through pkgconf.
2. The host afterwards.
   - `dnf history`: transaction 10 `install -y gcc make` (13 altered),
     transaction 11 `remove -y --setopt=clean…` (13 removed).
     `rpm -q gcc make`: neither installed.
   - `/usr/local/bin/paperkey`: root:root, 0755, `bin_t`,
     `paperkey 1.6 (linux-gnu)`, sha256 `a3f05a79…5fbafd8b`. It differs
     from the 12-04 hand build's; why was not read (below).
3. The control, the idempotent path. The same command with the normal
   PATH printed `paperkey 1.6 is already installed` and exited 0;
   `dnf history` still ended at transaction 11.

The refusing control for the source check (a sources file that does not
match) was read back on #784's head 41f3913d2 (REPLY 01a24293) and is
not repeated here.

## Not verified

- A host other than fabric-h2.
- That the new binary prints the same sheet as the old for a given key:
  `fabric-secrets store recovery-copy` was not rerun.
- Why the sha256 differs from the 12-04 hand build's. Both compiled
  against glibc el10_3 (the 12-04 record, transaction 7), so glibc is not
  the difference; the binaries' build paths and `.comment` sections were
  not compared.
