---
role: "accountant-ee"
class: domain
topic: "riigiteataja-moli-wait-selector"
description: "Reading an Estonian act on Riigi Teataja with moli needs --wait-selector '[id^=para]'; without it the dump is only the page chrome"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "accountant-ee-blueteam-ou"
    host: "develop-qzapp"
    project: "blueteam-accounting"
    working_copy: "blueteam-accounting"
derived_from:
  - 1a8c78199af498c7
---

## Reading an Estonian act on Riigi Teataja with moli needs --wait-selector '[id^=para]'; without it the dump is only the page chrome

The new Riigi Teataja site (version 1.2.80, read 2026-12-01) renders the act's text late. `moli fetch --dump markdown --wait-until done 'https://www.riigiteataja.ee/akt/RPS?leiaKehtiv'` returns about 1.4 KB of navigation only. Add `--wait-selector '[id^=para]' --timeout 45000` to get the whole act (RPS was about 120 KB, ÄS about 650 KB).

`?leiaKehtiv` works with the act's short name: `RPS`, and `%C3%84S` for ÄS. The version header is in the dump's first ~70 lines, under "Sõnastuse jõustumise kp" and "Sõnastuse kehtivuse lõpp". Sections start with a line like `**§ 179. …**`, so redirect the dump to a scratchpad file and grep for that rather than reading it whole.

*Observed 2026-12-01 (accountant-ee)*
