# `runtime/provisioning/platform/` — what differs per platform, in one file each

The provisioning worker (`new-agent-worker.sh`) sources
`platform/<id>.sh` after reading `/etc/os-release` (`ID`, and
`QUBES_*`/`/usr/share/qubes` for an AppVM); everything that is a
distribution's or a deployment's choice lives there, and nothing else in
the worker names one:

| function / variable | what it says |
|---|---|
| `PLATFORM_ID` | the id the host registry uses (`fedora-qubes`, `fedora`, `almalinux`, `debian`, `debian-qubes`) |
| `PKG_INSTALL_HINT` | the command a person runs to install packages, where they persist (a Qubes AppVM: in the TemplateVM) |
| `pkg_for <tool>` | the package that provides a tool of the fabric's contract |
| `PERSISTS_ACROSS_REBOOT` | whether a package installed on this machine is still there after a reboot (no, on a Qubes AppVM) |
| `GLOBAL_BASHRC` | the system bashrc a login shell sources (`/etc/bashrc` on Fedora, `/etc/bash.bashrc` on Debian) |
| `SUDO_GROUP_NOTE` | how sudo is granted to the operator here (the `qubes` group on Qubes; `sudo` on Debian) |

`almalinux` (AlmaLinux 10, a plain install; Rocky, RHEL and other
`ID_LIKE=rhel` stay unknown, and AlmaLinux under a Qubes marker is unknown
too): the Fedora names, with `gh` (and the operator's `kitty`) in EPEL, so
its install command enables EPEL first; `paperkey` is in no repository of
the release, so the package list leaves it out and the host audit names it
missing and names `build_paperkey.py`, the one command that builds it
from sources checked two independent ways or builds nothing (fetched
from upstream; the SHA-512 must equal Fedora dist-git's `sources`, and
the signature must verify against the key Fedora ships, in a throwaway
GNUPGHOME; see `runtime/hosts/README.md` step 8); its `python3` is 3.12, and
provisioning does not ask: the pin is the Python (measured on almalinux:10.2, 2026-11-11).

**The fabric's host contract** — the commands its hooks, scripts and
provisioning call, whatever the platform:
`bash sudo ssh getent pgrep timeout flock stat sha256sum cmp useradd
usermod shred install curl python3 node npm git gh jq gpg paperkey openssl bwrap`
(`paperkey` prints an agent's key for the owner's paper backup, ADR-038)
(`bwrap`, package `bubblewrap`, is no script's call: `review_check`'s sandbox needs it, ADR-065 rule 3)
(`libatomic`, package `libatomic` on Fedora and AlmaLinux and `libatomic1` on Debian and Ubuntu, is a library and no command:
step 0 of provisioning asks the dynamic loader for `libatomic.so.1`, never `command -v`; pnpm 11 needs it; `FABRIC_HOST_LIBRARIES` in `detect.sh` and `host_platform.py`)
(`openssl` signs and verifies the control plane's requests in its Python
port, `tools/fabric/control/sign.py`, ADR-040; plain Fedora, Debian and
Ubuntu images ship without it)
(`usermod
--add-subuids` needs shadow-utils 4.9 or later: Fedora 35+, Debian 12+) (`cmp` is
what bootstrap's idempotence rests on; a Fedora container without
diffutils rewrote every file on every run — the smoke job's first find). `pkg_for` maps each
to its package; the CI smoke jobs install that list from the map on a
Fedora and a Debian container and run the suites, so the map is proven
by being used.

**The operator's list** — what the operator's desktop needs on the host
the deck is attached from, `FABRIC_OPERATOR_TOOLS` in `detect.sh`:
`kitty` (the deck draws the agents' avatars with kitty's graphics protocol;
Ptyxis and VTE cannot). It is not in the host contract: no account's
script calls it, and CI installs the host list whole. The host audit
(step 0 of `new-agent` for the operator's own login, `--human`) names a
missing one as a warning, never a failure.

`packages.sh --operator [platform]` prints the ONE line to paste: the
install command, the host packages, then the operator's. In a Qubes
AppVM (`qubesdb-read /type` is `AppVM`) it is headed by the TemplateVM to
paste it in (`qubesdb-read /qubes-base-template`); without `--operator`
the output stays one package per line, which CI reads.

A project's extra needs (a container runtime, an image tool, a signing
wrapper) are the project's own `integration/provisioning/host-check.sh`.

## A Qubes AppVM: what lives where, and what a reboot must show

An AppVM's root volume is a volatile copy of its TemplateVM; only
`/home`, `/rw` and `/usr/local` survive a reboot. The fabric therefore
keeps three things in three places, and **nothing about the accounts is
ever done in the TemplateVM**:

| where | what | how it gets there |
|---|---|---|
| the TemplateVM | packages only: the host contract above (`node`, `git`, `gh`, `jq`, `python3`, `gpg`, …) and the operator's list (`kitty`) | a person, once, in the template at first run: paste the line `bash runtime/provisioning/platform/packages.sh --operator fedora-qubes` (or `python3 tools/fabric/provisioning/host_platform.py packages --operator fedora-qubes`) prints, then shut the template down and restart the AppVM; the worker's host audit names a missing one |
| `/rw/config/agent-fabric/accounts/` | the account records — one line per login from `passwd shadow group gshadow subuid subgid`, and `members` (the login's supplementary groups); root, 0600 | `persist_accounts.py`, run by the worker at every account's creation and by `bin/fabric-host <host> persist` for all placements |
| `/rw/config/rc.local.d/` | `agent-fabric-accounts.rc` (re-adds the records at boot, restores the memberships, enables linger, makes the lease directory `/run/lock/agent-fabric` — ADR-010), `agent-fabric-interweave.rc` (adds the carrier roster's `port_range` to `net.ipv4.ip_local_reserved_ports` at boot — ADR-064 rule 1) and `tmp-size.rc` (`/tmp` size) | `persist_accounts.py` installs and refreshes the first; `persist_host_settings.py` the second, generated from `runtime/interweave/roster.json`; the third is the operator's |
| `/etc/sysctl.d/90-agent-fabric-interweave.conf` (persistent platforms only) | `net.ipv4.ip_local_reserved_ports` covering the roster's `port_range` for the next boot — on a Qubes AppVM the boot script above sets it instead | `persist_host_settings.py`, which also sets the live value now (adding the range to what is there) and reads it back; `bin/fabric-host <host> persist` runs it after `persist_accounts.py`, and `fabric-ctl <login> interweave` reports `reserved_ports` |
| `/etc/systemd/journald.conf.d/90-agent-fabric-journal.conf` and `/var/log/journal` (persistent platforms only) | `Storage=persistent`, `SplitMode=uid`, so an account reads its own user journal; EL does not create the directory, journald then stays on `/run` | `persist_host_settings.py`, which restarts journald when the directory for this machine-id is not there |
| `/etc/systemd/system/user-.slice.d/50-agent-fabric-memory.conf`, and on a Qubes AppVM `/rw/config/rc.local.d/agent-fabric-memory.rc` | `[Slice]` `MemoryMax=` from the host's `account_memory_max` in `host-load.json` (ADR-010 rule 15), on every `user-<uid>.slice`; on an AppVM the boot script makes the drop-in, reloads systemd and sets the value on the slices already running, since `/etc` is volatile | `persist_host_settings.py`, which also applies it to the running slices now and reads `memory.max` back on each |
| `/etc/tmpfiles.d/agent-fabric.conf` (persistent platforms only) | the lease directory `/run/lock/agent-fabric` for the next boot — on a Qubes AppVM the boot script above makes it instead | `persist_accounts.py` installs it from `platform/agent-fabric.tmpfiles.conf` |
| `/home/<login>` | everything else: the account's tools (`~/.local`), its checkouts, its unit (`~/.config/systemd/user/`), its secrets | the worker, `bootstrap.sh`, `fabric-secrets sync` |

Creating the logins in the TemplateVM instead would work — the boot
script skips a login that is already present — but it is not the
design: the template would carry every account's uid and shadow line
into every AppVM built from it, and become a second source of truth for
what `persist_accounts.py` owns. Why bind-dirs is not used either: a
bound `/etc/passwd` is a mountpoint, and shadow-utils' `rename(2)` over
it fails with EBUSY, breaking every later `useradd`
(`docs/adr/ADR-029-the-control-plane-a-control-agent-per-account.md`).

After a reboot of the AppVM, from the coordinator's checkout:

```sh
getent passwd | grep -c agent-fabric        # every placed account is back
cat /sys/fs/cgroup/user.slice/user-<uid>.slice/memory.max   # the host's account_memory_max in bytes (12884901888 for 12G), before any persist run
loginctl show-user <login> -p Linger        # Linger=yes: its user manager, and the control agent, run without a login
bin/fabric-ctl all ping                     # every account answers within seconds (docs/adr/ADR-029-the-control-plane-a-control-agent-per-account.md)
```

The first reboot on `develop-qzapp` is recorded, when it happens, in
`docs/live-checks/2026-09-17-control-plane.md`.
