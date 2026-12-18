---
role: "fabric-coordinator"
class: workflow
topic: "interweave-pin-bump-procedure"
description: moving runtime/interweave/release.json to a new InterWeave release — what to verify, what to amend, and the rollout order while the dual run is live
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0980305b6aeaf49c
  - 73ad715d041cd2a7
  - 7b836044d0cc31ea
  - c08167ee76ab8a96
---

## moving runtime/interweave/release.json to a new InterWeave release — what to verify, what to amend, and the rollout order while the dual run is live

Done for v0.2.0 on 2026-10-28 (j401, commit 0c3fbc40 on develop-qzapp/user/feat/j401-owner-2026-10-25-v0-1-2):

- Verify four ways before writing: `gh release download` + own sha256sum; the page's asset `digest`; the `.sha256` asset; the release run on the tag (`gh run list --branch vX`, headSha = tag commit, deref the annotated tag via git/tags/<sha>). Asset `url` is `releases/assets/<id>` from `gh api .../releases/tags/vX`.
- Extract and read `bin/transportctl --version`, `bin/transport-daemon --version`, sha256 of each (program_sha256); diff `systemd/*.service` against ~/.config/systemd/user/.
- The installer reads the pin from each account's own checkout (carrier_install.py PIN_REL), so the pin must reach main and `upgrade fabric` before `interweave-install`.
- ADR-064 §6/§8 now name the pin, not a version, so a bump needs no amendment unless the decision moves. DIGEST entry budget is 250 words; an amendment needs an `- A <date>` bullet there, the history note, the table row, index.json `amendments` +1, and `tools/fabric/adr.py index --write`; `tests/test_adr.py` checks all.
- Rollout while the dual run is live: two accounts first with rule 13's `tests/live_interweave_two_accounts.py` on the new programs, then all; the parity window restarts after the fleet runs one version. Since j449 (fe878b52, ADR-064 rule 4 A 2026-10-31) a bump also pins the signature: the release's `minisign` {public_key, key_id, release_keys_commit} read from InterWeave packaging/release-keys.toml [archive] on InterWeave's MAIN (its release job signs from main's tip, not the tag), and each build's `minisig` = lines 2, 3 (after "trusted comment: "), 4 of `<name>.minisig`; verify first with `minisign -Vm <archive> -x <rebuilt .minisig> -P <key>`, plus a flipped-byte control. The installer's check is python-dev-02's (REQUEST 01a18f58); fabric-python has blake2b, no `cryptography`, so it is stdlib Ed25519.

v0.3.0, 2026-11-14 (j817, c44fae2b on PR #595): archive key unchanged but packaging/release-keys.toml moved on InterWeave main (00eb473f rotated the TAG key, ADR-0066) — release_keys_commit is the file's latest commit on main, read with `gh api "repos/.../commits?path=packaging/release-keys.toml&sha=main"`. tests/test_control_carrier_install.py RealPin named "0.2.0" and failed the bump; it now reads `current` (mutation: current=0.1.0 fails 2 tests). Also run the installer's own check: `PYTHONPATH=tools/fabric` + `control.minisign.verify_file(archive, key, minisig, name)` with a wrong-name control. pytest is not in fabric-python: `fabric-python -m unittest tests.<mod>`. Release notes' BREAKING (human-client store schema) does not touch transportctl/daemon; read them anyway.

Rollout 0.3.0 done 2026-11-14 ~03:15Z: #595 merged, upgrade fabric to 30, install on python-dev-02/03, rule 13 by both (REQUESTs 01a1d7c8-d4fa…, -d59a…; J92_RUN 1794621623186, all phases OK, files in a host scratch path), then `fabric-ctl all interweave-install` at load ~7: 30/30 ok, pinned, channel ok, no retry. That install outlives a 600 s foreground call: run it in the background. After the pin reaches main and BEFORE the install, `fabric-ctl all interweave` shows channel "off" on every account: read_channel compares the daemon's version to the pin, so it is a version mismatch, not a dead carrier (gzcoord-carrier status still ok). Control link read-back: `fabric-ctl all status` prints "relay only: user" = the operator, by design; 29 by InterWeave. The python-devs had no command for the control link's own check: that read-back is mine.

v0.4.0, 2026-11-26 (j972, pin 08afbc8e on main): 0.4.0 refuses any `address_backoff_max` but 30s. Check it in the renderer on main (`git grep -i backoff origin/main -- tools runtime`: none) and in your own `~/.config/interweave/profiles/gzcoord/config.yaml`. Auto mode refuses listing other accounts' homes, so the fleet-wide proof is `fabric-ctl all interweave`: the daemon would not start on a bad value, and here all 30 showed 0.4.0, pinned, channel ok. Rule 13 run 1795718229910 (a host scratch path) passed both ways. Control read-back is now control-arrivals.jsonl tallied by (op, carrier, verdict): every op ok over interweave from 30, and the relay leg `unauthenticated` (not traced: likely the InterWeave-only cutover, not checked against before 0.4.0). The job's "fan-in/restart figures not re-run on the tag" was left open.

Related: [[adr-064-waits-on-interweave-tag]].

v0.5.0, 2026-12-14 (j1301, W7 at d42b86dce, branch develop-qzapp/user/feat/j1301-interweave-pin-past-v0-4-0): 0.5.0 is a breaking cutover (endpoint ids, IPC major 3), so the bump is NOT this procedure's "move current": it is the merged plan docs/proposals/interweave-0.5.0-cutover.md, where W7 adds the release entry plus top-level `next` with `current` unchanged, and only W9 flips it, in the owner's window. pin_problem judges every entry under `releases` but ignores unknown top-level keys, so `next` is inert on main's readers. Same checks as before passed; key commit still 00eb473f; unit templates unchanged.

*References: adr-064-waits-on-interweave-tag*

*Anchors: `tools/fabric/control/carrier_install.py::PIN_REL`, `runtime/interweave/release.json::program_sha256`*

*Observed 2026-11-26 (fabric-coordinator)*
