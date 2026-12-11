# 2026-12-08: InterWeave's channel plugin loads from a managed directory marketplace, with no user-scope install; rules 5 and 8 for it

fabric-coordinator read this back for job j1359 on develop-qzapp, as login
`user`, on 2026-12-08 between about 20:55Z and 21:10Z. The pin was Claude
Code 2.1.332. The archive was the fleet's pinned InterWeave 0.4.0 release
(`interweave-0.4.0-x86_64-unknown-linux-gnu.tar.gz`, 125730583 bytes,
sha256 `22108168…65a2e9`, both as `runtime/interweave/release.json` gives
them). Its minisign signature was checked with the pin's public key:
"Signature and comment signature verified".

## The question

ADR-043 rule 1 (A 2026-12-08) accepted an exception to rule 3. Each
account installs the channel plugin at user scope, from a directory the
login owns, so a session can rewrite the bridge that its next launch
starts. The way out is a root-owned marketplace named in the host's
managed settings, and that raises four questions:

1. Does `--channels plugin:interweave@interweave` register a plugin that
   only managed settings enable, with no user-scope install?
2. When a user-scope install is still present, which copy runs?
3. Can managed settings fix the plugin's options, and can a user override
   them?
4. Does a `current`-style symlink in the marketplace path still load in
   place?

## How the read-back ran, without root

The read-back used an unprivileged mount namespace (`unshare -Um
--map-current-user --keep-caps`) with a tmpfs over `/etc/claude-code`.
The uid stayed 1000. The host's real `/etc/claude-code` was never
written. Each case did the following:

- Its `managed-settings.json` was the installed file
  (`disableSideloadFlags: true`, the channel allowlist, every guard hook)
  plus the keys of that case.
- It ran one session as the launcher's environment gives it:
  `claude -p --input-format stream-json --channels
  plugin:interweave@interweave --debug-file …`, with the account's
  `CLAUDE_CODE_OAUTH_TOKEN` from its synced secrets.
- It used a scratch `CLAUDE_CONFIG_DIR` and scratch `XDG_*` homes.
- It used a scratch daemon profile `rb1359` on `127.0.0.1:47359`, with
  one endpoint `{ id: claude, allowed_client_kinds: [claude-channel] }`.
  The account's `gzcoord` profile was not touched.
- The bridge processes were read from `/proc/<pid>/exe` and `cmdline`.

The marketplace was the archive's `claude-plugin/`, extracted to a scratch
directory. It is not root-owned in the namespace. The test therefore
measures what Claude Code loads, not the ownership guarantee, which
belongs to `fabric-managed`.

The managed keys for cases B to E:

```json
"extraKnownMarketplaces": { "interweave": { "source": { "source": "directory", "path": "<dir>" } } },
"enabledPlugins": { "interweave@interweave": true },
"pluginConfigs": { "interweave@interweave": { "options": { "profile": "rb1359", "endpoint": "claude" } } }
```

## What was measured

| case | managed keys | user config dir | bridge that ran (`/proc/<pid>/exe`) | debug log |
|---|---|---|---|---|
| A, control | none added (today's file) | user-scope install from a second copy, `--config profile=rb1359` | the user-scope copy | `plugin.register: interweave (user, …)`, then `Channel notifications re-registered after reconnect` |
| B, managed only | the three keys | empty | the managed directory's | `plugin.register: interweave (prepend, interweave@interweave), judged by core alone: admitted`, then `Channel notifications re-registered after reconnect` |
| C, both | the three keys | A's, with its user-scope install | the managed directory's | as in B, plus `WARN Marketplace 'interweave' is declared by managed settings and 'interweave' stood from another source (dir:…): withdrew 1 install record(s) and the cached copies made under that name` |
| D, options | the three keys (`profile=rb1359`) | user `pluginConfigs` saying `profile=bogusprof` | the managed directory's, `--profile rb1359` | as in B |
| E, symlink | the three keys, the path through a symlink | empty | `exe` resolves into the managed directory; `cmdline` shows the link path | as in B |

Case F ran after `fabric-managed` was built, at about 21:42Z.

- **Install, as the login with the override variables.**
  `tools/fabric/managed_settings.py install --sha 8f4c6c75a --plugin-archive
  <the archive>` was run into a scratch prefix.
  - It read the archive as 125730583 bytes with the pin's sha256.
  - It extracted 5 files, and the bridge's sha256 equalled
    `channel_bridge_sha256`.
  - It wrote `marketplace/interweave-0.4.0-22108168ae5c` with its
    `MANIFEST`, and swapped the `marketplace/interweave` link.
  - It rendered the three keys with `profile: gzcoord` and `endpoint: claude`.
- **A session.** It used that marketplace path, with the profile set to
  `rb1359` for the scratch daemon.
  - The bridge ran from
    `marketplace/interweave-0.4.0-22108168ae5c/interweave/bin/claude-channel`.
  - The debug log has `plugin.register: interweave (prepend, …)
    admitted`, then `Channel notifications re-registered after
    reconnect`.
  - The `MANIFEST` at the marketplace's root did not get in the way.

In every case, `cc-plugin-sec-default@builtin seated outermost: this
machine has managed settings` was logged. No `prependPlugins` key was set,
and the built-in guard kept its place.

## What it decides

- **Managed only is enough.** `extraKnownMarketplaces` with a `directory`
  source, plus managed `enabledPlugins`, registers the channel. No
  `claude plugin install`, no `installed_plugins.json` record and no
  user marketplace entry is needed (B).
- **The managed copy wins, and Claude Code retires the user's.** With
  both present, only the root-owned directory's bridge runs. At session
  start, Claude Code withdraws the user-scope install record and its
  cached copies (C). The login-owned `~/.local/share/interweave/claude-plugin`
  directory is left on disk, unused.
- **The options belong to the managed file.** Managed `pluginConfigs`
  beat a user's `pluginConfigs` for the same plugin (D). Both options are
  host-wide: the profile is the committed roster's (`runtime/interweave/roster.json`
  `profile`), and the endpoint is `roster.CLAUDE_ENDPOINT`. So no
  per-account option write remains.
- **A swapped symlink works.** A `current` link in the path loads the
  plugin in place, and the bridge runs from the link's target (E). The
  same atomic swap `fabric-managed` uses for its snapshot therefore serves
  the marketplace.
- **No `prependPlugins`.** The plugin ships no hooks module (it is not a
  mod), and Claude Code registers it at the prepend position without one.
  A managed `prependPlugins` would replace the default order (ADR-043
  rule 3), so the template does not set it.

## Rule 5: `claude plugin validate`

This ran on the tree extracted from the sha-verified, signature-verified
archive, not on an installed copy.

- `claude plugin validate .` on the marketplace: `✔ Validation passed`.
- `claude plugin validate ./interweave`: `✔ Validation passed`, with one
  plugin-directory warning, `ICON_MISSING`, which does not change the
  result.
- It provides `mcpServers: interweave stdio ${CLAUDE_PLUGIN_ROOT}/bin/claude-channel
  --profile ${user_config.profile} --endpoint ${user_config.endpoint}
  --delivery push --log-level ${user_config.log_level}` and `bin:
  claude-channel`.
- It has no `hooks:`, no `calls:` and no hooks module.
- The bridge `bin/claude-channel` has sha256
  `151a8a64ba6ec574472d40fa8752014bad83e67a13cc30a0e515e673a0c0ecfa`, the
  same in the archive and in this account's user-scope copy that day.

## Rule 8: the bridge's code, from the pinned commit

A code-high subagent reviewed `claude-channel` read-only. It read
InterWeave's source at `1b285844952b0bacee8867fdab69714ea98be765`, the
pin's `commit` for 0.4.0: the `apps/claude-channel` binary and every
workspace crate it reaches.

**Verdict: pass. At runtime the bridge executes no code and no shell on
a session's behalf.**

- **No process, no code load.**
  - It creates no process: no `std::process::Command` or
    `tokio::process`, since tokio's `process` feature is a
    dev-dependency only.
  - It loads no library of its own or from its input, and evaluates no
    input as code. glibc's NSS modules, which root's `/etc/nsswitch.conf`
    names, do load during the private-directory checks (see the residual
    risks below).
  - Every `Command::new` in `profile-config` is under `#[cfg(test)]`.
  - The only spawn is the build script's `git` (`tools/stamp`), which
    runs at build time.
  - Every reachable workspace crate sets `#![forbid(unsafe_code)]`.
- **Paths.**
  - Every path comes from `--profile`, `--endpoint` and the `XDG_*`
    variables.
  - It reads the profile's `config.yaml` and `profile-format.json`.
  - It writes only its own log under
    `$XDG_STATE_HOME/interweave/profiles/<p>/claude-channel/`, capped at
    1 MiB and rotated once.
  - No tool argument or peer message reaches a filesystem call.
- **Network.** Its one connection is the profile's Unix data socket under
  `$XDG_RUNTIME_DIR`. It has no TCP, DNS, HTTP or libp2p.
- **Input handling.**
  - A host line is capped at 1 MiB.
  - Tool arguments are typed structs with `deny_unknown_fields`.
  - Endpoint, channel and peer ids each have their own grammar.
  - Reply tokens are opaque table keys, with a 30-minute TTL and at most
    2048 of them.
- **Residual risks, all within the same-user boundary or by design.**
  - Peer content reaches the model, and `send`, `broadcast` and `join`
    let an influenced session move data to peers the daemon trusts. The
    daemon's trust list is the control there, and the fleet's roster
    sets it.
  - The bridge does not check the daemon socket's peer credentials. An
    owner-only `$XDG_RUNTIME_DIR` is what protects it.
  - The log `open` has no `O_NOFOLLOW`, inside an owner-only directory.
  - glibc NSS modules load during the private-directory checks.
- **Not read.**
  - Third-party crates.
  - The transport daemon itself.
  - Some non-test bodies, which were grepped rather than read line by
    line: the rest of `serve.rs`, and parts of `channel-core`,
    `ipc-protocol` and `profile-config`.
  - Whether the shipped binary was built from this commit. What ties
    them is the release run the pin names (`release_run`, run
    44354889876) and the archive's signature. The pin carries no
    `program_sha256` for `claude-channel` yet.

## Not verified

- **Root ownership** of the marketplace directory, and that a login
  cannot write it. The namespace's files were the login's. That
  guarantee is `fabric-managed install`'s, and `fabric-managed check`
  reads it back after the operator's reinstall.
- **A peer's message delivered into the session.** The read-back proves
  registration and which bridge runs. Delivery is the same bridge either
  way.
- **The debug logs** were in the session scratchpad and were not kept.
  The lines quoted above are the ones the session recorded.
