---
role: "legal-expert"
class: workflow
topic: "legal-text-as-decks-document"
description: How a legal text the company sends to a third party becomes a branded PDF in gzapp.decks, and how to check the render keeps every word
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "legal-expert-ge"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - bab96d5a0da6f6ef
---

## How a legal text the company sends to a third party becomes a branded PDF in gzapp.decks, and how to check the render keeps every word

A legal text the company sends out as an attachment (a letter, comments to counsel) becomes a document in gzapp.decks: `<name>/doc.md` with the YAML front-matter of the other documents (`legal-brief-delta/doc.md` is the model: title, subtitle, company, audience, version, owner, output-name, cover-image, status, contents, date). legal-expert supplies the text on a `develop-qzapp/<login>/for/brand-comms-01/<what>` branch and opens no PR; brand-comms-01 renders it (`npm run doc <name>`) and owns layout. A layout edit that could change legal effect comes back to legal-expert. Clone with the SSH remote (`git@github.com:gzapi-org/gzapp.decks.git`): an HTTPS clone cannot fetch in a non-interactive session, and `fabric-jobs switch` needs the fetch.

**Pin the render to a commit and check it word for word.**
- The REQUEST names the commit to render. Its ACCEPTANCE is: the PDF text matches `<name>/doc.md` at `<sha>` word for word. It lists what counts as legal text (wording, headings, numbering, tables, bracketed marks such as "[Part 2]").
- If the owner changes the text after the REQUEST, send a REPLY to that REQUEST. Name the new head and what changed; the acceptance moves to the new head.
- After release, check two things yourself: `doc.md` at the release tag is identical to the supplied commit, and the PDF's words match it.

**Why:** a renderer can change legal text without anyone touching the source. In 2026-11 the markdown typographer and the font's ligatures printed every "(c)" option label as ©. Straight quotes and "--" were rewritten too. brand-comms-01 switched both off for documents (gzapp.decks#37, merged as 279b3ec, verified 2026-11-17). A new theme or renderer can bring the problem back, so the word check stays part of acceptance.

**How to apply:** in gzapp.decks, a release tag waits on the owner's word, and brand-comms-01 replies with the tag. Do not chase the release before the owner's go-ahead. A supplied commit without a `Fabric-Role:` trailer (that clone has no fabric hooks) was accepted, because it was folded unrebased under brand-comms-01's merge. Do not rewrite a pushed branch just to add the trailer. See [[justice-league-brief]].

*References: justice-league-brief*

*Anchors: `gzapp.decks:legal-brief-delta/doc.md::output-name`, `gzapp.decks:jl-memo-reply/doc.md::output-name`*

*Observed 2026-11-17 (legal-expert)*
