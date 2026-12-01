---
role: "fabric-coordinator"
class: domain
topic: "tool-herdr-annotate"
description: "herdr-annotate (plannotator org, MIT, Rust plugin 0.10.0) reviewed 2026-11-22: a human-side Herdr plugin to annotate pane text and send it to the pane's agent; not a fabric dependency; borrow its bracketed-paste + ESC-strip + agent-ready…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8ac70b70aca59176
---

## herdr-annotate (plannotator org, MIT, Rust plugin 0.10.0) reviewed 2026-11-22: a human-side Herdr plugin to annotate pane text and send it to the pane's agent; not a fabric dependency; borrow its bracketed-paste + ESC-strip + agent-ready check for any typing into an agent pane

https://github.com/<owner>/herdr-annotate (an organization's repository), read 2026-11-22 at main
(pushed that day), source read through the GitHub API, nothing installed or run. MIT, Rust 2024,
`unsafe_code = "forbid"`, clippy pedantic; ratatui/serde/uuid/rustix only.

**What it is:** a Herdr plugin (min Herdr 0.8.0) for the human at the multiplexer. Select text in
any pane, comment in a popover, list and edit the notes (`annotations.jsonl` and `archives.jsonl`
in `HERDR_PLUGIN_STATE_DIR`), then copy them as Markdown or put them in the focused agent's
prompt. The Full variant also wraps plannotator-tui (a separate binary, pinned by version) for
reviewing Markdown documents, an agent's last reply, a pane's last 200 lines, or a git diff, with
an optional "Approve" gate. `npx skills add … --skill plannotator-tui -g` installs a skill so
agents ask for reviews themselves.

**Against the fabric:** our FleetDeck is a fork of Herdr (`~/projects/herdr`,
BlueTeam-OU/agent-fabric-fleetdeck, 0.10.0, rust-ui-dev's), and it has every CLI verb the plugin
calls (`agent get`, `agent prompt`, `launch_pending`, `plugin install|link`, `notification show`).
So it would probably run on the deck as an owner tool. That is the owner's and rust-ui-dev's call,
not the control plane's, and no fabric code should depend on it. Before anyone installs it:
- The install runs a build hook that downloads prebuilt binaries from the plugin's GitHub
  releases. Its SHA256SUMS comes from the same release, which catches corruption but does not
  prove who built the binary.
- The global skill would go into an agent's `~/.claude` from outside the fabric; ADR-043 says
  mods are managed only.
- The notes store selected terminal text in plain JSONL, so a selection that holds a secret
  stays on disk.

**Worth taking (`rust/src/agent_delivery.rs`):**
- Before typing into a pane, ask `agent get` whether the agent is ready. If it is at an approval
  or question dialog, has exited, or is still launching, refuse and type nothing; otherwise the
  text answers the dialog. Our manual relay ([[type-into-ssh-pane]]) uses `pane send-text` +
  `Enter` with no such check.
- `pane send-text` writes raw bytes and ignores bracketed-paste mode. They wrap the text in
  `ESC[200~ … ESC[201~` themselves, and they strip every ESC first so the text cannot close the
  paste early and run the rest as keystrokes (including a submit). Our send-text relay does
  neither. Relayed text is the owner's, but a future nudge tool that types message text would be
  an injection path. This may also explain the "text left unsent" cases in
  [[type-into-ssh-pane]]; that is not verified.
- Error messages name the command but never its remaining argv, because the user's text is
  passed as an argument (`herdr.rs` `run_herdr_output`).
- Goldens recorded from the old runtime check the port (`scripts/lite-goldens`), the same idea
  as LiteLLM's differential testing ([[tool-litellm]]).

Related: [[external-tools-evaluated]], [[fleet-deck-boot]].

*References: external-tools-evaluated, fleet-deck-boot, tool-litellm, type-into-ssh-pane*

*Observed 2026-11-22 (fabric-coordinator)*
