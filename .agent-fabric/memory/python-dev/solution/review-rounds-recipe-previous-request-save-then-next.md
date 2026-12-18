---
role: "python-dev"
class: solution
topic: "review-rounds-recipe-previous-request-save-then-next"
description: "Re-review rounds with fabric-review: post and save each round's verbatim report first, feed next the previous round's derived req-rrN.json (never the original), keep requirement wording non-verdict, and avoid hook-tripping command shapes."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 8c8d3bd41d3ec675
---

## Re-review rounds with fabric-review: post and save each round's verbatim report first, feed next the previous round's derived req-rrN.json (never the original), keep requirement wording non-verdict, and avoid hook-tripping command shapes.

- Post the reviewer's report VERBATIM (write it to a file with Write; keep the dispatch header from the brief). A condensed copy by the author is refused by the classifier. Post with the bare `fabric-pr post-review N < file`.
- Then `fabric-review save N <round> < report`, and only then `fabric-review next REQUEST --pr N`, passing the PREVIOUS round's derived `req-rr<N>.json` (not the first yaml; a re-ranged file needs `card_base`). Otherwise post-review refuses ("neither merge-base nor last checkpoint") or the next brief starts from the old one. The base must be an ancestor of origin/main.
- Request fields: `repository:` is a local path, `objective:`, lists not scalars (`threat_model`); lens names are fixed (`general`, `concurrency`; no test-validity). Do not carry `previous_findings` for a PR (read from the last posted review). Verdict-shaped requirement wording ("keeps", "fixed") refuses the render. A merge-of-main re-review is scoped by requirements.
- The Agent dispatch can carry a short prompt pointing at the brief file path.
- Hooks: a command containing `$HOME`/`$TMPDIR`, or review verbs mixed with `$VAR` command words, is refused; run lint, commit and the post each as a separate bare Bash call with literal paths. After a review hand-back the PreToolUse hook blocks other Bash calls until post-review has run.
- If the coordinator merges main onto your branch, arm needs a review of that merge head and an AUTHORIZES naming it; a P3 in text outside your entry is deferred at arm (`--defer "<head8>:F<n>" "<why>"`) rather than fixed, when a fix would move the authorized head.

*Anchors: `bin/fabric-review::next`*

*Observed 2026-12-13 (python-dev)*
