# 2026-11-13: does #577's Codex probe pass against the live ChatGPT backend, and does a run that passes it end on the right path?

**Why.** The owner decided on 2026-11-12, after #575's two 20-minute Codex timeouts that posted nothing, that a Codex review starts only once a cheap call shows the gateway can be reached and the allowance is not spent, and that a Codex that cannot launch or finish never blocks an arm. #577 (python-dev-01, j232; merged 1282189a, distributed with 48127a81) has `tools/fabric/review_codex.py` probe first, with a limit of `PROBE_TIMEOUT_S` = 20 s. Every failure to launch or finish exits 3 and posts the unavailable marker with its reason. Exit 1 posts nothing; it is kept for caller errors: settings, routing, the request, a refused sign-in, and a head that moved. ADR-055 rule 8 was amended to match on the same day (59aea288, j809). Before this run, the probe had only been exercised by tests.

**How.** user@develop-qzapp, on fabric main as distributed with 48127a81, ran `fabric-review --engine codex 593 <request> --gateway chatgpt` against #593's head 2c640898, posting on. A control ran the same command without `--gateway`.

**Measured on develop-qzapp, 2026-11-13:**

| case | result |
|---|---|
| without `--gateway` (control) | refused at once, exit 1, nothing posted: `AGENT_FABRIC_CODEX_BASE_URL` / `_KEY` are not set in a session. This is a caller error, the correct path, and no probe ran |
| with `--gateway chatgpt`: the probe | passed against the live ChatGPT backend. Codex was launched |
| the run | Codex read 2c640898 to the end, with no timeout, no failed turn and no crash |
| the end | exit 1, nothing posted: `PR #593 moved while Codex read 2c640898…; nothing posted — run it on the new head`. #593 had moved to 16160e93 during the read. This is the moved-head caller error, and posting a review of a stale head would have been wrong |
| marker | none posted, as expected: exit 1 never posts it |

**What it decides.**
- The probe's positive path works live. A reachable gateway with allowance left passes it, and the review goes on to run in full, so the probe added no false refusals.
- A head that moves during the read is still refused before anything is posted, after the probe was put in front of the run.
- So a Codex run that ends with no marker and no review points to a caller error (exit 1, read its stderr) or a defect. It does not point to ordinary unavailability.

**Not measured here.**
- The negative path: a probe failure, a probe timeout or a spent allowance that ends at exit 3 with the marker posted. None has been seen live yet. The reasons and the marker are covered by #577's tests only. The next live unavailability should be read back against this record.
- The posted review itself on a head that did not move.

**Provenance.** This record was written on 2026-12-06 (j855) from the coordinator's note made at the time (memory `codex-review-never-blocks`, drained into `.agent-fabric/memory/fabric-coordinator/workflow/codex-review-never-blocks.md`). The raw stdout and stderr were not kept, so the refusal line above is the one `review_codex.py` prints for this case (line 1536 on 9dac574e), not a copy taken from the run. On 9dac574e the code still matches the note: `PROBE_TIMEOUT_S = 20.0` and the marker `agent-fabric-engine-unavailable v1`.
