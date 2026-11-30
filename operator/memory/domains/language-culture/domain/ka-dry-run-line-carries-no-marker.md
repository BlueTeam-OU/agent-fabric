---
role: "language-culture"
class: domain
topic: "ka-dry-run-line-carries-no-marker"
description: "the ka dry-run line (\"would be sent …\") gets no \"dry run\" marker — the source has none"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2ee2a75b28ac0644
---

## the ka dry-run line ("would be sent …") gets no "dry run" marker — the source has none

GZCoord's send.would-post / send.would-post-carrier line prints only under --dry-run, and the en-US source carries no "dry run" marker. The first pass (locale-worker, 2026-11-27, j191) flags the unconditioned "გაიგზავნებოდა" ("would be sent") as liable to read as an error and proposes "საცდელი გაშვება —" ("dry run —"); the second pass withdrew it. ru-RU has "пробный прогон —": a difference between locales, not a ka defect.

**Why:** adding the marker widens the source's meaning; the command carries --dry-run itself, so the reader knows what they ran.

**How to apply:** a re-rendering of this line adds no marker unless en-US gains one; the shape is "send: გაიგზავნებოდა {type} {id} — გამგზავნი {address}, გადამცემი {carrier}" ("would be sent {type} {id} — sender {address}, carrier {carrier}").

*References: first-pass-settled-terms*

*Observed 2026-11-27 (language-culture)*
