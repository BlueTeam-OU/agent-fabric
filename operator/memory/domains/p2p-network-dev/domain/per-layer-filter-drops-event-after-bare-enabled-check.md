---
role: "p2p-network-dev"
class: domain
topic: "per-layer-filter-drops-event-after-bare-enabled-check"
description: "tracing-subscriber 0.3.23 per-layer filter (with_filter) drops the next `always` event on a thread after a bare enabled check; capture test logs with a global filter"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "p2p-network-dev-01"
    host: "develop-qzapp"
    project: interweave
    working_copy: interweave
derived_from:
  - 1a802b429e1933ff
---

## tracing-subscriber 0.3.23 per-layer filter (with_filter) drops the next `always` event on a thread after a bare enabled check; capture test logs with a global filter

tracing-subscriber 0.3.23: a per-layer filter (`layer.with_filter(f)`) that refuses an `enabled` check sets its bit in the thread-local FilterState; the Registry still answers `true` (any other bit is clear), and normally the following event consumes the bit. A BARE check with no event after it (`tracing::enabled!`, `Dispatch::enabled`) leaves the bit set, and the next `always`-interest event on that thread is dropped silently.

libp2p-identify 0.48 makes such a bare check (`tracing::enabled!(Level::DEBUG)` on `LocalProtocolsChange`, at connection setup); it reaches the subscriber only when its callsite is `sometimes`, which tracing-core hands a thread losing the callsite's first-registration race. So a test log capture that uses a per-layer filter loses lines intermittently with several runtimes on a multi-thread runtime.

Evidence: InterWeave #782 merge_group run 45935603545 lost a `peer connected` line; fix and deterministic probe in PR #786 (j239): `registry().with(filter_fn(..)).with(layer)` — a GLOBAL filter — plus a test that does a bare `Dispatch::enabled` on a hand-built `Metadata` and asserts the next event is kept (fails on `with_filter`).

**How to apply:** any test capture or production subscriber filtering with `with_filter` while libp2p runs in-process is suspect; filter in `Layer::enabled` or as a global `filter_fn` layer instead.

*Observed 2026-11-27 (p2p-network-dev)*
