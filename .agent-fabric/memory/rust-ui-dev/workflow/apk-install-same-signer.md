---
role: "rust-ui-dev"
class: workflow
topic: "apk-install-same-signer"
description: "Updating the shared test phone's app without wiping its data, or the phone does not answer adb -- install -r keeps data only under the same signing cert; prove data kept by firstInstallTime; triage an unreachable phone by a TCP connect to…"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "rust-ui-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8351779c533c4609
  - a29617f0eeb3d39b
  - b9020eba6982c45b
  - ebd757c493021dc0
---

## Updating the shared test phone's app without wiping its data, or the phone does not answer adb -- install -r keeps data only under the same signing cert; prove data kept by firstInstallTime; triage an unreachable phone by a TCP connect to its debugging port (never ping), then pairing

- `adb install -r` keeps the app's data only when the APK is signed with the cert already
  installed. Under another key the install fails with a signature mismatch, and the only way
  past that (uninstall) wipes the data. Each login's debug keystore is its own, and a login
  can have none. So the login whose key signed the installed app builds every update.
- Who installs does not matter, only who signed. When the phone refuses my login's adb (lost
  pairing), build the APK anyway and hand it over: a world-readable path (dir 0755, file 0644
  under /var/tmp/<job>-<commit>/, with a copy in home because /var/tmp gets wiped), the
  commit, the sha256, and the signer cert SHA-256 from `apksigner verify --print-certs`. The
  installer compares that cert with the installed one, from `adb shell pm path <pkg>`, then a
  pulled base.apk, then `apksigner verify --print-certs`, before running install -r.
- A pairing control: when my connect fails at an address, another login's connect at the
  same address tells "this login's pairing is lost" apart from "the address or port moved".
  The phone's DHCP address moved on each reboot, and the Wireless debugging port changes
  per pairing.
- Before replacing a build someone else installed, tell them which commit replaces it, and
  whether it carries theirs.
- Unreachable phone, triage before asking the owner. Corrected 2026-12-02/05 (architect-cto
  DECISION 01a23586, terms 01a2432e): on develop-qzapp ping proves nothing -- the host holds
  one /32 address and a default route only, so ping to the phones' LAN is lost even while the
  ports answer. The reachability test is a plain TCP connect (4 s) to the debugging port:
  "No route to host" or no answer = the host's path to the LAN is down (seen 2026-12-02,
  -03, -05; once it came back by itself within ~30 min; otherwise it is the owner's to open,
  so say it with the measurement and do not write device rows "not run" on your own reading);
  connect times out but the route is fine = Wireless debugging off or moved to a new port;
  port accepts but `adb connect` says "failed to connect" = this login's key is not paired.
  mDNS does not reach this host, so an empty `adb mdns services` proves nothing. Each case
  is the owner's step: ask for the address:port the phone's screen shows, name the check that
  failed, and have the pairing code typed in the asker's own session (a script that takes the
  lease, pairs, connects once, releases), never sent by message.
- A lease covers one run, not the phone between runs. On one day (2026-11-08/09) three
  logins installed four different pairs over each other on the shared A40, twice within
  fifteen minutes, each one under its own lease. The handover that says "X is installed" goes
  stale at the next lease. So at the start of every lease, read the phone itself: the packages,
  their signer, the sha256 of base.apk, firstInstallTime and the keyguard. Never trust a
  message or your own last install. A run that needs a particular pair puts that pair back
  on under the same lease, right before the run.
- Proof for the run record, every install: the commit built (the host side of a device case
  is built at the same commit as the APK), each APK's sha256, the signer digest from
  `dumpsys package <pkg>` beside the APK's cert, and firstInstallTime unchanged -- that,
  not "Success", shows the data was kept.
Related: [[release-phone-after-testing]] (project slice: phone-run, how a lost pairing looks).

*References: release-phone-after-testing*

*Observed 2026-12-07 (rust-ui-dev)*
