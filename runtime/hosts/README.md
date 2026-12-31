# Hosts: from a bare machine to agents living on it

A host is a machine the fabric's accounts live on. The hosts registry is
the operator repository's (ADR-045 step D):
`~/projects/blueteam-fabric/runtime/hosts/registry.json`, edited there and
merged in blueteam-fabric. Its shape is the engine's,
`runtime/hosts/schema/hosts.schema.json`. The registry is
fabric-coordinator's to write (ADR-010, `policies/AUTHORITY.md`).

This runbook is what the second host, `fabric-h2`, actually took between
2026-11-11 and 2026-11-29: an AlmaLinux 10 VM, reached over ssh from the
coordinator's host, develop-qzapp. Where a step is not built, it says so
and names the job or PR that builds it. Each step names its live check,
under `docs/live-checks/` in blueteam-fabric
(`~/projects/blueteam-fabric/docs/live-checks/`).

Who runs each step:

- **the owner**: anything as root, anything that needs a terminal, and
  anything that needs a credential only the owner holds;
- **the coordinator**: fabric-coordinator, the `user` login on
  develop-qzapp, in its own fabric checkout;
- **a contributor**: a role that builds a missing piece on its own branch.

On fabric-h2 the coordinator ran several root steps (the packages, the
host settings) through the operator's passwordless `sudo -n`, once the
owner had granted it. The steps below say which hand ran each one there.

`<host>` is the registry id, which is the host's short hostname. `<op>` is
the operator login there (`operator-fabric-h2` on fabric-h2
since j1216; `op` before). `<address>` is the address
the coordinator reaches it on (`192.168.200.79` for fabric-h2).

## 1. The machine

1. **The VM, and the OS on it.** The owner, or an agent that holds a
   copy of the hypervisor's API token (`platform-ops-<project>` or
   devex-tooling), on a contract the coordinator writes and an owner's
   word for that piece of work, behind ADR-074's fence (§5 rules 4, 5
   and 7; devex-tooling's copy is still in its store, ADR-074 §8). For
   fabric-h2, devex-tooling made VM 101 through the Proxmox API (its j320),
   and the owner installed AlmaLinux 10.2 (x86_64_v2) on its console, with
   the hostname `fabric-h2` and an operator login `op` in `wheel`.
   - Check: `hostname -s` on the console prints the id the registry will
     use.
   - Live check: `2026-11-11-fabric-h2-registered.md`.
2. **A fixed address.** The owner reserves the host's address on the
   network's DHCP server. For fabric-h2 this was not read back from the
   DHCP server.
   - Check: `ip -4 addr` on the host.
   - Live check: `2026-11-11-fabric-h2-registered.md`.
3. **The coordinator's ssh key on the operator.** The owner, in the
   coordinator's login, types the operator's password once:

   ```sh
   ssh-copy-id <op>@<address>
   ```

   - Check: the host-key pin and `fabric-host <host> check` in step 7.
   - Live check: `2026-11-11-fabric-h2-registered.md`.
4. **Passwordless sudo for the operator.** The owner, as root on the
   host: `/etc/sudoers.d/agent-fabric-<op>` holding
   `<op> ALL=(ALL) NOPASSWD: ALL`, owned `root:root`, mode `0440`, then
   `visudo -c`.
   - Check, once the entry exists (step 7):
     `fabric-host <host> run -- sudo -n true` exits 0.
   - Live check: `2026-11-11-fabric-h2-registered.md`.

## 2. The operator's checkout and the fleet's Python

5. **The operator's checkout.** As the operator, on the host (over ssh).
   The fabric is public, so https needs no key. If the host has no git
   yet, `sudo dnf install -y git-core` first. How fabric-h2's checkout was
   first made is not recorded; this is the clone the account steps use.

   ```sh
   git clone https://github.com/BlueTeam-OU/agent-fabric.git ~/projects/agent-fabric
   ```

   - Check: `git -C ~/projects/agent-fabric log -1 --format=%h`.
   - Live check: `2026-11-11-fabric-h2-registered.md` (the checkout at
     `e124a0f2`).
6. **The fleet Python pin.** Root, with the host's own `/usr/bin/python3`
   (ADR-040). The owner, or the coordinator through the operator's
   `sudo -n` once step 4 holds:

   ```sh
   sudo /usr/bin/python3 ~/projects/agent-fabric/tools/fabric/python_pin.py install
   ```

   AlmaLinux's own python3 is 3.12, below the fleet's floor. The pin is
   the Python every fabric tool runs, at `/usr/local/bin/fabric-python`.
   Without it `fabric-host` and the host worker refuse to run.
   - Check: `/usr/local/bin/fabric-python --version` prints the version in
     `runtime/python.json` (`Python 3.14.9` on fabric-h2), and
     `python_pin.py check` exits 0.
   - Live check: `2026-11-11-fabric-h2-registered.md`.
   - **Then the OpenTimestamps client** `fabric-sign` stamps every
     signature with (ADR-057 §5 rule 9), root, from that pin:

     ```sh
     sudo /usr/local/bin/fabric-python ~/projects/agent-fabric/tools/fabric/provisioning/install_ots.py
     ```

     It builds `/usr/local/share/fabric-ots-venv` from hash-pinned
     wheels. It never touches `/usr/local/share/opentimestamps-venv`,
     which the shared-key wrapper runs from. Without it every account's
     `fabric-sign ready` fails at step 3 and bootstrap writes no working
     copy's signing settings.
     - Check: it prints `opentimestamps-client <version> installed to
       /usr/local/share/fabric-ots-venv`, and a second run
       `already in place`.
     - Not measured yet: no host has run it against the real wheels.

## 3. The registry entry

7. **Read the host keys, write the entry, check it.** The coordinator.
   - Read the keys three ways, and require that all three agree:
     `ssh-keyscan <address>`, a second scan from another agent if one is
     at hand, and `/etc/ssh/ssh_host_*_key.pub` read as the operator over
     the session step 3's key opened.
   - Add the entry on a branch. Its fields:

     | field | what it holds | fabric-h2 |
     |---|---|---|
     | `platform` | os-release's ID, as the schema lists it | `almalinux` |
     | `ssh` | the coordinator's ssh destination for the operator; `null` only for the coordinator's own host | `operator-fabric-h2@192.168.200.79` (was `op@…` until j1216) |
     | `operator` | the login with sudo and the checkout; on a host of more than one agent, `operator-<host id>` (ADR-010 rule 14) | `operator-fabric-h2` (was `op`) |
     | `fabric` | the operator's checkout | `~/projects/agent-fabric` |
     | `sshd` | `address`, `port`, and `host_keys`: the three public keys read above (ADR-048 rule 5) | the LAN address, port 22 |
     | `interweave_address` | the literal IP other hosts' profiles dial for accounts placed here (ADR-064 rule 1) | `195.69.140.18`, a public forward to the VM |
     | `interweave_admit` | who the host's firewall admits on the roster's port range: `any`, or the coordinator's host's address as this host sees it | `any`, on the owner's word |
     | `operator_key` | the public half of the operator's signing key; written by `fabric-ctl keygen` in step 13, absent until then | |

   - Check against the branch's registry, before it merges:

     ```sh
     AGENT_FABRIC_HOSTS_REGISTRY=~/projects/blueteam-fabric/runtime/hosts/registry.json ~/projects/agent-fabric/bin/fabric-host <host> check
     ```

     It prints `host <host>: answers as <host>` and exits 0. Before the
     entry, the same call prints `hostexec: unknown host '<host>'` and
     exits 1. `AGENT_FABRIC_ROOT` does not reach hostexec; the variable
     above does.
   - Check the pin on the host itself, as the operator, against the
     branch's registry: `fabric-ssh-hosts check <host>` prints `match`.
   - Open the PR and merge it (`fabric-git-rules` for the arming rules).
   - Live check: `2026-11-11-fabric-h2-registered.md`.

## 4. What the host needs before an account

8. **Host packages.** Root. On fabric-h2 the coordinator ran them through
   the operator's `sudo -n`. The list is the platform's:

   ```sh
   fabric-host <host> run -- bash -c 'cd ~/projects/agent-fabric && runtime/provisioning/platform/packages.sh <platform>'
   ```

   On AlmaLinux, gh is in EPEL, so EPEL comes first:
   `sudo dnf install -y epel-release && sudo dnf install -y <the list>`.
   `packages.sh --operator` adds the operator's own tools (kitty).
   fabric-h2 took the list without them.
   - **paperkey is not packaged on AlmaLinux.** It is left out of the
     list and built by one command, as the operator, after the list:

     ```sh
     /usr/local/bin/fabric-python -I ~/projects/agent-fabric/runtime/provisioning/platform/build_paperkey.py
     ```

     - It fetches upstream `paperkey-1.6.tar.gz` and its `.sig`. Their
       SHA-512 must equal Fedora dist-git's `sources` at a pinned
       commit, and the signature must verify against the key Fedora
       ships there (primary `7D92FD313AB6F3734CC59CA1DB698D7199242560`),
       in a throwaway GNUPGHOME. Two independent sources, or nothing is
       built and dnf is never asked.
     - gcc and make go in a dnf transaction of their own, and exactly
       what it added is removed by name afterwards, also when the
       build fails (`dnf history undo` refuses when the transaction
       also upgraded glibc).
     - Already installed at the pinned version: it says so and exits 0
       with nothing changed. Its header is the contract.
     - Without paperkey no store on the host has a recovery copy
       (step 13).
   - Check: `new_agent.py`'s step 0 audit names any missing tool, and
     for paperkey on AlmaLinux the command above.
   - Live checks: `2026-11-29-fabric-h2-operator-key.md` (step 1),
     `2026-12-04-fabric-h2-paperkey-recovery-copy.md` (the hand build
     the script replaces), `2026-12-06-fabric-h2-build-paperkey.md`
     (the script, from main).
9. **The firewall and the reserved ports.** Root, through the operator's
   `sudo -n`; the coordinator ran it on fabric-h2. The step reads
   `interweave_admit` from the registry. It reserves the roster's port
   range from the kernel's ephemeral ports, and it opens that range in
   firewalld, live and permanent:

   ```sh
   fabric-host <host> persist
   ```

   - **Not fixed: `persist` refuses a host with no placements**
     (`no placements on <host>`, exit 2), and then runs neither of its
     two steps, although only the account step needs a placement. The fix
     went to python-dev as j1127. Until it lands, a new host runs the
     host-settings step alone, the exact line `persist` would run:

     ```sh
     fabric-host <host> run -- sudo -n /usr/local/bin/fabric-python -I @fabric/tools/fabric/provisioning/persist_host_settings.py
     ```

   - Check: the output, exit 0:
     - `net.ipv4.ip_local_reserved_ports: 47100-47199 added, now 47100-47199`
     - `/etc/sysctl.d/90-agent-fabric-interweave.conf: written`
     - `firewall: 47100-47199/tcp admitted in zone public, live and permanent (from any)`

     - since #739, a fourth line for the journal: `journal: …` with
       `/var/log/journal/<machine-id>` open (step 19). On a checkout
       before #740 it says `did not open` and exits 1 until the flush.

     A second run prints "already" for each, with exit 0. As root,
     `firewall-cmd --list-ports` and `firewall-cmd --permanent --list-ports`
     both read `47100-47199/tcp`. From outside the provider's network, a
     port in the range with no listener answers `ECONNREFUSED`, where
     before it answered `EHOSTUNREACH`.
   - Not measured: that the settings survive a reboot. fabric-h2 has not
     been rebooted since.
   - Live checks: `2026-11-14-fabric-h2-public-forward.md` and
     `2026-11-27-fabric-h2-public-forward.md` (the provider's forward),
     `2026-11-28-fabric-h2-firewall-admits-the-range.md` (this step).
10. **The managed settings (ADR-043).** The owner, as root, because
    ADR-043 option 1 makes this root install the owner's. Read the sha
    from the remote, never from the checkout (ADR-043 rule 9):

    ```sh
    fabric-host <host> run -- bash -c 'cd ~/projects/agent-fabric && git pull -q --ff-only'
    fabric-host <host> run -- git -C /home/<op>/projects/agent-fabric ls-remote origin refs/heads/main
    fabric-host <host> run -- gh release download <tag> -R <owner>/<repo> -p <asset> -D <dir>
    fabric-host <host> run -- sudo -n /home/<op>/projects/agent-fabric/bin/fabric-managed install --sha <that sha> --plugin-archive <dir>/<asset>
    ```

    - The third line fetches, as the operator's login, the session-channel plugin's release archive, which the
      managed settings load from a root-owned marketplace (ADR-043 rules 1 and 3). The tag, the repository and the
      asset are the carrier pin's `current` build (`runtime/interweave/release.json`), and the install's refusal
      prints the exact line when the archive is missing. Root trusts the file only at the pin's size and SHA-256.
      Once the pinned version is in place, `--plugin-archive` may be left out. The marketplace install is made only
      from a main that carries #832 (ADR-043 rule 1): its first session withdraws the accounts' user-scope record.

    - After ADR-045 step D the engine's main keeps no `operator/`, and the install also takes the operator
      repository's main, read the same way from its remote. Without `--operator-sha` it refuses, exit 2,
      before anything is written:

      ```sh
      fabric-host <host> run -- bash -c 'cd ~/projects/blueteam-fabric && git fetch -q origin'
      fabric-host <host> run -- git -C /home/<op>/projects/blueteam-fabric ls-remote origin refs/heads/main
      fabric-host <host> run -- sudo -n /home/<op>/projects/agent-fabric/bin/fabric-managed install --sha <engine sha> --operator-sha <that sha> --plugin-archive <dir>/<asset>
      ```

      The snapshot is then named by both shas, `fabric-<engine>-<operator>`, in the lines below too.
    - Without the managed-settings install, `new_agent.py` stops at step 2, before claude is
      installed, even with `--no-claude-account`.
    - The install prints `installed: managed settings in force from fabric-<sha>`
      (`fabric-<engine>-<operator>` after ADR-045 step D).
    - Check: `fabric-host <host> run -- /home/<op>/projects/agent-fabric/bin/fabric-managed check`
      prints `managed settings: in force (fabric-<sha>)`, exit 0. `drifted` also stops step 2 for an
      account that still needs claude installed. Re-run the install after
      main moves the managed template or the guard snapshot.
      `fabric-ctl <login> status` prints `managed DRIFTED` for an account
      on such a host.
    - Live check: none of its own. The owner ran it on 2026-11-29, at
      `ea9eff5dd`. `2026-11-29-two-host-read-back-control.md` reads back
      the snapshot as `managed DRIFTED` later the same day, after main
      had moved on.

## 5. The operator's own store and signing key

11. **The operator's identity and store (ADR-038, ADR-069 A
    2026-11-29).** The coordinator, after a by-hand pull of the operator's
    checkout:

    ```sh
    python3 tools/fabric/store_enroll.py <op> --host <host> --born-now
    fabric-secrets provision identity <op> --host <host>
    ```

    - It makes the operator's key on the host, certifies it, and seeds its
      store `BlueTeam-OU/fabric-agent-<agent id>` through the coordinator.
      On fabric-h2 this was the first enrolment over the ssh backend on an
      EL host. It ran with no porting failure.
    - `store_enroll.py` writes `identities/keys/` into the coordinator's
      operator clone, `~/projects/blueteam-fabric/identities/keys/`, not a
      worktree. Move the files to a blueteam-fabric branch, then commit,
      open the PR and merge (#730 for fabric-h2, from the engine's
      `operator/` before step D).
    - `provision identity` writes `AGENT_LOGIN` and `AGENT_HOST`. No
      `share` and no issued API key: the operator is not an agent.
    - Live check: `2026-11-29-fabric-h2-operator-key.md` (steps 3, 4).
12. **The operator's deploy key on its store.** The operator makes an ssh
    key at `~/.ssh/id_ed25519` (the record does not say how, or whether it
    has a passphrase), and GitHub's host keys from
    `runtime/provisioning/github-host-keys` go into its `known_hosts`. Then
    the coordinator adds the key, read-write, to that one store repository:

    ```sh
    gh repo deploy-key add <the operator's id_ed25519.pub> --repo BlueTeam-OU/fabric-agent-<agent id> --allow-write
    ```

    - The owner must allow deploy keys at the enterprise, once. Before
      that, gh refuses with HTTP 422, "Deploy keys are disabled for this
      repository".
    - Live check: `2026-11-29-fabric-h2-operator-key.md` (step 5).
13. **Sync and `fabric-ctl keygen`.** As the operator, on the host, once
    step 11's PR has merged and its checkout is pulled to it:

    ```sh
    ~/projects/agent-fabric/bin/fabric-secrets sync
    ~/projects/agent-fabric/bin/fabric-ctl keygen
    ```

    - Before the merge both refuse with `agent … is not yet on the
      fabric's main (lineage.json at origin/main)`, and write nothing.
    - `fabric-secrets sync` lists the shared names as missing. That is by
      design.
    - `keygen` prints `fabric-ctl: signing key made — private half in this
      login's store (FABRIC_CONTROL_SIGNING_KEY), public half in
      /home/<op>/projects/blueteam-fabric/runtime/hosts/registry.json
      (operator_key of <host>)`. The registry it writes is the operator's
      own blueteam-fabric clone. The coordinator
      copies that one `operator_key` line onto a branch and merges it
      (#731 for fabric-h2). Then the operator's checkout is reset to
      clean.
    - Every control daemon then accepts this key for every action op on
      every account (ADR-069 A 2026-11-29).
    - Check: a script, run as the operator, that prints verdicts only and
      never a key. It signs a request with the stored key and verifies the
      signature against the registry's `operator_key` (`True`), then
      against an unrelated fresh key as the control (`False`). The script
      is not in the tree.
    - **The store's recovery copy**, once paperkey is on the host
      (step 8), as the operator:
      `~/projects/agent-fabric/bin/fabric-secrets store recovery-copy`.
      - It commits `recovery/<agent id>.key.gpg` into the operator's
        store, encrypted to the owner's recovery key. It prints only the
        path. It runs inside a model session, because nothing secret
        reaches the output.
      - Without it, a lost host means `fabric-ctl keygen --force` on its
        rebuild, then a new registry commit.
    - **The paper copy for the owner's hand** is the owner's to make. In
      a terminal on the host, as the operator:
      `~/projects/agent-fabric/bin/fabric-secrets store paper`.
      - It refuses inside a model session (`CLAUDECODE` is set). The
        sheet goes to paper, never to a file in a repository or a
        message.
    - Live checks: `2026-11-29-fabric-h2-operator-key.md` (steps 6, 7,
      and the read-back), `2026-12-04-fabric-h2-paperkey-recovery-copy.md`.

## 6. The ssh the Fleet Deck enters accounts by

14. **ADR-048's ssh staging, off Qubes (rule 6, A 2026-12-01).**
    `tools/fabric/provisioning/ssh_host.py` (#737) stages the sshd drop-in,
    each placed login's keys file and the operator's under
    `/etc/agent-fabric-ssh/` and applies them with a lockout guard. The
    Qubes script, `ssh-operator.sh`, run here would cut off the
    coordinator's ssh. Root runs it through the operator's sudo, in this
    order:
    - moveto's `enter` first: `sudo runtime/provisioning/moveto/install.sh`
      in the operator's checkout; `provision` refuses without it.
    - `--dry-run` as the operator, no root: it prints every file, the
      `AllowUsers` line and the address sshd will listen on.
      `--from` is the network the coordinator's address is drawn from,
      as this host sees it (ADR-048 rule 1, A 2026-12-13): read the
      address from `$SSH_CLIENT`'s first word in a
      `fabric-host <host> run`, never a note's, and pass the network
      the owner names for it (fabric-h2: `10.10.10.0/24`; the address
      was .3 on 11-11, .2 on 12-01, .3 again on 12-13). `--from`
      takes a CIDR network since #886; its proof accepts a fresh
      login from any address in it.
    - The real run, as root. While it waits (300 s by default) the
      coordinator's host logs in as the operator once more
      (`fabric-host <host> check`); without that login it puts the old
      configuration back. After it, passwords, gssapi and every key in an
      account's own `~/.ssh/authorized_keys` stop working on that host.
      The host's console is the way in left if both are lost.
    - Until it has run, `new_agent.py` step 9b says
      `9b. ssh: <host> pins an sshd but has no ADR-048 staging …` and
      skips (#732).
    - Live check: `2026-12-01-fabric-h2-sshd-off-qubes.md` (proved and
      kept; publickey only, pin matches; the deck's pane entered later the
      same night, step 20).

## 7. The accounts

15. **Each account, by `new_agent.py`.** The coordinator, with
    `--host <host>`. `runtime/provisioning/README.md` ("On another host")
    has the whole sequence: the placement, the runs with exit 3 between
    merges, the roster row, and the hand-run steps. Before each run, pull
    the operator's checkout by hand (step 21).
    - Live check: `2026-11-29-two-host-read-back-data.md` ("Setup that the
      run needed").
16. **Its roster row, with `host` (#729, #735).** The coordinator. Step 7d
    writes the account's row on the far host, and the run ends open
    (exit 3) with the line
    `roster row of <login> needs the coordinator's countersignature: the row is <path> on <host>; …`.
    The row names its `host` already: step 7d writes the far host's
    registry id, read from the worker's own host name, and fails the step
    on a host the registry does not hold; a row for the coordinator's host
    has no `host` key (#783). The coordinator adds nothing before the
    countersignature. The fetch below is this runbook's.

    ```sh
    fabric-host <host> run -- cat /home/<op>/.local/state/agent-fabric/new-agent/roster-row-<login>.json > row.json
    gzcoord-carrier roster-admit row.json --port <a port in 47100-47199 that no row holds>
    ```

    - `roster-admit` countersigns `host` with the row and replaces
      `runtime/interweave/roster.json`. It refuses a port, login, agent id
      or PeerId that another row holds, and a port outside the range.
    - Commit the roster, open the PR and merge it (#735 for fabric-h2, at
      port 47132). Then re-run `new_agent.py`: it prints
      `7d. roster row valid` and
      `7e. agent-fabric-agentd and the carrier's units started`.
    - Live check: `2026-11-29-two-host-read-back-data.md`.
17. **Re-render every running carrier after a roster change.** A
    daemon started before the row merged keeps its old config. The
    coordinator runs `fabric-ctl all upgrade fabric`: since #727
    (merged 2026-11-29) it re-renders every running carrier whose roster
    changed and restarts its daemon, the coordinator's own last (ADR-029
    rule 18). By hand, as the account, for one the upgrade skipped:

    ```sh
    gzcoord-carrier render-config --write ~/.config/interweave/profiles/gzcoord/config.yaml
    systemctl --user restart interweave-daemon@gzcoord.service
    ```

    - Check: the config's diff adds the new row's PeerId to
      `allowed_peers` (what ends the `peer-untrusted` refusal) and its
      dial to `peers`
      (`/ip4/<interweave_address>/tcp/<port>/p2p/<PeerId>`), and the
      carrier logs `up as <host>/<login>, profile gzcoord, <n> valid roster row(s)`.
      Before it, a control send to the new account is refused as
      `peer-untrusted`.
    - On 2026-11-29 the coordinator's own carrier was re-rendered by
      hand, before #727. After #727 the second upgrade re-rendered the
      others: python-dev-01 read its own config and daemon back (one
      account, the rest unread). The upgrade table does not yet print
      the re-render (#738, open).
    - Live checks: `2026-11-29-two-host-read-back-data.md` (by hand),
      `2026-11-29-two-host-read-back-control.md` ("After #727").
18. **Persist the placements.** The coordinator, once the placement has
    merged: `fabric-host <host> persist`. It runs both steps: linger for
    every placed login, then step 9's host settings again. On fabric-h2
    `new_agent.py` step 1 already printed `persisted across reboot
    (linger)`.
    - On fabric-h2, 2026-11-29 (after #739): the host settings (sysctl,
      firewall) reported `already`, and no linger line was printed; the
      journal step reported it did not open
      `/var/log/journal/<machine-id>`, and one `journalctl --flush` by
      hand did (step 19).
    - Live check: `2026-11-29-fabric-h2-account-journal.md`.

## 8. The read-back

19. **The two-host read-back, data and control (ADR-069 rule 2).** The
    coordinator, with a throwaway account on the new host (on fabric-h2,
    `fabric-probe-h2`, role python-dev, `--no-claude-account`). In order:
    1. The control: the new host cannot reach the relay. As the account:
       `curl -s -o /dev/null -w %{http_code} -m 5 http://127.0.0.1:8765/`
       prints `000` and exits 7 (connection refused).
    2. One message each way. From the coordinator,
       `gzcoord-send … --force` to `<host>/<login>` (`--force` because the
       throwaway runs no session). From the account on the far host, one
       message back to the coordinator. Each side's
       `gzcoord-carrier status` then counts `received: 1`,
       `receipts_in: 1`, `receipts_out: 1`, and nothing `outstanding`.
    3. Control: `fabric-ctl <login> status` prints the account's row with
       `ok`. The account's agentd log shows `answered … (via
       interweave)` for each inline read, and no `dropped a message from
       a PeerId the roster does not hold`. A read answered beside the
       loop (`BESIDE_LOOP_OPS` in `agentd.py`: disk, gateway, …) and an
       action log `answered` with no tag; an action's tag is on its
       `started … (via interweave)` line. Step 1 is what shows they came
       over InterWeave.
    - Running as the account: `fabric-host <host> run --as <login>` sets
      `XDG_RUNTIME_DIR` (and the user bus) since #739, so
      `gzcoord-carrier status` and `systemctl --user` work as written.
    - The account's own journal: `fabric-host <host> persist` (step 18)
      writes journald's drop-in and makes `/var/log/journal` (#739), then
      restarts and flushes journald (#740, read from the code; not yet run
      on a host), so `journalctl --user` works as the account. A restart alone leaves journald on `/run`: an
      operator checkout from before #740 says `did not open
      /var/log/journal/<machine-id>`, and one
      `fabric-host <host> run -- sudo -n journalctl --flush` opens it.
      Until then, read as root:
      `fabric-host <host> run -- sudo -n journalctl _UID=<uid>`.
      fabric-h2's clock is local time, UTC+4.
    - Live checks: `2026-11-29-two-host-read-back-data.md` (data both ways;
      control failed, fixed by #736),
      `2026-11-29-two-host-read-back-control.md` (control answered) and
      `2026-11-29-fabric-h2-account-journal.md` (`--as` and the journal).

## 9. The Fleet Deck

20. **A tab for each account on the host.** Three things, in this order:
    - **The harness binary on the host, as root.** Every account's
      `agent-fabric-harness.service` starts only when
      `/usr/local/bin/agent-fabric-fleetdeck` exists
      (`ConditionPathExists`). Without it the tab's harness pane prints
      `moveto: no harness unit here` and closes. Install it with
      `sudo python3 -I tools/fabric/provisioning/install_fleetdeck.py
      --from <binary>` in the operator's checkout, copying the binary the
      coordinator's host runs (`scp` as the operator). Then run
      `systemctl --user start agent-fabric-harness.service` as each
      placed account (`fabric-host <host> run --as <login>`). The binary
      links only libc, libm and libgcc; the host's glibc must be at
      least the one the binary needs (`objdump -T`). fabric-h2 took the
      same 0.10.0 binary on 2026-12-01: glibc 2.39 on both hosts.
    - **The host's sshd, step 14.** The deck enters an account on another
      host by ssh only, through moveto (#734).
    - **The deck, by the owner, from an ordinary terminal (not a pane),
      no sudo:** `cd ~/projects/herdr && git pull --ff-only &&
      fleet-deck/install`, then `fleet-deck restart`. The install hands
      over the server alone. The controller that makes the tabs keeps
      running on the old code, and keeps the old tab list, until it is
      restarted. agent-fabric-fleetdeck#65 makes one tab per placed
      login on every host.
    - Live check: `2026-12-01-fabric-h2-sshd-off-qubes.md` (the sshd,
      and the tab end to end).

## 10. Upkeep

21. **Pull the operator's checkout by hand.** The coordinator.
    `fabric-ctl all upgrade fabric` upgrades the accounts, but it does not
    reach the far host's operator. Pull it after every upgrade, and before
    every step on that host:

    ```sh
    fabric-host <host> run -- bash -c 'cd ~/projects/agent-fabric && git pull -q --ff-only'
    ```

    - Check: `fabric-host <host> run -- git -C /home/<op>/projects/agent-fabric log -1 --format=%h`
      prints main's sha. On 2026-11-28 fabric-h2's checkout was found 1476
      commits behind.
    - An account the control plane cannot yet reach (before step 16's row
      and step 17's re-render) is not upgraded either. Pull its clone as
      the account, and restart its agentd as the account:
      `systemctl --user restart agent-fabric-agentd`.
    - Live checks: `2026-11-28-fabric-h2-firewall-admits-the-range.md`,
      `2026-11-29-two-host-read-back-control.md`.
22. **Re-install the managed settings when they drift.** The owner, as in
    step 10, whenever `fabric-managed check` on the host is not `in force`.
    Live check: none of its own (step 10).
