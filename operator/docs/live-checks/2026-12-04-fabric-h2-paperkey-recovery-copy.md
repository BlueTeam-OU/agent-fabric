# fabric-h2: paperkey built, the operator's store gets its recovery copy (2026-12-04, j1166)

**Measured by:** fabric-coordinator as `operator-fabric-h2` on fabric-h2,
fabric-h2's operator login. This is the job develop-qzapp/user's
REQUEST 01a23d88-0f6a handed over.
**Decides:** that paperkey can be built on AlmaLinux 10.2 from a source
checked two ways. Also that `operator-fabric-h2`'s store key, the key
behind fabric-h2's `operator_key`, now has a copy outside the host
(`runtime/hosts/README.md` steps 8 and 13).

## Before

- `which paperkey gcc make tar` found none of them. `dnf list --available
  paperkey` matched nothing in appstream, baseos, crb, epel or extras.
- `sudo -n true` succeeded.

## Steps

1. Source. Fedora's dist-git `rpms/paperkey` (rawhide) records
   `Version: 1.6` with these values:
   - `SHA512 (paperkey-1.6.tar.gz) = a07fc22b…dee21b01`
   - `SHA512 (paperkey-1.6.tar.gz.sig) = f39099a7…d110e276`
   - The signing key `gpgkey-DB698D7199242560.asc`.

   The tarball and signature downloaded from
   `www.jabberwocky.com/software/paperkey/` hashed to the same two values.
   `gpg --verify` with only Fedora's key in a throwaway home printed
   `Good signature from "David M. Shaw <dshaw@jabberwocky.com>"`. The
   signature was made by subkey `A1543829812C9EA987F14526FEA78A7AA1BC4FA4`,
   primary key `7D92 FD31 3AB6 F373 4CC5 9CA1 DB69 8D71 9924 2560`.
2. Toolchain. `sudo dnf install tar` ran as transaction 6, and tar stays
   (the suite needs it, j17). `sudo dnf install gcc make` ran as
   transaction 7.
   - Transaction 7 installed 13 packages.
   - It also upgraded glibc, glibc-common, glibc-gconv-extra,
     glibc-minimal-langpack, libgcc and libgomp from el10_2 to el10_3.
3. Build, in the session's scratchpad: `./configure --prefix=/usr/local`,
   `make` and `make check` all exited 0, with no `FAIL` line. Then
   `sudo install -m 0755 -o root -g root paperkey /usr/local/bin/paperkey`
   and `restorecon`.
4. Clean-up. `dnf history undo 7` refused:
   `Cannot find rpm nevra "libgomp-14.3.1-4.4.el10.alma.2.x86_64_v2"`.
   The old version of a package it upgraded is no longer on the mirrors.
   Instead, the 13 packages it installed were removed by name. The
   glibc/libgcc upgrades stay. They are the distribution's current
   errata, and a downgrade is not available.
5. Recovery copy. As `operator-fabric-h2`, with its checkout at
   ae5c4f83e, `bin/fabric-secrets store recovery-copy` printed:
   `…/secrets/recovery/01a233dd-4962-7c8d-85c6-77f216c98820.key.gpg:
   written, encrypted to the recovery key 19A371CA986E3820`.

## Read-back

- `which gcc make` finds neither. `paperkey --version` prints
  `paperkey 1.6 (linux-gnu)`. `rpm -q tar glibc` prints
  `tar-1.35-13.el10_2` and `glibc-2.39-147.el10_3.alma.1`.
- The store's HEAD is `23ff9d6` "agent operator-fabric-h2: recovery copy,
  encrypted to the recovery key 19A371CA986E3820". `git ls-remote origin`
  on `BlueTeam-OU/fabric-agent-01a233dd-…` shows the same commit on
  `refs/heads/main`.
- `recovery/<id>.recipient` reads `40A7633D78102CB8FA3F1CAB19A371CA986E3820`.
  `gpg --list-packets` (no decryption) shows one public-key packet, to
  keyid `82C53CF305BAC51D`. `operator/identities/recovery.asc` lists that
  keyid as the subkey of primary `19A371CA986E3820`.
- The key the copy covers is the store key of agent
  `01a233dd-4962-7c8d-85c6-77f216c98820`, fingerprint
  `B7DDD99200D24A0845026C177B8EAAB79EEF43C3`. That is the fingerprint of
  the committed `identities/keys/01a233dd-….asc`, and a secret key of
  this login holds it.

## Not measured

- Nobody has decrypted the copy. Only the owner can, with the recovery
  passphrase.
- The paper copy for the owner's hand (`fabric-secrets store paper`) was
  not made. It refuses inside a model session, and the owner runs it in
  a terminal on fabric-h2 as `operator-fabric-h2`.
- No store on fabric-h2 other than the operator's has a recovery copy
  yet. fabric-probe-h2's store is j7's and j8's.
