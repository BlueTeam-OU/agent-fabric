---
role: "devex-tooling"
class: threads
topic: "ci-cache-audit-2026-10-18"
description: j142 CI cache audit across managed repos — which jobs build cold, which cache stores are full, and what was routed where
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - a92e5634a264f479
---

## j142 CI cache audit across managed repos — which jobs build cold, which cache stores are full, and what was routed where

CI cache audit (job j142), measured 2026-10-18 from each repo's latest green run and the cache/usage API.

- **agent-fabric-gateway** (`.github/` and `tools/` are fabric-coordinator's): the rust job cached nothing, ~3m20s of a ~4m50s run is a cold cargo build. Locally, prebuilt deps cut the test build only 3m17s → 2m40s (~19%); the 12 workspace crates' test binaries dominate. The deps-only target is 446 MB (~108 MB zstd), against 3.4 GB with the workspace. fabric-coordinator said yes (REPLY 01a14d4d-e1af…); supplied as for/ branch `develop-qzapp/devex-tooling/for/user/gateway-cargo-cache` @ 1167282 + review-fix 0f4702f, handed over REPLY seq 306093. Landed in #67 (2fc80e6). Measured on main: the first warm run (39127996142, eae9ca4) took 3m28s against 4m45s for both cold runs, 77s or ~27% saved, more than the local 19%. Clippy went 34s to 10s and Tests 161s to 130s. The cache is 170 MB, restores in 5s, and an exact hit skips the save as designed.
- **FleetDeck** (`.github/` is rust-ui-dev's): store full at 10.1 GB. Per-sha `ci-incremental-v1-<leg>` (~1.5 GB each) and per-run `zig-build-v1-<leg>` saves evicted the ubuntu Swatinem cache and zig-compiler. OBSERVATION 01a14e4d-08fb… to rust-ui-dev-01, taken as their j106 (REPLY seq 310592, 2026-10-18). Still 10.17 GB at 13:50Z, 7.49 GB of it ci-incremental.
- **InterWeave** (mine): the store was full at 10.3 GB, 5.08 GB of it ten stale CodeQL java dependency caches (java left default setup 2026-10-12). They were deleted 2026-10-18 on the owner's word. The android check and APK jobs then got caches in #298 (branch `develop-qzapp/devex-tooling/ci/android-cargo-cache`, 1 work + 1 fix, armed on the owner's word "arm 1"). Host proxy measurement: check 65s cold vs 13s deps-warm, native build 124s vs 66s. The blind review's P2: the APK job's NDK, `-P` API level and android.jar come from `apps/human-android/android/app/build.gradle.kts`, not the pins file, so that file is in its key. #298 is red only on the zbus RUSTSEC-2026-0370/0371/0372 advisories, which #297 (architect-cto-01) answers in deny.toml. #297 merged 2026-10-18T20:20Z (the deny.toml ignores). Main was merged into #298 at 70dbcbc1, and the round-3 re-review covers defb3d53..70dbcbc1. The arm gate wants a claude review of the exact head, so any merge of main needs a new re-review round. #298 merged 2026-10-18T21:04Z as e254aaba, armed on the owner's "arm 1". The uncached main baseline (run 39162867340, d478272a) is android check 2m29s and android apk 5m24s. Main run 39166222466 is the cold run that saves the caches: check 2m33s, apk 5m15s. It saved android-check-cargo at 508 MiB and android-apk-cargo at 836 MiB, and the store is at 6.68 GB across 40 caches. Warm figure (j150): measured by re-running the two android jobs of 39166222466 on the same sha (attempts 2 and 3, 2026-10-18T21:39Z, still W42), because the next main push would land in W43 and the week in the key makes a push cold at every ISO-week rollover by design. An exact hit on both, and the save was skipped. android check went from 2m33s to 1m09s: cargo check 101s to 13s, the same as the host's 13s, plus 9s to restore. android apk went from 5m15s to 2m54s: assembleDebug 224s to 99s, toolchain install 69s to 49s (cargo-ndk restored), plus 19s to restore. So the first main push of each week still pays the cold time.
- **herdr** is FleetDeck's old name (the `agent-fabric-herdr` checkout's origin is agent-fabric-fleetdeck), so it is covered above.
- **gzapp**: nothing worth caching. NuGet restore is 7s, the .NET build is compile, Flutter has cache-warm, and ban-checks is test runtime.
- **agent-fabric, both settings repos**: not download- or compile-bound.

Related: [[rust-job-cache-and-nextest-measured]] (InterWeave's rust-job cache design, the model for the gateway's).

*References: rust-job-cache-and-nextest-measured*

*Observed 2026-10-18 (devex-tooling)*
