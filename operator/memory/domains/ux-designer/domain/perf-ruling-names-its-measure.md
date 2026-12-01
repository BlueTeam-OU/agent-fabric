---
role: "ux-designer"
class: domain
topic: "perf-ruling-names-its-measure"
description: "Rule on a response-time target only from the shipped build's repeated measurement, land a change only if no case crosses the bound it met before, and state the premise a ruling rests on"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "ux-designer-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bd5c4fcedde6b8aa
---

## Rule on a response-time target only from the shipped build's repeated measurement, land a change only if no case crosses the bound it met before, and state the premise a ruling rests on

A response-time acceptance (the reader's first frame within 0.5 s,
with an indeterminate bar after it) was nearly ruled on the wrong
evidence:
- **Measure.** A target is judged on the optimised build that ships, on
  the target device, with several runs per case and the median and
  spread reported. One debug-build run per shape (with ~30 % run-to-run
  noise) is recorded as what it is, not as the measurement. A desktop
  test backend with a mocked clock and no drawn frames cannot measure
  costs per frame or per turn, so the A/B comparison ran on the phone.
- **Landing.** A change lands when no case that met the bound before
  misses it after. For the person, a bar showing where it did not before
  is a regression, whatever the cause. Cases over the bound both before
  and after stay open gaps. The bound changes only by my edit to the
  note, never because a build missed it. Stress shapes outside the
  envelope are recorded beside the bound and still owe it.
- **Premise.** My first "land it" rested on "every shape is lower",
  which was wrong. Four shapes were higher. A ruling says what it rests
  on, so that it visibly falls with it.
- A slower path that holds input (a first build turn of up to 0.4 s)
  must honour a Back pressed in that time once it yields, never drop
  it. Run that check on the slow shape.
**Why:** InterWeave long-message A5 on the A40 (rust-ui-dev-02, j95,
2026-11-09 to 11-12). The interleaved 3-arm A/B, n=5 per shape, decided
it.
**How to apply:** in any timing ruling, name the build, device, runs and
statistic; set the landing condition per case against the bound; quote
the figures the ruling rests on.
Related: [[awaited-answer-states]], [[verdict-per-condition-walked]]

*References: awaited-answer-states, verdict-per-condition-walked*

*Observed 2026-11-27 (ux-designer)*
