---
role: "language-culture"
class: workflow
topic: "harness-write-token-stays"
description: "ru/harness.md no longer keeps «Пиши (Write) код» — en.md dropped that verb; check tokens with lint.py --tokens"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "language-culture-ru"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric-j101-russian-harness-md-lags-harness-en"
derived_from:
  - 747a3fb6d5591343
  - df03ac64d261b1bb
---

## ru/harness.md no longer keeps «Пиши (Write) код» — en.md dropped that verb; check tokens with lint.py --tokens

The verb "Write code that reads like…" is gone from runtime/claude-code/harness/en.md (the 2.1.332 capture, #807). "Write" now appears there only as the tool name in "# Memory". The rule "keep «Пиши (Write) код» in ru/harness.md" is therefore retired: the ru text no longer has that form, and lint does not ask for it. Checked 2026-12-07 in j144 (commit cc5bb08d8): `lint.py --tokens` gives identical output for en.md and ru/harness.md. The check stays the same: diff the `--tokens` output of the translation against the source's. `translates_digest` comes from `lint.py --digest <en.md>`.

*Anchors: `runtime/claude-code/harness/en.md::write to it directly with the Write tool`*

*Observed 2026-12-07 (language-culture)*
