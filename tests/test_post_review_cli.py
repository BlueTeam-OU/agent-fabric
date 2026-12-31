#!/usr/bin/env python3
"""fabric-pr post-review, driven through the real script with a
mocked `gh` on PATH. Ported from runtime/github/test_post-review.sh
(ADR-040 Wave 6), case for case.

What this exists to hold still: the MARKER. The review class's review is
authored by the same GitHub account as every other session's work, so
nothing but an exact marker distinguishes it from a thread reply — and
pr-review-status reads that exact string. A marker that drifts on one
side turns real review coverage back into "0 reviews", silently, which is
the failure this whole mechanism was built to end. Plain script: prints
ok/FAIL, exit 1 on any failure."""
from __future__ import annotations

import glob
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree  # noqa: E402 — tests/, the script's own directory
from engine_copy import engine_copy  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
scrub_process_env()

# Every git this suite starts, fixture or under test, reads none of the
# caller's ~/.gitconfig: set here, it reaches the calls that pass no env.
os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The command runs from an engine COPY (tests/engine_copy.py): the engine root whose origin and default branch the
# review-machinery rule reads is the checkout the code runs from (agent-fabric ADR-045 §5 rule 1), so a case's engine
# is the copy whose bin/fabric-pr it runs. POST_REVIEW, a script given by hand, runs as it is.
POST_REVIEW = os.path.abspath(os.environ["POST_REVIEW"]) if os.environ.get("POST_REVIEW") else ""
if not os.path.isfile(POST_REVIEW or os.path.join(ROOT, "bin", "fabric-pr")):
    sys.exit(f"test: script under test not found at {POST_REVIEW or os.path.join(ROOT, 'bin', 'fabric-pr')}")


def under_test(engine: str) -> list[str]:
    return ["bash", POST_REVIEW] if POST_REVIEW else [os.path.join(engine, "bin", "fabric-pr"), "post-review"]
# Both ends of the marker contract are Python modules, run as the commands
# every caller uses (fabric-pr post-review, fabric-pr review-status).
EMITTER = os.path.join(ROOT, "tools", "fabric", "github", "post_review.py")
READER = os.path.join(ROOT, "tools", "fabric", "github", "pr_review_status.py")
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
from github.review_status.verdicts import head_covered  # noqa: E402 — the gate's own coverage test
from github import review_coverage as rcov  # noqa: E402
from github import post_review as post_review_mod  # noqa: E402
import errors as errs  # noqa: E402
import review_lines as rlines  # noqa: E402
# The card and config every header below names; a case that needs the config the tool itself computes asks for it.
CARD, CONFIG = "5" * 40, "6" * 64

# The fake gh: the PR, its files as REST pages, and the POST, whose body is
# recorded so a case asserts on what was SENT, not on what the script said
# it would send.
GH_MOCK = r"""#!/usr/bin/env bash
S="$GH_STATE"
case "$1" in
  repo) echo "gzapi-org/gzapp"; exit 0 ;;
  pr)   cat "$S/pr.json"; exit 0 ;;
  api)
    # The merge-base of the PR with its base branch, as `--jq .merge_base_commit.sha` leaves it.
    case "$2" in */compare/*)
      # A cut commit list is decided by two compares, `<sha>...<head>` and `<base>...<sha>`: told apart by the sha before the dots.
      if [ -f "$S/cmp_up" ] && [ "$4" != ".merge_base_commit.sha" ]; then
        # base_refusal's merge-base read (its --jq) is not one of the two, and takes the merge-base file.
        spec="${2##*/compare/}"; spec="${spec%%\?*}"; sha="$(cat "$S/cmp_sha")"
        echo "COMPARE $spec" >> "$S/calls"
        if [ "${spec%%...*}" = "$sha" ]; then cat "$S/cmp_up"; exit 0; fi
        if [ "${spec##*...}" = "$sha" ]; then cat "$S/cmp_down"; exit 0; fi
      fi
      [ -f "$S/mergebase" ] && { cat "$S/mergebase"; exit 0; }
      echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
    esac
    # gh.api_list: `api -i <path>`, the status line and headers, a blank line, the list.
    if [ "$2" = "-i" ]; then
      case "$3" in
        */reviews*) f="$S/reviews.json" ;;
        */commits*) f="$S/commits_flat.json" ;;
        *) f="" ;;
      esac
      [ -n "$f" ] && [ -f "$f" ] && { printf 'HTTP/2.0 200 OK\r\n\r\n'; cat "$f"; exit 0; }
      echo "gh: Not Found (HTTP 404)" >&2; exit 1
    fi
    # evidence.py reads through gh.api: `api <path> --method GET --paginate --slurp`; the older form put the flags first.
    if [ "$2" = "--paginate" ] || [ "$3" = "--method" -a "$4" = "GET" -a "$5" = "--paginate" ]; then
      P="$2"; [ "$2" = "--paginate" ] && P="$4"
      case "$P" in */commits*)
        [ -f "$S/commits.json" ] && { cat "$S/commits.json"; exit 0; }
        echo '[{"message":"Not Found","documentation_url":"https://docs.github.com","status":"404"}]'
        echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
      esac
      # Kept apart from calls, whose line count numbers the payloads.
      echo "FILES $P" >> "$S/files_reads"
      [ -f "$S/files.json" ] && { cat "$S/files.json"; exit 0; }
      # As real gh does under --slurp: the error BODY on stdout, wrapped,
      # and a failing status (review of #70: stderr alone hid the case).
      echo '[{"message":"Not Found","documentation_url":"https://docs.github.com","status":"404"}]'
      echo "gh: Not Found (HTTP 404)" >&2; exit 1
    fi
    for a in "$@"; do
      [ "$prev" = "--input" ] && cp "$a" "$S/payload.json"
      prev="$a"
    done
    echo "POST $2" >> "$S/calls"
    # Every payload kept in call order (payload.json is the last): a report moved to a comment is two posts.
    for a in "$@"; do
      [ "$prev" = "--input" ] && cp "$a" "$S/payload.$(wc -l < "$S/calls").json"
      prev="$a"
    done
    [ -f "$S/api_fail_reviews" ] && case "$2" in */reviews) echo "gh: Validation Failed (HTTP 422)" >&2; exit 1 ;; esac
    [ -f "$S/api_empty_reviews" ] && case "$2" in */reviews) echo ""; exit 0 ;; esac
    [ -f "$S/api_empty_comments" ] && case "$2" in */comments) echo ""; exit 0 ;; esac
    [ -f "$S/api_fail" ] && { echo "gh: Validation Failed (HTTP 422)" >&2; exit 1; }
    [ -f "$S/api_empty" ] && { echo ""; exit 0; }
    echo "https://github.com/gzapi-org/gzapp/pull/1#pullrequestreview-1"
    exit 0 ;;
esac
echo "mock gh: unhandled $1" >&2; exit 1
"""


def rs_cfg():
    """The status reader's configuration for the account the cases post as: no posters, no verdict authors."""
    from github.review_status.config import read_config
    return read_config({})


def reader_marker() -> str:
    """The reader's REVIEW_MARKER, from the one file of pr_review_status.py
    and its parts (tools/fabric/github/review_status/) that defines it;
    none, or two, is no answer."""
    parts = sorted(glob.glob(os.path.join(os.path.dirname(READER), "review_status", "*.py")))
    found = [m for m in (marker_of(f) for f in [READER, *parts]) if m]
    return found[0] if len(found) == 1 else ""


def marker_of(path: str) -> str:
    """The REVIEW_MARKER constant as the source spells it, quotes dropped."""
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("REVIEW_MARKER = "):
                return line.split("=", 1)[1].strip().replace("'", "").replace('"', "")
    return ""


def main() -> int:
    fails = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal fails
        print(f"  {'ok  ' if good else 'FAIL'} {label}")
        if not good and detail:
            print("      " + detail.replace("\n", "\n      "))
        fails += not good

    host = subprocess.run(["hostname", "-s"], stdout=subprocess.PIPE, text=True, check=True, timeout=10).stdout.strip()
    clone_name = "gzapp-testclone"
    # The session is the agent (login), not the clone directory; the
    # clone's name is still accepted as this session for older branches.
    me = f"{host}/{pwd.getpwuid(os.geteuid()).pw_name}"
    me_legacy = f"{host}/{clone_name}"
    other = f"{host}/gzapp-otherclone"

    with tempfile.TemporaryDirectory() as sandbox:
        clone, state = f"{sandbox}/{clone_name}", f"{sandbox}/state"
        for d in (clone, f"{sandbox}/bin", state):
            os.makedirs(d)
        subprocess.run(["git", "-C", clone, "init", "-q"], check=True, timeout=30, stderr=subprocess.DEVNULL, env=git_env())
        genv = git_env()
        # The engines a case runs from, copies of this checkout: "none" has no origin, so the rule cannot tell which
        # repository is the engine's and judges (the default, as an engine root that was no checkout before);
        # "same"'s origin is the repository the mock serves, so the rule judges its PRs; "other"'s is another.
        engines = {}
        for name, url in (("none", None), ("same", "git@github.com:gzapi-org/gzapp.git"),
                          ("other", "https://github.com/BlueTeam-OU/agent-fabric.git")):
            engines[name] = engine_copy(f"{sandbox}/engine-{name}", only=("bin/", "tools/", "runtime/", "routing/"),
                                        git=True)
            if url:
                subprocess.run(["git", "-C", engines[name], "remote", "add", "origin", url], check=True,
                               capture_output=True, env=genv, timeout=30)

        def git(*args: str) -> str:
            r = subprocess.run(["git", "-C", clone, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                               capture_output=True, text=True, env=genv, timeout=60)
            if r.returncode:
                raise RuntimeError(f"git {args}: {r.stderr}")
            return r.stdout.strip()

        def commit(msg: str, files: dict) -> str:
            for name, text in files.items():
                path = os.path.join(clone, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
            git("add", "-A")
            git("commit", "-q", "-m", msg)
            return git("rev-parse", "HEAD")

        # The PR's head, an older commit of it a report may have reviewed, and the merge-base both start from: real
        # commits, because a v2 report's range is checked in this clone.
        ROOT_C = commit("root", {"r.txt": "r\n"})
        OLD = commit("old", {"o.py": "o\n"})
        HEAD = commit("head", {"h.py": "h\n"})
        with open(f"{sandbox}/bin/gh", "w", encoding="utf-8") as fh:
            fh.write(GH_MOCK)
        os.chmod(f"{sandbox}/bin/gh", 0o755)
        base = {k: v for k, v in os.environ.items()
                if not k.startswith(("GITHUB_", "AGENT_FABRIC_", "CLAUDE_", "ANTHROPIC_")) and k != "GIT_DIR"}
        # The repository the mock serves (gh.this_repo never reads gh's default).
        base["GH_REPO"] = "gzapi-org/gzapp"
        base.update(PATH=f"{sandbox}/bin:{base.get('PATH', '')}", GH_STATE=state)

        def drop(name: str) -> None:
            for n in {name, "commits_flat.json" if name == "commits.json" else name}:
                if os.path.exists(f"{state}/{n}"):
                    os.remove(f"{state}/{n}")

        def put(name: str, text: str) -> None:
            with open(f"{state}/{name}", "w", encoding="utf-8") as fh:
                fh.write(text)
            if name == "commits.json":   # gh.api_list reads the flat list, post_review's own call the pages
                with open(f"{state}/commits_flat.json", "w", encoding="utf-8") as fh:
                    json.dump([c for page in json.loads(text) for c in page], fh)

        def set_pr(branch: str, *files: str) -> None:
            """The PR on <branch>, changing <files> ("old=>new" a rename);
            none: the head's own o.py and h.py, which no review-machinery path is (ADR-065 §5 rule 8 asks nothing of
            the engine then). A case of a file list that cannot be read drops files.json after."""
            files = files or ("o.py", "h.py")
            put("pr.json", json.dumps({"number": 552, "state": "OPEN", "headRefName": branch,
                                       "headRefOid": HEAD, "baseRefName": "main", "author": {"login": "me"}}) + "\n")
            put("mergebase", ROOT_C)
            put("reviews.json", "[]\n")  # a PR with no review: GitHub answers an empty list, never a 404
            drop("files.json")
            drop("commits.json")
            for name in ("cmp_up", "cmp_down", "cmp_sha"):
                drop(name)
            if files:
                page = [{"previous_filename": f.split("=>")[0], "filename": f.split("=>")[1]} if "=>" in f
                        else {"filename": f} for f in files]
                put("files.json", json.dumps([page]) + "\n")
            put("calls", "")
            drop("payload.json")

        case: dict[str, str] = {}

        # A report with no dispatch header names its head with --head or is refused (ADR-020 §5 rule 6), so the checks
        # of everything else name the PR's head for it; head=None leaves --head out, and a report with a header names
        # its own.
        def range_header(head: str, base: str = ROOT_C) -> str:
            h = {"evidence_mode": "pinned", "engine": "claude", "base_sha": base, "head_sha": head, "card_base": CARD,
                 "config": CONFIG}
            return "```agent-fabric-dispatch v1\n" + json.dumps(h, indent=2) + "\n```\n"

        def covering(body: str) -> str:
            """The coverage block for the range the first header names: every path of `git diff --name-only`, read;
            none for a header that names no range."""
            m = re.search(r"```agent-fabric-dispatch v1\n(.*?)\n```", body, re.S)
            try:
                h = json.loads(m[1]) if m else {}
                paths = git("diff", "--name-only", f"{h['base_sha']}..{h['head_sha']}").splitlines() if h.get("card_base") else None
            except (ValueError, KeyError, RuntimeError, TypeError):
                paths = None
            if paths is None:
                return ""
            doc = {"paths": {p: {"status": "read"} for p in paths}, "lenses": {"security": "applied"}}
            return f"\n```{rcov.BLOCK_INFO}\n{json.dumps(doc, indent=1)}\n```\n"

        # A new review is v2 only: a body without a header gets the one naming `head`'s range, and a header without a
        # block the block of its range; v2=False posts what it is given.
        # A report with no Finding:/Judgement: line is refused (the cases of that refusal pass machine=False), so every
        # other case's body gets the line a report without findings carries.
        STATE_DIR = f"{sandbox}/agent-state"
        LEDGER = f"{STATE_DIR}/agents/{pwd.getpwuid(os.geteuid()).pw_name}/ledger.jsonl"
        FENCED = re.compile(r"(^```agent-fabric-dispatch v1\n)(.*?)(\n```$)", re.M | re.S)

        def render_briefs(body: str, purpose: str | None = None, purposeless: bool = False) -> str:
            """What fabric-review brief and the SubagentStop hook leave before a report exists: each header that is a
            JSON object gets a dispatch_id when the case wrote none, and the subagent ledger a dispatch row of its
            dispatch_id, purpose, base_sha and head_sha; a header that names no purpose gets "primary-review" unless the case
            says `purposeless` (or another header names one). `purpose`, when given, is the one the row records instead of the header's own:
            the header edited after the brief."""
            def one(m: re.Match) -> str:
                try:
                    h = json.loads(m.group(2))
                except ValueError:
                    return m.group(0)
                if not isinstance(h, dict):
                    return m.group(0)
                # fabric-review brief always names both (review_brief.dispatch_header); a case that wrote neither gets them.
                added = [k for k, v in (("dispatch_id", f"d-{len(ledger_rows) + 1}"),
                                        ("purpose", None if purposeless or named else "primary-review")) if v and k not in h]
                for k in added:
                    h[k] = f"d-{len(ledger_rows) + 1}" if k == "dispatch_id" else "primary-review"
                if added:
                    text = m.group(1) + json.dumps(h, indent=2) + m.group(3)
                else:
                    text = m.group(0)
                if isinstance(h["dispatch_id"], str):
                    ledger_rows.append({"schema_version": 1, "engine": "claude", "attribution": "dispatch",
                                        "dispatch_id": h["dispatch_id"], "purpose": purpose or h.get("purpose") or "other-subagent",
                                        "base_sha": h.get("base_sha"), "head_sha": h.get("head_sha"),
                                        "session_id": "s", "agent_id": f"a{len(ledger_rows)}"})
                return text
            ledger_rows.clear()
            # A case that names a purpose in any header means the rest to stay as written (a mixed pair is its subject).
            named = '"purpose"' in body
            body = FENCED.sub(one, body)
            os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
            with open(LEDGER, "w", encoding="utf-8") as fh:
                fh.writelines(json.dumps(r) + "\n" for r in ledger_rows)
            return body

        ledger_rows: list[dict] = []

        def invoke(body: str, *args: str, head: str | None = HEAD, v2: bool = True, machine: bool = True,
                   rendered: bool = True, recorded_purpose: str | None = None, purposeless: bool = False) -> tuple[int, str]:
            if machine and not re.search(r"^(?:Finding|Judgement):", body, re.M):
                body += "\nFinding: none\n"
            if v2 and head and "agent-fabric-dispatch" not in body:
                body, head = range_header(head) + body, None
            if v2 and "agent-fabric-dispatch" in body and rcov.BLOCK_INFO not in body:
                body += covering(body)
            if head and "agent-fabric-dispatch" not in body:
                args = (*args, "--head", head)
            body = render_briefs(body, recorded_purpose, purposeless) if rendered else body
            env = {**base, "AGENT_FABRIC_STATE_DIR": STATE_DIR}
            if case.get("launch_role"):
                env["AGENT_FABRIC_LAUNCH_ROLE"] = case["launch_role"]
            if case.get("fake_role"):
                env["FAKE_ROLE"] = case["fake_role"]
            r = subprocess.run(["timeout", "20", *under_test(case.get("fabric", engines["none"])), *args], cwd=clone, env=env, input=body,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
            # Both streams for the checks of what is said; stdout alone kept for those of where it is said, which the
            # contract fixes (review of 3de34c0d, F4).
            case["stdout"] = r.stdout
            return r.returncode, r.stdout + r.stderr

        def calls() -> str:
            try:
                with open(f"{state}/calls", encoding="utf-8") as fh:
                    return fh.read()
            except OSError:
                return ""

        def posted() -> bool:
            return "POST" in calls()

        def payload() -> dict:
            try:
                with open(f"{state}/payload.json", encoding="utf-8") as fh:
                    d = json.load(fh)
                return d if isinstance(d, dict) else {}
            except (OSError, ValueError):
                return {}

        def body_of() -> str:
            b = payload().get("body")
            return b if isinstance(b, str) else ""

        print("post-review: the marker is the first line of what is SENT")
        # Asserted against the request payload, not the script's own output:
        # the reader reads the stored body, so that is the only thing that
        # matters.
        set_pr(f"{me}/feat/thing")
        rc, out = invoke("A P1 in the ownership guard.", "552")
        check("exits 0", rc == 0, out)
        check("a review was posted", posted(), calls())
        v2_line = f"<!-- agent-fabric-review v2 base={ROOT_C} head={HEAD} card={CARD} config={CONFIG} -->"
        check("the marker is line 1 of the body", body_of().split("\n")[0] == v2_line, body_of()[:200])
        check("the caller's body survives verbatim", "A P1 in the ownership guard." in body_of(), body_of())
        # THE HEADLINE PROMISE, with a body that would catch a regression to
        # `-f body="…"`: a review body quotes code by definition, and a shell
        # would expand backticks and $vars before gh ever saw them — which
        # has already posted a mangled comment in this repo.
        nasty = "backtick `id` dollar $HOME quote \" apostrophe ' unicode ünïcode $(echo pwned)"
        set_pr(f"{me}/feat/thing")
        invoke(nasty, "552")
        check("a body full of shell metacharacters survives byte-for-byte", nasty in body_of(), body_of())

        print("post-review: it is posted as a REVIEW, at the head commit")
        p = payload()
        check("event=COMMENT (a review object, not an issue comment)", p.get("event") == "COMMENT", json.dumps(p))
        check("pinned to the head commit", p.get("commit_id") == HEAD, json.dumps(p))
        check("posted to the reviews endpoint", "POST repos/gzapi-org/gzapp/pulls/552/reviews" in calls(), calls())

        print("post-review: it says what it is — the review class's blind review, nothing less")
        check("stdout names the commit it is recorded on, the PR's head",
              f"recorded on {HEAD}, the head of PR #552" in case["stdout"], out)
        check("the body names the method", "**Blind review**" in body_of(), body_of())
        for word in ("substitute", "fallback", "not a real review", "not an equivalent"):
            check(f"the body never says '{word}'", word not in body_of(), body_of())

        print("post-review: --model is recorded when given, absent when not")
        set_pr(f"{me}/feat/thing")
        invoke("findings", "552", "--model", "opus")
        check("records the model", "<!-- model: opus -->" in body_of(), body_of())
        check("…and calls it the review class's", "the review class, dispatched" in body_of(), body_of())
        set_pr(f"{me}/feat/thing")
        invoke("findings", "552", "--model", "codex")
        check("the second engine's is marked the same", body_of().split("\n")[:2]
              == [v2_line, "<!-- model: codex -->"], body_of())
        check("…and names Codex, never the review class (ADR-053)",
              "Codex, the second review engine" in body_of() and "the review class, dispatched" not in body_of(),
              body_of())
        set_pr(f"{me}/feat/thing")
        invoke("findings", "552", "--model", "Codex")
        check("--model Codex is captioned as Codex too, as the status reader counts it (review of #220, F3)",
              "Codex, the second review engine" in body_of() and "the review class, dispatched" not in body_of(), body_of())
        set_pr(f"{me}/feat/thing")
        invoke("findings", "552")
        check("no model line when unset", "<!-- model:" not in body_of(), body_of())

        print("post-review: an older branch named for this clone is still this session's")
        set_pr(f"{me_legacy}/feat/thing")
        rc, out = invoke("findings", "552")
        check("exits 0", rc == 0, out)
        check("posted on the legacy-prefixed branch", posted())

        print("post-review: another session's PR is refused")
        set_pr(f"{other}/fix/theirs")
        rc, out = invoke("I should not be able to post this.", "552")
        check("exits 2", rc == 2, out)
        check("names the owning session", other in out, out)
        check("nothing was sent", not posted(), calls())

        print("post-review: the locale carve-out's merger may post on another session's locale-only PR")
        # A fabric whose identity.py answers the role the case plants: the
        # merger of a locale PR is fabric-coordinator (agent-fabric
        # AGENTS.md, carve-out). It is the account's checkout, not the engine
        # the command runs from: where roots.sibling_checkout finds it with no
        # variable, beside the working copy (<clone>/../agent-fabric), for
        # this block only.
        fake = f"{sandbox}/agent-fabric"
        os.makedirs(f"{fake}/runtime")
        with open(f"{fake}/runtime/identity.py", "w", encoding="utf-8") as fh:
            fh.write('import os, sys\nprint(os.environ.get("FAKE_ROLE", "") if "--role" in sys.argv else "someone")\n')
        loc = "identities/roles/language-culture/locale/ge/team.md"
        # Launched as the merger, as well as bound.
        case.update(fake_role="fabric-coordinator", launch_role="fabric-coordinator")
        set_pr(f"{other}/i18n/ge-team", loc)
        rc, out = invoke("findings", "552")
        check("the merger posts on a locale-only PR", rc == 0, out)
        check("…it was sent", posted())
        check("…the marker is still its first line", body_of().split("\n")[0] == v2_line, body_of()[:200])
        check("…and it says it was posted by the carve-out's merger",
              "posted by the locale carve-out's merger" in body_of(), body_of()[:300])

        def refused(*files: str) -> tuple[bool, str]:
            set_pr(f"{other}/i18n/ge-team", *files)
            rc, out = invoke("no", "552")
            return rc == 2 and not posted(), f"rc={rc}\n{out}"
        check("one file outside a locale refuses", *refused(loc, "tools/fabric/lint.py"))
        check("a path nested below a locale directory refuses",
              *refused("identities/roles/language-culture/locale/ge/sub/x.md"))
        check("an unreadable file list refuses", *refused())
        set_pr(f"{other}/i18n/ge-team", *(f"identities/roles/language-culture/locale/ge/f{i}.md" for i in range(1, 101)))
        rc, out = invoke("no", "552")
        check("a locale PR of 100 files posts", rc == 0 and posted(), f"rc={rc}\n{out}")
        check("3000 files, GitHub's list cap: it may be cut, so it refuses",
              *refused(*(f"identities/roles/language-culture/locale/ge/f{i}.md" for i in range(1, 3001))))
        set_pr(f"{other}/i18n/ge-team", loc)
        put("files.json", '[["not an object"]]\n')
        rc, out = invoke("no", "552")
        check("pages whose items are not files refuse, never read as 0 outside", rc == 2 and not posted(),
              f"rc={rc}\n{out}")
        check("a code file renamed INTO a locale directory refuses: its old path counts",
              *refused(f"tools/fabric/lint.py=>{loc}"))
        case["launch_role"] = "devex-tooling"
        check("bound fabric-coordinator but launched as another role: refused", *refused(loc))
        del case["launch_role"]
        check("bound fabric-coordinator, not started by the launcher (no stamp): refused", *refused(loc))
        case.update(launch_role="fabric-coordinator", fake_role="devex-tooling")
        check("another role refuses, even on a locale-only PR", *refused(loc))
        case.clear()
        shutil.rmtree(fake)

        print("post-review: a branch naming no session is allowed, with a warning")
        for b in ("agent/global-event-identity", "dependabot/pub/apps/x/y", "add-claude-github-actions-178"):
            set_pr(b)
            rc, out = invoke("findings", "552")
            check(f"posts on '{b}'", rc == 0 and posted(), f"rc={rc}")
        check("says the branch names no session", "names no session" in out, out)

        print("post-review: an unusual <type> is still another session's")
        # A shape test on <type> would make a real session's branch writable;
        # this predicate must agree with the sibling script's.
        for t in ("Fix", "chore(gh)", "WIP", "2fix"):
            set_pr(f"{other}/{t}/x")
            rc, _ = invoke("no", "552")
            check(f"refuses '{t}/'", rc == 2 and not posted(), f"rc={rc}")

        print("post-review: unreadable PR metadata REFUSES, it does not post")
        # .headRefName of an empty or field-less payload is "" or "null":
        # either has fewer than four segments, so a guard reading it as
        # "names no session" would take the POSTING path, where not knowing
        # whose PR this is has to mean stop.
        for pr_payload in ("{}", ""):
            put("pr.json", pr_payload)
            put("calls", "")
            drop("payload.json")
            rc, _ = invoke("findings", "552")
            check(f"refuses a PR payload of '{pr_payload or '<empty>'}'", rc == 2 and not posted(), f"rc={rc}")

        print("post-review: --dry-run sends nothing")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke("findings", "552", "--dry-run")
        check("exits 0", rc == 0, out)
        check("shows the marker", v2_line in out, out)
        check("no request was sent", not posted(), calls())

        print("post-review: a working-tree report is never posted as the review of a head (ADR-020 §5 rule 10)")
        # The header as a brief carries it (review_brief.dispatch_header), at the top of the report.
        def dispatch(mode: str, fence: str = "```agent-fabric-dispatch v1", head: str | None = HEAD) -> str:
            return (fence + "\n" + json.dumps({"dispatch_id": "d-1", "parent_session_id": "s-0123-session",
                                               "job_id": "j9", "repository": "/home/someone/projects/clone",
                                               "engine": "claude", "evidence_mode": mode, "head_sha": head,
                                               "base_sha": ROOT_C, "card_base": CARD, "config": CONFIG},
                                              indent=2) + "\n```\n")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(dispatch("working-tree") + "F1 (P2) …", "552")
        check("refused, exit 2, nothing sent", rc == 2 and not posted(), f"rc={rc}\n{out}{calls()}")
        check("…saying working-tree and the rule", "'working-tree'" in out and "ADR-020" in out, out)
        rc, out = invoke(dispatch("working-tree") + "F1 (P2) …", "552", "--dry-run")
        check("--dry-run refuses it too", rc == 2 and "would post" not in out, f"rc={rc}\n{out}")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(dispatch("pinned") + "F1 (P2) …\n\nFinding: none", "552")
        check("a pinned report posts, its findings whole", rc == 0 and posted()
              and "\n\nF1 (P2) …\n\nFinding: none\n\n```agent-fabric-coverage v1\n" in body_of(), f"rc={rc}\n{out}{calls()}")
        check("…and no dispatch header, no session id, job or clone path in what GitHub gets (#259, risk 1)",
              not any(w in body_of() for w in ("agent-fabric-dispatch", "s-0123-session", "j9", "/home/someone",
                                               "evidence_mode")), body_of())
        rc, out = invoke(dispatch("pinned") + "F1 (P2) …", "552", "--dry-run")
        check("--dry-run shows the body without it too", rc == 0 and "F1 (P2) …" in out
              and "s-0123-session" not in out, out)
        print("post-review: a header's dispatch_id and purpose are the rendered brief's, from the subagent ledger (REQUEST 01a259ef)")
        def briefed(purpose: str | None, dispatch_id: str | None = "d-rendered") -> str:
            h = {"evidence_mode": "pinned", "engine": "claude", "base_sha": ROOT_C, "head_sha": HEAD, "card_base": CARD,
                 "config": CONFIG, "purpose": purpose}
            if dispatch_id:
                h["dispatch_id"] = dispatch_id
            if purpose is None:
                del h["purpose"]
            return "```agent-fabric-dispatch v1\n" + json.dumps(h, indent=2) + "\n```\nF1 (P2) …\n\nFinding: none\n"
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(briefed("review"), "552")
        check("positive control: a header as rendered posts", rc == 0 and posted(), f"rc={rc}\n{out}{calls()}")
        for edited, was in (("finding-adjudication", "review"), ("review", "finding-adjudication")):
            set_pr(f"{me}/feat/thing")
            rc, out = invoke(briefed(edited), "552", recorded_purpose=was)
            check(f"a header edited from {was} to {edited} is refused, naming both, nothing sent",
                  rc == 2 and not posted() and f"'{edited}'" in out and f"'{was}'" in out and "edited after the brief" in out,
                  f"rc={rc}\n{out}{calls()}")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(briefed(None), "552", recorded_purpose="review", purposeless=True)
        check("a header whose purpose was taken out is refused as well", rc == 2 and not posted() and "None" in out, f"rc={rc}\n{out}")
        # F1 of #846 round 1: another dispatch's id and purpose together, on this report's range, is no rendered brief.
        set_pr(f"{me}/feat/thing")
        elsewhere = briefed("review", "d-rendered").replace(json.dumps(HEAD), json.dumps(OLD))
        rc, out = invoke(elsewhere, "552", rendered=False)
        check("a header carrying another dispatch's id and purpose but this report's range is refused",
              rc == 2 and not posted() and "edited after the brief" in out, f"rc={rc}\n{out}")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(briefed("review", "d-made-up"), "552", rendered=False)
        check("a dispatch_id no ledger row names is refused, naming the id and the ledger",
              rc == 2 and not posted() and "d-made-up" in out and "names no rendered brief" in out and LEDGER in out,
              f"rc={rc}\n{out}")
        rc, out = invoke(briefed("review", None), "552", rendered=False)
        check("a header with no dispatch_id is refused", rc == 2 and not posted() and "names no dispatch_id" in out, f"rc={rc}\n{out}")
        rc, out = invoke(briefed("review", "d-made-up"), "552", "--dry-run", rendered=False)
        check("--dry-run refuses an unrendered header too", rc == 2 and "would post" not in out, f"rc={rc}\n{out}")
        os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
        os.makedirs(LEDGER, exist_ok=True) if not os.path.exists(LEDGER) else (os.remove(LEDGER), os.makedirs(LEDGER))
        rc, out = invoke(briefed("review"), "552", rendered=False)
        check("an unreadable ledger refuses, saying so, never as absent", rc == 2 and not posted() and "cannot be read" in out, f"rc={rc}\n{out}")
        os.rmdir(LEDGER)

        set_pr(f"{me}/feat/thing")
        rc, out = invoke(dispatch("working-tree", "``` agent-fabric-dispatch v1") + "F1 (P2) …", "552")
        check("a spaced-fence working-tree header is refused, nothing sent (#259, F5)",
              rc == 2 and "'working-tree'" in out and not posted(), f"rc={rc}\n{out}{calls()}")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(dispatch("pinned"), "552", machine=False)
        check("a report that is only a header is refused as empty, nothing sent",
              rc == 2 and "empty" in out and not posted(), f"rc={rc}\n{out}{calls()}")

        print("post-review: a pinned review is posted against the head it read, never the PR's head now")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(dispatch("pinned") + "F1 (P2) …", "552")
        check("a report on the current head posts against it, saying nothing more",
              rc == 0 and payload().get("commit_id") == HEAD and "not the head" not in out, f"rc={rc}\n{out}")
        check("…and the gate counts it for the head", head_covered(HEAD, [], [payload()]), json.dumps(payload()))
        set_pr(f"{me}/feat/thing")
        put("commits.json", json.dumps([[{"sha": OLD}, {"sha": HEAD}]]) + "\n")
        rc, out = invoke(dispatch("pinned", head=OLD) + "F1 (P2) …", "552")
        check("a report of an older head, posted after a push, posts against that head (OBSERVATION 01a14011)",
              rc == 0 and posted() and payload().get("commit_id") == OLD, f"rc={rc}\n{out}{calls()}")
        check("…the gate counts nothing for the new head, and counts the head it read",
              not head_covered(HEAD, [], [payload()]) and head_covered(OLD, [], [payload()]), json.dumps(payload()))
        check("…and it says on stdout which commit it is recorded on, and that the head is not covered",
              f"recorded on {OLD}; the head {HEAD} of PR #552 is not covered by it." in case["stdout"], out)
        rc, out = invoke(dispatch("pinned", head=OLD) + "F1 (P2) …", "552", "--dry-run")
        check("--dry-run shows the head it would post against", rc == 0 and f"recorded on {OLD};" in out, out)

        print("post-review: a report with no header names the head it read with --head, or is refused")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke("F1 (P2) …", "552", head=None)
        check("no header, no --head: refused, nothing sent (ADR-020 §5 rule 6)",
              rc == 2 and not posted() and "no dispatch header and no --head" in out, f"rc={rc}\n{out}{calls()}")
        rc, out = invoke("F1 (P2) …", "552", "--dry-run", head=None)
        check("…--dry-run refuses it too", rc == 2 and "would post" not in out, f"rc={rc}\n{out}")
        set_pr(f"{me}/feat/thing")
        put("commits.json", json.dumps([[{"sha": OLD}, {"sha": HEAD}]]) + "\n")
        rc, out = invoke(range_header(OLD) + "F1 (P2) …", "552", "--head", OLD, head=None)
        check("--head an older commit of the PR posts against it, the head not covered",
              rc == 0 and payload().get("commit_id") == OLD and not head_covered(HEAD, [], [payload()])
              and f"the head {HEAD} of PR #552 is not covered" in case["stdout"], f"rc={rc}\n{out}{calls()}")
        set_pr(f"{me}/feat/thing")
        put("commits.json", json.dumps([[{"sha": HEAD}]]) + "\n")
        rc, out = invoke(range_header(OLD) + "F1 (P2) …", "552", "--head", OLD, head=None)
        check("--head outside the PR refuses, nothing sent",
              rc == 2 and not posted() and "is not a commit of PR #552" in out, f"rc={rc}\n{out}{calls()}")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke("F1 (P2) …", "552", "--head", HEAD[:12], head=None)
        check("an abbreviated --head refuses, nothing sent", rc == 2 and not posted() and "full commit sha" in out,
              f"rc={rc}\n{out}")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(dispatch("pinned") + "F1 (P2) …", "552", "--head", OLD, head=None)
        check("--head naming another commit than the header's refuses, nothing sent",
              rc == 2 and not posted() and "is not the head_sha" in out, f"rc={rc}\n{out}{calls()}")
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(dispatch("pinned") + "F1 (P2) …", "552", "--head", HEAD, head=None)
        check("--head naming the header's own commit posts", rc == 0 and payload().get("commit_id") == HEAD,
              f"rc={rc}\n{out}")

        def refused_head(label: str, report: str, why: str, commits: list | None = None) -> None:
            set_pr(f"{me}/feat/thing")
            if commits is not None:
                put("commits.json", json.dumps(commits) + "\n")
            rc, out = invoke(report + "F1 (P2) …", "552", head=OLD)
            check(label, rc == 2 and not posted() and why in out, f"rc={rc}\n{out}{calls()}")
        refused_head("headers naming different heads refuse, nothing sent",
                     dispatch("pinned") + dispatch("pinned", head=OLD), "different heads")
        refused_head("a pinned header naming no head_sha refuses, nothing sent",
                     dispatch("pinned", head=None), "names no head_sha")
        refused_head("a head_sha that is not a sha refuses, nothing sent",
                     dispatch("pinned", head="main"), "names no head_sha")
        refused_head("a sha outside the PR refuses, nothing sent",
                     dispatch("pinned", head=OLD), "is not a commit of PR #552", [[{"sha": HEAD}]])
        refused_head("unreadable PR commits refuse, nothing sent",
                     dispatch("pinned", head=OLD), "could not be read")
        refused_head("a sha not in a list GitHub cut at 250, its compare unreadable, refuses, nothing sent", dispatch("pinned", head=OLD),
                     "the compare failed", [[{"sha": f"{n:040x}"} for n in range(250)]])

        cut = [[{"sha": f"{n:040x}"} for n in range(250)]]

        def beyond_cut(label: str, up: str, down: str, want_posted: bool, why: str = "") -> None:
            """OLD is not among the 250 listed: run() must hand pr_commit_refusal OLD, the head and the base the right way round."""
            set_pr(f"{me}/feat/thing")
            put("commits.json", json.dumps(cut) + "\n")
            put("cmp_sha", OLD)
            put("cmp_up", up + "\n")
            put("cmp_down", down + "\n")
            rc, out = invoke(dispatch("pinned", head=OLD) + "F1 (P2) …", "552", head=OLD)
            seen = calls()
            check(label, (rc == 0 and posted()) if want_posted else (rc == 2 and not posted() and why in out),
                  f"rc={rc}\n{out}{seen}")
            # An answer that is not an ancestor ends the decision before the base is asked.
            check("  the compares asked old...head" + ("" if up.startswith("diverged") else ", then main...old"),
                  f"{OLD}...{HEAD}" in seen and (f"main...{OLD}" in seen) == (not up.startswith("diverged")), seen)
        beyond_cut("a sha beyond the cut, an ancestor of the head and off main, posts", "ahead 3", "ahead 5", True)
        beyond_cut("a sha beyond the cut and not an ancestor refuses, nothing sent", "diverged 3", "ahead 5", False, "compare says 'diverged'")
        beyond_cut("a sha beyond the cut and already on main refuses, nothing sent", "ahead 3", "ahead 0", False, "already on main")

        print("post-review: invocation errors are refused, not guessed at")
        set_pr(f"{me}/feat/thing")
        for label, body, args in (("an empty body is refused", "", ("552",)),
                                  ("a missing PR number is refused", "x", ()),
                                  ("a non-numeric PR is refused", "x", ("notanumber",)),
                                  ("--model without a value is refused", "x", ("552", "--model")),
                                  ("--head without a value is refused", "x", ("552", "--head")),
                                  ("an unknown option is refused", "x", ("552", "--bogus"))):
            rc, out = invoke(body, *args, head=None)
            check(label, rc == 2, f"rc={rc}\n{out}")

        print("post-review: a rejected post is reported, never assumed")
        set_pr(f"{me}/feat/thing")
        put("api_fail", "")
        rc, out = invoke("findings", "552")
        check("exits 2", rc == 2, out)
        check("says GitHub rejected it", "rejected" in out, out)
        check("  with GitHub's own reason", "Validation Failed (HTTP 422)" in out, out)
        check("  and says to look before re-running, never to post by hand", "never post it by hand" in out, out)
        drop("api_fail")
        set_pr(f"{me}/feat/thing")
        put("api_empty", "")
        rc, out = invoke("findings", "552")
        check("an empty URL is treated as NOT posted", rc == 2, out)
        check("  and says so", "NOT posted" in out, out)
        drop("api_empty")

        print("post-review: a report whose headers name a range is posted as v2 (agent-fabric ADR-065 §2 C, §5 rule 4)")
        c0 = commit("c0", {"a.py": "one\n", "b.py": "two\n"})
        c1 = commit("c1", {"a.py": "one\nmore\n", "sub/c.py": "three\n"})
        c2 = commit("c2", {"sub/c.py": "three\nfour\n"})
        git("checkout", "-q", "-b", "side", c0)
        side = commit("side", {"d.py": "d\n"})
        git("checkout", "-q", "-")
        from github.review_status import verdicts  # noqa: E402

        def fence_header(**over) -> str:
            h = {"evidence_mode": "pinned", "engine": "claude", "base_sha": c0, "head_sha": c1, "card_base": CARD,
                 "config": CONFIG, **over}
            return "```agent-fabric-dispatch v1\n" + json.dumps({k: v for k, v in h.items() if v != "-"}, indent=2) + "\n```\n"

        def cover(*paths: str, bad: tuple = (), lenses: dict | None = None) -> str:
            doc = {"paths": {p: ({"status": "not read", "reason": "too large"} if p in bad else {"status": "read"}) for p in paths},
                   "lenses": {"security": "applied"} if lenses is None else lenses}
            return f"```{rcov.BLOCK_INFO}\n{json.dumps(doc, separators=(',', ':'))}\n```\n"

        def v2_pr(head: str = c1, *, listed: tuple = (c0, c1), merge_base: str = c0) -> None:
            put("pr.json", json.dumps({"number": 552, "state": "OPEN", "headRefName": f"{me}/feat/thing", "headRefOid": head,
                                       "baseRefName": "main", "author": {"login": "me"}}) + "\n")
            put("mergebase", merge_base)
            put("reviews.json", "[]\n")  # a PR with no review: GitHub answers an empty list, never a 404
            put("commits.json", json.dumps([[{"sha": c} for c in listed]]) + "\n")
            put("calls", "")
            drop("payload.json")
            for n in range(1, 4):
                drop(f"payload.{n}.json")

        def v2_post(report: str, *args: str, header: str | None = None, raw: bool = False, machine: bool = True,
                    purposeless: bool = False) -> tuple[int, str]:
            """raw: the report as given, with no coverage block added to a header that has none."""
            return invoke((fence_header() if header is None else header) + report, "552", *args, head=None, v2=not raw,
                          machine=machine, purposeless=purposeless)

        report = "Found a P2 in sub/c.py.\n\n"
        v2_pr()
        rc, out = v2_post(report + cover("a.py", "sub/c.py"))
        check("a complete v2 report posts", rc == 0 and posted(), out)
        want = f"<!-- agent-fabric-review v2 base={c0} head={c1} card={CARD} config={CONFIG} -->"
        check("the first line is the marker the headers name", body_of().split("\n")[0] == want, body_of()[:300])
        check("pinned to the head the headers name", payload().get("commit_id") == c1, json.dumps(payload())[:200])
        check("no partial line, the blind review text follows the marker", body_of().split("\n")[1].startswith("**Blind review**"), body_of()[:300])
        check("the findings survive and the dispatch header is taken out", "Found a P2 in sub/c.py." in body_of() and "agent-fabric-dispatch" not in body_of())
        check("exactly one coverage block, at the end", body_of().count(rcov.BLOCK_INFO) == 1 and body_of().rstrip().endswith("```"), body_of()[-200:])
        reading = rcov.read_review(body_of())
        check("the readers' parser counts what was posted", reading is not None and reading.counts and reading.marker.head == c1, reading)
        counted = verdicts.classify([{"user": {"login": "me"}, "commit_id": c1, "body": body_of(), "author_association": "NONE"}],
                                    "me", rs_cfg())
        check("…and the status classifier files it as coverage", len(counted.blind) == 1 and not counted.partial, counted)

        v2_pr()
        rc, out = v2_post(report + cover("a.py", "sub/c.py", bad=("a.py",)), "--model", "codex")
        check("a partial report posts", rc == 0 and posted(), out)
        lines = body_of().split("\n")
        check("the line after the marker says how many paths are not read", lines[1] == "partial coverage: 1 path(s) not read", lines[:4])
        check("the model line follows it, so an engine is still read from the header", lines[2] == "<!-- model: codex -->"
              and verdicts.engine_of({"body": body_of()}) == "codex", lines[:4])
        check("a reader does not count it, and says why", verdicts.uncounted_v2({"body": body_of(), "commit_id": c1}) == "partial coverage: 1 path(s) not read")
        partial = verdicts.classify([{"user": {"login": "me"}, "commit_id": c1, "body": body_of(), "author_association": "NONE"}], "me", rs_cfg())
        check("…it is in the partial bucket, not the blind one", not partial.blind and len(partial.partial) == 1)

        v2_pr()
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), "--dry-run")
        check("--dry-run shows the v2 body and sends nothing", rc == 0 and not posted() and want in out and rcov.BLOCK_INFO in out, out)

        print("post-review: a review of hundreds of paths posts, and its coverage reads back")
        home = git("rev-parse", "--abbrev-ref", "HEAD")
        git("checkout", "-q", "-b", "big", c0)
        names = [f"memory/drain/{'long-directory-name' * 3}/{i:04d}-{'a-slug-of-a-memory-file' * 2}.md" for i in range(400)]
        cb = commit("a drain", {n: "x\n" for n in names})
        git("mv", "b.py", "memory/drain/renamed.md")
        git("commit", "-q", "-m", "a rename")
        cr = git("rev-parse", "HEAD")
        git("checkout", "-q", home)
        # Both what `git diff --name-only` prints (the brief's instruction) and the rename's source, which it does not.
        only = git("diff", "--name-only", f"{c0}..{cr}").splitlines()
        check("control: 401 paths in the range, the rename's source not among them", len(only) == 401 and "b.py" not in only, str(len(only)))

        def gate_counts(body: str, commit: str) -> bool:
            c = verdicts.classify([{"user": {"login": "me"}, "commit_id": commit, "body": body, "author_association": "NONE"}], "me", rs_cfg())
            return len(c.blind) == 1 and not c.partial

        def counts(body: str, wanted: list[str]) -> bool:
            r = rcov.read_review(body)
            return bool(r and r.counts and r.coverage and sorted(r.coverage.paths) == sorted(wanted))

        v2_pr(cr, listed=(c0, cb, cr))
        big = fence_header(base_sha=c0, head_sha=cr)
        # The block as the review writes it: compact. The old render re-expanded it past what the check let a block hold.
        compact = f"```{rcov.BLOCK_INFO}\n" + json.dumps({"paths": {p: {"status": "read"} for p in only}, "lenses": {}}, separators=(",", ":")) + "\n```\n"
        check("control: the written block is over the old 48000, and fits the new bound", 48_000 < len(compact) - 40 < rcov.MAX_BLOCK_CHARS, str(len(compact)))
        rc, out = v2_post(report + compact, header=big)
        check("400 paths: posts", rc == 0 and posted(), out)
        check("  as one review, the report in it", calls().count("POST") == 1 and "Found a P2" in body_of(), calls())
        check("  its coverage reads back and counts", counts(body_of(), only), body_of()[:300])
        check("  and the gate's own test counts it for the head", gate_counts(body_of(), cr), body_of()[:200])
        v2_pr(cr, listed=(c0, cb, cr))
        rc, out = v2_post(report + cover(*only, "b.py"), header=big)
        check("the rename's source named as well: posts", rc == 0 and posted() and counts(body_of(), [*only, "b.py"]), out)
        v2_pr(cr, listed=(c0, cb, cr))
        rc, out = v2_post(report + cover(*only, "memory/drain/never-there.md"), header=big)
        check("a path that is no rename's source and not in the range: still refused",
              rc == 2 and not posted() and "outside the range" in out, out)

        def defaulted(default: dict, named: dict) -> str:
            doc = {"paths": named, "lenses": {}, "default": default}
            return f"```{rcov.BLOCK_INFO}\n{json.dumps(doc, separators=(',', ':'))}\n```\n"

        v2_pr(cr, listed=(c0, cb, cr))
        rc, out = v2_post(report + defaulted({"status": "read"}, {}), header=big)
        check("a default 'read' and no path named: posts, and the gate counts it", rc == 0 and posted() and gate_counts(body_of(), cr), out)
        check("  the posted block is the default alone, not the 401 paths", len(body_of()) < 2000 and "memory/drain" not in body_of(), len(body_of()))
        v2_pr(cr, listed=(c0, cb, cr))
        rc, out = v2_post(report + defaulted({"status": "not read", "reason": "script"}, {only[0]: {"status": "read"}}), header=big)
        check("a default 'not read' with one path named read: posts, and is partial", rc == 0 and posted()
              and body_of().split("\n")[1].startswith("partial coverage:") and not gate_counts(body_of(), cr), out)
        v2_pr(cr, listed=(c0, cb, cr))
        rc, out = v2_post(report + defaulted({"status": "read"}, {only[0]: {"status": "not read", "reason": "binary"}}), header=big)
        check("a path named 'not read' under a default 'read' stays not read", rc == 0 and posted() and not gate_counts(body_of(), cr)
              and rcov.read_review(body_of()).coverage.not_read == [only[0]], out)
        v2_pr(cr, listed=(c0, cb, cr))
        rc, out = v2_post(report + defaulted({"status": "read"}, {"memory/drain/never-there.md": {"status": "read"}}), header=big)
        check("a default does not excuse a path named outside the range", rc == 2 and not posted() and "outside the range" in out, out)

        v2_pr(cr, listed=(c0, cb, cr))
        prose = "Finding F1: " + "a long account of what was read. " * 1200 + "\n\n"
        bare = prose
        prose += "Finding: F9 | P3 | possible | - | a placeholder finding\n"
        rc, out = v2_post(prose + compact, header=big)
        check("400 paths and a report over the cap: posts", rc == 0 and calls().count("POST") == 2, f"{out}\n{calls()}")
        check("  the report first, as a PR comment",
              calls().splitlines()[0] == "POST repos/gzapi-org/gzapp/issues/552/comments"
              and calls().splitlines()[1] == "POST repos/gzapi-org/gzapp/pulls/552/reviews", calls())

        def sent(n: int) -> dict:
            try:
                with open(f"{state}/payload.{n}.json", encoding="utf-8") as fh:
                    return json.load(fh)
            except (OSError, ValueError):
                return {}
        review = sent(2).get("body", "")
        check("  the comment holds the report", "Finding F1:" in sent(1).get("body", "") and len(sent(1).get("body", "")) <= rcov.MAX_REVIEW_CHARS)
        check("  the review holds marker and coverage, points at the comment, and has no report",
              counts(review, only) and "pullrequestreview-1" in review and "Finding F1:" not in review
              and len(review) <= rcov.MAX_REVIEW_CHARS, review[:400])
        check("  on the commit the headers name", sent(2).get("commit_id") == cr and sent(2).get("event") == "COMMENT")
        check("  the gate's own test counts it for the head", gate_counts(review, cr))
        v2_pr(cr, listed=(c0, cb, cr))
        rc, out = v2_post(prose + compact, "--dry-run", header=big)
        check("--dry-run shows both and sends neither", rc == 0 and not posted() and "comment, posted first" in out, out)
        v2_pr(cr, listed=(c0, cb, cr))
        put("api_fail", "")
        rc, out = v2_post(prose + compact, header=big)
        drop("api_fail")
        check("a comment GitHub rejects: no review is posted", rc == 2 and calls().count("POST") == 1 and "rejected" in out, f"{out}\n{calls()}")

        v2_pr(cr, listed=(c0, cb, cr))
        put("api_empty_comments", "")
        rc, out = v2_post(prose + compact, header=big)
        drop("api_empty_comments")
        check("a comment GitHub accepts with no URL: no review is posted, said as not posted",
              rc == 2 and calls().count("POST") == 1 and "returned no URL" in out and "NOT posted" in out, f"{out}\n{calls()}")

        for flag, why in (("api_fail_reviews", "rejected"), ("api_empty_reviews", "NOT posted")):
            v2_pr(cr, listed=(c0, cb, cr))
            put(flag, "")
            rc, out = v2_post(prose + compact, header=big)
            drop(flag)
            check(f"the review failing after the comment ({flag}): says the comment is already there",
                  rc == 2 and why in out and "pull/552#issuecomment" not in out and "is already there" in out
                  and calls().count("POST") == 2, f"{out}\n{calls()}")
        v2_pr(cr, listed=(c0, cb, cr))
        found = "Finding: F1 | P2 | certain | a.py:3 | a thing\nFinding: F2 | P3 | likely | - | another\n"
        rc, out = v2_post(bare + found + compact, header=big)
        review = sent(2).get("body", "")
        check("a split review keeps the report's Finding lines, and fabric-errors reads them from it",
              rc == 0 and "Finding: F1 | P2" in review and errs.read_review(review).findings == [("F1", "P2"), ("F2", "P3")]
              and "Finding:" in sent(1).get("body", ""), review[:500])
        lines = ("Finding: x", "Judgement: y", " Finding: z", "xFinding:", "finding: q", "Finding:", "text")
        check("a machine line is what errors reads one as, over lines of both kinds",
              all(bool(post_review_mod.MACHINE_LINE.match(l)) == bool(errs.FINDING_LINE.match(l) or errs.JUDGEMENT_LINE.match(l))
                  for l in lines) and sum(bool(post_review_mod.MACHINE_LINE.match(l)) for l in lines) == 3)

        v2_pr(cr, listed=(c0, cb, cr))
        rc, out = v2_post("**F1 (P2)** a finding in the old shape. " + bare + compact, header=big, machine=False)
        check("a split report with no machine lines is refused, nothing posted",
              rc == 2 and not posted() and "no Finding:/Judgement: lines" in out, f"rc={rc}\n{out[:300]}")

        print("post-review: a report whose Finding:/Judgement: lines arm cannot read is refused, nothing posted")
        v2_pr()
        good = "Finding: F1 | P2 | certain | a.py:3 | a thing\n"
        for label, text, why in (
            ("a Finding: line with label C1", "Finding: C1 | P2 | certain | a.py:3 | a thing\n", "Finding: C1 | P2"),
            ("a Finding: line short of a field", "Finding: F1 | P2 | certain | a.py:3\n", "Finding: F1 | P2 | certain | a.py:3"),
            ("a malformed line beside a good one", good + "Finding: C2 | P3 | likely | - | other\n", "Finding: C2 | P3"),
            ("a Judgement: line with an unknown verdict", good + "Judgement: F1 | maybe | why\n", "Judgement: F1 | maybe"),
            ("Judgement: lines with no Finding: line", "Judgement: F1 | real | why\n", "no Finding: line"),
            ("a report with no machine lines", "**F1 (P2)** a finding in the old shape.\n", "no Finding:/Judgement: lines"),
        ):
            rc, out = v2_post(report + text + cover("a.py", "sub/c.py"), machine=False)
            check(f"{label} is refused, nothing posted, the line named",
                  rc == 2 and not posted() and why in out and rlines.FINDING_SHAPE in out and rlines.JUDGEMENT_SHAPE in out
                  and rlines.NO_FINDINGS in out, f"rc={rc}\n{out[:400]}{calls()}")
        many = "".join(f"Finding: C{n} | P2 | certain | a.py:3 | {'long ' * 40}{n}\n" for n in range(8))
        rc, out = v2_post(report + many + cover("a.py", "sub/c.py"), machine=False)
        check("every malformed line is named, in full, not the first five cut short",
              rc == 2 and not posted() and all(f"Finding: C{n} | P2" in out and f"long {n}" in out for n in range(8))
              and "more malformed" not in out, f"rc={rc}\n{out[:300]}")
        for label, text in (("Finding: none", "Finding: none\n"),
                            ("a finding and its judgement", good + "Judgement: F1 | real | it is\n")):
            v2_pr()
            rc, out = v2_post(report + text + cover("a.py", "sub/c.py"), machine=False)
            check(f"a well-formed report with {label} posts", rc == 0 and posted(), f"rc={rc}\n{out[:300]}")
        v2_pr()
        rc, out = v2_post(report + "Finding: C1 | P2 | certain | a.py:3 | a thing\n" + cover("a.py", "sub/c.py"),
                          "--dry-run", machine=False)
        check("--dry-run refuses a malformed line too", rc == 2 and "Finding: C1 | P2" in out, out)

        git("checkout", "-q", "-b", "wide", c0)
        wide = [f"w/{'é' * 100}{i:03d}.md" for i in range(150)]
        cw = commit("non-ASCII names", {n: "x\n" for n in wide})
        git("checkout", "-q", home)
        v2_pr(cw, listed=(c0, cw))
        # Raw in the report (small), \uXXXX once re-written ASCII-only: the block that fitted is not the one to post.
        raw_block = f"```{rcov.BLOCK_INFO}\n" + json.dumps({"paths": {p: {"status": "read"} for p in wide}, "lenses": {}}, ensure_ascii=False, separators=(",", ":")) + "\n```\n"
        rc, out = v2_post(report + "Finding: none\n\n" + raw_block, header=fence_header(base_sha=c0, head_sha=cw))
        check("a block that re-renders past the review's cap is refused, nothing posted",
              rc == 2 and not posted() and "coverage block and machine lines alone" in out, f"rc={rc}\n{out[:300]}")

        print("post-review: v2 refusals — each leaves nothing posted")
        for label, body, header, why in (
            ("a block that omits a path of the range", report + cover("a.py"), None, "omits 1"),
            ("a block that names a path outside the range", report + cover("a.py", "sub/c.py", "z.py"), None, "outside the range"),
            ("a block naming a path of the PR but not of the range", report + cover("a.py", "sub/c.py", "b.py"), None, "outside the range"),
            ("no coverage block", report, None, "no coverage block"),
            ("a block that is not JSON", report + f"```{rcov.BLOCK_INFO}\nnot json\n```\n", None, "not JSON"),
            ("duplicate keys in the block", report + f'```{rcov.BLOCK_INFO}\n{{"paths": {{}}, "paths": {{}}, "lenses": {{}}}}\n```\n', None, "each key once"),
            ("a second coverage block", report + cover("a.py", "sub/c.py") + cover("a.py", "sub/c.py"), None, "more than one"),
            ("a second block quoted in a longer fence", report + cover("a.py", "sub/c.py") + "\n````text\n" + cover("a.py") + "````\n", None, "lines open a coverage block"),
            ("a marker-like line later in the body", f"{want}\n" + report + cover("a.py", "sub/c.py"), None, "looks like a review marker"),
            ("a v1 marker line in the body", "<!-- agent-fabric-review v1 -->\n" + report + cover("a.py", "sub/c.py"), None, "looks like a review marker"),
            ("a block with a path not read and no reason", report + f'```{rcov.BLOCK_INFO}\n{{"paths": {{"a.py": {{"status": "not read"}}, "sub/c.py": {{"status": "read"}}}}, "lenses": {{}}}}\n```\n', None, "needs a reason"),
            ("a huge block", report + f"```{rcov.BLOCK_INFO}\n" + json.dumps({"paths": {f"p{i}" * 5: {"status": "read"} for i in range(9000)}, "lenses": {}}) + "\n```\n", None, "over the"),
            ("a report too long for one review", "x" * 66000 + "\n" + cover("a.py", "sub/c.py"), None, "GitHub takes"),
            ("headers that disagree on the config", report + cover("a.py", "sub/c.py"), fence_header() + fence_header(config="7" * 64), "different ranges"),
            ("headers that disagree on the base", report + cover("a.py", "sub/c.py"), fence_header() + fence_header(base_sha=c1), "different"),
            ("one header with the range's fields and one without", report + cover("a.py", "sub/c.py"), fence_header() + fence_header(card_base="-", config="-"), "some of its dispatch headers"),
            ("a header with a config and no card_base", report + cover("a.py", "sub/c.py"), fence_header(card_base="-"), "card_base"),
            ("a header with a config and no base_sha", report + cover("a.py", "sub/c.py"), fence_header(base_sha="-"), "base_sha"),
            ("a short base", report + cover("a.py", "sub/c.py"), fence_header(base_sha=c0[:12]), "base_sha"),
            ("a config that is not sha256 hex", report + cover("a.py", "sub/c.py"), fence_header(config="Z" * 64), "config"),
            ("a base that is not an ancestor of the head", report + cover("a.py", "sub/c.py"), fence_header(base_sha=side), "not an ancestor"),
            ("a base the clone does not have", report + cover("a.py", "sub/c.py"), fence_header(base_sha="9" * 40), "failed"),
        ):
            v2_pr()
            rc, out = v2_post(body, header=header, raw=label == "no coverage block")
            check(f"{label}: refused, nothing posted", rc == 2 and not posted() and why in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c2))
        rc, out = v2_post(report + cover("a.py", "sub/c.py"))
        check("a head that is not a commit of the PR: refused", rc == 2 and not posted() and "not a commit of PR #552" in out, out)
        v2_pr(c2, listed=(c0, c1, c2))
        rc, out = v2_post(report + cover("a.py", "sub/c.py"))
        check("an older head of the PR posts against it, saying it is not the head", rc == 0 and payload().get("commit_id") == c1
              and f"the head {c2} of PR #552 is not covered by it" in out, out)
        v2_pr()
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), "--head", c0)
        check("a --head that names another commit: refused", rc == 2 and not posted(), out)

        print("post-review: hostile paths of the PR")
        evil = {"we\nird.py": "x\n", "tick```.py": "y\n"}
        git("checkout", "-q", "-b", "evil", c1)
        e1 = commit("evil", evil)
        v2_pr(e1, listed=(c0, c1, e1), merge_base=c1)
        h = fence_header(base_sha=c1, head_sha=e1)
        rc, out = v2_post(report + cover("we\nird.py", "tick```.py"), header=h)
        check("a path with a newline in the range refuses, even when the block names it", rc == 2 and not posted() and "control character" in out, out)
        git("rm", "-q", "-f", "we\nird.py")
        git("commit", "-q", "-m", "drop the newline path")
        e2 = git("rev-parse", "HEAD")
        v2_pr(e2, listed=(c0, c1, e1, e2), merge_base=c1)
        h = fence_header(base_sha=c1, head_sha=e2)
        rc, out = v2_post(report + cover("tick```.py"), header=h)
        check("a path holding a backquote run posts", rc == 0 and posted(), out)
        again = rcov.read_review(body_of())
        check("…in a fence longer than the run, which still reads as one block", again is not None and again.counts and "tick```.py" in again.coverage.paths
              and "\n````" + rcov.BLOCK_INFO in body_of(), body_of()[-300:])

        print("post-review: a new review is v2 only; v1 stays readable, never writable (ADR-065 §5 rule 4)")
        v2_pr()
        rc, out = invoke("findings", "552", v2=False, head=c1)
        check("no header, only --head: refused, nothing sent, saying the header is what is missing",
              rc == 2 and not posted() and "has no dispatch header" in out and "v2" in out, f"rc={rc}\n{out}")
        v2_pr()
        rc, out = invoke(fence_header(card_base="-", config="-") + "findings", "552", head=None, v2=False)
        check("a header with no card_base and no config: refused, nothing sent, naming both",
              rc == 2 and not posted() and "none of card_base and config" in out, f"rc={rc}\n{out}")
        v2_pr()
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), "--dry-run")
        check("…and the same report with its range posts (the control: the refusal is the missing range)", rc == 0 and want in out, out)
        v2_pr()
        old_body = "<!-- agent-fabric-review v1 -->\nan old review\n"
        check("…a v1 review already posted still counts for the head it is on (readers keep reading v1)",
              head_covered(c1, [], [{"user": {"login": "me"}, "commit_id": c1, "body": old_body, "author_association": "NONE"}]))

        print("post-review: the posted body reads back as the coverage that was validated")
        v2_pr()
        rc, out = v2_post(report + cover("a.py", "sub/c.py") + "\n```text\nan unclosed fence\n")
        check("a valid block followed by an unclosed fence: refused, nothing sent", rc == 2 and not posted() and "does not read back" in out,
              f"rc={rc}\n{out}")
        v2_pr()
        rc, out = v2_post(report + cover("a.py", "sub/c.py") + "\n```text\nan closed fence\n```\n")
        check("…the same with the fence closed posts, and reads as the validated coverage (the control)",
              rc == 0 and posted() and rcov.read_review(body_of()).counts, f"rc={rc}\n{out}")
        v2_pr()
        rc, out = v2_post("An open fence first:\n```text\n" + cover("a.py", "sub/c.py"))
        check("a fence opened before the block: refused too, nothing sent", rc == 2 and not posted(), f"rc={rc}\n{out}")

        print("post-review: a v2 review's base is the PR's merge-base or its last checkpoint's head")
        def real_config(card: str) -> str:
            """The fingerprint post-review itself computes in the case's environment, for a checkpoint it must accept."""
            r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import review_brief; "
                                "print(review_brief.config_fingerprint(sys.argv[2], sys.argv[3]))",
                                os.path.join(engines["none"], "tools", "fabric"), clone, card],
                               env=base, capture_output=True, text=True, timeout=60)
            if r.returncode or len(r.stdout.strip()) != 64:
                raise RuntimeError(r.stderr)
            return r.stdout.strip()

        def checkpoint_review(*, bad: tuple = (), base: str = c0, head: str = c1, at: str = "2026-10-20T10:00:00Z") -> dict:
            """A trusted v2 review of base..head (c0..c1 unless said) posted by the PR's author."""
            cfg = real_config(CARD)
            doc = {"paths": {p: ({"status": "not read", "reason": "too large"} if p in bad else {"status": "read"})
                             for p in ("a.py", "sub/c.py")}, "lenses": {}}
            text = (f"<!-- agent-fabric-review v2 base={base} head={head} card={CARD} config={cfg} -->\nround 1\n\n"
                    f"```{rcov.BLOCK_INFO}\n{json.dumps(doc)}\n```\n")
            # GitHub's id is the posting order the checkpoint reads (review_status.base.review_order): from the time
            # here, so the cases' order and same-time ties stay as written.
            return {"id": int("".join(c for c in at if c.isdigit())), "user": {"login": "me"}, "commit_id": head,
                    "submitted_at": at, "body": text}

        narrow = fence_header(base_sha=c1, head_sha=c2)
        v2_pr(c2, listed=(c0, c1, c2))
        rc, out = v2_post(report + cover("sub/c.py"), header=narrow)
        check("a narrow range with no checkpoint: refused, nothing sent, naming the merge-base",
              rc == 2 and not posted() and f"merge-base {c0[:12]}" in out and "has none" in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([checkpoint_review(bad=("a.py",))]))
        rc, out = v2_post(report + cover("sub/c.py"), header=narrow)
        check("a narrow range after a PARTIAL round: refused, nothing sent (a partial review is no checkpoint)",
              rc == 2 and not posted() and "neither the merge-base" in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([checkpoint_review(bad=("a.py",))]))
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), header=fence_header(base_sha=c0, head_sha=c2))
        check("…the full range after the same partial round posts (the control)", rc == 0 and posted(), f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([checkpoint_review()]))
        rc, out = v2_post(report + cover("sub/c.py"), header=narrow)
        check("a re-review from the head of a whole checkpoint posts (the chain)", rc == 0 and posted(), f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([checkpoint_review()]))
        rc, out = v2_post(report + cover("a.py", "b.py", "sub/c.py"),
                          header=fence_header(base_sha=HEAD, head_sha=c2))
        check("a base that is neither the merge-base nor the checkpoint's head, with a whole checkpoint there: refused",
              rc == 2 and not posted() and f"({c1[:12]})" in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([checkpoint_review()]))
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), header=fence_header(base_sha=c0, head_sha=c2))
        check("…and a base that is the merge-base posts with the checkpoint there too", rc == 0 and posted(), f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        drop("mergebase")
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), header=fence_header(base_sha=c0, head_sha=c2))
        check("the merge-base unreadable: refused even for the full range, nothing sent (fails closed)",
              rc == 2 and not posted() and "could not be read" in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("mergebase", "not a sha\n")
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), header=fence_header(base_sha=c0, head_sha=c2))
        check("a merge-base answer that is no sha: refused too", rc == 2 and not posted() and "could not be read" in out, f"rc={rc}\n{out}")

        # A re-review round has one review per engine, each of the same range: once the first posts c1..c2 the
        # checkpoint is (c1, c2), which is neither the second's merge-base nor its head-of-checkpoint.
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([checkpoint_review(), checkpoint_review(base=c1, head=c2, at="2026-10-20T11:00:00Z")]))
        rc, out = v2_post(report + cover("sub/c.py"), header=narrow)
        check("the second engine of a re-review round posts the same range as the first's checkpoint",
              rc == 0 and posted(), f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([checkpoint_review(), checkpoint_review(base=c1, head=c2, at="2026-10-20T11:00:00Z")]))
        rc, out = v2_post(report + cover("a.py", "b.py", "sub/c.py"), header=fence_header(base_sha=HEAD, head_sha=c2))
        check("…a same-head range from some other base is refused: the checkpoint's base is what is accepted",
              rc == 2 and not posted() and "neither the merge-base" in out, f"rc={rc}\n{out}")
        cur = git("rev-parse", "--abbrev-ref", "HEAD")
        git("checkout", "-q", "-b", "round3", c2)
        c3 = commit("c3", {"sub/c.py": "five\n"})
        git("checkout", "-q", cur)
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", json.dumps([checkpoint_review(), checkpoint_review(base=c1, head=c2, at="2026-10-20T11:00:00Z")]))
        rc, out = v2_post(report + cover("sub/c.py"), header=fence_header(base_sha=c1, head_sha=c3))
        check("…a range from the same base to a later head (c1..c3 after (c1, c2)) is refused, nothing sent",
              rc == 2 and not posted() and "neither the merge-base" in out and f"({c2[:12]})" in out, f"rc={rc}\n{out}")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", json.dumps([checkpoint_review(), checkpoint_review(base=c1, head=c2, at="2026-10-20T11:00:00Z")]))
        rc, out = v2_post(report + cover("sub/c.py"), header=fence_header(base_sha=c2, head_sha=c3))
        check("…and the chain from the checkpoint's head still posts (the control)", rc == 0 and posted(), f"rc={rc}\n{out}")
        check("…as no adjudication: its second line is not the adjudication line", not rcov.is_adjudication(body_of()),
              body_of()[:300])

        # The review's size bound is inclusive: a review of exactly MAX_REVIEW_CHARS posts as one review; a report whose
        # comment is exactly MAX_REVIEW_CHARS posts as comment and review. The padding is calibrated on a probe's own
        # posted length, so the cases stay exact whatever the header and the block weigh.
        def padded(n: int) -> str:
            return report + "x" * n + "\n" + cover("a.py", "sub/c.py")

        v2_pr()
        rc, out = v2_post(padded(1000))
        probe = len(body_of())
        check("the size probe: one review, under the bound", rc == 0 and calls().count("POST") == 1 and probe < rcov.MAX_REVIEW_CHARS, out)
        v2_pr()
        rc, out = v2_post(padded(1000 + rcov.MAX_REVIEW_CHARS - probe))
        check("a review of exactly MAX_REVIEW_CHARS: posts as one review, no comment",
              rc == 0 and len(body_of()) == rcov.MAX_REVIEW_CHARS and calls().count("POST") == 1, f"{out}\n{len(body_of())}\n{calls()}")
        v2_pr()
        rc, out = v2_post(padded(1 + rcov.MAX_REVIEW_CHARS - probe + 1000))
        check("…one character over: the report goes to a comment first", rc == 0 and calls().count("POST") == 2
              and calls().splitlines()[0].endswith("/issues/552/comments"), f"{out}\n{calls()}")
        comment_len = len(sent(1).get("body", ""))
        v2_pr()
        rc, out = v2_post(padded(1 + rcov.MAX_REVIEW_CHARS - probe + 1000 + rcov.MAX_REVIEW_CHARS - comment_len))
        check("a comment of exactly MAX_REVIEW_CHARS posts: comment, then the review", rc == 0 and calls().count("POST") == 2
              and len(sent(1).get("body", "")) == rcov.MAX_REVIEW_CHARS, f"{out}\n{len(sent(1).get('body', ''))}\n{calls()}")
        v2_pr()
        rc, out = v2_post(padded(1 + rcov.MAX_REVIEW_CHARS - probe + 1000 + rcov.MAX_REVIEW_CHARS - comment_len + 1))
        check("…one character more: refused, nothing sent", rc == 2 and not posted() and "GitHub takes" in out, out)

        # P20, P21: a payload that names the branch and not the head commit or the base branch is unknown, not a default.
        for missing, said in (("headRefOid", "head commit"), ("baseRefName", "base branch")):
            v2_pr()
            meta = json.load(open(f"{state}/pr.json"))
            del meta[missing]
            put("pr.json", json.dumps(meta) + "\n")
            rc, out = v2_post(report + cover("a.py", "sub/c.py"))
            check(f"a PR payload with no {missing}: refused, nothing sent, saying which", rc == 2 and not posted() and said in out, out)

        # REQUEST 01a1cf77 (gzapp#1246): a finding raised in round 1 of 3 had no review that could close it. An
        # adjudication is based on the head it was raised on, carries only judgements, and judges only labels raised there.
        print("post-review: an adjudication of an earlier round, based on the head its findings were raised on")

        def with_lines(review: dict, lines: str) -> dict:
            body = review["body"]
            cut = body.index("\n```" + rcov.BLOCK_INFO)
            return {**review, "body": body[:cut] + "\n" + lines + "\n" + body[cut:]}

        r1 = with_lines(checkpoint_review(), "Finding: F1 | P3 | likely | a.py:1 | round 1's F1\n"
                                             "Finding: F2 | P3 | likely | sub/c.py:1 | round 1's F2")
        r2 = with_lines(checkpoint_review(base=c1, head=c2, at="2026-10-20T11:00:00Z"), "Finding: none")
        r3 = with_lines(checkpoint_review(base=c2, head=c3, at="2026-10-20T12:00:00Z"), "Finding: none")
        rounds = json.dumps([r1, r2, r3])
        judged = "Judgement: F1 | fixed | the line is gone at the head\nJudgement: F2 | not-fixed | still there\nFinding: none\n"
        ADJ = "finding-adjudication"
        adjudicate = fence_header(base_sha=c1, head_sha=c3, purpose=ADJ)
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", rounds)
        rc, out = v2_post(judged, header=adjudicate)
        adjudication = body_of()
        check("judgements only, based on round 1's head of 3, read at the head: posted as an adjudication",
              rc == 0 and posted() and payload().get("commit_id") == c3 and rcov.is_adjudication(adjudication)
              and adjudication.split("\n")[1] == rcov.ADJUDICATION_LINE and "an adjudication of the findings raised on" in out,
              f"rc={rc}\n{out}\n{adjudication[:400]}")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", rounds)
        rc, out = v2_post("Finding: F3 | P2 | likely | sub/c.py:1 | a new one\n" + judged.replace("Finding: none\n", ""),
                          header=adjudicate)
        check("…the same base with a Finding: refused, nothing sent (an adjudication raises none)",
              rc == 2 and not posted() and "as an adjudication" in out and "carries only Judgement" in out, f"rc={rc}\n{out}")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", rounds)
        rc, out = v2_post("Judgement: F3 | fixed | gone\n" + judged, header=adjudicate)
        check("…a judgement of a label not raised on its base: refused, naming it and what was raised",
              rc == 2 and not posted() and "it judges F3" in out and "raised there: F1, F2" in out, f"rc={rc}\n{out}")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        # The checkpoint a full review of c3, so c2..c3 is no second engine's range of the last round.
        put("reviews.json", json.dumps([r1, r2, with_lines(checkpoint_review(base=c0, head=c3, at="2026-10-20T12:00:00Z"),
                                                           "Finding: none")]))
        rc, out = v2_post(judged, header=fence_header(base_sha=c2, head_sha=c3, purpose=ADJ))
        check("…based on a head no review raised a finding on: refused",
              rc == 2 and not posted() and "raised a finding on its base" in out, f"rc={rc}\n{out}")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        # P12: a finding IS raised on c3, by a review that is no checkpoint (another config), so c3..c3 is no re-review
        # (base_refusal refuses it) and the only thing wrong with it as an adjudication is that it judges at the head
        # its findings were raised on. With a checkpoint at c3 it would post as the next round from c3.
        r3_raised = with_lines(checkpoint_review(base=c2, head=c3, at="2026-10-20T12:00:00Z"),
                               "Finding: F4 | P3 | likely | a.py:2 | round 3's F4")
        r3_raised = {**r3_raised, "body": r3_raised["body"].replace(f"config={real_config(CARD)}", f"config={CONFIG}")}
        put("reviews.json", json.dumps([r1, r2, r3_raised]))
        rc, out = v2_post("Judgement: F4 | fixed | gone\nFinding: none\n",
                          header=fence_header(base_sha=c3, head_sha=c3, purpose=ADJ))
        check("…based on its own head, where a finding was raised: held to base_refusal, refused, nothing sent",
              rc == 2 and not posted() and "neither the merge-base" in out and "never that head itself" in out,
              f"rc={rc}\n{out}")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", json.dumps([{**r1, "user": {"login": "stranger"}}, r2, r3]))
        rc, out = v2_post(judged, header=adjudicate)
        check("…findings raised on its base by an account arm does not read: refused",
              rc == 2 and not posted() and "raised a finding on its base" in out, f"rc={rc}\n{out}")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", rounds)
        rc, out = v2_post(rcov.ADJUDICATION_LINE + "\n" + judged, header=fence_header(base_sha=c2, head_sha=c3))
        check("a report line that is the adjudication line is refused as marker-like, even on the checkpoint's head",
              rc == 2 and not posted() and "marker" in out, f"rc={rc}\n{out}")
        posted_adj = {"id": 20261020130000, "user": {"login": "me"}, "commit_id": c3,
                      "submitted_at": "2026-10-20T13:00:00Z", "body": adjudication.replace(CONFIG, real_config(CARD))}
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", json.dumps([r1, r2, r3, posted_adj]))
        rc, out = v2_post(report + cover("sub/c.py"), header=fence_header(base_sha=c2, head_sha=c3))
        check("an adjudication posted last is no checkpoint: the round's second engine (c2..c3) still posts",
              rc == 0 and posted() and not rcov.is_adjudication(body_of()), f"rc={rc}\n{out}")

        print("post-review: a change to the review machinery is posted only from a clean engine on main (ADR-065 §5 rule 8)")
        # origin's default branch as this clone has it: c0 is on it, `side` and c1 are not.
        git("update-ref", "refs/remotes/origin/main", c0)
        machinery = json.dumps([[{"filename": "tools/fabric/github/arm.py"}, {"filename": "sub/c.py"}]]) + "\n"
        plain_files = json.dumps([[{"filename": "a.py"}, {"filename": "sub/c.py"}]]) + "\n"
        key = "engine_commit"
        # The rule judges only the engine's own repository, the one its root's origin names: an engine root whose
        # origin is the repository the mock serves, so these cases judge, and one whose origin is another (`engines`).
        case["fabric"] = engines["same"]
        for label, files, engine, refused, says in (
            ("a machinery PR, its engine a clean commit on origin/main: posts", machinery, c0, False, ""),
            ("a machinery PR, a dirty engine: refused", machinery, c0 + "-dirty", True, "was dirty"),
            ("a machinery PR, an engine not on origin/main: refused", machinery, side, True, "not an ancestor of origin/main"),
            ("a machinery PR, an unknown engine: refused", machinery, "unknown", True, "engine is unknown"),
            ("a machinery PR whose headers name no engine (a brief from before the rule): refused", machinery, "-", True,
             "names no engine"),
            ("a machinery PR whose file list cannot be read, no engine: refused", None, "-", True, "could not be read whole"),
            ("a PR outside the set, a dirty engine: posts as before", plain_files, c0 + "-dirty", False, ""),
            ("a PR outside the set, no engine: posts as before", plain_files, "-", False, ""),
        ):
            v2_pr()
            if files is None:
                drop("files.json")
            else:
                put("files.json", files)
            rc, out = v2_post(report + cover("a.py", "sub/c.py"), header=fence_header(**{key: engine}))
            if refused:
                check(label, rc == 2 and not posted() and says in out and "ADR-065 §5 rule 8" in out
                      and "clean control plane at main" in out, f"rc={rc}\n{out}")
            else:
                check(label, rc == 0 and posted(), f"rc={rc}\n{out}")
        v2_pr()
        put("files.json", machinery)
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), header=fence_header(**{key: c0}))
        check("…the posted marker carries the engine after config",
              body_of().split("\n")[0] == f"<!-- agent-fabric-review v2 base={c0} head={c1} card={CARD} config={CONFIG} engine={c0} -->",
              body_of()[:300])
        v2_pr()
        put("files.json", machinery)
        rc, out = v2_post(report + cover("a.py", "sub/c.py"), header=fence_header(**{key: c0}) + fence_header())
        check("headers that disagree on the engine (one names none): refused, nothing sent",
              rc == 2 and not posted() and "different engines" in out, f"rc={rc}\n{out}")
        for label, engine, refused in (("an adjudication of a machinery PR, an engine not on origin/main: refused", side, True),
                                       ("an adjudication of a machinery PR, a clean engine on main: posted", c0, False)):
            v2_pr(c3, listed=(c0, c1, c2, c3))
            put("reviews.json", rounds)
            put("files.json", machinery)
            rc, out = v2_post(judged, header=fence_header(base_sha=c1, head_sha=c3, purpose=ADJ, **{key: engine}))
            check(label, (rc == 2 and not posted() and "ADR-065 §5 rule 8" in out) if refused else
                  (rc == 0 and posted() and rcov.is_adjudication(body_of())), f"rc={rc}\n{out}")

        print("post-review: the rule judges only a PR of the engine's own repository (ADR-065 §5 rule 8)")

        def files_read() -> str:
            try:
                with open(f"{state}/files_reads", encoding="utf-8") as fh:
                    return fh.read()
            except FileNotFoundError:
                return ""

        for fabric, label, files, engine, refused in (
            ("same", "the engine's own repository, a dirty engine: refused, its file list read (the control)",
             machinery, c0 + "-dirty", True),
            ("other", "another repository's machinery-path PR, a dirty engine: posts", machinery, c0 + "-dirty", False),
            ("other", "…no engine: posts", machinery, "-", False),
            ("other", "…its file list failing at GitHub, no engine: posts", None, "-", False),
            (None, "an engine root whose origin cannot be read, no engine: refused, the rule applies", machinery, "-", True),
        ):
            v2_pr()
            if files is None:
                drop("files.json")
            else:
                put("files.json", files)
            drop("files_reads")
            if fabric:
                case["fabric"] = engines[fabric]
            else:
                case.pop("fabric", None)
            rc, out = v2_post(report + cover("a.py", "sub/c.py"), header=fence_header(**{key: engine}))
            if refused:
                check(label, rc == 2 and not posted() and "ADR-065 §5 rule 8" in out and "FILES" in files_read(),
                      f"rc={rc}\n{out}\n{files_read()}")
            else:
                check(f"{label}, and no files API request made", rc == 0 and posted() and files_read() == "",
                      f"rc={rc}\n{out}\n{files_read()}")
        case.pop("fabric", None)
        git("update-ref", "-d", "refs/remotes/origin/main")
        put("files.json", plain_files)

        # REQUEST 01a248d1 (#588 round 3): the headers' purpose decides an adjudication, never base_refusal's order.
        print("post-review: an adjudication is what its brief's purpose says, whatever its base")
        v2_pr(c3, listed=(c0, c1, c2, c3), merge_base=c1)
        put("reviews.json", rounds)
        rc, out = v2_post(judged, header=adjudicate)
        check("adjudication purpose, base == merge-base (the base branch reached c1): posted with the adjudication "
              "line, base_refusal not asked (no compare call)",
              rc == 0 and posted() and rcov.is_adjudication(body_of()) and "/compare/" not in calls(),
              f"rc={rc}\n{out}\n{calls()}")
        v2_pr(c3, listed=(c0, c1, c2, c3), merge_base=c1)
        put("reviews.json", rounds)
        rc, out = v2_post(judged, "--dry-run", header=adjudicate)
        check("…--dry-run answers the same: an adjudication, nothing sent",
              rc == 0 and not posted() and rcov.ADJUDICATION_LINE in out and "/compare/" not in calls(), f"rc={rc}\n{out}")
        r2_raised = with_lines(checkpoint_review(base=c1, head=c2, at="2026-10-20T11:00:00Z"),
                               "Finding: F5 | P3 | likely | sub/c.py:1 | round 2's F5")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", json.dumps([r1, r2_raised]))
        rc, out = v2_post("Judgement: F5 | fixed | gone\nFinding: none\n", header=fence_header(base_sha=c2, head_sha=c3,
                                                                                               purpose=ADJ))
        check("adjudication purpose, base == the last checkpoint's head (c2): posted as an adjudication, not a round",
              rc == 0 and posted() and rcov.is_adjudication(body_of()), f"rc={rc}\n{out}\n{body_of()[:300]}")
        v2_pr(c3, listed=(c0, c1, c2, c3), merge_base=c1)
        put("reviews.json", rounds)
        rc, out = v2_post("Finding: F3 | P2 | likely | sub/c.py:1 | a new one\n" + judged.replace("Finding: none\n", ""),
                          header=adjudicate)
        check("adjudication purpose raising a finding on a base base_refusal accepts (the merge-base): refused, "
              "not posted as a round", rc == 2 and not posted() and "carries only Judgement" in out, f"rc={rc}\n{out}")
        for purpose in ("primary-review", "re-review"):
            v2_pr(c3, listed=(c0, c1, c2, c3))
            put("reviews.json", rounds)
            rc, out = v2_post(judged, header=fence_header(base_sha=c1, head_sha=c3, purpose=purpose))
            check(f"purpose {purpose}, judgements only, on an earlier round's head (c1): "
                  "refused by base_refusal, no fallback to an adjudication",
                  rc == 2 and not posted() and "neither the merge-base" in out and "adjudication" not in out,
                  f"rc={rc}\n{out}")
        # A header that names no purpose is no rendered brief (the hook records other-subagent for it), so it is refused by
        # rendered_refusal before base_refusal sees the range (#846 round 2, F4).
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", rounds)
        rc, out = v2_post(judged, header=fence_header(base_sha=c1, head_sha=c3, purpose="-"), purposeless=True)
        check("purpose unnamed, judgements only, on an earlier round's head (c1): refused as an edited header, "
              "not by base_refusal", rc == 2 and not posted() and "edited after the brief" in out and "neither the merge-base" not in out,
              f"rc={rc}\n{out}")
        v2_pr(c3, listed=(c0, c1, c2, c3))
        put("reviews.json", rounds)
        rc, out = v2_post("Judgement: F1 | fixed | gone\nFinding: none\n" + cover(),
                          header=fence_header(base_sha=c3, head_sha=c3, purpose=ADJ), raw=True)
        check("H..H with the adjudication purpose (c3..c3, the checkpoint at c3) still posts as the next round",
              rc == 0 and posted() and not rcov.is_adjudication(body_of()), f"rc={rc}\n{out}")
        for mixed, said in (((ADJ, "primary-review"), "primary-review"), ((ADJ, "-"), "none at line")):
            for extra in ((), ("--dry-run",)):
                v2_pr(c3, listed=(c0, c1, c2, c3))
                put("reviews.json", rounds)
                two = "".join(fence_header(base_sha=c1, head_sha=c3, purpose=p) for p in mixed)
                rc, out = v2_post(judged, *extra, header=two)
                check(f"headers naming purposes {mixed}{' (--dry-run)' if extra else ''}: refused, nothing sent",
                      rc == 2 and not posted() and "different purposes" in out and said in out
                      and "would post" not in out, f"rc={rc}\n{out}")

        # REQUEST 01a25f46 (one PR, six reviews): six partial reviews of one head all numbered from F1, and arm's gate told
        # the twins apart only by order. A label the PR already has is refused, whoever its review was posted by.
        print("post-review: a finding label already posted on the PR is refused")
        taken = with_lines(checkpoint_review(), "Finding: F1 | P3 | likely | a.py:1 | the first F1\n"
                                                "Finding: F2 | P3 | likely | sub/c.py:1 | the first F2")
        taken = {**taken, "id": 4242, "html_url": "https://github.com/gzapi-org/gzapp/pull/552#pullrequestreview-4242"}
        rerun = fence_header(base_sha=c1, head_sha=c2)
        full = fence_header(base_sha=c0, head_sha=c2)  # from the merge-base: a first review needs no checkpoint

        def relabel(*lines: str) -> tuple[int, str]:
            v2_pr(c2, listed=(c0, c1, c2))
            put("reviews.json", json.dumps([taken]))
            return v2_post("\n".join(lines) + "\n" + cover("sub/c.py"), header=rerun)
        rc, out = relabel("Finding: F1 | P2 | likely | sub/c.py:1 | raised again")
        check("a Finding: whose label an earlier review of the PR used: exit 2, nothing sent, naming label, review and head",
              rc == 2 and not posted() and "already used" in out and "F1 first posted in " in out
              and "pullrequestreview-4242" in out and f"on {c1[:12]}" in out, f"rc={rc}\n{out}")
        # Six twins of F1 (the incident): the review named is the FIRST one posted, whatever order the list came in.
        twin = {**taken, "id": 4243, "html_url": "https://github.com/gzapi-org/gzapp/pull/552#pullrequestreview-4243"}
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([twin, taken]))
        rc, out = v2_post("Finding: F1 | P2 | likely | sub/c.py:1 | again\n" + cover("sub/c.py"), header=rerun)
        check("a label held by two reviews: the first posted (lowest id) is named, not the listed first or the last",
              rc == 2 and "pullrequestreview-4242" in out and "pullrequestreview-4243" not in out, f"rc={rc}\n{out}")
        rc, out = relabel("Finding: F3 | P2 | likely | sub/c.py:1 | new", "Finding: F2 | P3 | likely | sub/c.py:2 | twin")
        check("…one collision among fresh labels refuses the whole report, naming only the one",
              rc == 2 and not posted() and "F2 first posted" in out and "F3 first" not in out, f"rc={rc}\n{out}")
        rc, out = relabel("Finding: F3 | P2 | likely | sub/c.py:1 | new", "Finding: F4 | P3 | likely | sub/c.py:2 | new")
        check("fresh labels past the highest posted: posts as before", rc == 0 and posted(), f"rc={rc}\n{out}")
        # A re-review judges an earlier finding with a Judgement: line; that is the label's purpose, not a reuse.
        rc, out = relabel("Judgement: F1 | fixed | gone at the head", "Judgement: F2 | not-fixed | still there",
                          "Finding: F3 | P3 | likely | sub/c.py:2 | new")
        check("a re-review that JUDGES F1 and F2 and raises F3: posts (only Finding: labels are taken)",
              rc == 0 and posted(), f"rc={rc}\n{out}")
        rc, out = relabel("Judgement: F1 | fixed | gone", "Finding: none")
        check("a re-review with no finding, judging F1: posts", rc == 0 and posted(), f"rc={rc}\n{out}")
        # The positive control of the next case: the same report posts when the review that holds F1 is not there.
        v2_pr(c2, listed=(c0, c1, c2))
        rc, out = v2_post("Finding: F1 | P2 | likely | sub/c.py:1 | first\n" + cover("a.py", "sub/c.py"), header=full)
        check("the control: F1 on a PR with no review posts", rc == 0 and posted(), f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([{**taken, "user": {"login": "stranger"}}]))
        rc, out = v2_post("Finding: F1 | P2 | likely | sub/c.py:1 | again\n" + cover("sub/c.py"), header=rerun)
        check("…a label taken in a review another account posted still collides",
              rc == 2 and not posted() and "already used" in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([{**taken, "body": "a person's review\nFinding: F1 | P2 | likely | a.py:1 | not ours"}]))
        rc, out = v2_post("Finding: F1 | P2 | likely | sub/c.py:1 | first\n" + cover("a.py", "sub/c.py"), header=full)
        check("…and a review that carries none of our markers takes no label",
              rc == 0 and posted(), f"rc={rc}\n{out}")
        for what, row in (("with no body", {k: v for k, v in taken.items() if k != "body"}), ("with a null body", {**taken, "body": None})):
            v2_pr(c2, listed=(c0, c1, c2))
            put("reviews.json", json.dumps([row]))
            rc, out = v2_post("Finding: F3 | P2 | likely | sub/c.py:1 | new\n" + cover("sub/c.py"), header=rerun)
            check(f"a listed review {what}: refused, nothing sent (its labels are unknown, not none)",
                  rc == 2 and not posted() and "without a readable body" in out and "4242" in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([{**taken, "body": taken["body"] + "\nFinding: F2 | P9 | nonsense\n"}]))
        rc, out = v2_post("Finding: F3 | P2 | likely | sub/c.py:1 | new\n" + cover("sub/c.py"), header=rerun)
        check("a marked review whose Finding line does not parse: refused, nothing sent (the labels it took are unknown)",
              rc == 2 and not posted() and "whose findings cannot be read" in out, f"rc={rc}\n{out}")
        # Gate 4c's own way out of an unreadable review is a later trusted review with `Supersedes: <id>`; post-review
        # must let that re-review raise a finding, and must not hold every later post to the lifted review forever.
        bad = {**taken, "body": taken["body"] + "\nFinding: F2 | P9 | nonsense\n"}
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([bad]))
        rc, out = v2_post("Supersedes: 4242\nFinding: F3 | P2 | likely | sub/c.py:1 | new\n" + cover("sub/c.py"), header=rerun)
        check("an unreadable review the report itself supersedes: a Finding posts",
              rc == 0 and posted(), f"rc={rc}\n{out}")
        later = with_lines(checkpoint_review(), "Supersedes: 4242\nFinding: F3 | P3 | likely | a.py:1 | raised on the re-review")
        later = {**later, "id": 4300, "html_url": "https://github.com/gzapi-org/gzapp/pull/552#pullrequestreview-4300"}
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([bad, later]))
        rc, out = v2_post("Finding: F4 | P2 | likely | sub/c.py:1 | new\n" + cover("sub/c.py"), header=rerun)
        check("an unreadable review a later review superseded: a later Finding posts",
              rc == 0 and posted(), f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        put("reviews.json", json.dumps([bad]))
        rc, out = v2_post("Supersedes: 9999\nFinding: F3 | P2 | likely | sub/c.py:1 | new\n" + cover("sub/c.py"), header=rerun)
        check("an unreadable review nothing supersedes (the line names another id): still refused",
              rc == 2 and not posted() and "whose findings cannot be read" in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        drop("reviews.json")
        rc, out = v2_post("Finding: F1 | P2 | likely | sub/c.py:1 | first\n" + cover("sub/c.py"), header=rerun)
        check("the PR's reviews unreadable: refused, nothing sent (taken labels unknown, never none)",
              rc == 2 and not posted() and "taken finding labels are unknown" in out, f"rc={rc}\n{out}")
        v2_pr(c2, listed=(c0, c1, c2))
        drop("reviews.json")
        rc, out = v2_post("Judgement: F1 | fixed | gone\nFinding: none\n" + cover("sub/c.py"), header=rerun)
        check("…a report that raises nothing asks no question of the list, and is not held by it",
              rc != 2 or "taken finding labels" not in out, f"rc={rc}\n{out}")

        print("post-review: a finding's Evidence citations are warned about, never judged (ADR-065 §5 rule 9)")
        # The log where the review server writes it for this login (review_mcp/server.obs_log_path, under
        # AGENT_FABRIC_STATE_DIR); each case writes the rows it needs, or none.
        obs_dir = f"{STATE_DIR}/agents/{pwd.getpwuid(os.geteuid()).pw_name}/review-observations"
        warned = "warning, Evidence (advisory"

        def obs_log(*rows: dict) -> None:
            shutil.rmtree(obs_dir, ignore_errors=True)
            if rows:
                os.makedirs(obs_dir)
                with open(f"{obs_dir}/20261227T000000Z-1.jsonl", "w", encoding="utf-8") as fh:
                    fh.writelines(json.dumps(r) + "\n" for r in rows)

        def show(ident: str, ok: bool = True, rev: str = HEAD, path: str = "h.py") -> dict:
            return {"id": ident, "tool": "review_show", "args": {"rev": rev, "path": path}, "ok": ok, "bytes": 1,
                    "resolved": {"rev": rev}}

        finding = "F1 (P2) the head's file.\n\nFinding: F1 | P2 | certain | h.py:1 | the head's file\n"

        def evidence_case(label: str, report: str, rows: tuple, expect: str | None, *args: str) -> None:
            set_pr(f"{me}/feat/thing")
            obs_log(*rows)
            rc, out = invoke(report, "552", *args)
            said = [l for l in out.splitlines() if warned in l]
            want = [] if expect is None else [expect]
            check(f"{label}: exit 0, posted, {'no warning' if expect is None else 'its one warning'}",
                  rc == 0 and posted() and len(said) == len(want) and all(w in said[0] for w in want),
                  f"rc={rc}\n{out}")
            check(f"{label}: the warning is on stderr, never with the URL",
                  not any(warned in l for l in case["stdout"].splitlines()), case["stdout"])
            # What is SENT carries the report and never the warning: a substring check of the report alone would pass
            # a change that appended the warnings to the body (review of #951, F1).
            sent = body_of()
            check(f"{label}: the posted body is the report's, with no warning in it",
                  ("Finding: F" in sent or "Finding: none" in sent)
                  and warned not in sent and all(w not in sent for w in want), sent)

        evidence_case("a clean citation", finding + "Evidence: F1 | obs-1\n", (show("obs-1"),), None)
        evidence_case("no Evidence line", finding, (show("obs-1"),), "finding F1 has no Evidence line")
        evidence_case("an id the log does not hold", finding + "Evidence: F1 | obs-9\n", (show("obs-1"),),
                      "finding F1 cites obs-9: no such call")
        evidence_case("an id whose call failed", finding + "Evidence: F1 | obs-1\n", (show("obs-1", ok=False),),
                      "finding F1 cites obs-1: that call failed")
        evidence_case("an id of another review's range", finding + "Evidence: F1 | obs-1\n", (show("obs-1", rev="7" * 40),),
                      "no observation log for this review's range")
        evidence_case("no log at all", finding + "Evidence: F1 | obs-1\n", (), "no observation log for this review's range")
        evidence_case("Finding: none, no log: not checked", "Nothing on the change.\n\nFinding: none\n", (), None)
        evidence_case("a Codex report, no log and no ids: not checked", finding, (), None, "--model", "codex")
        # The control for the two above: the same reports, checked, warn; so their silence was a decision, not a miss.
        evidence_case("…the same findings as the review class's: checked", finding, (), "no observation log", "--model", "opus")
        set_pr(f"{me}/feat/thing")
        obs_log()
        os.makedirs(f"{obs_dir}/20261227T000000Z-1.jsonl")   # a .jsonl the reader cannot open: unreadable, not absent
        rc, out = invoke(finding + "Evidence: F1 | obs-1\n", "552")
        said = [l for l in out.splitlines() if warned in l]
        check("an unreadable log: one warning, exit 0, posted",
              rc == 0 and posted() and len(said) == 1 and "could not be read" in said[0], f"rc={rc}\n{out}")
        obs_log()
        named = f"{sandbox}/named-obs.jsonl"
        with open(named, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(show("obs-1")) + "\n")
        base["FABRIC_REVIEW_OBS_LOG"] = named
        try:
            evidence_case("FABRIC_REVIEW_OBS_LOG names the log read", finding + "Evidence: F1 | obs-1\n", (), None)
        finally:
            del base["FABRIC_REVIEW_OBS_LOG"]
        set_pr(f"{me}/feat/thing")
        rc, out = invoke(finding + "Evidence: F1 | obs-1\n", "552", "--dry-run")
        check("--dry-run shows the warning and posts nothing",
              rc == 0 and not posted() and any(warned in l for l in out.splitlines()), f"rc={rc}\n{out}")

        print("post-review: the marker matches the READER's, byte for byte")
        # THE CROSS-FILE CONTRACT. Two constants in two modules; a one-sided
        # edit turns real coverage back into "0 reviews" with nothing failing.
        emit, read_ = marker_of(EMITTER), reader_marker()
        check("emitter and fabric-pr review-status agree on the marker", bool(emit) and emit == read_,
              f"emitter: {emit}\nreader : {read_}")

    print(f"\ntest_post_review_cli: {'OK' if not fails else f'FAILED — {fails} check(s)'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
