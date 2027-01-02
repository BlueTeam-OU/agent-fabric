# Provisioning — what an agent account needs from the control plane

An agent is a Linux login. Giving a role its own account is a host
action, and most of it is the deployment's (SSH and forge credentials,
commit signing, the toolchain of the projects it will work on, data
areas): that runbook lives with the deployment. This is the part that is
the control plane's, the same for every deployment and every project.

## The layout every account has

```text
~/projects/
├── CLAUDE.md                 workspace instructions: one line and an import
│                             of agent-fabric/CLAUDE.md (written by bootstrap)
├── .claude/settings.json     the hooks, wired to the checkout below (bootstrap)
├── agent-fabric/             this repository — a checkout per account
└── <working copy>/…          the managed repositories the account works in
```

The account name identifies the agent (`bin/fabric-whoami`); the
directory it stands in identifies context, never identity.

## The steps, per account

**One command does all of it** (fabric-coordinator, from its own login),
run again after each merge it waits on: a new login runs it two or three
times ("On another host" below has the order). It has two halves: the orchestrator, `new_agent.py`, runs where the
coordinator is and keeps what only the coordinator holds — the
registries, its own store (the account's parent, ADR-038), the API keys; the host half,
`new-agent-worker.sh`, runs on the host the account lives on
(blueteam-fabric's `runtime/hosts/registry.json`; `--host` places a new account) through
`runtime/hostexec/` — directly on this host, over ssh to any other — in
two phases around the secrets step. The host names itself and is
refused if it answers as anything but its registry id. The host half
starts with a host audit: the tools the fabric itself calls (git, gh,
node, npm, python3, jq, gpg) are checked and a missing one is named with
its package. On a Qubes AppVM, which keeps only `/home` and `/usr/local`
across a reboot, that package is the TemplateVM's; off Qubes it is the
host's own, and a tool the platform has no package for is named with the command that
builds it (paperkey on AlmaLinux: `platform/build_paperkey.py`), or
"install by hand" where there is none. The account's own tools go
under its `~/.local`.
What a project needs beyond that is the project's to say —
`projects/<id>/integration/provisioning/host-check.sh`, run on the host
for each `--project`:

```sh
python3 tools/fabric/new_agent.py <login> <role> (--claude-account <slug> | --no-claude-account) [--host <id>] [--project <id>]... [--surname <Surname>] [--no-signing-key] [--dry-run]
python3 tools/fabric/new_agent.py <login> --human [--host <id>] [--dry-run]   # a person's login (ADR-044)
python3 tools/fabric/new_agent.py <login> <role> --claude-account <slug> --project <id> --project <id>
python3 tools/fabric/new_agent.py <login> <role> --claude-account <slug> --host <host-id> --project <id>   # on another host
python3 tools/fabric/new_agent.py <login> <role> --no-claude-account --project <id>   # the broker path only
```

The Claude account it starts on is a template in the coordinator's store
(`bin/fabric-accounts templates`), checked before any account is made,
its token written into the new store before the first sync, and its
fingerprint compared in step 10 (ADR-031).

`--surname <Surname>` claims the agent's surname (agent-fabric ADR-056
rule 4): it must be on blueteam-fabric's `identities/personas/surnames.json` and unclaimed in
blueteam-fabric's `identities/personas/claims.json`, checked before anything is made, the
dry run too. Once step 5 has given the account its agent id, the claim
`{surname, first_name: null}` is written into the operator checkout's (~/projects/blueteam-fabric)
`claims.json` (5a) and the surname marked taken (`taken_by`) in
`surnames.json`, both uncommitted: fabric-coordinator commits them with
blueteam-fabric's `identities/keys/`. The agent chooses its sex and then a first name of
that sex itself (rules 5-6); `fabric-persona` names it "AI <Surname>,
<role>" until then.

Step 12 registers the signing subkey on GitHub and needs
`admin:ssh_signing_key` on the operator's gh token. So, before anything is
made (the dry run too, never for a human), the token's scopes are read from
the `X-OAuth-Scopes` header of `gh api -i user` (the token is never printed)
and, when the scope is missing, unreadable or not stated (a fine-grained or
app token), one paragraph says so and names the fix (`gh auth refresh -h
github.com -s admin:ssh_signing_key`, and the new token stored as `GH_TOKEN`,
as `fabric-secrets sync` rewrites gh's config from it). It never refuses the
run.

Every step is `must` (a failure stops the run, named; nothing after it
runs), `probe` (a question) or `best_effort` (one warning) —
`tests/test_new_agent_cli.py` runs the whole sequence against fakes on both
backends and injects a failure at each `must`. Idempotent — every step is checked before it is done, so it is also how
an account that came out short is completed. In order: the Linux account
(home 700, the shared-cache group, persisted across the host's reboot —
linger, and on Qubes the record snapshot under `/rw`,
`persist_accounts.py`); the home skeleton, then `claude` and `ori`
installed as the account the way their vendors say (`claude.ai/install.sh`
at the version the fleet pins in `runtime/claude-code/harness.json`, so a
new account starts where the others are (agent-fabric ADR-009); `--claude`
overrides it with a version, `stable` or `latest`, and with no pin
readable it is the vendor's latest; a build at or past 2.1.287, `stable` or `latest`
is refused while the host's managed settings are not in force, as
`fabric-ctl … upgrade claude` refuses it (agent-fabric ADR-043 rule 6), and a
build the account already has installs nothing and is not asked about — and `openrouter.ai/labs/ori/install.sh`; an installer that fails
fails the script, nothing is copied from another account); GitHub's host key in
`known_hosts`; `~/projects/agent-fabric` over https (the fabric is
public; the account has no key yet) — or, when the account already has
one, that clone fast-forwarded to `origin/main`, and refused when it is
off `main`; its key and store —
`python3 tools/fabric/store_enroll.py <login> --born-now`, made on its host and certified by
the coordinator — filled by the coordinator as its parent
(`fabric-secrets provision identity`, `share`, then `issue-key
openrouter` and `issue-key openai` **once each**: a key of the account's
own on each API; presence in its store is the check) — then, first, the
operator's `origin/main` (fetched by the parent) handed to the account as a git
bundle that seeds `~/projects/blueteam-fabric` (`operator_checkout.py bundle |
operator_checkout.py seed`; a clone already there is left alone, a human is not seeded):
`take-bundle` reads the store's writers from that clone, and step 6c makes it over SSH
only with the key the store's bundle brings — then the store handed to
the account as a bundle (`store child-bundle | store take-bundle`: its
SSH key is in that store, so it cannot pull it yet) and its first sync,
as the account, without a pull (`sync --no-pull`); every
`--project` cloned as the account over SSH from the remote the registry
names, and a clone already there (step 4's https one) has its origin set to
that remote — the fabric's own clone too when agent-fabric is not a
`--project` (the worker is given its registry remote, `--fabric-remote`); the provider of its first launch recorded (6b,
`provisioning/launch_record.py`: a blueteam-fabric `routing/profiles.json` layer's
`launch_provider` when one names it, else `anthropic` with a Claude
account, `openrouter` with `--no-claude-account`; a record already there is
kept); `bootstrap.sh`; `bin/fabric-role bind <role>`; the account's way onto the
channel, none of it through the relay (7c-7e, `provisioning/carrier_step.py`): the pinned
carrier release installed as the account, its roster row (valid in its clone, or written to
`~/.local/state/agent-fabric/new-agent/roster-row-<login>.json` of the operator, on the host the account is placed on, for
fabric-coordinator to `gzcoord-carrier roster-admit` and merge: the run then ends with exit 3
after every other step, and its re-run starts the units; exit 3 too when its key is not yet on origin/main (`roster-row` refuses with its own status 4, `gzcoord-carrier roster-row`'s "no committed key": commit and merge blueteam-fabric's `identities/keys/`; no row file
is written then) or the account has no user manager yet, `loginctl enable-linger`), and agentd and the carrier's units started in the account's user manager; the toolchain each
project's lockfile declares (pnpm under `~/.local`, `pnpm install`,
`npm ci`, a venv); on a host whose registry entry pins an `sshd` (said and skipped where the staging path is absent; any other staging goes to the script, whose refusal stops the run), the
account joined to the operator's ssh (9b, `provisioning/ssh_add_login.py`:
`AllowUsers` and its root-owned keys file, from the staging
`ssh-operator.sh` made, or, off Qubes, `ssh_host.py provision` made under `/etc/agent-fabric-ssh` — a host the coordinator
reaches over ssh, fabric-h2 — no reboot; ADR-048, A 2026-11-11); then verification (`fabric-secrets status`, `gh`, SSH
to every origin, the git identity, `launch --print` on both providers)
and the short list of what only a person at a terminal can do: the GPG
secret key (a passphrase prompt; on a terminal new-agent does it itself
as its last step, 11 — the coordinator's gpg exports the key its git
config signs with, the account's imports it on a pipe, pinentry asks the
passphrase, the ownertrust is set and a test signature as the account
proves it, and `fabric-sign ready openpgp` as the account; with no terminal the same step runs for a key
stored without a passphrase (gpg-agent's `keyinfo` protection column `C` on every keygrip, ADR-057 rule 11), and for a
protected key the run ends exit 3 naming the owner's terminal line; with `--no-signing-key`, the closing
names `python3 tools/fabric/new_agent.py --signing-key-only <login>`, which
runs step 11 alone for the existing account at a terminal later, and the
two gpg lines as the fallback), `~/.claude/.credentials.json` for the
plain-claude path (a credential copy a classifier refuses an agent), and
the workspace-trust dialog at the first interactive launch. It was
written on 2026-09-15 after two accounts walked by hand came out short —
a missing binary, a root-owned `~/.local/bin`, an untrusted host key, no
toolchain, and a `fill-from` that copied the coordinator's admin keys.

A **human login** (agent-fabric ADR-044) — a person's, such as the one
Fleet Deck runs on — is placed with `kinds` `human` in
blueteam-fabric's `runtime/hosts/registry.json` (merged) **before** `python3 tools/fabric/new_agent.py <login>
--human`: the kind decides what `fabric-secrets status` requires of it,
and its clone reads it there. The run makes the account, its fabric
clone, its key and store with its identity and `CLAUDE_BRIDGE_AUTH_TOKEN`
only, the hand-over and first sync; then verifies
its status and that nothing of a session is in its home. No claude or
ori, no SSH host keys, no bootstrap, no role, no Claude account, no
issued key, no signing key; moveto's sudo grant is the host operator's.

What the steps are, when done by hand:

1. **Clone agent-fabric** beside the working copies:
   `git clone git@github.com:BlueTeam-OU/agent-fabric.git ~/projects/agent-fabric`.
2. **Run bootstrap** as the account:
   `~/projects/agent-fabric/runtime/claude-code/bootstrap.sh`. It writes
   the workspace `CLAUDE.md` and `.claude/settings.json`, installs
   user-scope the capability-class agent files, the
   review class's Bash fence and the `subagent-dispatch` skill, and sets
   `core.hooksPath` on this checkout and on every registered working copy
   beside it (the attribution ban and the `.agent-fabric/` fence).
   Idempotent; re-run after pulling.
3. **Bind a role once**, as the account, from a login shell, inside its
   working copy: `~/projects/agent-fabric/bin/fabric-role bind <role>`
   (`tools/fabric/role.py`; refused inside a session). The binding lives
   under `${XDG_STATE_HOME:-~/.local/state}/agent-fabric/agents/<login>/`;
   the launcher refuses to run without one and renders the role into the
   session's system prompt. A different role later is a rebind here and a
   relaunch.
4. **Enrol the identity's secrets** (fabric-coordinator, from its own
   login): `python3 tools/fabric/store_enroll.py <login>`, then
   `fabric-secrets provision` — see "Secrets" below. After it,
   `OPENROUTER_API_KEY`, `GH_TOKEN`,
   `OPENAI_API_KEY` and the GZCoord token are in
   `~/.config/agent-fabric/secrets.env`, read by the tools that need
   them and sourced by no shell (ADR-038 rule 9), gh holds `GH_TOKEN`,
   git identity and signing are set, and `runtime/openrouter/launch` (with the `ori`
   CLI on `PATH`) runs from the working copy
   (`runtime/openrouter/README.md`). `provision share` copies only an
   allowlist of names and refuses the coordinator's own credentials
   (`*_ADMIN_KEY`, `*_PROVISIONING_KEY`, the templates, the signing key)
   even when named; a per-login name (the API keys, a port offset) has
   its own step.

The agent files (step 2) are written per account by
`runtime/claude-code/install-agent-files.sh`, which `bootstrap.sh` runs
for the launch's provider, so a `moveto` (pull + bootstrap) refreshes
them; there is no bulk installer any more (the one that existed knew
three classes and wrote stale files). `moveto/` opens a shell as another
account in its working copy.
`rename_working_copy.py <login> <old> <new>` moves a working copy and
carries the account's Claude Code history with it — transcripts, memory,
`~/.claude.json` project entry, prompt history, the binding — since all of
it is keyed by the clone's absolute path (2026-09-14: every clone renamed
from `~/projects/<login>` to `~/projects/gzapp`; a live session, or a
tree mid-work, is refused).

## On another host

The same command places an account on any host in the registry, with
`--host <id>`. The host must have been through `runtime/hosts/README.md`
first. This is the order `fabric-probe-h2` took on `fabric-h2` on
2026-11-29 (`docs/live-checks/2026-11-29-two-host-read-back-data.md` in blueteam-fabric).
fabric-coordinator runs every step from its own login unless the step
says otherwise.

1. **Pick a login no agent has had.** A login already in
   `~/projects/blueteam-fabric/identities/keys/lineage.json` is that agent: `store_enroll.py`
   reuses the id lineage records for it, so enrolling it on another host
   re-keys the existing agent's store (to move an existing agent with its key,
   see "Moving an agent" below). A new agent on another host takes a
   new login. `fabric-probe` stayed on develop-qzapp; the throwaway on
   fabric-h2 was `fabric-probe-h2`, retired 2026-12-05.
2. **The host's managed settings are in force** (ADR-043; the owner's root
   install, `runtime/hosts/README.md` step 10). Otherwise new_agent's
   step 2 stops
   before claude is installed, `--no-claude-account` included:
   `fabric-host <host> run -- /home/<op>/projects/agent-fabric/bin/fabric-managed check`
   must print `in force`.
3. **Pull the operator's checkout on that host by hand**, before every run.
   `fabric-ctl all upgrade fabric` does not reach it:

   ```sh
   fabric-host <host> run -- bash -c 'cd ~/projects/agent-fabric && git pull -q --ff-only'
   ```

4. **The first run.**

   ```sh
   python3 tools/fabric/new_agent.py <login> <role> --no-claude-account --host <host> --project <id>
   ```

   - It prints `placement: add "<login>": "<host>" to runtime/hosts/registry.json placement` (blueteam-fabric's file).
     The coordinator writes that placement in blueteam-fabric,
     `~/projects/blueteam-fabric/runtime/hosts/registry.json`.
   - Step 5 writes blueteam-fabric's `identities/keys/` (the account's certified key and
     `lineage.json`) into the coordinator's operator clone,
     `~/projects/blueteam-fabric/identities/keys/`, not a worktree. Move
     them to the blueteam-fabric branch beside the placement.
   - Step 9b says and skips a host whose ADR-048 ssh staging is absent
     (`9b. ssh: <host> pins an sshd but has no ADR-048 staging …`, #732).
     Off Qubes the staging is `ssh_host.py provision`'s, as
     `runtime/hosts/README.md` step 14 says.
   - The run ends with exit 3 (open). The account's key is not on
     origin/main yet, so `gzcoord-carrier roster-row` refuses with its
     status 4 and step 7d leaves the run open. This is read from the code:
     on fabric-h2 the first run stopped at step 9b, before #732 made it a
     skip.
5. **Merge blueteam-fabric's `identities/keys/` and the placement** in one PR (#733 for
   fabric-probe-h2). Then `fabric-ctl all upgrade fabric`, and step 3's
   pull again.
6. **The second run**, the same command. Step 7d now writes the account's
   roster row on the far host, at
   `/home/<op>/.local/state/agent-fabric/new-agent/roster-row-<login>.json`,
   and the run ends with exit 3 again, open on the row's countersignature.
7. **The roster row, with `host`.** A row for a host other than the
   coordinator's carries `host`, and `gzcoord-carrier roster-admit`
   countersigns it with the row (#729). Step 7d writes it: `host` is the
   far host's registry id, read from the worker's own host name, and a
   row for the coordinator's host has no `host` key. The coordinator adds
   nothing before the admit. Merge the roster (#735 for
   fabric-probe-h2), upgrade, and pull the operator's checkout.
8. **The third run**, the same command. It prints `7d. roster row valid`
   and `7e. agent-fabric-agentd and the carrier's units started`, and
   exits 0.
9. **Re-render every running carrier** that must reach the new account:
   `fabric-ctl all upgrade fabric` does it since #727
   (`runtime/hosts/README.md` step 17).

What a run on another host also shows:

- **Running as the account.** `fabric-host <host> run --as <login>`
  sets `XDG_RUNTIME_DIR` since #739, so `gzcoord-carrier status` and
  `systemctl --user` work there as here
  (`docs/live-checks/2026-11-29-fabric-h2-account-journal.md` in blueteam-fabric).
- **The account's journal.** On AlmaLinux an account reads its own
  journal once `fabric-host <host> persist` has run: it flushes journald
  since #740 (read from the code; the live check above ran before it, with
  one `journalctl --flush` as root by hand, which an older checkout still
  needs; `runtime/hosts/README.md` steps 18 and 19).
- **The signing key needs a terminal, unless it has no passphrase.** Step 11 imports the fleet's GPG
  key, and pinentry asks its passphrase at a terminal. With no terminal it runs only when every keygrip
  of the key reads protection `C` in gpg-agent's `keyinfo --list` (the cached column is never read); a
  protected key stops it, and the run exits 3. A run with no terminal and a protected key (or
  with `--no-signing-key`) ends by naming
  `python3 tools/fabric/new_agent.py --signing-key-only <login>`, which the
  coordinator runs later at a terminal.
- **A note, not a refusal.** While `BlueTeam-OU/blueteam-fabric` has no
  `main`, step 6c and the launch check print
  `operator repository at … has no main branch yet`.

## Moving an agent

`python3 tools/fabric/move_agent.py <login> --to <host>` moves an agent that already has an account to another registered host,
**its keyring carried, not rotated** (the owner's "move means move", 2026-10-30; agent-fabric ADR-064 rule 1, ADR-038 rule 4;
the order is section 3.5 of `docs/proposals/j422-control-plane-on-interweave-cli.md`). Run it as fabric-coordinator from its own
login, `--dry-run` first: it reads every precondition, says every refusal, and prints every step. The code is
`tools/fabric/move_agent.py` and `tools/fabric/provisioning/move*.py`; `tests/test_move_agent.py` is its suite.

What it refuses, all named in one run, before any account is made: the login is not an agent placed on a registered source; the
target is not registered, has no route, does not answer as its own id, or has its managed settings not in force
(`fabric-managed check`); the source has an active job, a working copy with uncommitted or untracked files, a branch with commits on
no remote (HEAD included), or a store with changes or commits not on its remote; the source's key is not the committed one
(`identities/keys/<id>.asc`) or its store is encrypted to another key; or any of those reads got no answer.

What it does, in order, each step safe to re-run:

1. **The account** on the target, by `new-agent-worker.sh prepare`, with the agent id `lineage.json` holds. No identity key is
   minted and no store key enrolled: `new_agent.py`'s step 5 and `store init` never run.
2. **The keyring**: `gpg --export-secret-keys` as the account on the source, piped to `gpg --import` as the account on the target
   through two `hostexec` processes joined by one file descriptor this process never reads. No key byte is in a file, a log or an
   argument. Then ownertrust, a read-back of the primary and every live subkey fingerprint against the committed key (and each
   secret really there, not a stub), and a test signature with the signing subkey.
   Step 2b, **the shared signing key** (ADR-057 rule 11), when the policy (`policies/signing.json` `default.key`) names one and the
   account on the target lacks its secret: exported on this coordinator's keyring and imported as the account, by the pipe
   new-agent step 11 uses; ownertrust 6; then `fabric-sign ready openpgp` as the account. Refused before any account is made:
   the coordinator's keyring holds no secret of it, the policy is missing or malformed, the target account's keyring cannot be read, or there is no terminal and some
   keygrip reads protection other than `C`. A failed export, import or ready is exit 1, naming the side. The carry never sets,
   strips or reads a passphrase.
3. **The store**, key ids unchanged: a `git bundle` of it as the account on the source, cloned as the account on the target, its
   remote and trust anchors (`agent-fabric.trustedbase`, `agent-fabric.firstcontact`) set to the source's; then
   `fabric-secrets sync --no-pull` there. The store is ciphertext and travels by the same pipe; git clones only from a file, so on the target it is a mode-0600 bundle in a scratch directory of the account's home until the clone ends (removed on exit, HUP, INT and TERM).
4. **The rest of the account**, by `new-agent-worker.sh finish --moved`: fresh clones from the registry of the main working copies
   the source held (a clone that is not a registry project is said, not carried), bootstrap, the role, the carrier release, **the
   transport key minted fresh** and the roster row written with `host` (ADR-064 rule 3); agentd installed and **stopped**, and every other enabled `agent-fabric-*` unit (the state-backup timer would push into the store the two hosts share) stopped with it; the launch provider the source last launched on (`launch-provider.json`) is recorded on the target first, so the agent files follow it. The row
   is left for the coordinator, so this step ends exit 3 until the roster holds it.
5. **The jobs**: `fabric-jobs export` on the source piped to `import` on the target, ids kept.

What is left to the coordinator: `roster-admit` refuses an agent id already in the roster, so the old row is removed first (ADR-064
rule 3); countersign the new row (`gzcoord-carrier roster-admit`) and merge the roster. Then the cut-over, in this order:

1. `python3 tools/fabric/move_agent.py <login> --to <host> --cut-over [--dry-run]` while the registry still places the login on the
   source: it first reads the jobs on both hosts and refuses when the source has an active job or its jobs are not the ones the move
   carried (the source stays live between the move and here), then stops the source (`fabric-ctl <login> interweave-stop --via hostexec`, then every enabled `agent-fabric-*` user unit
   and every carrier unit disabled and stopped, read back) and exits 3.
2. change the placement in blueteam-fabric's `runtime/hosts/registry.json` and merge it (the coordinator's).
3. `python3 tools/fabric/move_agent.py <login> --to <host> --cut-over --from <source>`: stops the source again by unit name (once
   the registry names the target, `fabric-ctl` would address the target), then starts the target's control agent and the carrier
   (`interweave-start`) and asks `fabric-ctl <login> ping`. Without `--from` after the merge it refuses: nothing records that the
   source was stopped, and an unchecked source is not a stopped one.

Locking the old account is the owner's.

What it does not do: copy the transport key or the `fabric-control` key (both are minted on the target; the control key by agentd's first
run, which the move's own bootstrap already made once before the account was left dormant), move a job's worktree (`fabric-jobs` records branches; a worktree is made again with
`git worktree add`), or start anything on the target before the cut-over. A bootstrap run on the target (a session start, an
upgrade) starts agentd again; do the cut-over before the account is used there.

## Secrets

An identity's secrets are recorded in **its own store** (ADR-038): a
pass-format git repository `BlueTeam-OU/fabric-agent-<agent-id>`
(ADR-039), each entry encrypted to the agent's own key, cloned at
`~/.local/share/agent-fabric/secrets`. The key is made in the account and
certified by its parent, the coordinator, which keeps a mirror of the
store to write into it — `put` encrypts to the child's committed key, so
the parent cannot read what it wrote. Nothing else is held for it: no
token, no service. What the store holds is derived into the places the
tools read:

| name | consumed as |
|---|---|
| `AGENT_LOGIN`, `AGENT_HOST` | `fabric-secrets sync` refuses a store whose `AGENT_LOGIN` is not the login running it — the invariant, enforced at the secret boundary |
| `OPENROUTER_API_KEY`, `GH_TOKEN`, `CLAUDE_BRIDGE_AUTH_TOKEN`, `SERPAPI_API_KEY`, `BRAVE_SEARCH_API_KEY` (language-culture logins: the locale search tools, `bin/fabric-websearch-locale`, installed by `runtime/mcp/websearch-locale/install.py`) | written to `~/.config/agent-fabric/secrets.env` (0600) and read from there by the tool that needs one — the launcher, the relay clients, the search tools; no shell sources it. `GH_TOKEN` also goes into gh's own configuration (`gh auth login --with-token`). A session's Bash holds none of them: the SessionStart hook unsets them (ADR-038 rule 9) |
| `GIT_USER_NAME`, `GIT_USER_EMAIL`, `GIT_SIGNING_KEY` | `git config --global` (strings; the signing key material stays in the keyring) |
| `GIT_GPG_PROGRAM` (an account's own override, never shared by a parent, never required) | `gpg.program`, only when it is an executable on this host; otherwise named in `skipped`, not written, removed from the store by that sync, and a global `gpg.program` an earlier sync wrote from the same value is unset. Bootstrap sets `gpg.program` (`~/.local/bin/fabric-sign`) per working copy, in the repositories blueteam-fabric's `policies/signing.json` lists (ADR-057 rule 2) |
| `SSH_PRIVATE_KEY`, `SSH_PUBLIC_KEY` | `~/.ssh/id_ed25519(.pub)`, written only when absent (`--force` replaces) |
| a project's `agent_env` names (blueteam-fabric's `projects/registry.json`; gzapp: `GZAPP_PORT_OFFSET`) | written to `secrets.env` when the store has them, never reported missing; a name the registry also lists in `plain_env` — a per-login value that is not a secret, like the port offset — goes to `~/.config/agent-fabric/env.sh` too, the one file `~/.bashrc` sources. An unmarked name is treated as a secret |

- `fabric-secrets sync` (as the account) pulls and applies;
  `--no-pull` applies the copy as it is, once, right after `store
  take-bundle`; `status` reports presence, modes and ages — neither
  prints a value.
- `python3 tools/fabric/store_enroll.py <login> [--host <id>] [--role <slug>] [--born-now]`
  (coordinator): the account's id, its private repository, its key and
  store made on its host, the certification, the mirror. With
  `--born-now` (a new account, with no GitHub key yet) its first commit
  reaches its repository through the coordinator, as a bundle (`store
  bundle | store seed-child`, ADR-038 §5 rule 5). Then
  `fabric-secrets store recovery-copy` as the account and `store backup`
  as the coordinator (ADR-038 §6).
- `fabric-secrets provision` (coordinator, the parent) fills a child's
  store: `identity <login> --host <id>` (AGENT_LOGIN, AGENT_HOST);
  `share <login…|all>` (the coordinator's own value of each shared name —
  GH_TOKEN, the relay token, the git strings, the SSH key pair — where
  the child lacks it); `issue-key openrouter|openai <login…>` (a key of
  the login's own, minted with the coordinator's `OPENROUTER_PROVISIONING_KEY`
  or `OPENAI_ADMIN_KEY` from its store and put straight into the child's;
  both providers then report spend per key, i.e. per agent). A name the
  child holds is left alone unless `--replace`. Only names, statuses and
  fingerprints are printed.
- Rotation of a shared value: `fabric-secrets store set --managed NAME`
  in the coordinator's own store (the value on stdin; `--managed`
  because the name is one the fabric manages, which `set` otherwise
  refuses), then `fabric-secrets
  provision share all --name NAME --replace`, then `fabric-ctl all
  secrets-sync`. A value only one login holds: `fabric-secrets store put
  <login> NAME`, then `fabric-ctl <login> secrets-sync`.
- Which Claude account a login runs on: `fabric-accounts assign`
  (ADR-031), a template's token from the coordinator's store into the
  login's.

## Root while working in an agent account

No agent account holds sudo, and none has a password. To work as an
agent, enter it from the operator's login with `sudo -iu <login>` (or
`su - <login>`); for root, `exit` back to the operator's shell, whose sudo
is its own. A password typed inside an agent's shell is typed into a shell
that agent configures — its `~/.bashrc` can wrap `sudo` and keep what it
reads — so giving an agent account sudo would give its own sessions root
(blind review of agent-fabric #101; the owner, 2026-10-06).

## What does not transfer between accounts

Session memory is the account's (`~/.claude/projects/…/memory/`); a drain
distils it into the corpus, nothing copies it across. Runtime bindings,
role history and local model overrides are per account for the same
reason: they say what *this* agent is doing.
