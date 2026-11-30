---
role: "fabric-coordinator"
class: solution
topic: "new-agent-launch-line-head-1"
description: "new_agent's 'launch (provider):' verification line shows only the first launch: line — a note can hide the real refusal or the profile; run launch --print as the account in full"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f1d7dd8f7300f738
---

## new_agent's 'launch (provider):' verification line shows only the first launch: line — a note can hide the real refusal or the profile; run launch --print as the account in full

`tools/fabric/provisioning/verify.py` runs `launch --print 2>&1 | grep -E '^launch:|resolved profile' | head -1`.
On 2026-11-28 (j1135, accountant-ee-blueteam-ou) it printed operator_checkout's note "operator repository
… blueteam-fabric has no main branch yet" — a note (`Sync("empty")`, launcher/currency.py adds it to notes and
goes on), not the refusal. The full output, run as the account, ended with the real stop: "the holder addenda
of role accountant-ee could not be read (tools/fabric/addenda.py); the launch stops" — a role whose catalogue
policy requires addenda cannot launch until the parent installs them (`fabric-secrets child roles-put`).

**Why:** the first matching line is whichever note comes first, so the summary misleads both ways.
**How to apply:** never diagnose a new account's launch from new_agent's summary line; have the owner run a
script that greps every `^launch:` line (auto mode refuses sudo -u <account> from the session). Fix queued as
j1142. Related: [[holder-addenda-plan]], [[blueteam-fabric-main-hold]].

*References: blueteam-fabric-main-hold, holder-addenda-plan*

*Anchors: `tools/fabric/provisioning/verify.py::resolved profile`*

*Observed 2026-11-28 (fabric-coordinator)*
