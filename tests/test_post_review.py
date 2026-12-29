#!/usr/bin/env python3
"""Tests for tools/fabric/github/post_review.py's internals; the behaviour
is tests/test_post_review_cli.py's, run through fabric-pr (ADR-040 §5
rule 5)."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools", "fabric"))
import gh  # noqa: E402
import results  # noqa: E402
import review_brief  # noqa: E402
from github import post_review, pr_reply, pr_review_status, review_coverage  # noqa: E402

LOC = "identities/roles/language-culture/locale/ge/team.md"


def main() -> int:
    fails = 0

    def check(label: str, good: bool) -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        fails += not good

    print("the marker is one string everywhere it is read")
    check("the reader's constant", post_review.REVIEW_MARKER == pr_review_status.REVIEW_MARKER)
    check("results.py's", results.REVIEW_MARKER is post_review.REVIEW_MARKER)

    print("the lane predicate agrees with pr-reply's")
    for b in ("h/l/feat/x", "h/l/Fix/x", "h/l/x", "dependabot/pub/a/b", "/l/feat/x", "snyk-bot/a/b/c"):
        check(f"'{b}'", post_review.branch_names_a_session(b) == pr_reply.branch_names_a_session(b))

    print("a report's dispatch header: only pinned posts (agent-fabric ADR-020 §5 rule 10)")

    def header(**req) -> str:
        """The header as review_brief renders it into a brief, for a request of these fields."""
        return "\n".join(review_brief.dispatch_header({"mode": "review", "repository": "/nowhere", **req}, None,
                                                       "claude", None, "d-1", "2026-10-14T00:00:00Z"))

    pinned, tree = header(range="a..b"), header(diff="/x.diff")
    check("the producer's two modes are what is told apart",
          '"evidence_mode": "pinned"' in pinned and '"evidence_mode": "working-tree"' in tree)
    for label, body, refused in (
        ("no header: posts", "F1 (P2) …", False),
        ("a pinned header: posts", f"{pinned}\nF1 (P2) …", False),
        ("a working-tree header: refused", f"{tree}\nF1 (P2) …", True),
        ("working-tree below the findings: refused", f"F1 (P2) …\n\n{tree}\n", True),
        ("a pinned and a working-tree header: refused", f"{pinned}\n{tree}", True),
        ("indented, tilde-fenced: refused", "  ~~~agent-fabric-dispatch v1\n" + tree.split("\n", 1)[1].rsplit("\n", 1)[0] + "\n  ~~~", True),
        ("evidence_mode explicitly working-tree on a ranged request: refused", header(range="a..b", evidence="working-tree"), True),
        ("no evidence_mode: refused", "```agent-fabric-dispatch v1\n{\"engine\": \"claude\"}\n```", True),
        ("not JSON: refused", "```agent-fabric-dispatch v1\nevidence_mode: pinned\n```", True),
        ("never closed: refused", pinned.rsplit("\n", 1)[0], True),
        ("another version's fence: refused, the name outside a header it reads", "```agent-fabric-dispatch v2\n{}\n```", True),
        ("CRLF line ends, working-tree: refused", tree.replace("\n", "\r\n") + "\r\nF1", True),
        ("CRLF line ends, pinned: posts", pinned.replace("\n", "\r\n") + "\r\nF1", False),
        ("evidence_mode given twice: refused",
         '```agent-fabric-dispatch v1\n{"evidence_mode": "working-tree", "evidence_mode": "pinned"}\n```', True),
        ("a pinned header whose JSON quotes a fence: posts",
         "````agent-fabric-dispatch v1\n{\"evidence_mode\": \"pinned\", \"note\": \"```\"}\n````", False),

        # CommonMark allows spaces between the fence and its info string (review of #259, F5).
        ("a spaced fence, working-tree: refused", tree.replace("```agent", "``` agent", 1) + "\nF1", True),
        ("a spaced tilde fence with a tab, working-tree: refused",
         "~~~ \tagent-fabric-dispatch v1\n" + tree.split("\n", 1)[1].rsplit("\n", 1)[0] + "\n~~~", True),
        ("a spaced fence, pinned: posts", pinned.replace("```agent", "```  agent", 1) + "\nF1", False),

        # A header DISPATCH_FENCE does not see is not read, so the name anywhere else refuses (review of #259, risk 1).
        ("a working-tree header in a blockquote: refused", "F1 (P2) …\n\n" + "\n".join("> " + l for l in tree.split("\n")), True),
        ("a pinned header in a blockquote: refused, unread", "\n".join("> " + l for l in pinned.split("\n")) + "\nF1", True),
        ("a working-tree header in a list item: refused",
         "- F1 (P2) quotes:\n  - " + tree.replace("\n", "\n    "), True),
        ("a pinned header, then a list item opening a working-tree one: refused",
         f"{pinned}\n- " + tree.replace("\n", "\n  "), True),
        ("a header nested in a list item's blockquote: refused",
         "1. F1 quotes:\n   > " + tree.replace("\n", "\n   > "), True),
        ("a spaced fence in a blockquote: refused", "\n".join("> " + l for l in tree.replace("```agent", "``` agent", 1).split("\n")), True),
        # Only a fence opens a header: prose and a quoted hunk naming it carry none, and post (supplier review, F1).
        ("the name in prose: posts", f"{pinned}\nF1 (P3) the agent-fabric-dispatch header is long", False),
        ("the version in inline code: posts", "F1 (P3) `agent-fabric-dispatch v1` is long", False),
        ("a quoted diff adding and removing a header's fence: posts, + and - opening no list item",
         "F1 (P2) quotes the hunk:\n```diff\n+```agent-fabric-dispatch v1\n+{}\n+```\n-```agent-fabric-dispatch v1\n```", False),
        ("a list item whose marker has a tab: refused", "-\t" + tree.replace("\n", "\n  "), True),
        ("a quoted hunk naming it: posts",
         "F1 (P2)\n```\n+DISPATCH_VERSION = \"agent-fabric-dispatch v1\"\n```", False),
    ):
        why = post_review.evidence_refusal(body)
        check(label, bool(why) is refused and (not refused or "agent-fabric-dispatch v1" in why))
    check("a working-tree refusal says what it read and the rule",
          all(w in post_review.evidence_refusal(tree) for w in ("'working-tree'", "ADR-020 §5 rule 10", "line 1")))
    quoted = post_review.evidence_refusal(f"{pinned}\nF1 quotes the fixture:\n\n````markdown\n{tree}\n````\n")
    check("a pinned report quoting a working-tree header: refused, saying a quote counts and where it is",
          "one it quotes too" in quoted and f"line {len(pinned.splitlines()) + 4}" in quoted)

    blockquoted = post_review.evidence_refusal("F1 (P2) …\n\n" + "\n".join("> " + l for l in tree.split("\n")))
    check(f"a stray name's refusal names its line and says what to do (got {blockquoted!r})",
          blockquoted.startswith("line 3 opens an agent-fabric-dispatch fence") and "blockquote" in blockquoted
          and "Take the block out" in blockquoted)
    later = post_review.evidence_refusal(f"{pinned}\nF1\n> {pinned.splitlines()[0]}")
    check("a stray after a recognised header is counted from the report's first line",
          later.startswith(f"line {len(pinned.splitlines()) + 2} opens"))
    check("a line is counted by \\n, not by every break splitlines knows",
          post_review.evidence_refusal(f"F1 a\u2028b\x0cc\nF2\n> {tree.splitlines()[0]}").startswith("line 3 ")
          and "header at line 2 " in post_review.evidence_refusal(f"F1 a\u2028b\n{tree}"))

    print("a pinned report names the one head it covers (agent-fabric ADR-020 §5 rule 10)")
    old, new = "a" * 40, "b" * 40

    def ranged(sha: str | None) -> str:
        """A pinned header as the brief renders it for a range whose head is sha."""
        return "\n".join(review_brief.dispatch_header({"mode": "review", "repository": "/nowhere", "range": "x..y"},
                                                       {"base_sha": "c" * 40, "head_sha": sha, "card_base": None},
                                                       "claude", None, "d-1", "2026-10-14T00:00:00Z"))
    for label, body, want, why in (
        ("no header: no head read here, so run() refuses it without --head", "F1 (P2) …", None, ""),
        ("one header: its head_sha", f"{ranged(old)}\nF1", old, ""),
        ("two headers on one head: that head", f"{ranged(old)}\nF1\n````\n{ranged(old)}\n````", old, ""),
        ("two headers on different heads: refused, naming both", f"{ranged(old)}\n{ranged(new)}", None,
         "different heads (aaaaaaaaaaaa at line 1, bbbbbbbbbbbb at line"),
        ("a header naming no head_sha: refused", f"{ranged(None)}\nF1", None, "names no head_sha"),
        ("a header from a request with no range: refused", header(range="a..b") + "\nF1", None, "names no head_sha"),
        ("an abbreviated sha: refused", f"{ranged(old[:12])}\nF1", None, "names no head_sha"),
        ("a sha-256 head: taken", f"{ranged('d' * 64)}\nF1", "d" * 64, ""),
    ):
        got, refusal = post_review.report_head(body)
        check(f"{label} (got {got!r}, {refusal!r})", got == want and (why in refusal if why else not refusal))

    print("a head that is not the PR's head is posted only when it is a commit of the PR, failing closed")
    real_run = gh.run
    try:
        for label, out, want in (
            ("listed: posts", [[{"sha": new}], [{"sha": old}]], ""),
            ("not listed: refused", [[{"sha": new}]], "is not a commit of PR #1"),
            ("a failing call: refused", None, "could not be read"),
            ("an error object for a page: refused", [{"message": "Not Found"}], "could not be read"),
            ("output that is not JSON: refused", "not json", "could not be read"),
            ("not in 250, GitHub's cap: the compare decides, and a failing one refuses", [[{"sha": new}] * 250],
             "the compare failed"),
            ("in 250, the cap: posts", [[{"sha": new}] * 249 + [{"sha": old}]], ""),
        ):
            gh.run = (lambda out: lambda args, **kw: (_ for _ in ()).throw(gh.GhError("gh api", "Not Found", 404))
                      if out is None else out if isinstance(out, str) else json.dumps(out))(out)
            got = post_review.pr_commit_refusal("o/r", "1", old, new, "main")
            check(f"{label} (got {got!r})", want in got if want else got == "")
    finally:
        gh.run = real_run

    print("a sha beyond GitHub's 250-commit cut is a commit of the PR iff an ancestor of the head and off the base")
    cut_pages = [[{"sha": new}] * 250]

    def comparing(answers: dict, calls: list):
        def fake(args, **kw):
            if "compare" not in args[1]:
                return json.dumps(cut_pages)
            calls.append(args[1])
            spec = args[1].split("/compare/")[1]
            out = answers.get("up" if spec.startswith(old) else "down")
            if out is None:
                raise gh.GhError("gh api", "Not Found", 404)
            return out
        return fake
    try:
        for label, answers, want in (
            ("ancestor of the head, ahead of the base: posts", {"up": "ahead 3", "down": "ahead 5"}, ""),
            ("identical to the head: posts", {"up": "identical 0", "down": "ahead 5"}, ""),
            ("not an ancestor (diverged): refused", {"up": "diverged 2", "down": "ahead 5"}, "compare says 'diverged'"),
            ("not an ancestor (behind): refused", {"up": "behind 2", "down": "ahead 5"}, "compare says 'behind'"),
            ("on the base: refused", {"up": "ahead 3", "down": "ahead 0"}, "already on main"),
            ("the ancestor compare fails: refused", {"down": "ahead 5"}, "the compare failed"),
            ("the base compare fails: refused", {"up": "ahead 3"}, "the compare failed"),
            ("an unreadable answer: refused", {"up": "ahead", "down": "ahead 5"}, "the compare failed"),
            ("a non-numeric ahead_by: refused", {"up": "ahead 3", "down": "ahead x"}, "the compare failed"),
        ):
            calls: list = []
            gh.run = comparing(answers, calls)
            got = post_review.pr_commit_refusal("o/r", "1", old, new, "main")
            check(f"{label} (got {got!r})", want in got if want else got == "")
            if want:
                check("  the refusal names what was checked", "ancestor of the head" in got and "250 commits" in got)
        calls = []
        gh.run = comparing({"up": "ahead 3", "down": "ahead 5"}, calls)
        post_review.pr_commit_refusal("o/r", "1", old, new, "rel/x")
        check(f"the compares are old...head and base...old, the base ref's slash kept (got {calls})",
              calls == [f"repos/o/r/compare/{old}...{new}?per_page=1", f"repos/o/r/compare/rel/x...{old}?per_page=1"])
    finally:
        gh.run = real_run

    print("the posted report carries no dispatch header (review of #259, risk 1)")
    named = header(range="a..b", job_id="j9")
    check("the fixture header names a job", '"job_id": "j9"' in named)
    strip = post_review.without_dispatch_headers
    for label, body, want in (
        ("no header: the report byte for byte", "F1 (P2) …\r\n\n", "F1 (P2) …\r\n\n"),
        ("a pinned header on top: only the findings", f"{named}\n\nF1 (P2) …", "F1 (P2) …"),
        ("a spaced fence: taken out too", named.replace("```agent", "``` agent", 1) + "\nF1", "F1"),
        ("CRLF line ends: taken out", (named + "\nF1").replace("\n", "\r\n"), "F1"),
        ("CRLF line ends: the rest keeps them", (named + "\nF1\nF2\n").replace("\n", "\r\n"), "F1\r\nF2"),
        ("line breaks splitlines knows besides \\n: kept as they are",
         f"{named}\nF1 a\u2028b\x0cc\x1dd\u0085e", "F1 a\u2028b\x0cc\x1dd\u0085e"),
        ("two headers, one quoted: both out, the prose kept",
         f"{named}\nF1 quotes it:\n\n````markdown\n{named}\n````\nF2", "F1 quotes it:\n\n````markdown\n````\nF2"),
        ("a longer fence holding a fence-like line: the whole header out",
         "````agent-fabric-dispatch v1\n{\"evidence_mode\": \"pinned\", \"note\": \"```\"}\n````\nF1", "F1"),
        ("another version's block: kept", "```agent-fabric-dispatch v2\n{}\n```", "```agent-fabric-dispatch v2\n{}\n```"),
    ):
        got = strip(body)
        check(f"{label} (got {got!r})", got == want and review_brief.DISPATCH_VERSION not in got)

    print("locale_only fails closed")
    real_run = gh.run

    def answering(out=None, fail=False):
        def fake(args, **kw):
            if fail:
                raise gh.GhError("gh api", "Not Found (HTTP 404)", 404)
            return out if isinstance(out, str) else json.dumps(out)
        return fake

    cases = [
        ("one locale file", [[{"filename": LOC}]], True),
        ("a role's locale at the operator's tree", [[{"filename": "operator/" + LOC}]], True),
        ("the shared prompt pieces did not move", [[{"filename": "operator/identities/prompt/locale/ge/team.md"}]], False),
        ("two pages of locale files", [[{"filename": LOC}], [{"filename": LOC.replace("team", "b")}]], True),
        ("a failing call", None, False),
        ("an error object for a page", [{"message": "Not Found"}], False),
        ("items that are not files", [["not an object"]], False),
        ("an empty list", [[]], False),
        ("a file with no name", [[{"filename": None}]], False),
        ("a code file renamed into locale/", [[{"filename": LOC, "previous_filename": "tools/x.py"}]], False),
        ("a path nested below a locale", [[{"filename": LOC.replace("team.md", "sub/x.md")}]], False),
        ("a name carrying a newline", [[{"filename": LOC + "\ntools/x.py"}]], False),
        ("3000 files, the list cap", [[{"filename": LOC}] * 3000], False),
        ("2999 files", [[{"filename": LOC}] * 2999], True),
        ("output that is not JSON", "not json", False),
    ]
    try:
        for label, out, want in cases:
            gh.run = answering(out, fail=out is None)
            check(label, post_review.locale_only("o/r", "1") is want)
    finally:
        gh.run = real_run

    print("a PR payload with a head but no branch refuses before the lane guard")
    real_view, real_run, real_repo = gh.pr_view, gh.run, os.environ.get("GH_REPO")
    real_state = os.environ.get("AGENT_FABRIC_STATE_DIR")
    state_dir = tempfile.mkdtemp(prefix="post-review-state-")
    os.environ["AGENT_FABRIC_STATE_DIR"] = state_dir
    import ledger
    os.makedirs(os.path.dirname(ledger.path()))
    with open(ledger.path(), "w", encoding="utf-8") as fh:  # the dispatch row the brief's header is checked against
        fh.write(json.dumps({"schema_version": 1, "engine": "claude", "attribution": "dispatch", "dispatch_id": "d-1",
                             "purpose": "review", "base_sha": "b" * 40, "head_sha": "a" * 40, "session_id": "s", "agent_id": "a"}) + "\n")
    gh.pr_view = lambda n, fields, **kw: {"number": n, "state": "OPEN", "headRefOid": "abc"}
    gh.run = lambda args, **kw: "o/r\n"
    # The repository is named, never read from the checkout's origin (a copy without a remote has none).
    os.environ["GH_REPO"] = "o/r"
    try:
        # A v2 report, since a report without a range is refused before the PR is read; its range is checked later.
        header = json.dumps({"dispatch_id": "d-1", "purpose": "review", "evidence_mode": "pinned", "base_sha": "b" * 40,
                             "head_sha": "a" * 40, "card_base": "c" * 40, "config": "d" * 64})
        post_review.run(["552"], f"```{review_brief.DISPATCH_VERSION}\n{header}\n```\nfindings\n\nFinding: none\n\n"
                                 f"```{review_coverage.BLOCK_INFO}\n{{\"paths\": {{}}, \"lenses\": {{}}}}\n```\n")
        check("refused", False)
    except post_review.Refused as e:
        check("refused, naming the branch", "head branch" in str(e))
    finally:
        gh.pr_view, gh.run = real_view, real_run
        if real_repo is None:
            os.environ.pop("GH_REPO", None)
        else:
            os.environ["GH_REPO"] = real_repo
        if real_state is None:
            os.environ.pop("AGENT_FABRIC_STATE_DIR", None)
        else:
            os.environ["AGENT_FABRIC_STATE_DIR"] = real_state
        shutil.rmtree(state_dir, ignore_errors=True)

    print("the read-back compares what the shared parser finds with what was validated")
    mk = review_coverage.Marker("b" * 40, "a" * 40, "c" * 40, "d" * 64)
    cov = review_coverage.Coverage({"x.py": ("read", "")}, {})
    whole = mk.line() + "\nreport\n\n" + review_coverage.render_block(cov) + "\n"
    check("a body that reads as the validated marker and coverage: no refusal", post_review.readback_refusal(whole, mk, cov) == "")
    check("another coverage: refused",
          "another range or another coverage" in post_review.readback_refusal(
              whole, mk, review_coverage.Coverage({"y.py": ("read", "")}, {})))
    check("another marker: refused",
          "another range or another coverage" in post_review.readback_refusal(
              whole, review_coverage.Marker("e" * 40, "a" * 40, "c" * 40, "d" * 64), cov))
    check("a block swallowed by an open fence: refused",
          "does not read back" in post_review.readback_refusal(
              mk.line() + "\nreport\n```text\n" + review_coverage.render_block(cov) + "\n", mk, cov))
    print("the range the headers name: one v2 marker, or none (agent-fabric ADR-065 §5 rule 4)")
    B, H, C, K = "1" * 40, "2" * 40, "3" * 40, "4" * 64

    def ranged(**over) -> str:
        fields = {"evidence_mode": "pinned", "base_sha": B, "head_sha": H, "card_base": C, "config": K, **over}
        return "```agent-fabric-dispatch v1\n" + json.dumps({k: v for k, v in fields.items() if v != "-"}) + "\n```\n"

    want = review_coverage.Marker(B, H, C, K)
    check("every header naming the same four: the marker", post_review.report_range(ranged() + "F1") == (want, ""))
    check("the same range twice is one", post_review.report_range(ranged() + "x\n" + ranged()) == (want, ""))
    check("a header from before the fields: no marker, no refusal (v1)", post_review.report_range(ranged(card_base="-", config="-") + "F1") == (None, ""))
    check("no header: no marker", post_review.report_range("F1") == (None, ""))
    for label, text, why in (
        ("a different config", ranged() + ranged(config="5" * 64), "different ranges"),
        ("a different base", ranged() + ranged(base_sha=C), "different ranges"),
        ("a different card", ranged() + ranged(card_base=B), "different ranges"),
        ("one with the fields and one without", ranged() + ranged(card_base="-", config="-"), "some of its dispatch headers"),
        ("no card_base", ranged(card_base="-"), "card_base"), ("no config but a card_base", ranged(config="-"), "config"),
        ("no base_sha", ranged(base_sha="-"), "base_sha"), ("a null base_sha", ranged(base_sha=None), "base_sha"),
        ("an abbreviated head", ranged(head_sha=H[:12]), "head_sha"), ("a number for the config", ranged(config=7), "config"),
        ("a sha256-length base", ranged(base_sha="1" * 64), "base_sha"),
    ):
        got, refusal = post_review.report_range(text + "F1")
        check(f"{label}: refused", got is None and why in refusal)
    # The producer's own header (review_brief.dispatch_header) for a ranged request: once it carries card_base and
    # config, post-review reads exactly those into the marker; before, it names a v1 report. Either way the two agree.
    info = {"base_sha": B, "head_sha": H, "card_base": C}
    made = "\n".join(review_brief.dispatch_header({"mode": "review", "repository": "/nowhere", "range": f"{B}..{H}"}, info,
                                                  "claude", None, "d-1", "2026-10-14T00:00:00Z"))
    fields = json.loads(made.split("\n", 1)[1].rsplit("\n", 1)[0])
    got, refusal = post_review.report_range(made + "\nF1")
    if "config" in fields:
        check("the renderer's own header is read into the v2 marker", refusal == "" and got == review_coverage.Marker(B, H, C, fields["config"], fields["engine_commit"]))
    else:
        check("a renderer whose header lacks the fields posts v1", (got, refusal) == (None, ""))

    print("the engine the headers name goes into the marker, and they agree on it (agent-fabric ADR-065 §5 rule 8)")
    E = "5" * 40
    key = review_brief.ENGINE_COMMIT_KEY
    check("every header naming one engine: the marker carries it",
          post_review.report_range(ranged(**{key: E}) + ranged(**{key: E}) + "F1") == (review_coverage.Marker(B, H, C, K, E), ""))
    check("a dirty or unknown engine is carried as written", all(
        post_review.report_range(ranged(**{key: v}) + "F1") == (review_coverage.Marker(B, H, C, K, v), "")
        for v in (E + review_brief.DIRTY, review_brief.ENGINE_UNKNOWN)))
    for label, text, why in (
        ("two engines", ranged(**{key: E}) + ranged(**{key: "6" * 40}), "different engines"),
        ("one header with an engine and one without", ranged(**{key: E}) + ranged(), "different engines"),
        ("an engine and another range", ranged(**{key: E}) + ranged(base_sha=C, **{key: "6" * 40}), "different ranges"),
        ("an abbreviated engine", ranged(**{key: E[:12]}), key), ("a number for the engine", ranged(**{key: 5}), key),
        ("an engine marked otherwise than -dirty", ranged(**{key: E + "-modified"}), key),
    ):
        got, refusal = post_review.report_range(text + "F1")
        check(f"{label}: refused", got is None and why in refusal)

    print("machinery_refusal: a machinery PR's review is posted only from a clean engine on main")

    class Files:
        listed: object = []
        read: list = []

        def __init__(self, repo, pr):
            self.repo = repo

        def files(self):
            Files.read.append(self.repo)
            if isinstance(Files.listed, Exception):
                raise Files.listed
            return Files.listed

    saved = (post_review.evidence.PrEvidence, review_brief.engine_problem, review_brief.FABRIC_ROOT)
    asked: list = []
    # The rule judges only the engine's own repository, its root's origin: these cases post to o/r, so the engine
    # root is one whose origin names o/r, and the cases judge what they judged before the rule had that scope.
    engines = tempfile.mkdtemp()
    genv = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for name, url in (("o-r", "git@github.com:o/r.git"), ("other", "https://github.com/BlueTeam-OU/agent-fabric.git"),
                      ("no-origin", None)):
        subprocess.run(["git", "init", "-q", os.path.join(engines, name)], check=True, capture_output=True, env=genv,
                       timeout=30)
        if url:
            subprocess.run(["git", "-C", os.path.join(engines, name), "remote", "add", "origin", url], check=True,
                           capture_output=True, env=genv, timeout=30)
    review_brief.FABRIC_ROOT = os.path.join(engines, "o-r")
    post_review.evidence.PrEvidence = Files
    fallbacks: list = []
    review_brief.engine_problem = lambda engine, fallback=None, root=None: (
        asked.append(engine) or fallbacks.append((fallback, root)) or ("" if engine == E else f"bad {engine}"))
    try:
        for label, listed, engine, refused in (
            ("a machinery PR, a clean engine on main: posts", [{"filename": "tools/fabric/github/arm.py"}], E, False),
            ("a machinery PR, an engine engine_problem refuses: refused", [{"filename": "tools/fabric/github/arm.py"}],
             E + review_brief.DIRTY, True),
            ("a machinery PR whose marker names no engine: refused", [{"filename": "runtime/claude-code/review/lenses/x.md"}],
             None, True),
            ("a file renamed out of the set: refused", [{"filename": "elsewhere.py", "previous_filename": "tools/fabric/errors.py"}],
             None, True),
            ("a PR outside the set: posts whatever the engine", [{"filename": "docs/x.md"}], None, False),
            ("a file list that cannot be read, no engine: refused", gh.GhError("gh api", "HTTP 502"), None, True),
            ("a file list that cannot be read, a clean engine: posts", gh.GhError("gh api", "HTTP 502"), E, False),
        ):
            Files.listed, asked[:] = listed, []
            refusal = post_review.machinery_refusal("/clone", "o/r", "7", review_coverage.Marker(B, H, C, K, engine))
            check(label, bool(refusal) is refused and (not refused or (post_review.MACHINERY_RULE in refusal
                                                                       and "clean control plane at main" in refusal)))
        cut = lambda *names: post_review.evidence.Incomplete("files", 3000, 3000, tuple({"filename": n} for n in names))
        for label, listed, engine, says in (
            ("a list cut at GitHub's cap whose listed part meets the set, no engine: refused as a machinery change",
             cut("docs/x.md", "tools/fabric/review_lines.py"), None, "changes the review machinery"),
            ("a cut list whose listed part does not, no engine: refused, the rest unknown, no retry offered",
             cut("docs/x.md"), None, "could not be read whole"),
            ("a list GitHub failed to give, no engine: refused, the retry offered", gh.GhError("gh api", "HTTP 502"), None,
             "post again once GitHub lists its files"),
        ):
            Files.listed = listed
            refusal = post_review.machinery_refusal("/clone", "o/r", "7", review_coverage.Marker(B, H, C, K, engine))
            check(label, says in refusal and ("post again" in refusal) is isinstance(listed, gh.GhError))
        Files.listed = cut("tools/fabric/review_lines.py")
        check("…a cut list that meets the set, a clean engine on main: posts",
              post_review.machinery_refusal("/clone", "o/r", "7", review_coverage.Marker(B, H, C, K, E)) == "")
        Files.listed, fallbacks[:] = [{"filename": "tools/fabric/github/arm.py"}], []
        post_review.machinery_refusal("/clone", "o/r", "7", review_coverage.Marker(B, H, C, K, E))
        check("the engine is read in the engine root, the PR's clone only its fallback",
              fallbacks == [("/clone", None)])
        Files.listed = [{"filename": "docs/x.md"}]
        asked[:] = []
        post_review.machinery_refusal("/clone", "o/r", "7", review_coverage.Marker(B, H, C, K, None))
        check("outside the set the engine is not even read", asked == [])

        print("machinery_refusal: only a PR of the engine's own repository is judged")
        machinery_pr = [{"filename": "tools/fabric/github/arm.py"}]
        check("the engine root's origin is matched case-blind: O/R is o/r", review_brief.machinery_applies("O/R"))
        review_brief.FABRIC_ROOT = os.path.join(engines, "other")
        for label, listed, engine in (
            ("another repository's machinery-path PR, no engine: posts", machinery_pr, None),
            ("…a dirty engine: posts", machinery_pr, E + review_brief.DIRTY),
            ("…its file list failing at GitHub: posts", gh.GhError("gh api", "HTTP 502"), None),
        ):
            Files.listed, Files.read[:], asked[:] = listed, [], []
            refusal = post_review.machinery_refusal("/clone", "o/r", "7", review_coverage.Marker(B, H, C, K, engine))
            check(f"{label}, its files never asked for nor its engine read",
                  refusal == "" and Files.read == [] and asked == [])
        review_brief.FABRIC_ROOT = os.path.join(engines, "no-origin")
        Files.listed, Files.read[:] = machinery_pr, []
        refusal = post_review.machinery_refusal("/clone", "o/r", "7", review_coverage.Marker(B, H, C, K, None))
        check("an engine root whose origin cannot be read: the rule applies, the files asked for, no engine refused",
              post_review.MACHINERY_RULE in refusal and Files.read == ["o/r"])
        review_brief.FABRIC_ROOT = os.path.join(engines, "absent")
        check("…an engine root that is no directory: it applies too", review_brief.machinery_applies("o/r"))
        review_brief.FABRIC_ROOT = os.path.join(engines, "o-r")
        Files.listed, Files.read[:] = machinery_pr, []
        post_review.machinery_refusal("/clone", "o/r", "7", review_coverage.Marker(B, H, C, K, None))
        check("…and the engine's own repository's files are asked for (the control of the cases that ask nothing)",
              Files.read == ["o/r"])
    finally:
        post_review.evidence.PrEvidence, review_brief.engine_problem, review_brief.FABRIC_ROOT = saved
        shutil.rmtree(engines, ignore_errors=True)
    # j837: post-review takes the adjudication path by the header's purpose alone, so the second engine's purpose
    # (review_codex passes second-engine-review for every mode) must not replace an adjudication's.
    def purpose_of(mode: str, passed: str | None) -> tuple:
        made = "\n".join(review_brief.dispatch_header({"mode": mode, "repository": "/nowhere", "range": f"{B}..{H}"}, info,
                                                      "codex", passed, "d-2", "2026-10-14T00:00:00Z"))
        return post_review.report_purpose(made + "\nF1")
    check("a second engine's finding-adjudication header still names finding-adjudication, the purpose post-review reads",
          purpose_of("finding-adjudication", "second-engine-review") == (post_review.ADJUDICATION_PURPOSE, ""))
    check("…while its review and re-review keep second-engine-review",
          [purpose_of(m, "second-engine-review")[0] for m in ("review", "re-review")] == ["second-engine-review"] * 2)
    check("first_dispatch_header gives the fenced block as written", post_review.first_dispatch_header("x\n" + ranged() + "y") == ranged().rstrip("\n"))
    check("…and nothing for none, or for one never closed", post_review.first_dispatch_header("x") == ""
          and post_review.first_dispatch_header("```agent-fabric-dispatch v1\n{}") == "")

    one = f"```{review_coverage.BLOCK_INFO}\n" + json.dumps({"paths": {"a.py": {"status": "read"}}, "lenses": {}}) + "\n```"
    rest, cov = post_review.v2_report("findings\n\n" + one + "\n")
    check("v2_report: the report without its block, and the block read", rest == "findings" and list(cov.paths) == ["a.py"])
    for label, text in (("a marker-like line", "<!-- agent-fabric-review v2 -->\n" + one), ("a second block", one + "\n" + one),
                        ("no block", "findings"), ("only a block", one)):
        try:
            post_review.v2_report(text)
            check(f"v2_report: {label}: refused", False)
        except post_review.Refused:
            check(f"v2_report: {label}: refused", True)

    print("--help and a usage error never wait on an open stdin (review of #71)")
    shim = [os.path.join(HERE, "bin", "fabric-pr"), "post-review"]
    for args, want in ((["--help"], 0), (["--bogus"], 2)):
        held = subprocess.Popen([*shim, *args], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        try:
            rc = held.wait(timeout=20)
        except subprocess.TimeoutExpired:
            held.kill()
            held.wait()
            rc = None
        finally:
            held.stdin.close()
        check(f"{' '.join(args)} exits {want} with stdin still open", rc == want)
    print("--help's examples: the review class's form, and that the guard no longer exempts it (review of #283, F2; ADR-065)")
    spec = importlib.util.spec_from_file_location(
        "review_bash_guard", os.path.join(HERE, "runtime", "claude-code", "hooks", "review-bash-guard.py"))
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    examples, cur = [], None
    for line in post_review.HELP.splitlines():
        if line.startswith("  fabric-pr post-review 552"):
            cur = [line[2:]]
        elif cur is not None:
            cur.append(line[2:])
            if line == "  EOF":
                examples.append("\n".join(cur))
                cur = None
    check(f"one example, the review class's form: no --head, and no header-less form is shown ({len(examples)} found)",
          len(examples) == 1 and "--head" not in examples[0].splitlines()[0])
    if len(examples) == 1:
        check("it opens its body with an agent-fabric-dispatch v1 block",
              examples[0].splitlines()[1] == f"```{review_brief.DISPATCH_VERSION}")
        # The session posts (ADR-065 §5 rule 6): the guard keeps no exemption
        # for the review class's form, which its ordinary rules refuse.
        check("the guard has no review-post exemption, and refuses the review class's form",
              not hasattr(guard, "posted_review") and guard.verdict(examples[0]) is not None)
    print(f"\n{'FAILED' if fails else 'all passed'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
