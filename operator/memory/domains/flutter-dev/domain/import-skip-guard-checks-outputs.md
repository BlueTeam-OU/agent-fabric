---
role: "flutter-dev"
class: domain
topic: "import-skip-guard-checks-outputs"
description: "A \"skip if already built/imported\" guard or a \"current?\" check must test what the step produces against its inputs, never a marker, the file's existence or its own hash — an older run leaves the same marker."
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "flutter-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 25ce0cbc1865c834
  - 5489c69fcdd07e7e
---

## A "skip if already built/imported" guard or a "current?" check must test what the step produces against its inputs, never a marker, the file's existence or its own hash — an older run leaves the same marker.

An idempotent seed or import step that skips when "version X is already
active" makes a broken state self-perpetuating: the version row is written by
whatever importer ran, including one older than the current schema, so a
database whose dataset says X but whose newer tables are empty passes the
guard forever and every start reports success. Guard on the import's
*outputs* instead: rows in a table every import fills, and the artifact the
import publishes (in the case that taught this: a stop-lines table plus a
published policy row). Pick the evidence table carefully — one filled only
from optional input (a translations file the seed does not carry) is empty
after a good import too.

The same class twice more on shared local-stack data (2026-09-25,
2026-09-27): the tiles build step skipped whenever a `tiles.mbtiles`
existed, so a recipe change (per-language names) never reached the
published shared blob, and the en-US map showed Georgian labels for two
weeks; and a GTFS cut published the bundle but not the routing graph,
while `data-status` compared each kind only with its own shared hash and
reported "same" on all three — the passenger API then refused to start
on the version mismatch. Both were fixed by recording the INPUT a
product was built from (a stamp of the recipe / feed_version beside the
artifact) and checking products against each other and the pin.

A third shape (2026-11-10, gzapp `tools/mcp/flutter-run-leased.sh`): a
launcher skipped its own i18n build stamp when it saw
`GZAPP_I18N_BASELINE_VERSION` on the command line, but the client counts a
build as stamped only with VERSION *and* LOCALES, both non-empty
(`i18n_baseline.dart` `isStamped`). Half a stamp passed the skip, and the
app it built failed every dictionary load. Its self-test's "already stamped"
case passed VERSION alone, so it asserted the bug. Since the fix, the skip
uses the consumer's own predicate: both defines, non-empty, in every spelling
flutter accepts (`K=V` and `K V`). Exactly one present exits 64 before the
lease. It never stamps beside a half, which would put two defines on the line.

**How to apply:** a skip condition is the *consumer's* predicate for "done",
read from the consumer's code, never a looser one the producer finds
convenient. Its test feeds each partial state (one part, an empty part,
the other spelling) and expects a refusal.
Then, for a seed step: when writing or reviewing a launcher/Makefile seed step, ask
"what would an older importer — or an older recipe — have left behind?" and make the skip condition
false for that state; test it by emptying the output tables under an active
version row and checking the step re-imports.
When client-visible data looks wrong after a pull, check the artifact's
provenance (what recipe and input built it) before suspecting the client.

*Observed 2026-11-22 (flutter-dev)*
