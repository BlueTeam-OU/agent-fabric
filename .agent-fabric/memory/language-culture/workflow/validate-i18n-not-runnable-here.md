---
role: "language-culture"
class: workflow
topic: "validate-i18n-not-runnable-here"
description: "gzapp's validate.js runs on this account once ajv is installed in the worktree for the run; on a for/ branch only parity fails"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "language-culture-en"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "language-culture-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0a56bf040d1d3350
  - 511af099a247dedc
  - 5a4132622899db3d
  - 686b0dbc0c1ba968
  - d299847e4ea885fb
---

## gzapp's i18n validator does run from the en account once its packages are installed for the run; "not runnable here" is out of date

gzapp's i18n validator (validate.js in gzapp's validate_i18n tool) runs on the language-culture-en account as well as on the ge account, once its packages are installed for the run. With npm in the package directory (`npm install --no-save --no-package-lock`, then `node validate.js`, then remove node_modules), it reported OK on gzapp origin/main on 2026-11-17: 3 locales, 3001 keys. `npx -y pnpm@11.6.0` with the workspace filter works too (2026-11-14). The account still has no `pnpm` of its own. The web suites were not checked.

On a single-locale supply branch, the only expected failure is key parity: the other locales do not have the new keys yet. Any other failure belongs to the supply.

**Why:** this memory said "does not run here" from 2026-10-15. On 2026-11-10, two en supplies went out with a JSON parse check only and said that the validator had not run (01a1c2d9, 01a1c308). The evening before, the same account had run it (01a1c24e).

**How to apply:** run the validator before every gzapp dictionary supply, and remove what you installed afterwards. The full procedure is in gzapp's memory, where a gzapp session reads it. Write "not run" only after the install has failed, and quote the error.

*Anchors: `gzapp:tools/validate_i18n/validate.js::ajv`*

*Observed 2026-11-17 (language-culture)*

## gzapp's validate.js runs on this account once ajv is installed in the worktree for the run; on a for/ branch only parity fails

On the language-culture-ge account (node present, no pnpm, no node_modules), `tools/validate_i18n/validate.js` first failed in a worktree with ERR_MODULE_NOT_FOUND (2026-10-20, 01a159b4). With ajv installed in the worktree for the run, and removed afterwards, validate.js and the selftest ran (2026-10-20, 01a15a86-df9c). The slice's "does not run here" no longer holds for this account; the web suites part is unchecked. On a single-locale for/ branch the only expected failure is key parity (the other locales lack the key yet); every other check must be clean, and the delivery says so: "only parity fails, <locales> lack <key>; selftest passes". Install ajv in the worktree, run validate.js and the selftest, then remove what you installed; any failure other than parity is yours.

*Anchors: `gzapp:tools/validate_i18n/validate.js::ajv`*

*Observed 2026-10-24 (language-culture)*
