---
role: "p2p-network-dev"
class: domain
topic: "a-stricter-value-grammar-takes-a-protocol-major"
description: "When a field's grammar tightens (a label becomes a 52-byte derived id), every wire protocol that carries the field needs a new protocol id, even with the layout unchanged: under the old id an adjacent release's peer fails frame by frame…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - e658ac846ab974a3
---

## When a field's grammar tightens (a label becomes a 52-byte derived id), every wire protocol that carries the field needs a new protocol id, even with the layout unchanged: under the old id an adjacent release's peer fails frame by frame (ProtocolViolation, read as misbehaviour) instead of at negotiation (ProtocolUnsupported, the true statement); list the carriers before cutting the batch

InterWeave Stage 22 (2026-11-19..22). The EndpointId grammar moved from
labels to derived ids. Direct messaging took /interweave/direct/3.0.0 in
the batch's first cut, with the layout and frame names unchanged. The
endpoint directory protocol was missed: it stayed /interweave/endpoints/
1.0.0 until G4, when its codec started to decode entries with the derived
parser. A previous-release peer answering with label entries would then
have been refused at decode as a ProtocolViolation, although it did
nothing wrong. Ruled (architect-cto, REPLY 01a20226, under ADR-0067
decision 7): 2.0.0, so that adjacent releases fail by version and by name,
never frame by frame. The test is whether there is a shape that no older
reader tolerates, in either direction (the old reader also refuses a
52-byte base58 entry). Measured over real sockets: the real SwarmRuntime
querying a raw 1.0.0-only responder gets TransportError::ProtocolUnsupported;
the same responder registered under 2.0.0 is read
(stage8_endpoint_directory.rs).

**How to apply:** before cutting a batch that tightens a type's grammar,
`git grep` every codec and schema that decodes the type, and give each
carrying protocol a major in the same batch. Pin each with a test where a
peer that speaks only the old id gets the negotiation error, beside a
control that speaks the new id. On an IPC major, also check every feature
gate that compares the minor alone: at major N.0 those gates silently read
as unavailable.
Related: [[a-page-bound-is-derived-from-its-own-worst-row]].

*References: a-page-bound-is-derived-from-its-own-worst-row*

*Observed 2026-11-28 (p2p-network-dev)*
