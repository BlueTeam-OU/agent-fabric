---
role: "fabric-coordinator"
class: domain
topic: "tool-free-claude-code"
description: "free-claude-code (FCC, AGPL-3.0-only) reviewed 2026-11-18: a desktop proxy routing 12 harnesses to 61 providers, not our gateway's shape and its code is unusable under our Apache-2.0; borrow mid-stream fallback by continuation, the…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 494105cddd440fec
---

## free-claude-code (FCC, AGPL-3.0-only) reviewed 2026-11-18: a desktop proxy routing 12 harnesses to 61 providers, not our gateway's shape and its code is unusable under our Apache-2.0; borrow mid-stream fallback by continuation, the stream-contract test oracle, the retryable failure taxonomy

github.com/<owner>/free-claude-code was read on 2026-11-18 at main (pushed that day). It has about 71k stars and 11k forks, is Python 3.14 with uv, and is about 540 source files. I read the README and 14 core files through `gh api`. Nothing was run or installed.

**What it is.** A local server (`fcc-server`) with an admin web UI. It speaks Anthropic Messages, OpenAI Chat, OpenAI Responses and Gemini to the client. It routes Claude Code, Codex, Pi, OpenCode, Cline, Claude Desktop and others to 61 providers: free tiers, ChatGPT and Copilot OAuth, local LM Studio, llama.cpp and Ollama. It also writes itself into each harness's config ("Connect"). Other parts are a browser coding-session UI, Discord and Telegram bots with voice notes (Whisper), and an SQLite state store. It pitches free tokens.

**Verdict: no adoption, no dependency, no code.**
- **Licence:** AGPL-3.0-only. Nothing may be copied into agent-fabric or the gateway, which are Apache-2.0. Ideas only, re-derived.
- **Shape:** it is a single-user desktop multiplexer. Our gateway is one process per harness session, loopback, with a plan from the control plane (see [[tool-litellm]] for that comparison).
- **Things we have retired:** the chat bots are the Telegram path we retired (ADR-033).
- **Billing risk:** OAuth-reusing subscription providers are a terms risk we do not take for billing ([[subscription-pool-settled]]).

**Worth taking.** These are for the gateway's holders. The gateway's project truth is architect-cto's ([[gateway-to-architect-cto]]), so each goes as a proposal, not a commit of mine.

1. **Mid-stream fallback by continuation** (`application/model_fallback/decision.py:next_step`, `core/stream_recovery.py:assess_recovery`). A failed upstream may fall over to the next model after bytes reached the client only when:
   - the delivered prefix is text or thinking only, non-empty and eligible;
   - no normal stop was seen.
   
   How the continuation runs:
   - The next model gets the prefix as assistant history plus a user turn: "interrupted, continue exactly where it stopped, do not repeat" (`core/continuation_request.py`).
   - Its stream is re-indexed into the open response, and the duplicated seam is stripped. The strip removes the longest suffix of the expected text that is a prefix of the new text (`core/continuation_overlap.py`).
   - If the continuation contradicts already-seen text, that is a non-retryable 502.
   
   Limits:
   - Once tool calls have been released, it hands off (ends the turn so the client runs them) or fails. It never continues.
   - Recovery state is capped at 1 MiB. Past the cap, recovery stops.
2. **A stream-contract oracle for tests** (`core/anthropic/stream_contracts.py`). It checks:
   - `message_start` comes first, then `message_stop` or an allowed `error`;
   - block indexes are never reused;
   - deltas match the block kind;
   - every block is closed and at least one exists.
   
   It is cheap to re-derive as an assertion over any gateway SSE capture. It complements LiteLLM's rule that a stall is a failure.
3. **The failure taxonomy** (`core/failures.py`). Nine kinds: invalid_request, context_window_exceeded, authentication, permission, rate_limit, overloaded, timeout, upstream, unavailable. Each failure is an immutable value with `status_code`, `retryable` and the stream evidence attached. Fallback reads the evidence, never the exception text.

**Smaller things.**
- A strict sliding-window limiter whose `acquire_if(predicate)` re-checks at admission.
- Rewriting `\p{Cc|Cf|Zl|Zp}` in tool-schema regexes to explicit ranges for providers whose regex engines lack Unicode classes. This matters only if the gateway routes Claude Code's tools to a non-Anthropic model.

**Not found.** The 14 files read have no multi-key rotation code, though the README claims it. They also have no stall timer; stall evidence arrives from code I did not read.

*References: gateway-to-architect-cto, subscription-pool-settled, tool-litellm*

*Observed 2026-11-18 (fabric-coordinator)*
