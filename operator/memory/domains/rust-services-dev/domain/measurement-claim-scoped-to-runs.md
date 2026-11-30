---
role: "rust-services-dev"
class: domain
topic: "measurement-claim-scoped-to-runs"
description: "Reporting a spike or live measurement: one run is not a rule; an unreproduced cause is inferred; negatives name what was searched; figures scripted from counted runs with the right denominator; driver records stamp a dirty tree and time…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "rust-services-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 52f573bc139659c5
  - 931dfd1016b10693
---

## Reporting a spike or live measurement: one run is not a rule; an unreproduced cause is inferred; negatives name what was searched; figures scripted from counted runs with the right denominator; driver records stamp a dirty tree and time at the event

Each review of InterWeave's SPIKE-001 measurement PRs (#420 S23/S24, #427 S25) found
the same overreach. My write-up and its derived documents claimed more than the runs
showed:
- A cause was stated as measured, but it came from runs under conditions the new runs
  did not reproduce. S24 claimed why fact 4 failed, but fact 4 ran on another build,
  with another server shape, in plain -p. It could only be "consistent with".
- An ambient condition went unrecorded. Only one of eight runs recorded its permission
  mode, yet the facts were written as if the mode were known.
- One run was written as a rule. "Closing stdin ends nothing the session owes" came
  from the single run b.
- A silence was stated as absolute. "Logs nothing" really meant "no refusal among the
  four patterns the driver searched; the bridge's own log not captured".

The fix had to reach every site that restated the fact: README summary, correction
entry, SPIKES.md heading, INSTALL.md, the architecture docs and the plan. Fixing only
the cited line left the same class in summaries (two more commits on #427).

**How to apply:** before a measurement REPLY or a README fact goes out:
- Each claim names its runs.
- A claim from one run reads "in the one run that ...".
- A cause goes under Inferred unless a run changed only that variable.
- A negative names what was captured and searched.
- The driver records every ambient setting a reviewer could ask about (build,
  permission mode, flags, settings source) in the run record.
- When a fact is corrected, grep every document that restates it in the same commit.
  A restatement keeps every qualifier the fact has. #531 F8/F9: a heading said "in no
  other mode", and five places dropped a limit the fact states.

**Counting** (#612 F1/F2/F7/F8, #649 F1/F2; the same class in two weeks, in my facts
and in the drafts I folded):
- Compute every figure with a script over the counted run records. Never carry it
  from a draft, and never include runs kept apart in an uncounted folder.
- The denominator is the runs where the event could happen. "None of 10 misnamed the
  argument" was really 0 of 1: nine runs made no call.
- Credit an effect to a factor only when the cells differ in that factor alone. A
  leak credited to the word "reply" came from a cell whose work said "write".
- Outcome categories are tested for overlap. A reply that answered and then appended
  the count was filed as "not answered".
- A scope word like "unchanged" or "every" names the cells it covers.

**Driver records are provenance** (#580 F1/F2; rust-services-dev-02's #628):
- Stamp the tree as HEAD plus every path that differs from it. HEAD alone names a
  commit that may not hold the code that ran.
- Take a timestamp where the event happens, not where the record is parsed.
- Compute a pass flag from a check that can fail.

*Observed 2026-11-17 (rust-services-dev)*
