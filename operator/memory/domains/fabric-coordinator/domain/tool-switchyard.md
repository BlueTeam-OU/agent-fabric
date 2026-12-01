---
role: "fabric-coordinator"
class: domain
topic: "tool-switchyard"
description: "NVIDIA NeMo Switchyard (read 2026-11-27): Rust libsy per-request model routing (Stage/escalation/advisor/plan-execute), Apache-2.0, pre-1.0; what it offers our class routing and agent-fabric-gateway"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5e90ccd7929dbd57
---

## NVIDIA NeMo Switchyard (read 2026-11-27): Rust libsy per-request model routing (Stage/escalation/advisor/plan-execute), Apache-2.0, pre-1.0; what it offers our class routing and agent-fabric-gateway

github.com/<owner>/Switchyard, Apache-2.0, Rust (libsy crate, beta) + Python/TS bindings; created 2026-05, pushed 2026-11-26, ~3.7k stars, pre-1.0 ("pin the version"). Read from its README, docs/routing_algorithms/*, docs/benchmarks.md, examples/claude/README.md on 2026-11-27.

**What it is:** a routing *decision* library for an agent harness or gateway. The host owns clients, credentials and retries; `Algorithm::run_stream` yields CallModel / CallDecision / Done steps. The server is demo-only. Integrations: Envoy "Agent Router", LiteLLM (experimental), NeMo Relay, OpenRouter (`model: nvidia/switchyard`), a Claude Code plugin (Sonnet<->Opus per request, needs harness mods, Linux x86_64; subagents keep Claude's own selection).

**Algorithms:**
- Stage (the default, "Auto"): scores recent tool results. Errors, stalls and critical severity push toward the capable model; clean writes and production push toward the efficient one. Repeated failures and context compaction are hard overrides to capable. Holds keep a tier, a confidence threshold of 0.5 gives an ambiguous band, and an optional classifier decides inside the band.
- The rest: LLM classifier (a judge decides whether the cheap model can do it), Composite (both), Escalation, Advisor gate (a strong model approves or redoes the cheap one's terminal turns, never serves one), Plan/Execute (strong plans, cheap executes), sub-agent-aware (parent and sub-agent traffic routed separately), and prefill-activation classifiers.

**Their numbers (their own benchmarks, not reproduced):**
- DeepSWE v1.1, GPT-6 Astra/Luna, 3 runs: Astra alone 72.3%; Stage 72.9% at 22.6% saved; Plan/Execute 69.3% at 82% saved; Luna alone 62.5%.
- SWE-Atlas: Stage 58.6% vs 60.0% at 9% saved.
- TB2.1, Opus 4.8 + GLM 5.2: routing beat Opus alone at about 30% less cost.
- Advisor gate came out weakest on the older DeepSWE run.
- Their own rule: measure cost per *solved task* against a single-model baseline, not cost per call.

**For us:**
- (1) Our fabric routing is static: a capability class maps to a model at launch, and a session's model is fixed at exec. Per-request switching in a session conflicts with that invariant and with prompt-cache reuse, and never applies to the review class.
- (2) Worth borrowing as policy, not code:
  - Stage's escalation signals, applied to delegation: retry a code-medium subagent's work on code-high after a red suite, repeated tool errors or a compaction.
  - Plan/Execute: their data supports our code-plan → code-medium split.
  - A per-class outcome ledger (solved/cost), so a class choice is measured, not guessed.
- (3) agent-fabric-gateway (Rust) is where libsy could embed. But the gateway's README says "Keep routing policy outside this repository" (its ADR-001 boundary), and a crate dependency under Apache-2.0 needs a licensing word from the owner, who has so far admitted only attributed MIT, per piece ([[gateway-reuse-mit-and-adr-007-decided]]).

Gateway review 2026-11-27 (rust-services-dev-01 j120, agent-fabric-gateway#103 at Switchyard 435d3b9a): skip all three protocol crates — llm-client retries and fails over on its own (gateway ADR-001/006), translation forges empty thinking signatures and drops unknown stream events (ADR-010), and cargo deny fails licences (foldhash Zlib via serde_json preserve_order). Ruled accepted; its case inventory feeds Stage 9. libsy review: rust-services-dev-02 j93, agent-fabric-gateway#101: skip (content-based model choice forbidden by gateway ADR-001 r10/12, ADR-004 r13, ADR-003 r6; escalation fails over itself vs ADR-006; no roadmap routing stage to replace; cargo deny fails MIT-0 + Zlib, 123->227 packages). Ruled accepted 2026-11-27; four "depend later" conditions kept in the doc. Net: Switchyard saves the gateway no delivery time today.
Not adopted. Candidate: a spike by the gateway's holder, rust-services-dev-01, only on the owner's word. Related: [[external-tools-evaluated]].

*References: external-tools-evaluated, gateway-reuse-mit-and-adr-007-decided*

*Observed 2026-11-27 (fabric-coordinator)*
