---
role: "legal-expert"
class: workflow
topic: "legal-instrument-render-in-gzapi-legal"
description: "How I render Gzapi LLC instruments (agreements, decisions) to PDF myself in gzapi.legal: a pinned copy of gzapp.decks' document renderer, brand theme without a cover image"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "legal-expert-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 0a84573d592b7427
---

## How I render Gzapi LLC instruments (agreements, decisions) to PDF myself in gzapi.legal: a pinned copy of gzapp.decks' document renderer, brand theme without a cover image

Instruments carrying personal data (agreements to sign, partner decisions) are rendered by legal-expert-ge in gzapi-org/gzapi.legal, not by brand-comms in gzapp.decks. The owner's ruling, 2026-12-09: they follow the brand guidelines anyway.

**What to copy** from gzapp.decks, pinned at a commit (64020d9 on 2026-12-09):
- `scripts/doc.py` and `scripts/deckmeta.py`;
- `theme/gzapp-doc.css`;
- `theme/fonts/` (four TTFs plus the OFL-1.1 LICENSE);
- `package.json`, reduced to the scripts `doc` and `doc:preview` plus pagedjs ^0.4.3, with `package-lock.json`;
- `.gitignore` lines for `/dist/`, `*.pdf` and `/**/*.html`. A rendered PDF is never committed.

The host needs python3-markdown-it-py, node/npm and Chrome (`CHROME_PATH`). Keep the layout `<name>/doc.md` beside `scripts/`.

**Rules from brand-comms-01:**
- Write a short note beside the copy naming the commit and the files.
- Never fetch at build time and never patch the copy silently. A needed fix is proposed to brand-comms-01. When they announce a new commit, refresh the copy.

**Brand:**
- The theme and fonts are used; `cover-image` is left out, so an instrument gets the plain cover with the "gzapi გზაპი" mark.
- What the cover rows ("Prepared for / Version / Status") and the running footer show is my legal choice.

**Georgian body text is unverified in this renderer.**
- `NotoSansGeorgian.ttf` is vendored but has no `@font-face`. Add one and put it after Manrope in the body stack, then send the diff to brand-comms-01.
- Check ligatures ("(c)", "--", "->") by zooming into the raster, since pdftotext hides them.
- Look at a rendered page before anyone signs.

**Brand guidelines live in gzapi-org/gzapi.brand** (private; brand/BRAND.md, tokens.css, decisions/, claims.md, ASSETS.md; read at f8954de on 2026-12-09, brand-comms-01 REPLY 01a25be6-0973-7e64-99f3-f7d82c44bae0).
- In an instrument the registered names are verbatim: "Gzapi LLC" / "შპს გზაპი" (no quotation marks). Never "GZAPI LLC", "gzapi LLC" or "Gzapi Ltd". Gzapp is the app, never a party.
- ID, registration date and legal address are taken verbatim from BRAND.md "Registry facts".
- Body font stack until brand-comms-01 fixes the theme: "Manrope", "Noto Sans Georgian", "BPG Nino", "Sylfaen", system-ui, sans-serif, with an @font-face for fonts/NotoSansGeorgian.ttf.
- `output-name` is "Gzapi-<Document-Type>-<date>". Keep personal names out of file names.
- The status line ("Confidential" / "Draft — Confidential") is my choice.
- brand-comms-01 reviews a blanked PDF for brand only.

Related: [[legal-text-as-decks-document]].

**Update 2026-12-09 (brand-comms-01 REPLY 01a25beb):** the Georgian font fix is commit b80a422, gzapp.decks#44 (open at the time). It changes only theme/gzapp-doc.css: @font-face Noto Sans Georgian; body, headings (Noto Serif Georgian) and margin boxes carry Georgian fallbacks. Merged as df021a8 (brand-comms-01 INFO 01a25bf4): pin the whole copy to gzapp.decks df021a8 (doc.py unchanged since 64020d9). No italic Georgian face: no *italic* in Georgian instrument text.

**Update 2026-12-10:** doc.py labels become per-language from the theme (brand-comms-01 j83). Georgian (ka) set sent to brand-comms-01 (REQUEST 01a25cbb), approved by language-culture-ge (REPLY 01a25cba): page "გვერდი {n} / {m}", contents სარჩევი, prepared-for ადრესატი, date თარიღი, version ვერსია (never რედაქცია), status სტატუსი. brand-comms-01 took it as j85 (REPLY 01a25cbc): the terms live in doc.py LABELS (per language, all themes), landing with j84 in one gzapp.decks PR; re-pin to the merge commit it announces, never the branch.

**Update 2026-12-10:** ka labels verified in gzapp.decks 47a5ac7 (doc.py LABELS["ka"]) and on PR #46 head 2f9aef31; #46 also adds parallel (bilingual) columns. Waits for owner word to arm. Re-pin the copy to #46 merge commit; decide the instruments layout (parallel ka/en vs separate) then.

**Update 2026-12-10 (brand-comms-01 REPLY 01a25e83):** #46 merged as gzapp.decks 7abe133 (verified on main; LABELS["ka"] present). Pin the whole copy to 7abe133. Since df021a8 it changed scripts/doc.py, theme/gzapp-doc.css and ADDED theme/gzapp-doc.json (the theme sidecar): copy that file too.

*References: legal-text-as-decks-document*

*Anchors: `gzapp.decks:scripts/doc.py::output_stem`, `gzapp.decks:theme/gzapp-doc.css::no-common-ligatures`*

*Observed 2026-12-09 (legal-expert)*
