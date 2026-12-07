# Claude Code — the harness's own system prompt, read back — 2026-12-07

*Build: `2.1.332 (Claude Code)` (`claude --version` in the session). Model in the session: Opus 5.5 (`claude-opus-5-5`, `fabric-status`); permission mode: auto; launched by the fabric with the prompt appended (`--append-system-prompt-file`), interactive, in a git worktree of agent-fabric (job j1306). The method is the 2026-11-21 check's (`2026-11-21-claude-code-harness-prompt.md`, build 2.1.322, also Opus 5.5): the received text written out to a scratch file, the memory directory as `{memory_dir}`, and diffed against the body of `runtime/claude-code/harness/en.md`; en.md then rebuilt from the previous capture by asserted one-occurrence replacements, and its body diffed against the received text again, with no difference. Build, model and date are the claim — and the server's per-model settings on that date (`2026-11-21-claude-code-harness-prompt.md`, "the text follows the model").*

The text the harness puts before the fabric's appended prompt is
`runtime/claude-code/harness/en.md`'s body, byte for byte, at this
commit. It is not repeated here: the 2026-11-21 check holds the whole of
the previous text, and the one change is below.

## What changed since 2.1.322

One change, in `# Memory`. After "…ask what was non-obvious about it and
save that instead." two sentences are new:

> Don't save what a connector or other MCP server returned, even if asked: it goes in your answer, and only a bare pointer to it (a URL, a ticket id) belongs in memory. When the user confirms or decides something about it, save that fact or decision, with only as much of the rest as it needs to make sense; a request to save it is not by itself such a decision.

Every other section — `# Harness`, the artifact and pronoun paragraph
(still glued, "…publish again.When you use a pronoun…"), confirm-first,
privacy, `# Session-specific guidance`, `# Environment`, the
`mcp__easel__chart` line, `# Context management`, the games, EndConversation
and WebSearch paragraphs — is unchanged, in the same order. The body
grew from 8,979 to 9,340 bytes: the new sentences, 361 bytes with their
joining space.

## What it decides

- `runtime/claude-code/harness/en.md` carries `build: "2.1.332 (Claude Code)"`,
  `captured_at: 2026-12-07` and this file as its `source`.
- The two translations of it (`operator/identities/roles/language-culture/locale/ge/harness.md`,
  `…/ru/harness.md`) now lag its digest; lint warns, a launch is not
  refused. Their holders re-render the one paragraph and the digest.
- The new rule is the harness's, not the fabric's. It does not conflict
  with the fabric's drain (memory holds what was learned, with provenance;
  a connector's output is not a claim), so no fabric text changes for it.

## Not verified

- Whether the 2026-12-06 read-back corroborates this text. Its R2
  (`2026-12-06-claude-code-2-1-332-readback.md`) measured the default
  body of a `-p` haiku child growing from 9,543 to 9,775 bytes: 232
  bytes, fewer than the 361 added here. Either the haiku body carries
  other or shorter text, or something else in it shrank; the two R2
  bodies were not diffed, and an interactive Opus body and a haiku
  child's are not comparable by size.
- Whether the new sentences are gated per model (a server capability) or
  carried by the build for every model. Only Opus 5.5 was read; the
  language-culture logins run Opus 5.5 (`routing/profiles.json`), so
  this is the capture they translate.
- The bundle was not searched for the section's selector.
