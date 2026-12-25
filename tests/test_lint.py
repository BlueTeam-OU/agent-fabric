#!/usr/bin/env python3
"""Behavioural tests for tools/fabric/lint.py.

Stdlib only; runnable as `python3 tests/test_lint.py`. Each case builds a
throwaway agent-fabric root in a temp directory, so nothing here touches
the real working copy. Fixtures copy the real schemas so schema validation
is actually exercised rather than skipped by `load_schema` returning None.

The corpus holds two kinds of markdown that look alike and are judged by
opposite rules. Knowledge slices carry provenance frontmatter and face the
role-template schema, the evidence rule, the budget and INDEX membership.
`identities/roles/<role>/skills/` and `commands/` hold installable payload
that role.py copies verbatim into `.claude/`, so their .md files carry
skill frontmatter and would fail every slice test at once.

The exemption is therefore narrow by construction, and each case below
pins one edge of it. **Each names the mutation it kills**:

  payload_is_exempt           <- reverting the payload branch; counting
                                 payload into `slices`
  hygiene_still_runs          <- exempting payload from the hygiene scan
  slices_are_still_linted     <- widening PAYLOAD_DIRS (e.g. adding "domain")
  exemption_is_anchored       <- widening PAYLOAD_DIRS; matching the dir
                                 name at any depth
  payload_shape_is_asserted   <- dropping payload_shape_findings
  index_need_not_list_payload <- reverting the payload branch; counting
                                 payload into `slices`

And the layout rules the split into identities/ and memory/ introduced:

  authored_classes_only_in_identities <- letting a charter-class slice
                                 into memory/ without evidence
  knowledge_not_in_identities <- letting a distilled slice sit beside the
                                 charter, where nothing indexes it
  index_lists_domain_slices   <- indexing only the project directory
  taxonomy_roles_are_catalogued <- a binding for a role nobody defined
"""
from __future__ import annotations

import ast
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from git_env import git_env, scrub_process_env  # noqa: E402 — tests/, the script's own directory
from instance_fixtures import own_instance_tree, with_client, write_clients  # noqa: E402 — tests/, the script's own directory
own_instance_tree()
scrub_process_env()

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LINT = os.path.join(ROOT, "tools", "fabric", "lint.py")
REAL_SCHEMAS = os.path.join(ROOT, "identities", "schemas")
REAL_PROJECT_SCHEMAS = os.path.join(ROOT, "projects", "schemas")
REAL_ROUTING = os.path.join(ROOT, "routing")
REAL_PROMPT = os.path.join(ROOT, "identities", "prompt")
REAL_ALIASES = os.path.join(ROOT, "runtime", "claude-code", "aliases.json")
REAL_I18N_SCHEMA = os.path.join(ROOT, "communication", "gzcoord", "i18n", "i18n.schema.json")
PROJECT = "demo"
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))


@contextlib.contextmanager
def operator_at(tree: str):
    """AGENT_FABRIC_OPERATOR naming OP(tree) for an in-process lint call, then as it was: unexported, lint reads the
    login's clone (move-plan step D), never a fixture's operator/."""
    saved = os.environ.get("AGENT_FABRIC_OPERATOR")
    os.environ["AGENT_FABRIC_OPERATOR"] = OP(tree)
    try:
        yield
    finally:
        if saved is None:
            os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        else:
            os.environ["AGENT_FABRIC_OPERATOR"] = saved


def OP(tree: str, *parts: str) -> str:
    """A path in a fixture tree's operator data, <tree>/operator, which run_lint names as AGENT_FABRIC_OPERATOR.
    The engine's own files stay at os.path.join(tree, ...)."""
    return os.path.join(os.path.join(tree, "operator"), *parts)


SKILL = """---
name: webapp-testing
description: Drive a running web app with Playwright when a rendered page must be checked.
license: Apache-2.0
---

# Web Application Testing

Payload, not a claim.
"""

SLICE = """---
role: "web-dev"
class: domain
description: "A well-formed slice, shaped like the real ones"
tier: 2
distilled_at: "2026-09-06"
derived_from:
  - 1e965e01a6ef7e31
  - 7b465cbdb303fddf
---

A claim with provenance.
"""

CHARTER = """---
role: "web-dev"
class: charter
description: "The web sub-apps."
tier: 1
distilled_at: "2026-09-06"
---

# web-dev
"""

NO_FRONTMATTER = "# Just a heading\n\nNo frontmatter at all.\n"


def own_evidence(text: str, key: str) -> str:
    """SLICE with evidence of its own: two slices of one class sharing one derived_from set are refused as one memory
    landed twice (ADR-050 rule 11, A 2026-12-11), so a case writing several slices gives each its own."""
    import hashlib
    return text.replace("7b465cbdb303fddf", hashlib.sha256(key.encode()).hexdigest()[:16])

DIRTY_SKILL = """---
name: leaky
description: Payload carrying what must never be committed.
---

Run it against ghp_ABCDEFGHIJKLMNOP in Springfield.
"""

CATALOG = {"version": 1, "roles": [{"id": "web-dev", "title": "Web sub-app developer"}]}
TAXONOMY = {
    "version": 1, "project": PROJECT,
    "projects": {"include": ["demo"], "exclude": [], "unattributed_bucket": "observer-sessions"},
    "reattribution": {"path_markers": {"include": [], "exclude": []},
                      "keywords": {"include": [], "exclude": []}},
    "roles": [{"id": "web-dev", "paths": ["apps/admin_web/"]}],
}
PROFILES = {
    "version": 2,
    "defaults": {"session": "anthropic/claude-sonnet-5"},
    "roles": {"web-dev": {"session": "z-ai/glm-5.3", "capabilities": {"code-low": "z-ai/glm-5.3-flash"}}},
    "agents": {"web-dev-01": {"session": "~z-ai/glm-flash-latest"}},
}


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def make_base(root: str) -> str:
    """A minimal agent-fabric root with the real schemas, one catalogued
    role, and one project binding it."""
    fabric = os.path.join(root, "fabric")
    shutil.copytree(REAL_SCHEMAS, os.path.join(fabric, "identities", "schemas"))
    shutil.copytree(REAL_PROJECT_SCHEMAS, os.path.join(fabric, "projects", "schemas"))
    # The routing files (minus the profiles, which each case writes)
    # and the Claude Code alias binding, so the routing checks actually run.
    # The engine's capabilities, and the operator half (the review grade) from
    # the frozen fixture: the live review-grade list is instance data.
    shutil.copytree(REAL_ROUTING, os.path.join(fabric, "routing"), ignore=shutil.ignore_patterns("profiles.json", "policies"))
    shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "routing-distinct", "policies"), OP(fabric, "routing", "policies"))
    os.makedirs(os.path.join(fabric, "runtime", "claude-code"))
    shutil.copy2(REAL_ALIASES, os.path.join(fabric, "runtime", "claude-code", "aliases.json"))
    # The launch-prompt sections every session appends; lint requires them.
    shutil.copytree(REAL_PROMPT, os.path.join(fabric, "identities", "prompt"))
    # The real dictionary schema: it is where the key shape is stated, and
    # lint READS it rather than restating it — so a fixture without it put
    # every case on a fallback branch instead of the one that ships
    # (re-review F-A on PR #28).
    os.makedirs(os.path.join(fabric, "communication", "gzcoord", "i18n"))
    shutil.copy2(REAL_I18N_SCHEMA, os.path.join(fabric, "communication", "gzcoord", "i18n", "i18n.schema.json"))
    # Required by lint (bootstrap exits 1 without it); the one case that
    # tests its absence removes it.
    os.makedirs(os.path.join(fabric, "runtime", "control"))
    shutil.copy2(os.path.join(ROOT, "runtime", "control", "agent-fabric-agentd.service"),
                 os.path.join(fabric, "runtime", "control", "agent-fabric-agentd.service"))
    write(OP(fabric, "identities", "roles", "catalog.json"), json.dumps(CATALOG))
    write(OP(fabric, "projects", PROJECT, "taxonomy.json"), json.dumps(TAXONOMY))
    write(OP(fabric, "identities", "roles", "web-dev", "charter.md"), CHARTER)
    return fabric


def ident(fabric: str, *rest: str) -> str:
    return OP(fabric, "identities", "roles", "web-dev", *rest)


def dom(fabric: str, *rest: str) -> str:
    return OP(fabric, "memory", "domains", "web-dev", *rest)


def wc_demo(fabric: str) -> str:
    """The demo project's working copy: a sibling of the fixture fabric,
    where the project's memory lives (<wc>/.agent-fabric/memory/)."""
    return os.path.join(os.path.dirname(fabric), "wc-demo")


def proj(fabric: str, *rest: str) -> str:
    return os.path.join(wc_demo(fabric), ".agent-fabric", "memory", "web-dev", *rest)


# Links a project's index writes to fabric-side slices go through the
# sibling checkout, whatever the fixture fabric is called (layout.link_rel).
F = "../agent-fabric/"
CHARTER_LINE = f"- [`{F}identities/roles/web-dev/charter.md`]({F}identities/roles/web-dev/charter.md) — The web sub-apps.\n"


def index_for(*entries: str) -> str:
    return "# Index\n\n" + CHARTER_LINE + "".join(entries)


def run_lint(fabric: str, *extra: str) -> tuple[int, str]:
    # The demo working copy is named whenever it exists, so lint sees the
    # project's memory where it lives; a case may name it itself too.
    wc = wc_demo(fabric)
    if os.path.isdir(wc) and not any(a.startswith(f"{PROJECT}=") for a in extra):
        extra = ("--working-copy", f"{PROJECT}={wc}", *extra)
    # The fixture is the whole tree, its operator at OP(fabric): named, because unexported lint reads the login's
    # clone (move-plan step D), and a caller's own operator would outrank the fixture (ADR-045).
    env = {**os.environ, "AGENT_FABRIC_OPERATOR": OP(fabric)}
    proc = subprocess.run([sys.executable, LINT, "--fabric", fabric, *extra], capture_output=True, text=True, env=env)
    return proc.returncode, proc.stdout + proc.stderr


HYGIENE = {"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "city name"}]}


def with_project_hygiene(root: str) -> str:
    """A working copy for the demo project carrying its own hygiene list —
    the deployment's names are the project's to ban, not the fabric's."""
    wc = os.path.join(root, "wc-demo")
    write(os.path.join(wc, ".agent-fabric", "hygiene.json"), json.dumps(HYGIENE))
    return f"{PROJECT}={wc}"


def case_clean_base_passes() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        code, out = run_lint(fabric)
        assert code == 0, f"a minimal well-formed root tripped the linter:\n{out}"


def case_the_callers_operator_is_not_part_of_a_fixture() -> None:
    """An exported AGENT_FABRIC_OPERATOR is the caller's, never the fixture's."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        operator = os.path.join(root, "operator")
        write(os.path.join(operator, "projects", "registry.json"), json.dumps({"projects": {"nobody": {}}}))
        saved = os.environ.get("AGENT_FABRIC_OPERATOR")
        os.environ["AGENT_FABRIC_OPERATOR"] = operator
        try:
            code, out = run_lint(fabric)
        finally:
            if saved is None:
                del os.environ["AGENT_FABRIC_OPERATOR"]
            else:
                os.environ["AGENT_FABRIC_OPERATOR"] = saved
        assert code == 0, f"the caller's operator tree was linted with the fixture:\n{out}"


def case_payload_is_exempt() -> None:
    """Well-formed payload passes. Kills: reverting the payload branch."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "skills", "webapp-testing", "SKILL.md"), SKILL)
        write(ident(fabric, "commands", "check.md"), SKILL)
        code, out = run_lint(fabric)
        assert code == 0, f"well-formed payload tripped the linter:\n{out}"


def case_hygiene_still_runs_over_payload() -> None:
    """Payload is exempt from slice checks, never from the hygiene scan."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "skills", "leaky", "SKILL.md"), DIRTY_SKILL)
        code, out = run_lint(fabric)
        assert code == 1, f"a credential in payload passed CI:\n{out}"
        assert "credential" in out, f"the token went unreported:\n{out}"
        assert "city name" not in out, f"a deployment name was banned with no project list in sight:\n{out}"
        # The city is banned by the PROJECT's list, through its working copy.
        code, out = run_lint(fabric, "--working-copy", with_project_hygiene(root))
        assert code == 1 and "city name" in out, f"the banned place name went unreported:\n{out}"


def case_a_projects_own_name_is_held_to_its_own_set() -> None:
    """A project's "scope": "others" pattern withholds a name everywhere
    but in that project's own slices; a hygiene finding names the label,
    never the hit (it lands in CI's log); a broken hygiene list is a
    finding, never a traceback. Kills: holding project slices to the
    union, echoing the hit, letting HygieneError escape main()."""
    scoped = {"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "city name", "scope": "others"}]}
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        wc = os.path.join(root, "wc-demo")
        write(os.path.join(wc, ".agent-fabric", "hygiene.json"), json.dumps(scoped))
        write(proj(fabric, "solution", "city.md"), SLICE.replace("A claim with provenance.", "The stack runs in Springfield."))
        write(dom(fabric, "domain", "city.md"), SLICE.replace("A claim with provenance.", "The stack runs in Springfield."))
        code, out = run_lint(fabric, "--working-copy", f"{PROJECT}={wc}")
        mine = [line for line in out.splitlines() if "city name" in line]
        assert any("domains/web-dev/domain/city.md" in line for line in mine), f"the fabric slice passed:\n{out}"
        assert not any("solution/city.md" in line for line in mine), f"the project's own slice was held to the union:\n{out}"
        assert "Springfield" not in out and "springfield" not in out, f"a finding echoed the withheld text:\n{out}"
        write(os.path.join(wc, ".agent-fabric", "hygiene.json"), "{not json")
        code, out = run_lint(fabric, "--working-copy", f"{PROJECT}={wc}")
        assert code == 1 and "Traceback" not in out and "hygiene.json" in out, f"a broken list was not one finding:\n{out}"


def case_an_own_scoped_name_is_refused_in_its_own_projects_corpus_only() -> None:
    """A project's "scope": "own" pattern holds in that project's own slices
    and nowhere else (the owner, 2026-11-19: gzapp's corpus never names the
    city, another project's may): lint refuses it in the listing project's
    slice, passes it in another project's, still refuses it in a fabric
    domain slice (read in every project: the strictest set), and a no-scope
    entry is refused everywhere (the positive control). Pattern: springfield
    (own) and shelbyville (no scope). Kills: dropping the "own" branch of
    layout.load_hygiene_patterns (the other project's slice is then refused).
    A slice in the other project whose origin names demo holds a claim
    re-homed out of demo, and demo's "own" name follows it, as the drain
    screened it (j1187). Kills: lint holding a re-homed slice to its new
    project's set alone."""
    hyg = {"patterns": [{"pattern": "\\bspringfield\\b", "flags": "i", "label": "city name", "scope": "own"},
                        {"pattern": "\\bshelbyville\\b", "flags": "i", "label": "control name"}]}
    text = SLICE.replace("A claim with provenance.", "The stack runs in Springfield and Shelbyville.")
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(OP(fabric, "projects", "other", "taxonomy.json"), json.dumps({**TAXONOMY, "project": "other"}))
        wc = wc_demo(fabric)
        wc_other = os.path.join(root, "wc-other")
        write(os.path.join(wc, ".agent-fabric", "hygiene.json"), json.dumps(hyg))
        write(proj(fabric, "solution", "city-demo.md"), text)
        write(os.path.join(wc_other, ".agent-fabric", "memory", "web-dev", "solution", "city-other.md"), text)
        write(dom(fabric, "domain", "city.md"), text)
        # Two origin records, demo's first: a parser folding the second record's fields over the first's loses demo.
        rehomed = text.replace("derived_from:", f'origin:\n  - agent: someone\n    host: h\n    project: "{PROJECT}"\n'
                                                '  - agent: another\n    host: h\n    project: "other"\nderived_from:')
        assert rehomed != text
        write(os.path.join(wc_other, ".agent-fabric", "memory", "web-dev", "solution", "city-rehomed.md"), rehomed)
        code, out = run_lint(fabric, "--working-copy", f"other={wc_other}")
        lines = out.splitlines()
        own = [ln for ln in lines if "city name" in ln]
        ctl = [ln for ln in lines if "control name" in ln]
        assert any("city-demo.md" in ln for ln in own), f"its own project's slice passed:\n{out}"
        assert any("domains/web-dev/domain/city.md" in ln for ln in own), f"the fabric slice passed:\n{out}"
        assert not any("city-other.md" in ln for ln in own), f"another project's slice was held to it:\n{out}"
        assert any("city-rehomed.md" in ln for ln in own), f"a claim re-homed out of its project passed:\n{out}"
        assert any("city-other.md" in ln for ln in ctl), f"the control: a no-scope name passed in another project:\n{out}"
        assert "Springfield" not in out and "Shelbyville" not in out, f"a finding echoed the text:\n{out}"


def case_secrets_are_refused_by_shape() -> None:
    """Passwords, keys and tokens assigned a value, key material and known
    token shapes are refused wherever they appear; a sentence about a
    token, a placeholder and an environment variable's name are not."""
    leaks = ["password=hunter2hunter2", "api_key: 0123456789abcdef", 'ANTHROPIC_API_KEY="sk-ant-api03-abcdefghijklmnopqrstuvwxyz"',
             "token = ZmFrZS10b2tlbi12YWx1ZQ", "AKIAIOSFODNN7EXAMPLE", "-----BEGIN RSA PRIVATE KEY-----",
             "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
             "dp.st.dev.abcdefghijklmnop", "client_secret: q1w2e3r4t5y6u7i8"]
    fine = ["the token arrives with fabric-secrets sync", "export CLAUDE_BRIDGE_AUTH_TOKEN=<value>", "token_env_file: infra/local/.env.local",
            "password: (redacted)", "api_key: ${OPENROUTER_API_KEY}", "secret: none", "A bearer token is sent on every call."]
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        # One run per list, not per entry: each entry sits in its own file and the finding names the file, so every
        # entry is still judged on its own; a lint run costs a process start.
        for i, leak in enumerate(leaks):
            write(dom(fabric, "domain", f"leak{i}.md"), SLICE.replace("A claim with provenance.", f"Set {leak} and retry."))
        code, out = run_lint(fabric)
        assert code == 1, out
        for i, leak in enumerate(leaks):
            assert any(f"leak{i}.md" in ln and "credential" in ln for ln in out.splitlines()), f"a secret passed: {leak!r}\n{out}"
        for f in os.listdir(dom(fabric, "domain")):
            os.remove(dom(fabric, "domain", f))
        for i, text in enumerate(fine):
            write(dom(fabric, "domain", f"fine{i}.md"), own_evidence(SLICE.replace("A claim with provenance.", text), f"fine{i}"))
        code, out = run_lint(fabric)
        assert code == 0, f"a harmless line was refused: {fine!r}\n{out}"


def case_a_persons_name_is_refused_everywhere() -> None:
    """The fabric's own hygiene list (policies/hygiene.json) applies with no
    project list in sight: a person is named by role. Kills: dropping the
    fabric list from load_hygiene_patterns."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        os.makedirs(os.path.join(fabric, "policies"), exist_ok=True)
        # Lint prints the pattern's label as written: the fixture's label carries the advice, and the name is a fixture's.
        write(OP(fabric, "policies", "hygiene.json"), json.dumps({"patterns": [
            {"pattern": "\\bAda(\\s+Fixture)?\\b", "label": "person's name -- refer to the CEO by role", "refer_as": "the CEO"}]}))
        write(dom(fabric, "domain", "named.md"), SLICE.replace("A claim with provenance.", "Ada Fixture asked for it; Ada caught the workaround."))
        code, out = run_lint(fabric)
        assert code == 1 and "person's name" in out and "the CEO" in out, f"a person's name passed, or the finding does not say what to write instead:\n{out}"
        write(dom(fabric, "domain", "named.md"), SLICE.replace("A claim with provenance.", "The CEO asked for it; the CEO caught the workaround."))
        code, out = run_lint(fabric)
        assert code == 0, f"naming the role tripped the linter:\n{out}"


def case_slices_are_still_linted() -> None:
    """Kills: widening PAYLOAD_DIRS to swallow a slice directory."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "skills", "ok", "SKILL.md"), SKILL)
        write(dom(fabric, "domain", "good.md"), SLICE)
        write(dom(fabric, "domain", "bad.md"), NO_FRONTMATTER)
        write(proj(fabric, "INDEX.md"), index_for(
            "- [`../agent-fabric/memory/domains/web-dev/domain/good.md`](../agent-fabric/memory/domains/web-dev/domain/good.md) — A well-formed slice, shaped like the real ones\n",
            "- [`../agent-fabric/memory/domains/web-dev/domain/bad.md`](../agent-fabric/memory/domains/web-dev/domain/bad.md) — x\n"))
        code, out = run_lint(fabric)
        assert code == 1, f"a slice with no frontmatter should fail:\n{out}"
        assert "domain/bad.md" in out, f"the bad slice went unreported:\n{out}"
        assert "good.md" not in out, f"the well-formed slice was flagged:\n{out}"


def case_one_derived_from_set_twice_is_refused() -> None:
    """Two slices of one role and class with one derived_from set are one memory landed twice (ADR-050 rule 11,
    A 2026-12-11); a partial overlap is a budget part or a multi-claim topic and passes, as does the same set in
    another class. Kills: dropping the check, keying it on any shared id, or leaving the class out of the key."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        partial = SLICE.replace("  - 7b465cbdb303fddf\n", "  - 0000000000000001\n")
        other_class = SLICE.replace("class: domain", "class: workflow")
        write(dom(fabric, "domain", "good.md"), SLICE)
        write(dom(fabric, "domain", "part.md"), partial)
        write(dom(fabric, "workflow", "same.md"), other_class)
        entries = [f"- [`{F}memory/domains/web-dev/{p}`]({F}memory/domains/web-dev/{p}) — A well-formed slice, shaped like the real ones\n"
                   for p in ("domain/good.md", "domain/part.md", "workflow/same.md")]
        write(proj(fabric, "INDEX.md"), index_for(*entries))
        code, out = run_lint(fabric)
        assert "the same derived_from" not in out, f"a partial overlap or another class was refused:\n{out}"
        write(dom(fabric, "domain", "twin.md"), SLICE)
        write(proj(fabric, "INDEX.md"), index_for(*entries, entries[0].replace("good.md", "twin.md")))
        code, out = run_lint(fabric)
        assert code == 1 and "domain/twin.md: the same derived_from as" in out and "domain/good.md" in out, out


def case_a_stale_section_is_a_warning_never_a_finding() -> None:
    """ADR-050 rule 2: a section memory_check sorts stale-hard is named as a warning; it never fails the lint, and a
    section whose anchors hold is silent."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(os.path.join(fabric, "tools", "kept.py"), "def run():\n    return 1\n")
        index = index_for("- [`../agent-fabric/memory/domains/web-dev/domain/good.md`](../agent-fabric/memory/domains/web-dev/domain/good.md)"
                          " — A well-formed slice, shaped like the real ones\n")
        write(proj(fabric, "INDEX.md"), index)
        write(dom(fabric, "domain", "good.md"), SLICE)
        code, out = run_lint(fabric)
        assert code == 0 and "stale-hard" not in out, f"a slice with no anchor warned:\n{out}"
        anchored = SLICE.rstrip("\n") + "\n\n## Anchored\n\nThe fact.\n\n*Anchors: `tools/kept.py::run`*\n\n*Observed 2026-03-01 (web-dev)*\n"
        write(dom(fabric, "domain", "good.md"), anchored)
        code, out = run_lint(fabric)
        assert code == 0 and "stale-hard" not in out, f"anchors that hold warned:\n{out}"
        write(dom(fabric, "domain", "good.md"), anchored.replace("tools/kept.py::run", "tools/kept.py::gone_symbol`, `tools/gone.py"))
        code, out = run_lint(fabric)
        assert code == 0, f"a stale section failed the lint:\n{out}"
        assert "warning: memory/domains/web-dev/domain/good.md: section 'Anchored' is stale-hard (tools/kept.py::gone_symbol" in out, out


def case_a_dead_link_is_a_warning_never_a_finding() -> None:
    """j565: a [[link]] or References topic that names no slice its reader has is a warning, one per slice; it never fails
    the lint. A field slice reads the fabric's memory alone, so its link to a project slice is `other corpus`; a project
    slice reads its own corpus and the fabric's; a [[x]] in a code span is no link. Kills: not calling link_warnings for
    either corpus, not handing the fabric's corpus the projects' (an `other corpus` link read as `no such topic`), a
    warning promoted to a finding."""
    def with_body(body: str, topic: str) -> str:
        # A link is read inside a slice's sections (assembler/slices.parse_slice), as the drain writes every slice.
        return own_evidence(SLICE.replace("tier: 2\n", f'tier: 2\ntopic: "{topic}"\n').replace("A claim with provenance.", f"## A section\n\n{body}"), topic)

    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        line = " — A well-formed slice, shaped like the real ones\n"
        field = "../agent-fabric/memory/domains/web-dev/domain/"
        local = ".agent-fabric/memory/web-dev/solution/"
        write(proj(fabric, "INDEX.md"), index_for(*(f"- [`{p}`]({p}){line}" for p in (
            f"{field}target.md", f"{field}field.md", f"{local}local.md"))))
        write(dom(fabric, "domain", "target.md"), with_body("The fact linked to.", "the-target"))
        write(proj(fabric, "solution", "local.md"), with_body("Builds on [[the-target]] and [[field]].", "the-local"))
        write(dom(fabric, "domain", "field.md"), with_body("Builds on [[the-target]] and `[[a-code-example]]`.", "the-field"))
        code, out = run_lint(fabric)
        assert code == 0 and "links to no slice" not in out, f"links that resolve warned:\n{out}"

        write(dom(fabric, "domain", "field.md"), with_body("Builds on [[the-local]] and [[the-targte]].", "the-field"))
        write(proj(fabric, "solution", "local.md"), with_body("Builds on [[no-such-memory]].\n\n*References: the-target, gone-topic*",
                                                              "the-local"))
        code, out = run_lint(fabric)
        assert code == 0, f"a dead link failed the lint:\n{out}"
        assert ("warning: memory/domains/web-dev/domain/field.md: links to no slice its reader has: "
                "[[the-local]] (other corpus), [[the-targte]] (no such topic)") in out, out
        assert ("/web-dev/solution/local.md: links to no slice its reader has: "
                "[[no-such-memory]] (no such topic), References gone-topic (no such topic)") in out, out
        assert "target.md: links" not in out, f"a slice with no link warned:\n{out}"


def case_a_section_a_slice_names_and_its_target_lacks_is_a_warning_never_a_finding() -> None:
    """j209: "the section X in [[Z]]" where Z has no `### X` is a warning, one per slice, with the readers of a link; a dead [[Z]]
    is the link warning alone. Kills: not calling unresolved_sections from link_warnings, a warning promoted to a finding,
    a dead target reported per section as well."""
    def slice_of(topic: str, body: str) -> str:
        return own_evidence(SLICE.replace("tier: 2\n", f'tier: 2\ntopic: "{topic}"\n').replace("A claim with provenance.", f"## A section\n\n{body}"), topic)

    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        line = " — A well-formed slice, shaped like the real ones\n"
        field = "../agent-fabric/memory/domains/web-dev/domain/"
        local = ".agent-fabric/memory/web-dev/solution/"
        write(proj(fabric, "INDEX.md"), index_for(*(f"- [`{p}`]({p}){line}" for p in (f"{field}target.md", f"{local}local.md"))))
        write(dom(fabric, "domain", "target.md"), slice_of("the-target", "### kept-name\n\nThe fact."))
        write(proj(fabric, "solution", "local.md"), slice_of("the-local", "The section kept-name in [[the-target]]."))
        code, out = run_lint(fabric)
        assert code == 0 and "names a section" not in out, f"a section that exists warned:\n{out}"
        write(proj(fabric, "solution", "local.md"), slice_of(
            "the-local", "The sections kept-name and old-name in [[the-target]]; the section gone in [[no-such-slice]]; `the section x in [[the-target]]`."))
        code, out = run_lint(fabric)
        assert code == 0, f"a missing section failed the lint:\n{out}"
        assert "/web-dev/solution/local.md: names a section its target does not have: old-name in [[the-target]]\n" in out + "\n", out
        assert "gone in" not in out and "x in [[" not in out, f"a dead target or a code span gave a section row:\n{out}"
        assert "[[no-such-slice]] (no such topic)" in out, f"control: the dead link is reported as a link:\n{out}"


def case_a_cue_in_another_script_is_refused() -> None:
    """A slice's description and its headings are English like its body:
    they are the index line and what a holder reads before choosing.
    Kills: checking the body only, or only Italian."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        ru_desc = SLICE.replace('description: "A well-formed slice, shaped like the real ones"',
                                'description: "По-русски merge ветки — вливать"')
        ka_head = SLICE.replace("A claim with provenance.", "## შერწყმულია ამ დღეს\n\nA claim with provenance.")
        write(dom(fabric, "domain", "ru.md"), own_evidence(ru_desc, "ru"))
        write(dom(fabric, "domain", "ka.md"), own_evidence(ka_head, "ka"))
        write(dom(fabric, "domain", "good.md"), SLICE)
        write(dom(fabric, "domain", "it.md"), own_evidence(SLICE.replace('description: "A well-formed slice, shaped like the real ones"',
                                                            'description: "Questo valore della chiave vale anche senza sessione"'), "it"))
        write(dom(fabric, "domain", "h3.md"), own_evidence(SLICE.replace("A claim with provenance.", "### Русский подзаголовок\n\nA claim with provenance."), "h3"))
        write(dom(fabric, "domain", "fenced.md"), own_evidence(SLICE.replace("A claim with provenance.", "```\n# Русский комментарий в коде\n```\n\nA claim with provenance."), "fenced"))
        code, out = run_lint(fabric)
        assert code == 1, out
        assert "h3.md: heading is not English" in out, "a ### heading escaped the check:\n" + out
        assert "it.md: description is not English" in out, "an Italian cue escaped the check:\n" + out
        assert "fenced.md" not in out, "a fenced code line was read as a heading:\n" + out
        assert "ru.md: description is not English" in out, out
        assert "ka.md: heading is not English" in out, out
        assert "good.md: description" not in out and "good.md: heading" not in out, out


def case_exemption_is_anchored_at_the_role_root() -> None:
    """Only `identities/roles/<role>/skills/` is payload. Keying on the
    name alone would let anyone park unlinted files under `domain/skills/`."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(dom(fabric, "domain", "skills", "sneaky.md"), NO_FRONTMATTER)
        code, out = run_lint(fabric)
        assert code == 1, f"a nested skills/ must still be linted:\n{out}"
        assert "sneaky.md" in out, f"nested payload escaped the linter:\n{out}"


def case_payload_shape_is_asserted() -> None:
    """Misplaced payload is loud here, because role.py drops it silently."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "skills", "single-file.md"), SKILL)
        os.makedirs(ident(fabric, "skills", "empty-dir"))
        write(ident(fabric, "commands", "nested", "deep.md"), SKILL)
        code, out = run_lint(fabric)
        assert code == 1, f"misplaced payload passed silently:\n{out}"
        assert "single-file.md" in out, f"a non-directory under skills/ went unreported:\n{out}"
        assert "empty-dir" in out, f"a skill with no SKILL.md went unreported:\n{out}"
        assert "commands/nested" in out, f"a directory under commands/ went unreported:\n{out}"


def case_index_need_not_list_payload() -> None:
    """A role with an INDEX.md and payload — the real web-dev shape."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(dom(fabric, "domain", "good.md"), SLICE)
        write(proj(fabric, "INDEX.md"), index_for(
            "- [`../agent-fabric/memory/domains/web-dev/domain/good.md`](../agent-fabric/memory/domains/web-dev/domain/good.md) — A well-formed slice, shaped like the real ones\n"))
        write(ident(fabric, "skills", "webapp-testing", "SKILL.md"), SKILL)
        code, out = run_lint(fabric)
        assert code == 0, f"payload was counted against the index:\n{out}"
        assert "index has drifted" not in out, f"index drift reported for payload:\n{out}"


def case_index_description_drift_is_caught() -> None:
    """An INDEX.md entry whose description no longer matches the slice."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(dom(fabric, "domain", "good.md"), SLICE)
        write(proj(fabric, "INDEX.md"), index_for(
            "- [`../agent-fabric/memory/domains/web-dev/domain/good.md`](../agent-fabric/memory/domains/web-dev/domain/good.md) — STALE WORDING\n"))
        code, out = run_lint(fabric)
        assert code != 0, f"a drifted index description was not caught:\n{out}"
        assert "STALE WORDING" in out, f"the finding does not quote the index text:\n{out}"
        assert "A well-formed slice" in out, f"the finding does not quote the slice text:\n{out}"


def case_a_sibling_working_copy_is_linted_unasked() -> None:
    """The working copies beside the checkout are linted without being
    named, so a charter edited here with the project's index describing
    the old one fails the fabric's own run before the project's CI does
    (2026-09-17). The sibling is found by its remote against the registry;
    --no-siblings turns it off. Kills: dropping the discovery, or making
    it ignore a drifted index."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(dom(fabric, "domain", "good.md"), SLICE)
        wc = wc_demo(fabric)
        write(proj(fabric, "INDEX.md"), index_for(
            "- [`../agent-fabric/memory/domains/web-dev/domain/good.md`](../agent-fabric/memory/domains/web-dev/domain/good.md) — STALE WORDING\n"))
        # a git working copy whose remote the fixture registry maps to the demo project
        _write_license_layout(fabric, {"version": 1, "projects": {
            "agent-fabric": {"license": "Apache-2.0", "remotes": ["git@github.com:gzapi-org/agent-fabric.git"]},
            "demo": {"license": "Apache-2.0", "remotes": ["git@example.com:org/demo.git"]}}}, REUSE_OK)
        subprocess.run(["git", "-C", wc, "init", "-q"], check=True, env=git_env())
        subprocess.run(["git", "-C", wc, "remote", "add", "origin", "git@example.com:org/demo.git"], check=True, env=git_env())
        proc = subprocess.run([sys.executable, LINT, "--fabric", fabric], capture_output=True, text=True,
                              env={**os.environ, "AGENT_FABRIC_OPERATOR": OP(fabric)})
        assert proc.returncode != 0 and "STALE WORDING" in proc.stdout + proc.stderr, f"the sibling's drifted index passed unasked:\n{proc.stdout}{proc.stderr}"
        proc = subprocess.run([sys.executable, LINT, "--fabric", fabric, "--no-siblings"], capture_output=True, text=True,
                              env={**os.environ, "AGENT_FABRIC_OPERATOR": OP(fabric)})
        assert proc.returncode == 0, f"--no-siblings still looked beside the checkout:\n{proc.stdout}{proc.stderr}"


def case_fabric_ref_is_one_full_commit_id() -> None:
    """A project may record the fabric commit its indexes were assembled
    against (.agent-fabric/fabric-ref), for its CI to check out instead of
    the fabric's default branch. Absent is fine; present, it is one line,
    one full lowercase commit id, newline-terminated — anything else is a
    finding naming the project. Kills: skipping the file, accepting a
    short id, or a second line."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(proj(fabric, "INDEX.md"), index_for())
        ref = os.path.join(wc_demo(fabric), ".agent-fabric", "fabric-ref")
        code, out = run_lint(fabric)
        assert code == 0, f"no fabric-ref, yet a finding:\n{out}"
        write(ref, "a" * 40 + "\n")
        code, out = run_lint(fabric)
        assert code == 0, f"a well-formed fabric-ref failed:\n{out}"
        for bad, why in (("a" * 40, "no newline"), ("A" * 40 + "\n", "uppercase"), ("a" * 7 + "\n", "short id"),
                         ("a" * 40 + "\n" + "b" * 40 + "\n", "two lines"), ("", "empty")):
            write(ref, bad)
            code, out = run_lint(fabric)
            assert code != 0 and "fabric-ref" in out, f"{why} passed:\n{out}"


def case_index_lists_domain_slices() -> None:
    """A role's domain slices live outside the project directory and must
    still be indexed there. Kills: indexing only the project directory."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(dom(fabric, "domain", "good.md"), SLICE)
        write(proj(fabric, "INDEX.md"), index_for())
        code, out = run_lint(fabric)
        assert code == 1, f"an unindexed domain slice passed:\n{out}"
        assert "does not list ../blueteam-fabric/memory/domains/web-dev/domain/good.md" in out, out
        # And a domain with slices that no project indexes at all is named.
        os.remove(proj(fabric, "INDEX.md"))
        os.rmdir(proj(fabric))
        code, out = run_lint(fabric)
        assert code == 1 and "indexed by no project" in out, out


def case_an_index_links_the_operators_files_through_its_clone_or_the_old_way() -> None:
    """move-plan step D: a project index links the operator's files through ../blueteam-fabric/, and one rendered
    before then keeps ../agent-fabric/ until a drain renders it again; both spellings list a slice, both resolve, and a
    description that drifted is caught under either. Kills: lint expecting only one spelling, or resolving the new
    one through the engine's tree."""
    new_charter = CHARTER_LINE.replace(F, "../blueteam-fabric/")
    good = "memory/domains/web-dev/domain/good.md"
    line = lambda lead, words: f"- [`{lead}{good}`]({lead}{good}) — {words}\n"  # noqa: E731
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(dom(fabric, "domain", "good.md"), SLICE)
        described = "A well-formed slice, shaped like the real ones"
        for charter, lead in ((new_charter, "../blueteam-fabric/"), (CHARTER_LINE, F), (new_charter, F)):
            write(proj(fabric, "INDEX.md"), "# Index\n\n" + charter + line(lead, described))
            code, out = run_lint(fabric)
            assert code == 0, f"an index spelling {lead!r} was refused:\n{out}"
            write(proj(fabric, "INDEX.md"), "# Index\n\n" + charter + line(lead, "STALE WORDING"))
            code, out = run_lint(fabric)
            assert code == 1 and "STALE WORDING" in out, (lead, out)
        write(proj(fabric, "INDEX.md"), "# Index\n\n" + new_charter + line("../blueteam-fabric/", described)
              + "- [`../blueteam-fabric/memory/domains/web-dev/domain/gone.md`](../blueteam-fabric/memory/domains/web-dev/domain/gone.md) — x\n")
        code, out = run_lint(fabric)
        assert code == 1 and "links ../blueteam-fabric/memory/domains/web-dev/domain/gone.md, which does not exist" in out, out


def case_project_index_needs_no_fabric_coordinator_domain_slice() -> None:
    """fabric-coordinator's domain slices are listed in agent-fabric's own INDEX only (assembler/index.py
    _unlisted_here), so another project's fabric-coordinator INDEX that leaves them out has not drifted; its charter
    link is still expected. Kills: lint expecting every role's domain slices in every project's index."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        cat = json.load(open(OP(fabric, "identities", "roles", "catalog.json"), encoding="utf-8"))
        cat["roles"].append({"id": "fabric-coordinator", "title": "Coordinator"})
        write(OP(fabric, "identities", "roles", "catalog.json"), json.dumps(cat))
        tax = dict(TAXONOMY); tax["roles"] = TAXONOMY["roles"] + [{"id": "fabric-coordinator", "paths": [".agent-fabric/"]}]
        write(OP(fabric, "projects", PROJECT, "taxonomy.json"), json.dumps(tax))
        write(OP(fabric, "identities", "roles", "fabric-coordinator", "charter.md"),
              CHARTER.replace('role: "web-dev"', 'role: "fabric-coordinator"'))
        write(OP(fabric, "memory", "domains", "fabric-coordinator", "domain", "tool-review.md"),
              SLICE.replace('role: "web-dev"', 'role: "fabric-coordinator"'))
        fc_index = os.path.join(wc_demo(fabric), ".agent-fabric", "memory", "fabric-coordinator", "INDEX.md")
        write(fc_index, "# Index\n\n" + CHARTER_LINE.replace("web-dev", "fabric-coordinator"))
        code, out = run_lint(fabric)
        assert "domains/fabric-coordinator/domain/tool-review.md" not in out, \
            f"a project index was required to list fabric-coordinator's domain slice:\n{out}"
        # The charter link stays expected: an index without it has drifted.
        write(fc_index, "# Index\n\n")
        code, out = run_lint(fabric)
        assert "does not list ../blueteam-fabric/identities/roles/fabric-coordinator/charter.md" in out, out


def case_a_bound_project_without_a_fabric_coordinator_directory_is_not_asked_to_index_its_domain() -> None:
    """The per-index exception is not enough: a project that binds fabric-coordinator and has no directory for it yet
    was told its INDEX lists none of the domain slices, which the assembler never renders there. Kills: the
    'indexed by no project' check naming fabric-coordinator."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        cat = json.load(open(OP(fabric, "identities", "roles", "catalog.json"), encoding="utf-8"))
        cat["roles"].append({"id": "fabric-coordinator", "title": "Coordinator"})
        write(OP(fabric, "identities", "roles", "catalog.json"), json.dumps(cat))
        tax = dict(TAXONOMY); tax["roles"] = TAXONOMY["roles"] + [{"id": "fabric-coordinator", "paths": [".agent-fabric/"]}]
        write(OP(fabric, "projects", PROJECT, "taxonomy.json"), json.dumps(tax))
        write(os.path.join(wc_demo(fabric), ".agent-fabric", "taxonomy.json"), json.dumps(tax))  # the copy lint reads first
        os.makedirs(os.path.join(wc_demo(fabric), ".agent-fabric", "memory", "web-dev"))  # a project is visible by its memory
        write(OP(fabric, "identities", "roles", "fabric-coordinator", "charter.md"),
              CHARTER.replace('role: "web-dev"', 'role: "fabric-coordinator"'))
        write(OP(fabric, "memory", "domains", "fabric-coordinator", "domain", "tool-review.md"),
              SLICE.replace('role: "web-dev"', 'role: "fabric-coordinator"'))
        code, out = run_lint(fabric)
        assert "memory/domains/fabric-coordinator" not in out, out


def case_agent_fabrics_own_index_still_needs_fabric_coordinators_domain_slice() -> None:
    """The control plane's own fabric-coordinator INDEX is where those slices are listed (assembler/index.py
    _unlisted_here), so lint still calls it drifted when one is missing. Kills: lint dropping the domain slices for
    every project, agent-fabric's own included (the project clause of the exception)."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        cat = json.load(open(OP(fabric, "identities", "roles", "catalog.json"), encoding="utf-8"))
        cat["roles"].append({"id": "fabric-coordinator", "title": "Coordinator"})
        write(OP(fabric, "identities", "roles", "catalog.json"), json.dumps(cat))
        write(OP(fabric, "identities", "roles", "fabric-coordinator", "charter.md"),
              CHARTER.replace('role: "web-dev"', 'role: "fabric-coordinator"'))
        write(OP(fabric, "memory", "domains", "fabric-coordinator", "domain", "tool-review.md"),
              SLICE.replace('role: "web-dev"', 'role: "fabric-coordinator"'))
        own_index = os.path.join(fabric, ".agent-fabric", "memory", "fabric-coordinator", "INDEX.md")
        write(own_index, "# Index\n\n" + CHARTER_LINE.replace("web-dev", "fabric-coordinator"))
        code, out = run_lint(fabric)
        assert "does not list ../blueteam-fabric/memory/domains/fabric-coordinator/domain/tool-review.md" in out, out


def case_domain_bound_by_an_unseen_project_is_not_judged() -> None:
    """A domain whose role no VISIBLE project binds is not required to be
    indexed: another repository's CI passes only its own working copy and
    must not fail on a role that repository never holds. Kills: judging
    every domain whenever any project is visible (the 2026-09-17 queue
    failure)."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        # the fixture project binds web-dev and indexes it; a second role's
        # domain has slices and no index anywhere this run can see
        write(dom(fabric, "domain", "good.md"), SLICE)
        write(proj(fabric, "INDEX.md"), index_for(
            "- [`../agent-fabric/memory/domains/web-dev/domain/good.md`](../agent-fabric/memory/domains/web-dev/domain/good.md) — A good slice\n"))
        other = OP(fabric, "memory", "domains", "db-admin", "domain", "plan.md")
        write(other, SLICE.replace('role: "web-dev"', 'role: "db-admin"'))
        cat = json.load(open(OP(fabric, "identities", "roles", "catalog.json"), encoding="utf-8"))
        cat["roles"].append({"id": "db-admin", "title": "DB"})
        write(OP(fabric, "identities", "roles", "catalog.json"), json.dumps(cat))
        code, out = run_lint(fabric)
        assert "indexed by no project" not in out, f"a role the visible project does not bind was judged:\n{out}"
        # …and once the visible project binds that role, the missing index is named.
        tax = dict(TAXONOMY); tax["roles"] = TAXONOMY["roles"] + [{"id": "db-admin", "paths": ["infra/db/"]}]
        write(OP(fabric, "projects", PROJECT, "taxonomy.json"), json.dumps(tax))
        code, out = run_lint(fabric)
        assert code == 1 and "memory/domains/db-admin" in out and "indexed by no project" in out, out


GE_BODY = "\n# web-dev — წესდება\n\n" + ("ეს არის ქართული თარგმანი, რომელიც სრულად ქართულ დამწერლობაზეა დაწერილი. " * 6) + "\n"


def _digest_of_body(path: str) -> str:
    import hashlib
    import re as _re
    text = open(path, encoding="utf-8").read()
    body = _re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=_re.DOTALL)
    return "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


def _translation(digest: str, klass: str = "charter") -> str:
    return (f'---\nrole: "web-dev"\nclass: {klass}\ndescription: "ქართული წესდება"\ntier: 1\ndistilled_at: "2026-09-17"\n'
            f'translates: identities/roles/web-dev/charter.md\ntranslates_digest: {digest}\n---\n' + GE_BODY)


WORKER = """---
name: locale-worker
description: ენის როლის მხოლოდ ქართულენოვანი მუშაკი (agent-fabric) — იღებს ქართულს, პასუხობს ქართულად
model: opus
tools: TaskStop
---

შენ ხარ ქართული ენის რედაქტორი. პასუხობ მხოლოდ ქართულად.
"""


def case_locale_translation_is_a_charter_with_a_digest() -> None:
    """A locale charter is linted on its own terms (schema, class, source
    and digest) and never as a generic slice beside a worker file that
    carries no fabric frontmatter. Kills: dropping the locale/ exemption
    in lint_slices, or the translation rule itself."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "locale", "ge", "charter.md"), _translation(_digest_of_body(ident(fabric, "charter.md"))))
        write(ident(fabric, "locale", "ge", "worker.md"), WORKER)
        code, out = run_lint(fabric)
        assert code == 0, f"a well-formed translation and worker failed:\n{out}"
        # class must be charter; the source must be this role's charter
        write(ident(fabric, "locale", "ge", "charter.md"), _translation(_digest_of_body(ident(fabric, "charter.md")), klass="brief"))
        code, out = run_lint(fabric)
        assert code == 1 and "is class charter" in out, out


def case_locale_brief_translates_like_the_charter() -> None:
    """A role with a brief gets a locale brief the same way as its
    charter: class brief, translates naming the English brief, its
    digest. The schema admitted only charter.md until 2026-09-18, when
    the first brief translation was refused on arrival. Kills: narrowing
    the pattern back, or a translation naming a file that is not an
    authored identity file."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "brief.md"), CHARTER.replace("class: charter", "class: brief"))
        write(proj(fabric, "INDEX.md"), index_for(
            "- [`../agent-fabric/identities/roles/web-dev/brief.md`](../agent-fabric/identities/roles/web-dev/brief.md) — The web sub-apps.\n"))
        digest = _digest_of_body(ident(fabric, "brief.md"))
        write(ident(fabric, "locale", "ge", "brief.md"),
              _translation(digest, "brief").replace("translates: identities/roles/web-dev/charter.md",
                                                    "translates: identities/roles/web-dev/brief.md"))
        code, out = run_lint(fabric)
        assert code == 0, f"a locale brief naming its brief was refused:\n{out}"
        write(ident(fabric, "locale", "ge", "brief.md"),
              _translation(digest, "brief").replace("translates: identities/roles/web-dev/charter.md",
                                                    "translates: identities/roles/web-dev/recall.md"))
        code, out = run_lint(fabric)
        assert code != 0 and "translates" in out, f"a translation of a non-identity file passed:\n{out}"


def case_a_locale_charter_needs_every_shared_piece_in_that_locale() -> None:
    """A role whose charter is rendered in a locale needs each shared prompt
    piece rendered there too, in the role's own locale/ or in
    identities/prompt/locale/<locale>/, or its holder reads that section in
    English (ADR-060 §5 rule 8); brief-missing only for a role with no brief.
    The prompt locale folder holds the shared pieces and nothing else, and
    lint and the render name the same pieces. Kills: dropping the coverage
    rule, the brief skip, or the stray-file rule; a piece added to one list."""
    import launch_prompt
    from fabric_lint_rules import locales
    assert locales.SHARED_PIECES == launch_prompt.SHARED_PIECES, (locales.SHARED_PIECES, launch_prompt.SHARED_PIECES)
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "locale", "zz", "charter.md"), _translation(_digest_of_body(ident(fabric, "charter.md"))))
        code, out = run_lint(fabric)
        for piece in ("header", "team", "memory", "brief-missing"):
            assert f"locale/zz/charter.md: no zz rendering of {piece}.md" in out, (piece, out)
        write(ident(fabric, "brief.md"), CHARTER.replace("class: charter", "class: brief"))
        code, out = run_lint(fabric)
        assert "no zz rendering of brief-missing.md" not in out and "no zz rendering of team.md" in out, out
        prompt = os.path.join(fabric, "identities", "prompt", "locale")
        shutil.copytree(os.path.join(prompt, "ge"), os.path.join(prompt, "zz"))
        code, out = run_lint(fabric)
        assert "no zz rendering" not in out, f"the shared zz pieces were not counted:\n{out}"
        write(os.path.join(prompt, "zz", "notes.md"), "stray\n")
        code, out = run_lint(fabric)
        assert code != 0 and "identities/prompt/locale/zz/notes.md: not a shared prompt piece" in out, out


def case_translation_lag_is_reported() -> None:
    """The English charter moves, the translation keeps the old digest:
    named as a warning, never silently served as current — and never a
    failing finding, since the source must land before its holder can
    re-render (2026-09-18). Its tokens are not judged against the moved
    source. Kills: dropping the digest comparison, or failing on lag."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "locale", "ge", "charter.md"), _translation(_digest_of_body(ident(fabric, "charter.md"))))
        assert run_lint(fabric)[0] == 0
        write(ident(fabric, "charter.md"), CHARTER + "\nA paragraph with `a-new-span` the translation does not carry yet.\n")
        code, out = run_lint(fabric)
        assert code == 0 and "the translation lags" in out and "warning:" in out, \
            f"a lag must be named and still pass — the source lands before its holder can re-render:\n{out}"
        assert "a-new-span" not in out, f"tokens of a source that moved were judged against the stale translation:\n{out}"


def case_locale_worker_shape_and_hygiene() -> None:
    """The worker file is not a slice, but its shape is asserted (the
    dispatcher's name, a description in the locale with the installer's
    marker, an alias, one inert tool) and hygiene still runs over its body."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "locale", "ge", "worker.md"), WORKER)
        assert run_lint(fabric)[0] == 0
        bad = WORKER.replace("name: locale-worker", "name: ka-worker").replace("(agent-fabric)", "").replace("tools: TaskStop\n", "tools: Read, Bash\n")
        write(ident(fabric, "locale", "ge", "worker.md"), bad)
        code, out = run_lint(fabric)
        assert code == 1, out
        for phrase in ("locale-worker", "agent-fabric` marker", "its one tool is TaskStop"):
            assert phrase in out, f"{phrase!r} not reported:\n{out}"
        # An empty tools line is the trap: it inherits every tool.
        write(ident(fabric, "locale", "ge", "worker.md"), WORKER.replace("tools: TaskStop\n", "tools:\n"))
        code, out = run_lint(fabric)
        assert code == 1 and "inherits every tool" in out, out
        # An English description is the leak: its only reader is the bridge, which reasons in the locale.
        write(ident(fabric, "locale", "ge", "worker.md"), WORKER.replace("description: ენის როლის მხოლოდ ქართულენოვანი მუშაკი (agent-fabric) — იღებს ქართულს, პასუხობს ქართულად", "description: The Georgian-only worker (agent-fabric): receives Georgian, answers Georgian"))
        code, out = run_lint(fabric)
        assert code == 1 and "not in the locale" in out, out
        write(ident(fabric, "locale", "ge", "worker.md"), WORKER + "\nRun it against ghp_ABCDEFGHIJKLMNOP.\n")
        code, out = run_lint(fabric)
        assert code == 1 and "credential" in out, f"a credential in the worker body passed:\n{out}"


EN_WITH_TOKENS = """---
role: "web-dev"
class: charter
description: "The web sub-apps."
tier: 1
distilled_at: "2026-09-06"
---

# web-dev

Run `bin/fabric-status` first, then read `docs/x.md` under
`identities/roles/web-dev/`. Ask `fabric-ctl <login>
script` for the notes. Never `/compact` mid-review; the model is
`claude-fable-5-1`. See [[blind-review-loop]] and MEMORY.md; the
placeholder {role} is filled at render. Every OBSERVATION names its lane.

```markdown
---
name: <slug>
---
```
"""
KA_WITH_TOKENS = """
# web-dev — წესდება

ჯერ გაუშვი `bin/fabric-status`, მერე წაიკითხე `docs/x.md`
`identities/roles/web-dev/`-ის ქვეშ. ჩანაწერებისთვის ჰკითხე `fabric-ctl <login> script`.
არასოდეს `/compact` შემოწმების შუაში; მოდელია `claude-fable-5-1`.
იხილე [[blind-review-loop]] და MEMORY.md; ჩანაცვლება {role} რენდერისას ივსება.
ყოველი OBSERVATION თავის ზოლს ასახელებს.

```markdown
---
name: <slug>
---
```
"""


def _translation_of(source_rel: str, klass: str, digest: str, body: str, role: str | None = "web-dev") -> str:
    head = f'---\nclass: {klass}\n' + (f'role: "{role}"\ndescription: "თარგმანი"\ntier: 1\ndistilled_at: "2026-09-17"\n' if role else '')
    return head + f'translates: {source_rel}\ntranslates_digest: {digest}\n---\n' + body


def case_protected_tokens_must_match() -> None:
    """A translation keeps every identifier the source quotes, the same
    number of times: a span that wraps at another column is the same
    span; a dropped path, a renamed command, a lost placeholder, an added
    span are each one finding naming the category. Kills: comparing prose,
    or splitting a wrapped backticked span at the newline."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "charter.md"), EN_WITH_TOKENS)
        good = _translation_of("identities/roles/web-dev/charter.md", "charter", _digest_of_body(ident(fabric, "charter.md")), KA_WITH_TOKENS)
        write(ident(fabric, "locale", "ge", "charter.md"), good)
        code, out = run_lint(fabric)
        assert code == 0, out
        bad = good.replace("`docs/x.md`", "`docs/y.md`").replace("`/compact`", "`/შეკუმშვა`").replace("{role}", "{როლი}").replace("MEMORY.md", "MEMORY-ის ფაილი") + "\nდამატებული `Bash` ბრძანება.\n"
        write(ident(fabric, "locale", "ge", "charter.md"), bad)
        code, out = run_lint(fabric)
        assert code == 1, out
        for phrase in ("backticked span '`docs/x.md`' appears 0 time(s), 1 in the source", "backticked span '`/compact`' appears 0",
                       "placeholder '{role}' appears 0", "file name 'MEMORY.md' appears 0", "backticked span '`Bash`' appears 1 time(s), 0 in the source"):
            assert phrase in out, f"{phrase!r} not reported:\n{out}"
        assert "fabric-ctl <login> script" not in out, f"a wrapped span is the same span:\n{out}"
        # An inflected locale glues a suffix to a name with a dash: the suffix is prose, the token is the name.
        write(ident(fabric, "locale", "ge", "charter.md"), good.replace("`/compact` შემოწმების", "/compact-ით შემოწმების").replace("`docs/x.md`", "docs/x.md-ში"))
        code, out = run_lint(fabric)
        assert code == 1, out
        assert "backticked span '`/compact`' appears 0" in out and "slash command '/compact' appears 1 time(s), 0 in the source" in out, out
        assert "/compact-ით" not in out and "x.md-ში" not in out and "path '/x.md'" not in out, f"the glued suffix is not part of the token:\n{out}"


def case_each_translation_names_its_source_and_lags_when_it_moves() -> None:
    """Every prompt piece a locale may translate — header, brief-missing,
    team, memory, harness — names its source and its digest; a source
    that moved is a lag finding; a wrong source path is named. Kills: a
    table that only knows the charter."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        prompt = os.path.join(fabric, "identities", "prompt")
        for name in ("header", "brief-missing", "team", "memory"):
            src = os.path.join(prompt, f"{name}.md")
            body = open(src, encoding="utf-8").read()
            ka = "\n".join("ქართული " * 8 if (not line.strip() or line.startswith("#")) and "{" not in line else line for line in body.splitlines())   # keep every token line, translate nothing else
            write(ident(fabric, "locale", "ge", f"{name}.md"), _translation_of(f"identities/prompt/{name}.md", "prompt-translation", _digest_of_body(src), ka, role=None))
        code, out = run_lint(fabric)
        assert code == 0, out
        # The source moves without growing: the test is about lag, and the
        # real prompt sits near its token budget, which an appended sentence
        # once crossed, failing the case for the wrong reason.
        team = open(os.path.join(prompt, "team.md"), encoding="utf-8").read()
        write(os.path.join(prompt, "team.md"), team.replace(" the ", " THE ", 1))
        code, out = run_lint(fabric)
        assert code == 0 and "warning: identities/roles/web-dev/locale/ge/team.md: translates identities/prompt/team.md at sha256:" in out \
            and "the translation lags" in out, f"a lag is named as a warning and does not fail (the source lands first):\n{out}"
        write(ident(fabric, "locale", "ge", "memory.md"), _translation_of("identities/prompt/team.md", "prompt-translation", "sha256:" + "0" * 64, "x {role}\n", role=None))
        code, out = run_lint(fabric)
        assert "locale/ge/memory.md: translates 'identities/prompt/team.md', not identities/prompt/memory.md" in out, out


def case_harness_translation_shape_digest_and_tokens() -> None:
    """locale/<suffix>/harness.md translates runtime/claude-code/harness/en.md:
    class harness-translation, the source's digest, every protected token
    including {memory_dir}, the flat harness budget."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        lc = OP(fabric, "docs", "live-checks", "2026-09-17-x.md"); os.makedirs(os.path.dirname(lc), exist_ok=True); write(lc, "# x\n")
        src = os.path.join(fabric, "runtime", "claude-code", "harness", "en.md")
        write(src, "---\nclass: harness-source\nbuild: \"2.1.274 (Claude Code)\"\nmodel: claude-opus-5-5\ncaptured_at: 2026-09-17\nsource: docs/live-checks/2026-09-17-x.md\n---\n"
                   "You are Claude Code. Use `Skill` for a `/<skill-name>`; load `ToolSearch(\"select:EndConversation\")` first.\n\n# Memory\n\nYour memory is at `{memory_dir}`.\n")
        ka = "შენ ხარ Claude Code. გამოიყენე `Skill` `/<skill-name>`-სთვის; ჯერ ჩატვირთე `ToolSearch(\"select:EndConversation\")`.\n\n# მეხსიერება\n\nშენი მეხსიერება არის `{memory_dir}`.\n"
        write(ident(fabric, "locale", "ge", "harness.md"), _translation_of("runtime/claude-code/harness/en.md", "harness-translation", _digest_of_body(src), ka, role=None))
        code, out = run_lint(fabric)
        assert code == 0, out
        write(ident(fabric, "locale", "ge", "harness.md"), _translation_of("runtime/claude-code/harness/en.md", "harness-translation", _digest_of_body(src), ka.replace("`{memory_dir}`", "`/home/ge/.claude/projects/x/memory/`"), role=None))
        code, out = run_lint(fabric)
        assert code == 1 and "backticked span '`{memory_dir}`' appears 0 time(s), 1 in the source" in out, out
        write(ident(fabric, "locale", "ge", "harness.md"), _translation_of("runtime/claude-code/harness/en.md", "prompt-translation", _digest_of_body(src), ka, role=None))
        code, out = run_lint(fabric)
        assert code == 1 and "class 'prompt-translation'; a locale harness is class harness-translation" in out, out


def case_harness_source_shape() -> None:
    """runtime/claude-code/harness/en.md, when a fabric carries it: class,
    build, model, captured_at, an existing live check as its source, the
    memory-directory placeholder exactly once. Absent, nothing is said
    (a fixture fabric). Kills: a capture with no build or model, or with the
    login's real memory path left in."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        assert run_lint(fabric)[0] == 0, "no capture, no finding"
        lc = OP(fabric, "docs", "live-checks", "2026-09-17-x.md"); os.makedirs(os.path.dirname(lc), exist_ok=True); write(lc, "# x\n")
        good = ("---\nclass: harness-source\nbuild: \"2.1.274 (Claude Code)\"\nmodel: claude-opus-5-5\ncaptured_at: 2026-09-17\nsource: docs/live-checks/2026-09-17-x.md\n---\n"
                "You are Claude Code.\n\n# Memory\n\nYou have a persistent file-based memory at `{memory_dir}`.\n")
        write(os.path.join(fabric, "runtime", "claude-code", "harness", "en.md"), good)
        code, out = run_lint(fabric)
        assert code == 0, out
        write(os.path.join(fabric, "runtime", "claude-code", "harness", "en.md"), good.replace("build: \"2.1.274 (Claude Code)\"\n", "").replace("model: claude-opus-5-5\n", "").replace("{memory_dir}", "/home/x/.claude/projects/-home-x/memory/"))
        code, out = run_lint(fabric)
        assert code == 1, out
        for phrase in ("no `build`", "no `model`", "{memory_dir} appears 0 time(s)"):
            assert phrase in out, f"{phrase!r} not reported:\n{out}"
        write(os.path.join(fabric, "runtime", "claude-code", "harness", "en.md"), good.replace("2026-09-17-x.md", "2026-09-17-missing.md"))
        code, out = run_lint(fabric)
        assert code == 1 and "not an existing docs/live-checks/ note" in out, out


def case_prompt_templates_carry_their_placeholders() -> None:
    """identities/prompt/header.md names the login ({agent}, {host},
    {role}); a header without {agent} would read the same for every login.
    Kills: checking only {role} on every template."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        p = os.path.join(fabric, "identities", "prompt", "header.md")
        write(p, open(p, encoding="utf-8").read().replace("{agent}", "someone"))
        code, out = run_lint(fabric)
        assert code == 1 and "header.md: no {agent} placeholder" in out, out


def case_locale_file_shape() -> None:
    """locale.json fixes the search tools' country and languages, one block
    per engine; lint asserts the shapes each engine takes and a description
    in the locale. Kills: an unchecked file the server would refuse at start."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        good = ('{"tag": "ka-GE", "timezone": "Asia/Tbilisi", "serpapi": {"gl": "ge", "hl": "ka", "google_domain": "google.ge", "lr": "lang_ka", "tool_description": "ვებ-ძიება ქართულად"},'
                ' "brave": {"country": "ALL", "tool_description": "გლობალური ვებ-ძიება"}}')
        write(ident(fabric, "locale", "ge", "locale.json"), good)
        code, out = run_lint(fabric)
        assert code == 0, out
        write(ident(fabric, "locale", "ge", "locale.json"), good.replace('"gl": "ge"', '"gl": "GE"').replace('"hl": "ka"', '"hl": "KA-"').replace('"lr": "lang_ka"', '"lr": "ka"').replace("ვებ-ძიება ქართულად", "Web search in Georgian").replace('"ALL"', '"all"'))
        code, out = run_lint(fabric)
        assert code == 1, out
        for phrase in ("serpapi.gl 'GE'", "serpapi.hl 'KA-'", "serpapi.lr 'ka'", "serpapi.tool_description is not in the locale", "brave.country 'all'"):
            assert phrase in out, f"{phrase!r} not reported:\n{out}"
        write(ident(fabric, "locale", "ge", "locale.json"), '{"tag": "ka-GE", "timezone": "Asia/Tbilisi", "brave": {"country": "US", "search_lang": "en", "ui_lang": "en-US", "tool_description": "ძიება"}}')
        code, out = run_lint(fabric)
        assert code == 0, f"one engine alone, with the languages Brave has: {out}"
        write(ident(fabric, "locale", "ge", "locale.json"), good.replace('"tool_description": "ვებ-ძიება ქართულად"', '"label": "main engine", "tool_description": "ვებ-ძიება ქართულად"'))
        code, out = run_lint(fabric)
        assert code == 1 and "serpapi.label 'main engine'" in out, f"a label not in the locale is refused: {out}"
        write(ident(fabric, "locale", "ge", "locale.json"), '{"tag": "ka-GE", "timezone": "Asia/Tbilisi"}')
        code, out = run_lint(fabric)
        assert code == 1 and "no engine block" in out, out
        # Every IANA spelling is a timezone's shape; a path or a space is not (#294 review).
        for tz in ("UTC", "Etc/GMT-3", "America/Port-au-Prince", "America/Argentina/Buenos_Aires"):
            write(ident(fabric, "locale", "ge", "locale.json"), good.replace("Asia/Tbilisi", tz))
            code, out = run_lint(fabric)
            assert code == 0, f"{tz} refused:\n{out}"
        for tz in ("Asia/../etc", "/Asia/Tbilisi", "Asia Tbilisi"):
            write(ident(fabric, "locale", "ge", "locale.json"), good.replace("Asia/Tbilisi", tz))
            code, out = run_lint(fabric)
            assert code == 1 and "timezone" in out, f"{tz} passed:\n{out}"
        # The standing reminder is optional, and in the locale when present.
        write(ident(fabric, "locale", "ge", "locale.json"), good[:-1] + ', "reminder": " - იფიქრე ქართულად"}')
        code, out = run_lint(fabric)
        assert code == 0, f"a reminder in the locale passes: {out}"
        write(ident(fabric, "locale", "ge", "locale.json"), good[:-1] + ', "reminder": " - think in Georgian"}')
        code, out = run_lint(fabric)
        assert code == 1 and "reminder ' - think in Georgian' is not in the locale" in out, out
        write(ident(fabric, "locale", "ge", "locale.json"), good[:-1] + ', "reminder": "  "}')
        code, out = run_lint(fabric)
        assert code == 1 and "a non-empty line, or absent" in out, out
        write(ident(fabric, "locale", "ge", "locale.json"), good[:-1] + ', "country": "GE"}')
        code, out = run_lint(fabric)
        assert code == 1 and "unknown field(s) ['country']" in out, out
        write(ident(fabric, "locale", "ge", "locale.json"), "{not json")
        code, out = run_lint(fabric)
        assert code == 1 and "not JSON" in out, out


def case_i18n_dictionary_is_complete_and_keeps_its_identifiers() -> None:
    """An active locale's <tag>.json carries EVERY key of the default
    dictionary and no other, every value a non-empty string, and every
    identifier inside a value byte-identical — a flag, the protocol
    marker, a SPEC reference, a path. A dictionary with no non-Latin value
    is the default copied, not translated. Kills: a key that falls back
    silently for the life of a release; a translated `--replay` nobody can
    type; an English copy that looks active."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        default = {"inbox.head": "gzcoord inbox for {who}, on {channel}",
                   "replay.usage": "usage: inbox.mjs --replay <seq|message-id>",
                   "inbox.others-header": "Not addressed to you (SPEC §17):"}
        write(os.path.join(fabric, "communication", "gzcoord", "i18n", "en-US.json"), json.dumps(default))
        write(ident(fabric, "locale", "ge", "locale.json"),
              '{"tag": "ka-GE", "timezone": "Asia/Tbilisi", "brave": {"country": "ALL", "tool_description": "ძიება"}}')
        good = {"inbox.head": "ᲨᲔᲛᲝᲡᲣᲚᲘ gzcoord {who}, {channel}",
                "replay.usage": "ᲒᲐᲛᲝᲧᲔᲜᲔᲑᲐ: inbox.mjs --replay <seq|message-id>",
                "inbox.others-header": "ᲐᲠ ᲐᲠᲘᲡ ᲨᲔᲜᲗᲕᲘᲡ (SPEC §17):"}
        write(ident(fabric, "locale", "ge", "ka-GE.json"), json.dumps(good, ensure_ascii=False))
        code, out = run_lint(fabric)
        assert code == 0, out

        # No dictionary at all is not a finding: the default locale is served.
        os.remove(ident(fabric, "locale", "ge", "ka-GE.json"))
        code, out = run_lint(fabric)
        assert code == 0, f"an inactive locale is not a finding: {out}"

        short = dict(good); del short["replay.usage"]
        short["invented.key"] = "ᲠᲐᲦᲐᲪ"
        write(ident(fabric, "locale", "ge", "ka-GE.json"), json.dumps(short, ensure_ascii=False))
        code, out = run_lint(fabric)
        assert code == 1, out
        assert "1 key(s) of communication/gzcoord/i18n/en-US.json missing" in out, out
        assert "['invented.key'] are not in" in out, out

        broken = dict(good)
        broken["replay.usage"] = "ᲒᲐᲛᲝᲧᲔᲜᲔᲑᲐ: inbox.mjs --ᲒᲐᲨᲚᲐ <seq|message-id>"
        broken["inbox.others-header"] = "ᲐᲠ ᲐᲠᲘᲡ ᲨᲔᲜᲗᲕᲘᲡ (ᲡᲞᲔᲪᲘᲤᲘᲙᲐᲪᲘᲐ §17):"
        write(ident(fabric, "locale", "ge", "ka-GE.json"), json.dumps(broken, ensure_ascii=False))
        code, out = run_lint(fabric)
        assert code == 1, out
        assert "long flag '--replay'" in out, out
        assert "SPEC" in out, out

        empty = dict(good); empty["inbox.head"] = ""
        write(ident(fabric, "locale", "ge", "ka-GE.json"), json.dumps(empty, ensure_ascii=False))
        code, out = run_lint(fabric)
        assert code == 1 and "inbox.head is '' — a value is a non-empty string" in out, out

        write(ident(fabric, "locale", "ge", "ka-GE.json"), json.dumps(default))
        code, out = run_lint(fabric)
        assert code == 1 and "no value is in the locale" in out, out

        # A placeholder's NAME is an identifier the translation must keep
        # byte-identical, so counting it as Latin letters made a real
        # translation read as an English copy.
        # Every value here fails the old letter count and only the first
        # passes the new one, so the case turns on the placeholder rule
        # alone: 8 Georgian letters against 17 Latin with the placeholder
        # names counted, 8 against 7 without them.
        write(ident(fabric, "locale", "ge", "ka-GE.json"),
              json.dumps({"inbox.head": "ᲨᲔᲛᲝᲡᲣᲚᲘ gzcoord {who}, {channel}",
                          "replay.usage": "ᲒᲐᲛᲝ: inbox.mjs --replay <seq|message-id>",
                          "inbox.others-header": "ᲐᲠ (SPEC §17):"}, ensure_ascii=False))
        code, out = run_lint(fabric)
        assert code == 0, f"a placeholder-heavy translation is still a translation: {out}"

        write(ident(fabric, "locale", "ge", "ka-GE.json"), "{not json")
        code, out = run_lint(fabric)
        assert code == 1 and "not JSON" in out, out

        # A control character in a value reaches a session's context. A
        # NEWLINE most of all: it prints a second line there, which the
        # reader cannot tell from a line the tool itself wrote.
        # One run for all eight: each rides its own key (the default dictionary gains the keys, so none is "not in" it),
        # and the finding names the key it found one in.
        bads = ("\x07", "\n", "\t", "\u009b", "\u2028", "\u202e", "\u200b", "\U000E0041")
        write(os.path.join(fabric, "communication", "gzcoord", "i18n", "en-US.json"),
              json.dumps({**default, **{f"ctl.k{i}": "plain" for i in range(len(bads))}}))
        write(ident(fabric, "locale", "ge", "ka-GE.json"),
              json.dumps({**good, **{f"ctl.k{i}": f"ᲐᲠ ᲐᲠᲘᲡ{bad} (SPEC §17):" for i, bad in enumerate(bads)}}, ensure_ascii=False))
        code, out = run_lint(fabric)
        assert code == 1, out
        for i, bad in enumerate(bads):
            assert f"ctl.k{i} carries a control character" in out, f"{bad!r} passed:\n{out}"
        assert "inbox.others-header carries" not in out, out
        write(os.path.join(fabric, "communication", "gzcoord", "i18n", "en-US.json"), json.dumps(default))

        # The schema states the key shape and nothing else does, so lint
        # SAYS when it cannot be read instead of quietly restating it.
        write(ident(fabric, "locale", "ge", "ka-GE.json"), json.dumps(good, ensure_ascii=False))
        schema = os.path.join(fabric, "communication", "gzcoord", "i18n", "i18n.schema.json")
        os.remove(schema)
        code, out = run_lint(fabric)
        assert code == 1 and "the key shape is stated here and nothing else states it" in out, out
        write(schema, json.dumps({"type": "object"}))
        code, out = run_lint(fabric)
        assert code == 1 and "no usable propertyNames.pattern" in out, out
        # A pattern that does not compile, and a schema that is not an
        # object: both used to leave lint as a traceback.
        for shape in (json.dumps({"propertyNames": {"pattern": "["}}), json.dumps(["not", "an", "object"])):
            write(schema, shape)
            code, out = run_lint(fabric)
            assert code == 1 and "no usable propertyNames.pattern" in out, f"{shape}:\n{out}"
        # And the schema is judged even when the default dictionary is not there.
        os.remove(schema)
        default_json = os.path.join(fabric, "communication", "gzcoord", "i18n", "en-US.json")
        os.remove(default_json)
        code, out = run_lint(fabric)
        assert code == 1 and "the key shape is stated here and nothing else states it" in out, out
        write(default_json, json.dumps(default))
        shutil.copy2(REAL_I18N_SCHEMA, schema)
        code, out = run_lint(fabric)
        assert code == 0, out


def case_non_latin_translation_budget_is_stricter() -> None:
    """A Georgian body is budgeted at the measured 1.5 characters a token,
    not four, against three times the tier-1 budget (the measured cost of
    a full rendering): a body that passes the flat estimate is refused,
    and a full rendering's size passes. Kills: using CHARS_PER_TOKEN for a
    non-Latin body; a ceiling no rendering can meet."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        # ~15 000 letters: 3 750 tokens at 4/char (under 9 000), 10 000 at 1.5/char (over)
        big = "\n# წ\n\n" + ("ქართული ტექსტი " * 1000) + "\n"
        text = _translation(_digest_of_body(ident(fabric, "charter.md"))).replace(GE_BODY, big)
        write(ident(fabric, "locale", "ge", "charter.md"), text)
        code, out = run_lint(fabric)
        assert code == 1 and "at 1.5 chars/token" in out and "locale budget 9000" in out, out
        # The first real rendering's size (11 041 characters, ~7 360 at 1.5) passes.
        real = "\n# წ\n\n" + ("ქართული ტექსტი " * 735) + "\n"
        write(ident(fabric, "locale", "ge", "charter.md"), _translation(_digest_of_body(ident(fabric, "charter.md"))).replace(GE_BODY, real))
        code, out = run_lint(fabric)
        assert code == 0, out


def case_quoted_description_round_trips() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        inner = 'Uses the two-step "commented out, later" pattern'
        write(dom(fabric, "domain", "good.md"), SLICE.replace(
            'description: "A well-formed slice, shaped like the real ones"', f'description: "{inner}"'))
        write(proj(fabric, "INDEX.md"), index_for(
            f"- [`../agent-fabric/memory/domains/web-dev/domain/good.md`](../agent-fabric/memory/domains/web-dev/domain/good.md) — {inner}\n"))
        code, out = run_lint(fabric)
        assert code == 0, f"an unescaped-quote description was read differently than assemble reads it:\n{out}"


def case_authored_classes_only_in_identities() -> None:
    """A charter-class file under memory/ is a hand-authored claim with no
    evidence smuggled past provenance."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(proj(fabric, "charter.md"), CHARTER)
        write(proj(fabric, "INDEX.md"), index_for(
            "- [`.agent-fabric/memory/web-dev/charter.md`](.agent-fabric/memory/web-dev/charter.md) — The web sub-apps.\n"))
        code, out = run_lint(fabric)
        assert code == 1 and "belongs under identities/roles/" in out, out


def case_brief_is_identity_too() -> None:
    """The brief (how the role works, read to every session at launch) is
    the third authored class: beside the charter it lints clean and the
    index may list it; under memory/ it is refused like a charter."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        brief = CHARTER.replace("class: charter", "class: brief")
        write(ident(fabric, "brief.md"), brief)
        write(proj(fabric, "INDEX.md"), index_for(
            CHARTER_LINE +
            "- [`../agent-fabric/identities/roles/web-dev/brief.md`](../agent-fabric/identities/roles/web-dev/brief.md) — The web sub-apps.\n"))
        code, out = run_lint(fabric)
        assert code == 0, f"a brief beside its charter was refused:\n{out}"
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(proj(fabric, "brief.md"), CHARTER.replace("class: charter", "class: brief"))
        write(proj(fabric, "INDEX.md"), index_for(
            "- [`.agent-fabric/memory/web-dev/brief.md`](.agent-fabric/memory/web-dev/brief.md) — The web sub-apps.\n"))
        code, out = run_lint(fabric)
        assert code == 1 and "belongs under identities/roles/" in out, out


def case_prompt_templates_are_linted() -> None:
    """The launch-prompt sections are not slices, so they are checked by
    name: present, carrying {role}, hygiene-clean, within one budget."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        os.remove(os.path.join(fabric, "identities", "prompt", "team.md"))
        code, out = run_lint(fabric)
        assert code == 1 and "identities/prompt/team.md: missing" in out, out
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(os.path.join(fabric, "identities", "prompt", "memory.md"), "# Memory\n\nGeneric text, no placeholder.\n")
        code, out = run_lint(fabric)
        assert code == 1 and "no {role} placeholder" in out, out
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(os.path.join(fabric, "identities", "prompt", "memory.md"), "{role} " + "padding words " * 2000)
        code, out = run_lint(fabric)
        assert code == 1 and "exceeds the" in out and "budget every session pays" in out, out


def case_knowledge_not_in_identities() -> None:
    """A distilled slice beside the charter is knowledge nothing indexes."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(ident(fabric, "solution.md"), SLICE.replace("class: domain", "class: solution"))
        code, out = run_lint(fabric)
        assert code == 1 and "belongs under memory/" in out, out


def case_taxonomy_roles_are_catalogued() -> None:
    """A project may bind only roles the catalogue defines, and only with
    repository-relative paths."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        tax = dict(TAXONOMY)
        tax["roles"] = [{"id": "web-dev", "paths": ["apps/"]}, {"id": "ghost", "paths": ["/home/someone/x/"]}]
        write(OP(fabric, "projects", PROJECT, "taxonomy.json"), json.dumps(tax))
        code, out = run_lint(fabric)
        assert code == 1, out
        assert "'ghost' is not in identities/roles/catalog.json" in out, out
        assert "machine-specific" in out, out


def write_profiles(fabric: str, doc: dict) -> None:
    write(OP(fabric, "routing", "profiles.json"), json.dumps(doc))


def case_model_profiles_layered_file_passes() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write_profiles(fabric, PROFILES)
        code, out = run_lint(fabric)
        assert code == 0, f"a well-formed layered profile tripped the linter:\n{out}"


def case_model_profiles_cheap_review_is_refused() -> None:
    """A row that moves the review class off the review-grade list is a
    finding; a row that moves a CODING class to a cheap model is not."""
    import copy
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        doc = copy.deepcopy(PROFILES)
        doc["agents"]["web-dev-01"]["capabilities"] = {"code-review": "z-ai/glm-5.3-flash"}
        write_profiles(fabric, doc)
        code, out = run_lint(fabric)
        assert code == 1, f"a non-review-grade review model passed:\n{out}"
        assert "agents.web-dev-01" in out and "review-grade" in out, f"the row went unnamed:\n{out}"
        doc = copy.deepcopy(PROFILES)
        doc["agents"]["web-dev-01"]["capabilities"] = {"code-high": "z-ai/glm-5.3-flash"}
        write_profiles(fabric, doc)
        code, out = run_lint(fabric)
        assert code == 0, f"a cheap coding class was review-gated:\n{out}"


def case_model_profiles_agents_are_logins() -> None:
    import copy
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        doc = copy.deepcopy(PROFILES)
        doc["agents"]["clone-74e1ddd4096a45ce"] = {"session": "z-ai/glm-5.3"}
        write_profiles(fabric, doc)
        code, out = run_lint(fabric)
        assert code == 1 and "is not a Linux login" in out, out


def case_model_profiles_unknown_role_is_refused() -> None:
    import copy
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        doc = copy.deepcopy(PROFILES)
        doc["roles"]["wed-dev"] = doc["roles"].pop("web-dev")
        write_profiles(fabric, doc)
        code, out = run_lint(fabric)
        assert code == 1, f"a typo'd role key passed:\n{out}"
        assert "roles.wed-dev" in out, f"the unknown role went unnamed:\n{out}"


def case_model_profiles_schema_is_enforced() -> None:
    import copy
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        doc = copy.deepcopy(PROFILES)
        doc["defaults"]["session"] = "Claude Sonnet"
        write_profiles(fabric, doc)
        code, out = run_lint(fabric)
        assert code == 1, f"a malformed model id passed the schema:\n{out}"
        assert "routing/profiles.json" in out, f"the file went unnamed:\n{out}"


def case_model_profiles_without_an_engine_column_are_not_judged_on_it() -> None:
    """The routing code may be newer than the routing data it reads (a tree
    from before the openai column, through --fabric or AGENT_FABRIC_ROOT):
    an engine provider the data has no column for is not a defect of every
    profile row. tests/run.sh's corpus lint found four such findings,
    2026-10-12."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        path = os.path.join(fabric, "routing", "capabilities.json")
        caps = json.load(open(path, encoding="utf-8"))
        caps["providers"].pop("openai")
        json.dump(caps, open(path, "w", encoding="utf-8"))
        write_profiles(fabric, PROFILES)
        code, out = run_lint(fabric)
        assert code == 0 and "unknown provider" not in out and "on openai" not in out, out


def case_model_profiles_take_an_openai_layer_for_the_review_only() -> None:
    """A committed layer may route the Codex engine (providers.openai): its
    code-review model and level, review-graded; never a session or a coding
    class."""
    import copy
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        doc = copy.deepcopy(PROFILES)
        doc["agents"]["web-dev-01"]["providers"] = {
            "openai": {"capabilities": {"code-review": "gpt-6.1-sol"}, "effort": {"code-review": "xhigh"}}}
        write_profiles(fabric, doc)
        code, out = run_lint(fabric)
        assert code == 0, f"an admitted openai layer tripped the linter:\n{out}"
        for layer, why in (({"session": "gpt-6.1-sol"}, "routing/profiles.json"),
                           ({"capabilities": {"code-high": "gpt-6.1-sol"}}, "routing/profiles.json"),
                           ({"capabilities": {"code-review": "claude-opus-5-5"}}, "routing/profiles.json"),
                           ({"capabilities": {"code-review": "gpt-unadmitted"}}, "review-grade"),
                           ({"effort": {"code-review": "max"}}, "routing/profiles.json")):
            doc["agents"]["web-dev-01"]["providers"] = {"openai": layer}
            write_profiles(fabric, doc)
            code, out = run_lint(fabric)
            assert code == 1 and why in out, f"{layer} passed:\n{out}"


def _write_license_layout(fabric: str, registry: dict, reuse_toml: str, licenses: tuple = ("Apache-2.0",),
                          clients: bool = True) -> None:
    """`clients=False` writes the registry as given, for a case that judges
    the clients themselves."""
    os.makedirs(OP(fabric, "projects"), exist_ok=True)
    if clients:
        write_clients(OP(fabric, "projects"))
        registry = with_client(registry)
    with open(OP(fabric, "projects", "registry.json"), "w", encoding="utf-8") as fh:
        json.dump(registry, fh)
    with open(os.path.join(fabric, "REUSE.toml"), "w", encoding="utf-8") as fh:
        fh.write(reuse_toml)
    shutil.rmtree(os.path.join(fabric, "LICENSES"), ignore_errors=True)
    os.makedirs(os.path.join(fabric, "LICENSES"))
    for lic in licenses:
        with open(os.path.join(fabric, "LICENSES", lic + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(lic + "\n")


REUSE_OK = """version = 1
[[annotations]]
path = ["**"]
precedence = "aggregate"
SPDX-FileCopyrightText = "t"
SPDX-License-Identifier = "Apache-2.0"
"""


def case_the_repository_is_one_license() -> None:
    """Apache-2.0 throughout: REUSE.toml may assign nothing else, every
    identifier it uses has its text, every project names ITS OWN license
    as information, and no project knowledge lives here."""
    registry = {"projects": {
        "agent-fabric": {"license": "Apache-2.0"},
        PROJECT: {"license": "LicenseRef-demo-Proprietary"},
    }}
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        _write_license_layout(fabric, registry, REUSE_OK)
        code, out = run_lint(fabric)
        assert code == 0, f"a single-license layout was refused:\n{out}"
        # a second license assigned in REUSE.toml
        _write_license_layout(fabric, registry, REUSE_OK + '[[annotations]]\npath = ["projects/demo/**"]\nprecedence = "override"\nSPDX-FileCopyrightText = "t"\nSPDX-License-Identifier = "LicenseRef-demo-Proprietary"\n', licenses=("Apache-2.0", "LicenseRef-demo-Proprietary"))
        code, out = run_lint(fabric)
        assert code == 1 and "Apache-2.0 throughout" in out, f"a second license passed:\n{out}"
        # a port keeps its upstream's notice beside ours, naming the upstream (ADR-066 §5 rule 10)
        port = ('[[annotations]]\npath = ["tools/fabric/ported.py"]\nprecedence = "override"\n'
                'SPDX-FileCopyrightText = ["2026 Upstream", "2026 t"]\nSPDX-License-Identifier = "Apache-2.0 AND MIT"\n')
        upstream = 'SPDX-FileContributor = "https://example.com/upstream/tree/abc"\n'
        _write_license_layout(fabric, registry, REUSE_OK + port + upstream, licenses=("Apache-2.0", "MIT"))
        code, out = run_lint(fabric)
        assert code == 0, f"a port with its upstream notice was refused:\n{out}"
        _write_license_layout(fabric, registry, REUSE_OK + port, licenses=("Apache-2.0", "MIT"))
        code, out = run_lint(fabric)
        assert code == 1 and "Apache-2.0 throughout" in out, f"a port naming no upstream passed:\n{out}"
        _write_license_layout(fabric, registry, REUSE_OK + port.replace("Apache-2.0 AND MIT", "MIT") + upstream,
                              licenses=("Apache-2.0", "MIT"))
        code, out = run_lint(fabric)
        assert code == 1 and "Apache-2.0 throughout" in out, f"a file under MIT alone passed:\n{out}"
        _write_license_layout(fabric, registry, REUSE_OK + port + upstream)
        code, out = run_lint(fabric)
        assert code == 1 and "no LICENSES/MIT.txt" in out, f"a port's license with no text passed:\n{out}"
        # the one license has no text
        _write_license_layout(fabric, registry, REUSE_OK, licenses=())
        code, out = run_lint(fabric)
        assert code == 1 and "no LICENSES/Apache-2.0.txt" in out, f"missing license text passed:\n{out}"
        # a project naming no license at all
        _write_license_layout(fabric, {"projects": {"agent-fabric": {"license": "Apache-2.0"}, PROJECT: {}}}, REUSE_OK)
        code, out = run_lint(fabric)
        assert code == 1 and "project 'demo' names no license" in out, f"licenseless project passed:\n{out}"
        # project knowledge in the fabric
        _write_license_layout(fabric, registry, REUSE_OK)
        os.makedirs(OP(fabric, "memory", "projects", PROJECT), exist_ok=True)
        code, out = run_lint(fabric)
        assert code == 1 and "lives in the project's repository" in out, f"project knowledge here passed:\n{out}"


def case_every_client_with_a_project_names_a_settings_repository() -> None:
    """A client some project names, with no settings_repo, would have its
    projects armed under no policy; a malformed one is refused too, and a
    client without projects needs none."""
    registry = {"projects": {"agent-fabric": {"license": "Apache-2.0", "client": "self"},
                             PROJECT: {"license": "Apache-2.0", "client": "acme"}}}
    def clients(**acme) -> str:
        return json.dumps({"version": 1, "clients": {
            "self": {"settings_repo": "o/agent-fabric-settings"}, "acme": acme, "idle": {}}})
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        _write_license_layout(fabric, registry, REUSE_OK, clients=False)
        path = OP(fabric, "projects", "clients.json")
        write(path, clients(settings_repo="acme/agent-fabric-settings"))
        code, out = run_lint(fabric)
        assert code == 0, f"a client with a settings_repo, and one without projects and none, was refused:\n{out}"
        write(path, clients())
        code, out = run_lint(fabric)
        assert code == 1 and "client 'acme' has projects and no settings_repo" in out, out
        assert "client 'idle'" not in out and "client 'self'" not in out, out
        for bad in ("not-a-repo", "o/..", "../r", "a/b/c"):
            write(path, clients(settings_repo=bad))
            code, out = run_lint(fabric)
            assert code == 1 and "client 'acme' has projects and no settings_repo" in out, (bad, out)


def case_every_project_names_a_defined_client() -> None:
    """ADR-045 §5 rule 5: a working copy resolves remote -> project ->
    client, so a project's client must be one projects/clients.json
    defines. A tree is judged whenever its registry has projects."""
    registry = {"projects": {"agent-fabric": {"license": "Apache-2.0", "client": "self"},
                             PROJECT: {"license": "Apache-2.0", "client": "acme"}}}
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        _write_license_layout(fabric, registry, REUSE_OK, clients=False)
        write(OP(fabric, "projects", "clients.json"),
              json.dumps({"version": 1, "clients": {"self": {"settings_repo": "o/s"}, "acme": {"settings_repo": "o/s"}}}))
        code, out = run_lint(fabric)
        assert code == 0, f"defined clients were refused:\n{out}"
        write(OP(fabric, "projects", "clients.json"), json.dumps({"version": 1, "clients": {"self": {"settings_repo": "o/s"}}}))
        code, out = run_lint(fabric)
        assert code == 1 and "names client 'acme', which projects/clients.json does not define" in out, out
        os.remove(OP(fabric, "projects", "clients.json"))
        code, out = run_lint(fabric)
        assert code == 1 and "names client 'self'" in out, f"a deleted clients.json passed:\n{out}"
        _write_license_layout(fabric, {"projects": {"agent-fabric": {"license": "Apache-2.0", "client": "self"},
                                                    PROJECT: {"license": "Apache-2.0"}}}, REUSE_OK, clients=False)
        code, out = run_lint(fabric)
        assert code == 1 and "project 'demo' names no client" in out, f"a project with no client passed:\n{out}"


def case_a_registry_with_projects_and_no_clients_is_a_finding() -> None:
    """Deleting clients.json and every client field must not pass lint
    (ADR-045 §5 rule 5)."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        _write_license_layout(fabric, {"projects": {"agent-fabric": {"license": "Apache-2.0"},
                                                    PROJECT: {"license": "Apache-2.0"}}}, REUSE_OK, clients=False)
        assert not os.path.exists(OP(fabric, "projects", "clients.json"))
        code, out = run_lint(fabric)
        assert code == 1 and "project 'demo' names no client" in out, f"a clientless registry passed:\n{out}"


def case_the_class_list_a_reader_sees_is_the_real_one() -> None:
    """README.md and CLAUDE.md spell out the capability classes; each list
    must be exactly what routing/capabilities.json defines. The README
    said `review` for a class named code-review for days (2026-09-16)."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        classes = sorted(json.load(open(os.path.join(fabric, "routing", "capabilities.json")))["classes"])
        row = "| **CAPABILITY** | x | `routing/capabilities.json` classes: " + ", ".join(f"`{c}`" for c in classes) + " |\n"
        write(os.path.join(fabric, "README.md"), "# r\n\n" + row)
        code, out = run_lint(fabric)
        assert code == 0, f"the real list was refused:\n{out}"
        write(os.path.join(fabric, "README.md"), "# r\n\n" + row.replace("`code-review`", "`review`"))
        code, out = run_lint(fabric)
        assert code == 1 and "README.md: names capability class 'review'" in out \
            and "does not name capability class 'code-review'" in out, f"a wrong class name passed:\n{out}"
        write(os.path.join(fabric, "README.md"), "# r\n\nno classes here\n")
        code, out = run_lint(fabric)
        assert code == 1 and "class list was not found" in out, f"a README without the list passed:\n{out}"
        # CLAUDE.md's sentence is checked the same way
        write(os.path.join(fabric, "README.md"), "# r\n\n" + row)
        write(os.path.join(fabric, "CLAUDE.md"), "- **Subagents** name a capability class in `subagent_type` — the five\n  are `code-low`, `code-medium` — and the alias.\n")
        code, out = run_lint(fabric)
        assert code == 1 and "CLAUDE.md: does not name capability class 'code-high'" in out, f"CLAUDE.md drift passed:\n{out}"


def case_a_bound_and_held_role_is_not_a_candidate() -> None:
    """candidate: true is refused once a project taxonomy binds the role and
    a login named for it is placed on a host — the proof is structural
    (2026-09-18). Without a placed login, or with the flag gone, clean.
    Kills: dropping the rule, or matching a login that is not the role's."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        cat_path = OP(fabric, "identities", "roles", "catalog.json")
        cat = json.load(open(cat_path, encoding="utf-8"))
        for r in cat["roles"]:
            if r["id"] == "web-dev":
                r["candidate"] = True
        write(cat_path, json.dumps(cat))
        reg = OP(fabric, "runtime", "hosts", "registry.json")
        host = {"version": 1, "hosts": {"h1": {"platform": "debian", "ssh": None, "operator": "operator-h1", "fabric": "x"}}}
        write(reg, json.dumps({**host, "placement": {"db-admin": "h1", "web-developer-x": "h1"}}))
        code, out = run_lint(fabric)
        assert code == 0, f"a candidate with no login of its own was refused (web-developer-x is not web-dev's):\n{out}"
        write(reg, json.dumps({**host, "placement": {"web-dev-01": "h1"}}))
        code, out = run_lint(fabric)
        assert code == 1 and "role 'web-dev' is a candidate" in out and "web-dev-01 holds it" in out, f"a bound and held candidate passed:\n{out}"
        for r in cat["roles"]:
            r.pop("candidate", None)
        write(cat_path, json.dumps(cat))
        code, out = run_lint(fabric)
        assert code == 0, f"the flag dropped, still a finding:\n{out}"


def case_a_skill_carries_rules_not_occasions() -> None:
    """ADR-016: a skill's description says when to load it; its body names
    no date, no pull-request number and no numbered login."""
    import sys as _s
    _s.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
    import lint as L
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        write(OP(root, "runtime", "hosts", "registry.json"),
              json.dumps({"version": 1, "hosts": {}, "placement": {"web-dev-01": "h", "user": "h"}}))
        good = os.path.join(root, "policies", "good", "SKILL.md")
        write(good, '---\nname: good\ndescription: "Load it when a thing happens."\n---\n# Good\nThe user runs it.\n')
        assert L.skill_findings(root) == [], L.skill_findings(root)
        bad = os.path.join(root, "policies", "bad", "SKILL.md")
        write(bad, '---\nname: bad\ndescription: "A thing."\n---\n# Bad\nSince 2026-09-28 (#57), web-dev-01 does it.\n')
        got = L.skill_findings(root)
        assert any("names no occasion" in f for f in got), got
        assert any("a date" in f for f in got) and any("pull-request number" in f for f in got), got
        assert any("'web-dev-01'" in f for f in got) and not any("'user'" in f for f in got), got
        os.remove(bad)
        # The description is scanned too, and a number glued to a word counts.
        write(bad, '---\nname: bad\ndescription: "Load it when X; since 2026-09-28, web-dev-01 found it (PR#57)."\n---\n# Bad\nBody.\n')
        got = L.skill_findings(root)
        assert any("a date" in f for f in got) and any("'web-dev-01'" in f for f in got), got
        assert any("pull-request number" in f and "PR#57" in f for f in got), got
        os.remove(bad)
        write(bad, '---\nname: bad\ndescription: "Load it when X."\n---\n# Bad\nSee gzapp#12.\n')
        assert any("gzapp#12" in f for f in L.skill_findings(root)), L.skill_findings(root)
        os.remove(bad)
        loc = OP(root, "identities", "roles", "r", "locale", "ru", "skills", "x", "SKILL.md")
        write(loc, '---\nname: x\ndescription: "x"\n---\n2026-01-01\n')
        assert not any("locale" in f for f in L.skill_findings(root)), "a locale's copy is its holder's"


def case_the_host_registry_is_one_host_per_id_and_placements_are_known() -> None:
    def registry(hosts, placement):
        return json.dumps({"version": 1, "hosts": hosts, "placement": placement})
    H = {"platform": "debian", "ssh": "op@h2.example", "operator": "op", "fabric": "~/projects/agent-fabric"}
    L = {"platform": "fedora-qubes", "ssh": None, "operator": "user", "fabric": "~/projects/agent-fabric"}
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        shutil.copytree(os.path.join(ROOT, "runtime", "hosts", "schema"), os.path.join(fabric, "runtime", "hosts", "schema"))
        reg = OP(fabric, "runtime", "hosts", "registry.json")
        write(reg, registry({"local": L, "h2": H}, {"a": "local", "b": "h2"}))
        code, out = run_lint(fabric)
        assert code == 0, f"a sound registry was refused:\n{out}"
        write(reg, registry({"local": L, "h2": H, "h3": H}, {"a": "local"}))
        code, out = run_lint(fabric)
        assert code == 1 and "share the ssh destination" in out, f"two hosts on one destination passed:\n{out}"
        write(reg, registry({"h2": H}, {"a": "h2"}))
        code, out = run_lint(fabric)
        assert code == 1 and "exactly one host has ssh null" in out, f"no local host passed:\n{out}"
        write(reg, registry({"local": L}, {"a": "elsewhere"}))
        code, out = run_lint(fabric)
        assert code == 1 and "names host 'elsewhere', which is not registered" in out, f"an unknown placement passed:\n{out}"
        # ADR-044: a placed login's kind is agent or human.
        write(reg, json.dumps({"version": 1, "hosts": {"local": L}, "placement": {"a": "local", "deck": "local"},
                               "kinds": {"deck": "human"}}))
        code, out = run_lint(fabric)
        assert code == 0, f"a human kind was refused:\n{out}"
        write(reg, json.dumps({"version": 1, "hosts": {"local": L}, "placement": {"a": "local"}, "kinds": {"a": "robot"}}))
        code, out = run_lint(fabric)
        assert code == 1 and "'robot'" in out, f"a kind that is neither agent nor human passed:\n{out}"
        write(reg, json.dumps({"version": 1, "hosts": {"local": L}, "placement": {"a": "local"}, "kinds": {"ghost": "human"}}))
        code, out = run_lint(fabric)
        assert code == 1 and "'ghost', which is not placed" in out, f"a kind for an unplaced login passed:\n{out}"
        write(reg, registry({"Bad_Host": L}, {}))
        code, out = run_lint(fabric)
        assert code == 1 and "Bad_Host" in out, f"an id that is not a short hostname passed:\n{out}"
        write(reg, registry({"local": {**L, "role": "fabric-coordinator"}}, {}))
        code, out = run_lint(fabric)
        assert code == 1 and "role" in out, f"a role in a host entry passed (placement is never identity):\n{out}"


def case_the_agentd_unit_has_one_exec_start_that_runs_the_control_agent() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        unit = os.path.join(fabric, "runtime", "control", "agent-fabric-agentd.service")
        os.remove(unit)
        code, out = run_lint(fabric)
        assert code == 1 and "agent-fabric-agentd.service: is missing" in out, f"no unit file at all passed:\n{out}"
        with open(os.path.join(ROOT, "runtime", "control", "agent-fabric-agentd.service"), encoding="utf-8") as fh:
            real = fh.read()
        write(unit, real)
        code, out = run_lint(fabric)
        assert code == 0, f"the shipped unit was refused:\n{out}"
        start = next(ln for ln in real.splitlines() if ln.startswith("ExecStart="))
        for text, want in ((real.replace(start + "\n", ""), "has 0 ExecStart lines, not one"),
                           (real + start + "\n", "has 2 ExecStart lines, not one"),
                           (real.replace(start, "ExecStart=/usr/bin/env node %h/projects/agent-fabric/runtime/control/agentd.mjs"),
                            "ExecStart does not run tools/fabric/control/agentd.py"),
                           (real.replace("tools/fabric/control/agentd.py", "tools/fabric/control/ctl.py"),
                            "ExecStart does not run tools/fabric/control/agentd.py")):
            write(unit, text)
            code, out = run_lint(fabric)
            assert code == 1 and want in out, f"{want!r} not said:\n{out}"


def case_a_moved_path_link_points_at_the_operators_copy_and_nowhere_else() -> None:
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        link = os.path.join(fabric, "identities", "roles")
        os.symlink("../operator/identities/roles", link)
        g = lambda *a: subprocess.run(["git", "-C", fabric, *a], check=True, capture_output=True, env=git_env())  # noqa: E731
        g("init", "-q")
        g("add", "-A")
        code, out = run_lint(fabric)
        assert "a symlink to" not in out, f"a correct shim was refused:\n{out}"
        os.remove(link)
        os.symlink("../evil", link)
        g("add", "-A")
        code, out = run_lint(fabric)
        assert code == 1 and "identities/roles: a symlink to '../evil'" in out, f"a retargeted shim passed:\n{out}"
        # #692 F19: a link the move left that the move list names otherwise (identities/agents: the list
        # names only its README), held by its twin. docs/legal was this case until it joined the list (j1068).
        os.remove(link)
        os.symlink("../operator/identities/roles", link)
        write(os.path.join(fabric, "operator", "identities", "agents", "README.md"), "# agents\n")
        agents = os.path.join(fabric, "identities", "agents")
        os.symlink("../operator/identities/agents", agents)
        g("add", "-A")
        code, out = run_lint(fabric)
        assert "a symlink to" not in out, f"a correct off-list shim was refused:\n{out}"
        os.remove(agents)
        os.symlink("../evil", agents)
        g("add", "-A")
        code, out = run_lint(fabric)
        assert code == 1 and "identities/agents: a symlink to '../evil'" in out, f"a retargeted off-list shim passed:\n{out}"


def case_a_managed_projects_name_stays_out_of_generic_files() -> None:
    """A project id from the registry in a role skill, the provisioning,
    a tool or the GZCoord runtime is a finding; the fabric's own remote,
    tests, READMEs and history are not."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        _write_license_layout(fabric, {"projects": {
            "agent-fabric": {"license": "Apache-2.0", "remotes": ["git@github.com:gzapi-org/agent-fabric.git"]},
            "acme.shop": {"license": "Apache-2.0", "remotes": ["git@github.com:acme/acme.shop.git"]}}}, REUSE_OK)
        code, out = run_lint(fabric)
        assert code == 0, f"the base was refused:\n{out}"
        write(ident(fabric, "skills", "probe", "SKILL.md"), SKILL + "\nRead ACME_SHOP_PORT_OFFSET first.\n")
        code, out = run_lint(fabric)
        assert code == 1 and "identities/roles/web-dev/skills/probe/SKILL.md" in out and "'ACME_SHOP_'" in out, f"a project's variable in a skill passed:\n{out}"
        write(ident(fabric, "skills", "probe", "SKILL.md"), SKILL + "\nThe acme.shop checkout is under ~/projects.\n")
        code, out = run_lint(fabric)
        assert code == 1 and "'acme.shop'" in out, f"a project's id in a skill passed:\n{out}"
        write(ident(fabric, "skills", "probe", "SKILL.md"), SKILL + "\nClone gzapi-org/agent-fabric first; see the README.\n")
        code, out = run_lint(fabric)
        assert code == 0, f"the fabric's own remote was taken for a project:\n{out}"
        os.makedirs(os.path.join(fabric, "runtime", "provisioning"), exist_ok=True)
        write(os.path.join(fabric, "runtime", "provisioning", "test_x.sh"), "# acme.shop in a test is fine\n")
        write(os.path.join(fabric, "runtime", "provisioning", "README.md"), "# acme.shop in a README is fine\n")
        code, out = run_lint(fabric)
        assert code == 0, f"a test or README was linted as generic code:\n{out}"
        write(os.path.join(fabric, "runtime", "provisioning", "x.sh"), "echo acme.shop\n")
        code, out = run_lint(fabric)
        assert code == 1 and "runtime/provisioning/x.sh:1" in out, f"provisioning naming a project passed:\n{out}"
        os.remove(os.path.join(fabric, "runtime", "provisioning", "x.sh"))
        # A shared skill under policies/ is generic (ADR-016 rule 1); the rest
        # of policies/ describes the fabric's history with its projects.
        write(os.path.join(fabric, "policies", "AUTHORITY.md"), "acme.shop's CI runs its own copy.\n")
        code, out = run_lint(fabric)
        assert code == 0, f"policies/ prose was linted as generic:\n{out}"
        write(os.path.join(fabric, "policies", "shared-thing", "SKILL.md"), SKILL + "\nThe acme.shop checkout first.\n")
        code, out = run_lint(fabric)
        assert code == 1 and "policies/shared-thing/SKILL.md" in out and "'acme.shop'" in out, \
            f"a project's id in a policy skill passed:\n{out}"


def case_review_lenses_are_named_described_and_bounded() -> None:
    """The lens directory is the vocabulary: each file names itself, has a
    one-line description, a body under the cap; general.md must exist."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        lenses = os.path.join(fabric, "runtime", "claude-code", "review", "lenses")
        write(os.path.join(lenses, "general.md"), "---\nname: general\ndescription: The ordinary review.\n---\nLook at everything.\n")
        write(os.path.join(lenses, "security.md"), "---\nname: security\ndescription: Trust boundaries.\n---\nWhere does input enter?\n")
        code, out = run_lint(fabric)
        assert code == 0, f"sound lenses were refused:\n{out}"
        write(os.path.join(lenses, "security.md"), "---\nname: secure\ndescription: Trust boundaries.\n---\nWhere does input enter?\n")
        code, out = run_lint(fabric)
        assert code == 1 and "security.md: name 'secure' must equal the filename" in out, f"a misnamed lens passed:\n{out}"
        write(os.path.join(lenses, "security.md"), "---\nname: security\ndescription: Trust boundaries.\n---\n" + ("x" * 1600) + "\n")
        code, out = run_lint(fabric)
        assert code == 1 and "the cap is 1500" in out, f"an oversized lens passed:\n{out}"
        write(os.path.join(lenses, "security.md"), "Where does input enter?\n")
        code, out = run_lint(fabric)
        assert code == 1 and "no frontmatter" in out, f"a lens without frontmatter passed:\n{out}"
        os.remove(os.path.join(lenses, "security.md")); os.remove(os.path.join(lenses, "general.md"))
        write(os.path.join(lenses, "cleanup.md"), "---\nname: cleanup\ndescription: Dead code.\n---\nWhat is unreachable now?\n")
        code, out = run_lint(fabric)
        assert code == 1 and "no general.md" in out, f"a lens directory without general passed:\n{out}"


def case_a_committed_agent_source_may_not_pin_effort() -> None:
    """The one-writer invariant: a class's level is routing/effort.json's
    and is written into the INSTALLED copy by install-agent-files.sh. A
    hand-written one in the source is the second place it is decided, and
    the one nobody updates. Kills: dropping agent_source_findings."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        agent = os.path.join(fabric, "runtime", "claude-code", "agents", "code-high.md")
        write(agent, "---\nname: code-high\ndescription: x\nmodel: opus\n---\n\nDo the work.\n")
        code, out = run_lint(fabric)
        assert code == 0, f"an agent source without a level tripped the linter:\n{out}"

        write(agent, "---\nname: code-high\ndescription: x\nmodel: opus\neffort: max\n---\n\nDo the work.\n")
        code, out = run_lint(fabric)
        assert code != 0 and "effort:" in out and "code-high.md" in out, \
            f"a hand-written effort: in a committed agent source was not refused:\n{out}"

        # The locale worker is installed the same way, so it is the same rule.
        write(agent, "---\nname: code-high\ndescription: x\nmodel: opus\n---\n\nDo the work.\n")
        worker = OP(fabric, "identities", "roles", "language-culture", "locale", "ge", "worker.md")
        write(worker, "---\nname: locale-worker\ndescription: (agent-fabric) x\nmodel: opus\neffort: low\n---\n\nx\n")
        code, out = run_lint(fabric)
        assert code != 0 and "worker.md" in out, \
            f"the locale worker is outside the one-writer rule:\n{out}"


def case_decision_records_are_lint_findings() -> None:
    """docs/adr/ in a fabric is checked by tools/fabric/adr.py and each of its
    findings is a lint finding (agent-fabric ADR-001); a fabric with no
    records is not asked for any."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        code, out = run_lint(fabric)
        assert code == 0 and "adr:" not in out, out
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "adr-mini", "docs", "adr"), OP(fabric, "docs", "adr"))
        idx = OP(fabric, "docs", "adr", "index.json")
        with open(idx, "a", encoding="utf-8") as fh:
            fh.write(" ")
        code, out = run_lint(fabric)
        assert code == 1 and "adr: docs/adr/index.json: stale" in out, out


def case_a_committed_agent_key_needs_its_lineage() -> None:
    """ADR-038 §5 rule 2, ADR-039: lineage.json naming an agent whose key
    is not committed, an entry keyed by anything but an agent id, or a
    committed key with no lineage entry, is a finding; no identities/keys/
    at all is clean."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    AID = "019bbe31-2fff-7a2f-9849-96bdf286e011"   # a UUIDv7 born 2026-01-14T20:27:33.247Z
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        assert lint.key_lineage_findings() == [], "no keys committed yet is clean"
        keys = OP(root, "identities", "keys")
        os.makedirs(keys)
        with open(os.path.join(keys, "lineage.json"), "w", encoding="utf-8") as fh:
            json.dump({AID: {"login": "someone", "born": "2026-01-14T20:27:33.247Z", "fingerprint": "0" * 40, "parent": None},
                       "someone-else": {"fingerprint": "1" * 40, "parent": None}}, fh)
        with open(os.path.join(keys, "stray.asc"), "w", encoding="utf-8") as fh:
            fh.write("")
        got = lint.key_lineage_findings()
        assert any(f"{AID} has no committed key" in f for f in got), got
        assert any("someone-else is not an agent id" in f for f in got), got
        assert any("stray.asc: no lineage.json entry" in f for f in got), got


def case_a_cited_fabric_document_must_resolve() -> None:
    """A fabric document path or 'agent-fabric ADR-NNN' cited in a tracked
    file that resolves nowhere is a finding — from the root or the citing
    file's directory; evidence, history, memory and tests are exempt; a
    deeper docs/ path is a project's example and not a fabric document."""
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(os.path.join(fabric, "docs", "here.md"), "# here\n")
        write(os.path.join(fabric, "communication", "gzcoord", "docs", "RELAY.md"), "# relay\n")
        write(os.path.join(fabric, "tools", "fabric", "cites.py"),
              "# see docs/here.md and docs/gone.md and agent-fabric ADR-042\n"
              "# a project's docs/scratchpad/decision.md is an example\n")
        write(os.path.join(fabric, "communication", "gzcoord", "README.md"), "see docs/RELAY.md beside me\n")
        write(OP(fabric, "docs", "live-checks", "2026-09-17-x.md"), "cites docs/also-gone.md\n")
        subprocess.run(["git", "-C", fabric, "init", "-q"], check=True, env=git_env())
        subprocess.run(["git", "-C", fabric, "add", "-A"], check=True, env=git_env())
        code, out = run_lint(fabric)
        assert "tools/fabric/cites.py: cites docs/gone.md, which does not exist" in out, out
        assert "tools/fabric/cites.py: cites agent-fabric ADR-042, which does not exist" in out, out
        assert "docs/here.md, which" not in out and "scratchpad" not in out, "a resolving path or a project's example was flagged"
        assert "RELAY.md" not in out, "a path relative to the citing file's own directory resolves"
        assert "also-gone" not in out, "a live check is evidence and exempt"
        assert code == 1, "a dangling citation is a finding"


def case_a_cited_operator_record_resolves_in_the_operator_tree() -> None:
    """An engine file citing docs/live-checks/<x>.md or docs/adr/<x>.md cites an operator record: after move-plan
    step D the engine has neither directory, nor a shim to them, and the record is found in the operator's tree
    (roots.live_checks_dir, roots.adr_dir), never as "<engine>/docs/...". A citation in neither tree is still a
    finding, and an engine record still resolves in the engine."""
    import importlib.util
    from instance_fixtures import split_fabric
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test_doc_paths", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as tmp:
        engine, _, clone = split_fabric(tmp, {"docs/live-checks/2026-12-01-x.md": "# evidence\n",
                                              "docs/adr/ADR-900-org.md": "# an organisational record\n"},
                                        {"docs/adr/ADR-901-engine.md": "# an engine record\n",
                                         "tools/fabric/cites.py": "# docs/live-checks/2026-12-01-x.md, "
                                         "docs/adr/ADR-900-org.md, docs/adr/ADR-901-engine.md, "
                                         "docs/live-checks/2026-12-02-gone.md, docs/adr/ADR-902-gone.md\n"})
        saved = os.environ.get("AGENT_FABRIC_OPERATOR")
        os.environ["AGENT_FABRIC_OPERATOR"] = clone   # operator_root() after step D: the operator's own tree
        try:
            got = lint.doc_path_findings(engine)
        finally:
            if saved is None:
                os.environ.pop("AGENT_FABRIC_OPERATOR", None)
            else:
                os.environ["AGENT_FABRIC_OPERATOR"] = saved
        cited = "tools/fabric/cites.py: cites "
        assert cited + "docs/live-checks/2026-12-01-x.md, which does not exist" not in got, got
        assert cited + "docs/adr/ADR-900-org.md, which does not exist" not in got, got
        assert cited + "docs/adr/ADR-901-engine.md, which does not exist" not in got, got
        assert cited + "docs/live-checks/2026-12-02-gone.md, which does not exist" in got, got
        assert cited + "docs/adr/ADR-902-gone.md, which does not exist" in got, got


def case_a_cited_operator_record_is_a_finding_while_the_engine_keeps_operator() -> None:
    """#870 F5: with operator/ tracked in the engine (steps B to D) its docs/adr/ is its own and has no shim, so a
    citation found only under operator/docs/ stays a finding, as before the operator-tree lookup."""
    import importlib.util
    from instance_fixtures import nested_fabric
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test_doc_paths_nested", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as tmp:
        nested = nested_fabric(tmp, {"docs/live-checks/2026-12-01-x.md": "# evidence\n",
                                     "docs/adr/ADR-900-org.md": "# an organisational record\n"},
                               {"docs/adr/ADR-901-engine.md": "# an engine record\n",
                                "tools/fabric/cites.py": "# docs/live-checks/2026-12-01-x.md, "
                                "docs/adr/ADR-900-org.md, docs/adr/ADR-901-engine.md\n"})
        saved = {k: os.environ.pop(k, None) for k in ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_ROOT")}
        try:
            got = lint.doc_path_findings(nested)
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v
        cited = "tools/fabric/cites.py: cites "
        assert cited + "docs/live-checks/2026-12-01-x.md, which does not exist" in got, got
        assert cited + "docs/adr/ADR-900-org.md, which does not exist" in got, got
        assert cited + "docs/adr/ADR-901-engine.md, which does not exist" not in got, got


def case_arm_direct_block() -> None:
    """arm.json's optional `direct` block: roles in the catalogue, a
    compilable pr_paths, and cases it matches; no block, no finding."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_direct_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        rel = os.path.join("projects", "demo", "integration", "gh", "arm.json")

        def arm(direct=None):
            doc = {"boundary": {"paths": "^src/", "cases": ["src/a"]}}
            if direct is not None:
                doc["direct"] = direct
            write(OP(root, rel), json.dumps(doc))
            g("add", "-A")
        good = {"roles": ["devex-tooling"], "pr_paths": "^\\.github/|key", "cases": [".github/ci.yml", "lib/key.rs"]}
        write(OP(root, "identities", "roles", "catalog.json"),
              json.dumps({"roles": [{"id": "architect-cto"}, {"id": "devex-tooling"}]}))
        g("init", "-q", "-b", "main")
        arm()
        assert lint.arm_direct_findings(root) == [], "no direct key: not judged"
        arm(good)
        assert lint.arm_direct_findings(root) == [], lint.arm_direct_findings(root)
        for bad, word in (({**good, "roles": []}, "non-empty list"),
                          ({**good, "roles": "devex-tooling"}, "non-empty list"),
                          ({**good, "roles": ["nobody"]}, "'nobody' is not a role"),
                          ({k: v for k, v in good.items() if k != "pr_paths"}, "direct.pr_paths"),
                          ({**good, "pr_paths": "("}, "direct.pr_paths"),
                          ({**good, "cases": []}, "direct.cases"),
                          ({k: v for k, v in good.items() if k != "cases"}, "direct.cases"),
                          ({**good, "cases": [".github/ci.yml", "content/a.md"]}, "'content/a.md' is not a PR path")):
            arm(bad)
            assert any(word in f for f in lint.arm_direct_findings(root)), (bad, lint.arm_direct_findings(root))
        # not_cases is the other floor: paths that must go direct.
        arm({**good, "not_cases": ["design-tokens.json", "src/styles/app.css"]})
        assert lint.arm_direct_findings(root) == [], lint.arm_direct_findings(root)
        arm({**good, "not_cases": ["design-tokens.json", "lib/key.rs"]})
        assert any("not_case 'lib/key.rs' matches" in f for f in lint.arm_direct_findings(root)), lint.arm_direct_findings(root)
        arm({**good, "not_cases": "design-tokens.json"})
        assert any("direct.not_cases must be a list" in f for f in lint.arm_direct_findings(root))
        # record_paths drops the review gate for what it names, so its cases are held out of pr_paths and the boundary.
        rec = {**good, "record_paths": "^decisions/[^/]+\\.md$", "record_cases": ["decisions/0001-a.md"]}
        arm(rec)
        assert lint.arm_direct_findings(root) == [], lint.arm_direct_findings(root)
        for bad, word in (({**rec, "record_paths": "("}, "direct.record_paths must be"),
                          ({k: v for k, v in rec.items() if k != "record_paths"}, "direct.record_paths must be"),
                          ({k: v for k, v in rec.items() if k != "record_cases"}, "direct.record_cases must list"),
                          ({**rec, "record_cases": []}, "direct.record_cases must list"),
                          ({**rec, "record_cases": ["notes/a.md"]}, "'notes/a.md' is not a record"),
                          ({**rec, "record_paths": "\\.md$", "record_cases": ["key.md"]}, "'key.md' matches direct.pr_paths"),
                          ({**rec, "record_paths": ".", "record_cases": ["src/a.md"]}, "'src/a.md' is inside the security boundary"),
                          # arm matches the boundary case-insensitively, so lint must too (#488 round 1 F3)
                          ({**rec, "record_paths": ".", "record_cases": ["SRC/a.md"]}, "'SRC/a.md' is inside the security boundary")):
            arm(bad)
            assert any(word in f for f in lint.arm_direct_findings(root)), (bad, lint.arm_direct_findings(root))


def case_arm_boundary_history_reads_a_base_from_before_the_move() -> None:
    """#692 F13: a base from before ADR-045 step B keeps arm.json at projects/<id>/..., not under operator/.
    Read at the operator's path, the base had no file and every history rule passed in silence."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test_f13", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        rel = os.path.join("projects", "demo", "integration", "gh", "arm.json")
        doc = {"boundary": {"paths": "^src/|key", "exempt": "^docs/", "cases": ["src/a.rs", "lib/key.rs"]}}
        write(os.path.join(root, rel), json.dumps(doc))
        write(os.path.join(root, "identities", "roles", "catalog.json"),
              json.dumps({"roles": [{"id": "architect-cto"}, {"id": "devex-tooling"}]}))
        g("init", "-q", "-b", "main")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "pre-move base")
        g("branch", "base")
        os.makedirs(os.path.dirname(OP(root, rel)), exist_ok=True)
        os.makedirs(os.path.dirname(OP(root, "identities", "roles", "catalog.json")), exist_ok=True)
        g("mv", rel, os.path.relpath(OP(root, rel), root))
        g("mv", os.path.join("identities", "roles", "catalog.json"),
          os.path.relpath(OP(root, "identities", "roles", "catalog.json"), root))
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "the move")
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "a pure move changes no pattern: clean"
        doc["boundary"]["paths"] = "^src/|key|^vendor/"
        write(OP(root, rel), json.dumps(doc))
        got = lint.arm_boundary_findings(root, base_ref="base")
        assert any("changed with no new boundary.changes entry" in f for f in got), \
            ("a pattern changed across the move, unrecorded, against a pre-move base", got)


def case_arm_boundary_history_reads_the_stored_layout_with_an_operator_outside() -> None:
    """#692 F13: AGENT_FABRIC_OPERATOR names the tree lint reads, not where git stores it. An operator
    outside the checkout made the prefix read raise, and the history rules were skipped without a word."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test_f13_outside", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as tmp:
        root, outside = os.path.join(tmp, "checkout"), os.path.join(tmp, "elsewhere")
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        rel = os.path.join("projects", "demo", "integration", "gh", "arm.json")
        doc = {"boundary": {"paths": "^src/|key", "exempt": "^docs/", "cases": ["src/a.rs", "lib/key.rs"]}}
        catalog = json.dumps({"roles": [{"id": "architect-cto"}, {"id": "devex-tooling"}]})
        os.makedirs(root)
        write(OP(root, rel), json.dumps(doc))
        write(OP(root, "identities", "roles", "catalog.json"), catalog)
        g("init", "-q", "-b", "main")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        g("branch", "base")
        doc["boundary"]["paths"] = "^src/|key|^vendor/"
        write(os.path.join(outside, rel), json.dumps(doc))
        write(os.path.join(outside, "identities", "roles", "catalog.json"), catalog)
        saved = os.environ.get("AGENT_FABRIC_OPERATOR")
        os.environ["AGENT_FABRIC_OPERATOR"] = outside
        try:
            got = lint.arm_boundary_findings(root, base_ref="base")
        finally:
            if saved is None:
                os.environ.pop("AGENT_FABRIC_OPERATOR", None)
            else:
                os.environ["AGENT_FABRIC_OPERATOR"] = saved
        assert any("changed with no new boundary.changes entry" in f for f in got), \
            ("a pattern changed in an operator outside the checkout, unrecorded", got)


def case_arm_boundary_history_reads_the_operator_repository_after_step_d() -> None:
    """After move-plan step D the engine keeps no operator/: the arm.json history rules compare the operator
    tree lint reads against the operator repository's main (roots.operator_git), not the engine's base, where
    no file is found and every rule passed in silence. Fixtures only: the login's home is a temporary directory."""
    import importlib.util
    from instance_fixtures import git_commit, login_home_at, split_fabric
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test_step_d", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    rel = "projects/demo/integration/gh/arm.json"
    doc = {"boundary": {"paths": "^src/|key", "exempt": "^docs/", "cases": ["src/a.rs", "lib/key.rs"]}}
    files = {rel: json.dumps(doc),
             "identities/roles/catalog.json": json.dumps({"roles": [{"id": "architect-cto"}, {"id": "devex-tooling"}]}),
             "projects/registry.json": json.dumps(with_client({"version": 1, "projects": {"demo": {}}})),
             "projects/clients.json": json.dumps({"version": 1, "clients": {"fixture-client": {"settings_repo": "o/s"}}})}
    with tempfile.TemporaryDirectory() as tmp:
        engine, home, clone = split_fabric(tmp, files)
        saved = {k: os.environ.pop(k, None) for k in ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_OPERATOR_GIT",
                                                      "AGENT_FABRIC_OPERATOR_REF")}
        os.environ["AGENT_FABRIC_OPERATOR"] = clone   # the tree lint reads: the operator's working tree
        try:
            with login_home_at(lint.roots, home):
                assert lint.arm_boundary_findings(engine, base_ref="origin/main") == [], "the base as it stands: clean"
                git_commit(clone, {rel: json.dumps({**doc, "boundary": {**doc["boundary"], "paths": "^src/|key|^vendor/"}})},
                           main=False)
                got = lint.arm_boundary_findings(engine, base_ref="origin/main")
                assert any("changed with no new boundary.changes entry" in f for f in got), \
                    ("a pattern changed against the operator's main, unrecorded", got)
                git_commit(clone, {rel: None}, main=False)
                got = lint.arm_boundary_findings(engine, base_ref="origin/main")
                assert any("deleted while projects/registry.json still names 'demo'" in f for f in got), \
                    ("an arm.json deleted against the operator's main while its project is registered", got)
            # The operator's base unread is a finding, never a pass with a stderr line (#870 F2): the read tree is
            # no checkout of the repository named (no clone in this home), and then a clone whose ref has no
            # merge-base (AGENT_FABRIC_OPERATOR_REF naming a ref it lacks).
            with login_home_at(lint.roots, os.path.join(tmp, "nowhere")):
                got = lint.arm_boundary_findings(engine, base_ref="origin/main")
            assert any(f.startswith("arm.json history cannot be compared: ") and "nowhere" in f and
                       "no checkout of the operator repository" in f for f in got), got
            os.environ["AGENT_FABRIC_OPERATOR_REF"] = "refs/remotes/origin/gone"
            with login_home_at(lint.roots, home):
                got = lint.arm_boundary_findings(engine, base_ref="origin/main")
            assert any(f.startswith("arm.json history cannot be compared: no base of the operator repository ")
                       and "refs/remotes/origin/gone" in f for f in got), got
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def case_arm_boundary_cases_only_leave_retired() -> None:
    """A project's arm.json lists the paths that must stay boundary: each
    must match its own patterns, and one the branch forked with leaves only
    into boundary.retired with why and whose word (reviews of #89, #90)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        rel = os.path.join("projects", "demo", "integration", "gh", "arm.json")
        def arm(cases, retired=None, paths="^src/|key", exempt="^docs/", changes=None, waiver_role=None):
            b = {"paths": paths, "exempt": exempt, "cases": cases}
            if retired is not None:
                b["retired"] = retired
            if changes is not None:
                b["changes"] = changes
            doc = {"boundary": b}
            if waiver_role is not None:
                doc["waiver_role"] = waiver_role
            write(OP(root, rel), json.dumps(doc))
        write(OP(root, "identities", "roles", "catalog.json"),
              json.dumps({"roles": [{"id": "architect-cto"}, {"id": "devex-tooling"}]}))
        arm(["src/a.rs", "lib/key.rs"])
        g("init", "-q", "-b", "main")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        g("branch", "base")
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "cases that match: clean"
        arm(["src/a.rs"])
        got = lint.arm_boundary_findings(root, base_ref="base")
        assert any("'lib/key.rs' is dropped" in f for f in got), got
        arm(["src/a.rs"], retired={"lib/key.rs": "keys moved to crates/; architect-cto, seq 1"})
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "retired with why and word: clean"
        arm(["src/a.rs"], retired={"lib/key.rs": "removed"})
        assert any("is dropped" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "a reason citing no approval anyone could look up (#91's review)"
        arm(["src/a.rs"], retired={"lib/key.rs": "architect-cto, 01a105c9-b3e2-779e-99ed-9a8347021555"})
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "a message id is a locator"
        arm(["src/a.rs"], retired={"lib/key.rs": " "})
        assert any("is dropped" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "a blank reason is no reason"
        arm(["src/a.rs", "lib/key.rs"], paths="^src/")
        got = lint.arm_boundary_findings(root, base_ref="base")
        assert any("'lib/key.rs' is not boundary" in f for f in got), "a narrowed pattern its case catches"
        arm(["docs/src/x.md"], paths="src/")
        assert any("not boundary" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "an exempt path is no boundary case"
        write(OP(root, rel), json.dumps({"boundary": {"paths": "^src/"}}))
        assert any("boundary.cases must list" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "no cases at all"
        # The cases are a floor (review of #91): an alternative no case
        # depends on goes, every case still matches, and only the record of
        # the change stands between that and a silent narrowing.
        arm(["src/a.rs", "lib/key.rs"], paths="^src/|key|^vendor/")
        got = lint.arm_boundary_findings(root, base_ref="base")
        assert any("changed with no new boundary.changes entry" in f for f in got), \
            ("widening the patterns needs a record too", got)
        arm(["src/a.rs", "lib/key.rs"], exempt="^docs/|^vendor/")
        assert any("changed with no new boundary.changes entry" in f
                   for f in lint.arm_boundary_findings(root, base_ref="base")), "a widened exemption, unrecorded"
        arm(["src/a.rs", "lib/key.rs"], exempt="^docs/|^vendor/", changes={"vendor": " "})
        assert any("cites no approval" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "a blank reason records nothing"
        arm(["src/a.rs", "lib/key.rs"], exempt="^docs/|^vendor/",
            changes={"vendor exempt": "vendored docs only; architect-cto, seq 2"})
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "a relay seq is a locator"
        arm(["src/a.rs", "lib/key.rs"], exempt="^docs/|^vendor/", changes={"vendor exempt": "agreed with the team"})
        assert any("cites no approval" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "a change citing nothing checkable"
        arm(["src/a.rs", "lib/key.rs"], exempt="^docs/|^vendor/",
            changes={"vendor exempt": "vendored docs only; gzapi-org/InterWeave#177"})
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "a recorded change: clean"
        arm(["src/a.rs", "lib/key.rs"], exempt="^docs/|^vendor/",
            changes={"vendor exempt": "vendored docs only; architect-cto, #177"})
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "a bare #N is a locator"
        arm(["src/a.rs", "lib/key.rs"], exempt="^docs/|^vendor/|^third/",
            changes={"vendor exempt": "vendored docs only; architect-cto, seq 2", "third exempt": "same again"})
        assert any("'third exempt' cites no approval" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "a second new entry riding on the first's locator (#91's review)"
        # A record is history (#91's review): committed into the base, it
        # may be neither rewritten nor removed.
        arm(["src/a.rs", "lib/key.rs"], changes={"first": "the original rule; architect-cto, seq 3"})
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "a record")
        g("branch", "-f", "base")
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "an unchanged record: clean"
        arm(["src/a.rs", "lib/key.rs"], paths="^src/|key|^vendor/",
            changes={"first": "vendor too; architect-cto, seq 3"})
        got = lint.arm_boundary_findings(root, base_ref="base")
        assert any("'first' is rewritten" in f for f in got), ("a new change under an old record", got)
        arm(["src/a.rs", "lib/key.rs"], changes={})
        assert any("'first' is removed" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "a record removed"
        # retired is history as much as changes is (review of #92, F2).
        arm(["src/a.rs"], changes={"first": "the original rule; architect-cto, seq 3"},
            retired={"lib/key.rs": "keys moved; architect-cto, seq 4"}, waiver_role="architect-cto")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "retired, and a waiver role")
        g("branch", "-f", "base")
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "the base as it stands: clean"
        arm(["src/a.rs"], changes={"first": "the original rule; architect-cto, seq 3"},
            retired={"lib/key.rs": "keys moved; someone else, seq 9"}, waiver_role="architect-cto")
        assert any("boundary.retired entry 'lib/key.rs' is rewritten" in f
                   for f in lint.arm_boundary_findings(root, base_ref="base")), "a retired record rewritten"
        arm(["src/a.rs"], changes={"first": "the original rule; architect-cto, seq 3"},
            retired={}, waiver_role="architect-cto")
        assert any("boundary.retired entry 'lib/key.rs' is removed" in f
                   for f in lint.arm_boundary_findings(root, base_ref="base")), "a retired record removed"
        # Who may waive is the boundary too (review of #92, F1).
        keep = {"changes": {"first": "the original rule; architect-cto, seq 3"},
                "retired": {"lib/key.rs": "keys moved; architect-cto, seq 4"}}
        arm(["src/a.rs"], waiver_role="devex-tooling", **keep)
        assert any("waiver_role changed with no new" in f for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "a waiver role moved with no record"
        arm(["src/a.rs"], waiver_role="devex-tooling", retired=keep["retired"],
            changes={**keep["changes"], "waiver": "devex-tooling waives; the owner, seq 10"})
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "a recorded waiver role change: clean"
        arm(["src/a.rs"], waiver_role="architect-ctoo", retired=keep["retired"],
            changes={**keep["changes"], "waiver": "typo; the owner, seq 11"})
        assert any("waiver_role 'architect-ctoo' is not a role" in f
                   for f in lint.arm_boundary_findings(root, base_ref="base")), "a misspelt waiver role"
        # A record added with no pattern change is checked too, base or none
        # (review of #92): history would otherwise keep it uncited.
        arm(["src/a.rs"], waiver_role="architect-cto", retired=keep["retired"],
            changes={**keep["changes"], "note": "agreed with the team"})
        for ref in ("base", "no-such-ref"):
            assert any("'note' cites no approval" in f for f in lint.arm_boundary_findings(root, base_ref=ref)), \
                ("an uncited record with no pattern change", ref)
        # A base whose arm.json is malformed: a finding, never a crash
        # (review of #92, round 2).
        for broken in ("{ broken", "[]"):
            write(OP(root, rel), broken)
            g("add", "-A")
            g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "broken base")
            g("branch", "-f", "base")
            arm(["src/a.rs"], waiver_role="architect-cto", retired=keep["retired"], changes=keep["changes"])
            got = lint.arm_boundary_findings(root, base_ref="base")
            assert got == [], ("the repair's records are all cited: nothing to report", broken, got)
        os.remove(OP(root, "identities", "roles", "catalog.json"))
        assert any("cannot be checked: identities/roles/catalog.json" in f
                   for f in lint.arm_boundary_findings(root, base_ref="base")), "an unreadable catalogue is named"
        arm(["src/a.rs"], paths="^src/")
        assert lint.arm_boundary_findings(root, base_ref="no-such-ref") == [], \
            "without a base (a project CI's depth-1 fabric checkout), nothing is compared"
        # A deleted arm.json takes its records with it (review of #92): it
        # leaves only with its project.
        write(OP(root, "identities", "roles", "catalog.json"),
              json.dumps({"roles": [{"id": "architect-cto"}]}))
        write(OP(root, "projects", "registry.json"), json.dumps({"projects": {"demo": {}}}))
        arm(["src/a.rs"], paths="^src/")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "a usable arm.json")
        g("branch", "-f", "base")
        g("rm", "-q", os.path.relpath(OP(root, rel), root))
        got = lint.arm_boundary_findings(root, base_ref="base")
        assert any("deleted while projects/registry.json still names 'demo'" in f for f in got), \
            ("an arm.json deleted under a registered project", got)
        write(OP(root, "projects", "registry.json"), "{ not json")
        assert any("projects/registry.json: unreadable" in f and "cannot be judged" in f
                   for f in lint.arm_boundary_findings(root, base_ref="base")), \
            "an unreadable registry is no clean bill for a deletion (review of #96)"
        write(OP(root, "projects", "registry.json"), json.dumps({"projects": {}}))
        assert lint.arm_boundary_findings(root, base_ref="base") == [], "…and allowed when the project leaves too"
        assert lint.arm_boundary_findings(root, base_ref="no-such-ref") == [], "…and nothing without a base"


def case_every_registered_project_declares_an_arm_json() -> None:
    """A project in projects/registry.json with no arm.json is a finding
    naming it: arm.sh would refuse every PR of it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        g("init", "-q", "-b", "main")
        write(OP(root, "projects", "registry.json"),
              json.dumps({"projects": {"has": {}, "lacks": {}}}))
        write(OP(root, "projects", "has", "integration", "gh", "arm.json"), "{}")
        g("add", "-A")
        got = lint.arm_declared_findings(root)
        assert len(got) == 1 and "'lacks'" in got[0] and "'has'" not in got[0], ("one project lacks one", got)
        write(OP(root, "projects", "lacks", "integration", "gh", "arm.json"), "{}")
        assert any("'lacks'" in f for f in lint.arm_declared_findings(root)), \
            "an untracked arm.json is not declared: lint reads what is tracked"
        g("add", "-A")
        assert lint.arm_declared_findings(root) == [], "every project has one: no finding"
        write(OP(root, "projects", "registry.json"), "{ not json")
        assert lint.arm_declared_findings(root) == [], "an unreadable registry is reported elsewhere"


def case_every_registered_project_declares_a_gzcoord_config() -> None:
    """A project in projects/registry.json with no usable GZCoord config is
    a finding naming it: gzcoord-inbox would exit 3 in its working copy
    (j332)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    good = json.dumps({"relay_url": "http://127.0.0.1:8765", "channel": "x:gzcoord"})
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        cfg = lambda p: OP(root, "projects", p, "integration", "gzcoord", "config.json")
        g("init", "-q", "-b", "main")
        write(OP(root, "projects", "registry.json"),
              json.dumps({"projects": {"has": {}, "lacks": {}}}))
        write(cfg("has"), good)
        g("add", "-A")
        got = lint.gzcoord_declared_findings(root)
        assert len(got) == 1 and "'lacks'" in got[0] and "'has'" not in got[0], ("one project lacks one", got)
        assert "control under dual" in got[0], ("the finding says what the missing file costs", got)
        write(cfg("lacks"), good)
        assert any("'lacks'" in f for f in lint.gzcoord_declared_findings(root)), \
            "an untracked config is not declared: lint reads what is tracked"
        g("add", "-A")
        assert lint.gzcoord_declared_findings(root) == [], "every project has one: no finding"
        write(cfg("lacks"), json.dumps({"relay_url": "http://127.0.0.1:8765"}))
        got = lint.gzcoord_declared_findings(root)
        assert any("needs a relay_url and a channel" in f for f in got), \
            "a config without a channel is what the inbox reads as not configured"
        assert any("integration_config reads it as not configured" in f for f in got), got
        assert not any("exits 3" in f for f in got), ("the inbox has no exit 3", got)
        write(cfg("lacks"), json.dumps({"relay_url": "http://127.0.0.1:8765", "channel": ""}))
        assert any("needs a relay_url and a channel" in f for f in lint.gzcoord_declared_findings(root)), \
            "an empty channel is not configured either"
        write(cfg("lacks"), "{ not json")
        assert any("unreadable" in f for f in lint.gzcoord_declared_findings(root)), "an unreadable config is named"
        write(cfg("lacks"), json.dumps({"relay_url": "http://127.0.0.1:8765", "channel": "x:control"}))
        assert any("control channel" in f for f in lint.gzcoord_declared_findings(root)), "a control channel is refused"
        write(OP(root, "projects", "registry.json"), "{ not json")
        assert lint.gzcoord_declared_findings(root) == [], "an unreadable registry is reported elsewhere"
    with tempfile.TemporaryDirectory() as plain:
        write(os.path.join(plain, "projects", "registry.json"), json.dumps({"projects": {"lacks": {}}}))
        assert lint.gzcoord_declared_findings(plain) == [], "not a git checkout: absence proves nothing"


def case_instance_files_are_read_from_the_operator_tree() -> None:
    """An exported AGENT_FABRIC_OPERATOR outranks the engine tree for a
    project's arm.json, its gzcoord config and the committed keys (ADR-045)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    from fabric_lint_rules import docs
    with tempfile.TemporaryDirectory() as root:
        engine, operator = os.path.join(root, "engine"), os.path.join(root, "operator")
        g = lambda *a: subprocess.run(["git", "-C", engine, *a], check=True, capture_output=True, env=git_env())
        good = json.dumps({"boundary": {"paths": "^src/", "exempt": "^docs/", "cases": ["src/a.rs"]}})
        write(os.path.join(engine, "projects", "demo", "integration", "gh", "arm.json"), good)
        g("init", "-q", "-b", "main")
        g("add", "-A")
        write(os.path.join(engine, "projects", "registry.json"), json.dumps({"projects": {"demo": {}}}))
        write(os.path.join(engine, "projects", "demo", "integration", "gzcoord", "config.json"),
              json.dumps({"relay_url": "http://127.0.0.1:8765", "channel": "a:gzcoord"}))
        g("add", "-A")
        write(os.path.join(operator, "projects", "registry.json"), json.dumps({"projects": {"demo": {}}}))
        write(os.path.join(operator, "projects", "demo", "integration", "gh", "arm.json"), "{}")
        write(os.path.join(operator, "projects", "demo", "integration", "gzcoord", "config.json"),
              json.dumps({"relay_url": "http://127.0.0.1:8765", "channel": "a:control"}))
        write(os.path.join(operator, "identities", "keys", "lineage.json"), "[]")
        saved = os.environ.get("AGENT_FABRIC_OPERATOR")
        try:
            os.environ.pop("AGENT_FABRIC_OPERATOR", None)
            assert lint.arm_boundary_findings(engine, base_ref="no-such-ref") == [], "the engine's own arm.json is usable"
            assert lint.gzcoord_declared_findings(engine) == [], "the engine's own gzcoord config is usable"
            os.environ["AGENT_FABRIC_OPERATOR"] = operator
            got = lint.gzcoord_declared_findings(engine)
            assert any("control channel" in f for f in got), ("the operator's gzcoord config was not the one read", got)
            got = lint.arm_boundary_findings(engine, base_ref="no-such-ref")
            assert any("not a usable arm.json" in f for f in got), ("the operator's arm.json was not the one read", got)
            if shutil.which("gpg"):
                got = docs.key_lineage_findings()
                assert any("lineage.json" in f for f in got), ("the operator's keys were not the ones verified", got)
        finally:
            if saved is None:
                os.environ.pop("AGENT_FABRIC_OPERATOR", None)
            else:
                os.environ["AGENT_FABRIC_OPERATOR"] = saved


def case_presence_is_judged_in_the_tree_the_file_is_read_from() -> None:
    """With AGENT_FABRIC_OPERATOR exported, arm.json and the gzcoord config
    are read from the operator's tree, so their presence is judged there
    (j337): a project the operator declares and the engine lacks is no
    finding; one the operator lacks and the engine has is (#352 review)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    good = json.dumps({"relay_url": "http://127.0.0.1:8765", "channel": "x:gzcoord"})
    arm = lambda tree: os.path.join(tree, "projects", "demo", "integration", "gh", "arm.json")
    cfg = lambda tree: os.path.join(tree, "projects", "demo", "integration", "gzcoord", "config.json")
    registry = lambda tree: write(os.path.join(tree, "projects", "registry.json"), json.dumps({"projects": {"demo": {}}}))

    def findings() -> list[str]:
        return lint.arm_declared_findings(engine) + lint.gzcoord_declared_findings(engine)

    saved = os.environ.get("AGENT_FABRIC_OPERATOR")
    try:
        for operator_is_git in (True, False):
            with tempfile.TemporaryDirectory() as root:
                engine, operator = os.path.join(root, "engine"), os.path.join(root, "operator")
                g = lambda tree, *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, env=git_env())
                registry(engine)
                g_init = lambda tree: (os.makedirs(tree, exist_ok=True), g(tree, "init", "-q", "-b", "main"))
                g_init(engine)
                g(engine, "add", "-A")
                registry(operator)
                write(arm(operator), "{}")
                write(cfg(operator), good)
                if operator_is_git:
                    g_init(operator)
                    g(operator, "add", "-A")
                kind = "git" if operator_is_git else "non-git"
                os.environ["AGENT_FABRIC_OPERATOR"] = operator
                assert findings() == [], (kind, "the operator declares what the engine lacks", findings())
                # positive control: the engine declares them, the operator does not
                write(arm(engine), "{}")
                write(cfg(engine), good)
                g(engine, "add", "-A")
                os.remove(arm(operator))
                os.remove(cfg(operator))
                if operator_is_git:
                    g(operator, "add", "-A")
                got = findings()
                assert any("has no projects/demo/integration/gh/arm.json" in f for f in got), (kind, got)
                assert any("has no projects/demo/integration/gzcoord/config.json" in f for f in got), (kind, got)
                os.environ.pop("AGENT_FABRIC_OPERATOR")
                assert findings() == [], (kind, "no operator: the engine's own index, unchanged", findings())
    finally:
        if saved is None:
            os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        else:
            os.environ["AGENT_FABRIC_OPERATOR"] = saved


def case_read_tree_listing_and_its_two_edges() -> None:
    """j147 (#354 round 1): the arm rules list arm.json from the tree they
    open it from, so one only the operator has is checked; a checkout with
    an empty index keeps the old answer (nothing tracked proves nothing);
    an operator tree untracked inside a larger repository is judged by
    existence, not by an index that is not its own."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    cfg = json.dumps({"relay_url": "http://127.0.0.1:8765", "channel": "x:gzcoord"})
    registry = json.dumps({"projects": {"demo": {}}})
    unusable = json.dumps({"boundary": {"paths": "("}, "direct": []})
    arm = lambda tree: os.path.join(tree, "projects", "demo", "integration", "gh", "arm.json")
    gz = lambda tree: os.path.join(tree, "projects", "demo", "integration", "gzcoord", "config.json")
    git = lambda tree, *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, env=git_env())

    def both(engine: str) -> list[str]:
        return (lint.arm_boundary_findings(engine, base_ref="no-such-ref") + lint.arm_direct_findings(engine)
                + lint.arm_declared_findings(engine) + lint.gzcoord_declared_findings(engine))

    saved = os.environ.get("AGENT_FABRIC_OPERATOR")
    try:
        os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        # 1. only the operator has an arm.json: both arm rules check it
        for operator_is_git in (True, False):
            with tempfile.TemporaryDirectory() as root:
                engine, operator = os.path.join(root, "engine"), os.path.join(root, "operator")
                write(os.path.join(engine, "projects", "registry.json"), registry)
                git_init = lambda tree: (os.makedirs(tree, exist_ok=True), git(tree, "init", "-q", "-b", "main"))
                git_init(engine)
                git(engine, "add", "-A")
                write(os.path.join(operator, "projects", "registry.json"), registry)
                write(arm(operator), json.dumps({"boundary": {"paths": "^src/", "cases": ["src/a"]}, "direct": []}))
                write(gz(operator), cfg)
                if operator_is_git:
                    git_init(operator)
                    git(operator, "add", "-A")
                os.environ["AGENT_FABRIC_OPERATOR"] = operator
                kind = "git" if operator_is_git else "non-git"
                assert any("direct must be an object" in f for f in lint.arm_direct_findings(engine)), \
                    (kind, "arm_direct_findings never listed the operator's arm.json", lint.arm_direct_findings(engine))
                write(arm(operator), unusable)
                if operator_is_git:
                    git(operator, "add", "-A")
                got = lint.arm_boundary_findings(engine, base_ref="no-such-ref")
                assert any("not a usable arm.json" in f for f in got), \
                    (kind, "arm_boundary_findings never listed the operator's arm.json", got)
                # An operator tree that is not there (unexported, the login's clone would be read: live data).
                os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(root, "no-operator")
                assert lint.arm_direct_findings(engine) == [], (kind, "no operator: the engine has none to check")

        # 2. empty index: the old answer, [] , in the engine and as the operator
        for as_operator in (False, True):
            with tempfile.TemporaryDirectory() as root:
                tree = os.path.join(root, "tree")
                # as the engine, the checkout's own operator/ holds the registry (named: since step D no engine tree
                # selects it); as the operator, the tree is it
                write(os.path.join(tree if as_operator else os.path.join(tree, "operator"), "projects", "registry.json"), registry)
                git(tree, "init", "-q", "-b", "main")
                engine = os.path.join(root, "engine") if as_operator else tree
                os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(tree, "operator")
                if as_operator:
                    write(os.path.join(engine, "projects", "registry.json"), registry)
                    git(engine, "init", "-q", "-b", "main")
                    git(engine, "add", "-A")
                    os.environ["AGENT_FABRIC_OPERATOR"] = tree
                assert both(engine) == [], (as_operator, "nothing tracked proves nothing", both(engine))
                # positive control: the same tree with one file tracked is judged
                git(tree, "add", "-A")
                got = both(engine)
                assert any("has no projects/demo/integration/gh/arm.json" in f for f in got), (as_operator, got)
                os.environ.pop("AGENT_FABRIC_OPERATOR", None)

        # 3. an operator tree untracked inside a larger repository
        with tempfile.TemporaryDirectory() as root:
            engine, outer = os.path.join(root, "engine"), os.path.join(root, "outer")
            operator = os.path.join(outer, "ops")
            write(os.path.join(engine, "projects", "registry.json"), registry)
            git(engine, "init", "-q", "-b", "main")
            git(engine, "add", "-A")
            write(os.path.join(outer, "README"), "x")
            git(outer, "init", "-q", "-b", "main")
            git(outer, "add", "-A")      # the operator tree below is not added: untracked
            write(os.path.join(operator, "projects", "registry.json"), registry)
            write(arm(operator), unusable)
            write(gz(operator), cfg)
            os.environ["AGENT_FABRIC_OPERATOR"] = operator
            got = both(engine)
            assert not any("has no projects/demo" in f for f in got), ("existence, not the outer index", got)
            assert any("not a usable arm.json" in f for f in got), ("and its arm.json is listed and read", got)
            os.remove(gz(operator))      # positive control: a file really missing is still found
            assert any("has no projects/demo/integration/gzcoord/config.json" in f for f in both(engine)), both(engine)
    finally:
        if saved is None:
            os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        else:
            os.environ["AGENT_FABRIC_OPERATOR"] = saved


def case_a_base_before_step_a_holds_the_allowlist_at_policies() -> None:
    """ADR-045 step A moved the allowlist to tools/fabric/: a branch forked before it still has its additions judged
    against the list at the old path, not read as a base without one."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())  # noqa: E731
        write(os.path.join(root, "bin", "long-tool"), "#!/usr/bin/env bash\n" + "echo x\n" * 13)
        write(os.path.join(root, "policies", "bash-allowlist.json"), json.dumps({"stays": {}}))
        g("init", "-q", "-b", "main")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        os.remove(os.path.join(root, "policies", "bash-allowlist.json"))
        write(os.path.join(root, "tools", "fabric", "bash-allowlist.json"), json.dumps({"stays": {"bin/long-tool": "x"}}))
        got = lint.bash_shape_findings(root, base_ref="main")
        assert any("stays entry bin/long-tool is added; the pre-Python list is closed" in f for f in got), got


def case_bash_is_a_forwarder_or_on_the_allowlist() -> None:
    """ADR-040 §5 rule 2 (A 2026-10-11): a tracked bash file (.sh, .bash, or
    a bash/sh shebang) is a forwarder by rule 1's shape (at most 12 lines of
    code, no loop, no case) or on bash-allowlist.json's `stays` (closed: an
    addition is a finding) or `ports` (only shrinks; an entry now shaped as
    a forwarder is ported). Stale entries, entries with no reason or batch,
    and the retired `scripts` key are findings; additions are judged only
    against a base that has the section."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    allow = lambda d: write(os.path.join(root, "tools", "fabric", "bash-allowlist.json"), json.dumps(d))
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        fwd = "#!/usr/bin/env bash\n# a comment\npy=/usr/local/bin/fabric-python\nexec \"$py\" -I m.py \"$@\"\n"
        write(os.path.join(root, "bin", "fwd"), fwd)                                       # by shebang, forwarder
        write(os.path.join(root, "bin", "long-tool"), "#!/usr/bin/env bash\n" + "echo x\n" * 13)   # 13 lines
        write(os.path.join(root, "runtime", "loop.sh"), "for x in a b; do echo $x; done\n")    # by extension, a loop
        write(os.path.join(root, "runtime", "c.bash"), "case $1 in a) :;; esac\n")           # by .bash, a case
        write(os.path.join(root, "runtime", "keep.sh"), "while :; do :; done\n")
        write(os.path.join(root, "runtime", "then.sh"), "if true; then for i in 1 2; do echo $i; done; fi\n")
        write(os.path.join(root, "runtime", "brace.sh"), "{ while :; do :; done; }\n")
        write(os.path.join(root, "runtime", "elcase.sh"), "if x; then :; else case $1 in a) :;; esac; fi\n")
        for name, line in (("bang.sh", "! while :; do :; done\n"), ("elif.sh", "if a; then :; elif case $1 in x) true;; esac; then :; fi\n"),
                           ("time.sh", "time for i in 1; do :; done\n"), ("dofor.sh", "eval x; do for i in 1; do :; done\n")):
            write(os.path.join(root, "runtime", name), line)
        write(os.path.join(root, "tools", "long.py"), "#!/usr/bin/env python3\n" + "x = 1\n" * 200)
        allow({"stays": {"runtime/keep.sh": "pre-Python"}})
        g("init", "-q", "-b", "main")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        g("branch", "base")
        got = lint.bash_shape_findings(root, base_ref="base")
        assert any(f.startswith("bin/long-tool: bash that is not a forwarder (13 lines of code)") for f in got), got
        assert any(f.startswith("runtime/loop.sh: bash that is not a forwarder (a loop)") for f in got), got
        assert any(f.startswith("runtime/then.sh: bash that is not a forwarder (a loop)") for f in got), \
            ("a loop after then", got)
        assert any(f.startswith("runtime/brace.sh: bash that is not a forwarder (a loop)") for f in got), \
            ("a loop in a brace group", got)
        assert any(f.startswith("runtime/elcase.sh: bash that is not a forwarder (a case)") for f in got), \
            ("a case after else", got)
        for name in ("bang.sh", "elif.sh", "time.sh", "dofor.sh"):
            assert any(f.startswith(f"runtime/{name}: bash that is not a forwarder") for f in got), \
                (f"a compound command after the lead of {name}", got)
        assert any(f.startswith("runtime/c.bash: bash that is not a forwarder (a case)") for f in got), \
            ("a .bash file is bash", got)
        assert not any(f.startswith(("bin/fwd:", "runtime/keep.sh:", "tools/long.py")) for f in got), \
            ("a forwarder, a stays entry and a Python file pass", got)
        assert lint.bash_size_findings is lint.bash_shape_findings
        allow({"stays": {"runtime/keep.sh": "pre-Python", "bin/long-tool": "x"}, "ports": {"runtime/loop.sh": "b6"}})
        got = lint.bash_shape_findings(root, base_ref="base")
        assert any("stays entry bin/long-tool is added; the pre-Python list is closed" in f for f in got), got
        assert not any("runtime/loop.sh" in f for f in got), ("ports added against a base without ports: not judged", got)
        allow({"stays": {"runtime/keep.sh": "pre-Python"}, "ports": {"bin/fwd": "b6", "runtime/gone.sh": "b6",
                                                                    "runtime/loop.sh": " "}})
        got = lint.bash_shape_findings(root, base_ref="no-such-ref")
        assert any("bin/fwd has the forwarder's shape now" in f for f in got), ("a ported entry", got)
        assert any("ports entry runtime/gone.sh is gone or not bash" in f for f in got), ("a stale entry", got)
        assert any("ports entry runtime/loop.sh gives no batch" in f for f in got), ("a blank batch", got)
        allow({"scripts": {}, "stays": {"runtime/keep.sh": "pre-Python"}})
        got = lint.bash_shape_findings(root, base_ref="no-such-ref")
        assert any("`scripts` is the retired 160-line list" in f for f in got), got
        # A base with `ports`: an addition there is a finding (the list only shrinks).
        allow({"stays": {"runtime/keep.sh": "pre-Python"}, "ports": {"runtime/loop.sh": "b6"}})
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "ports")
        g("branch", "-f", "base")
        allow({"stays": {"runtime/keep.sh": "pre-Python"}, "ports": {"runtime/loop.sh": "b6", "runtime/c.bash": "b6"}})
        got = lint.bash_shape_findings(root, base_ref="base")
        assert any("ports entry runtime/c.bash is added; the ports list only shrinks" in f for f in got), got
        # A branch behind its base: the base has since dropped a ports entry the
        # branch still carries. Not an addition: the branch forked with it.
        allow({"stays": {"runtime/keep.sh": "pre-Python"}, "ports": {"runtime/loop.sh": "b6"}})
        g("checkout", "-q", "-b", "behind")
        g("checkout", "-q", "base")
        allow({"stays": {"runtime/keep.sh": "pre-Python"}, "ports": {}})
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "ported upstream")
        g("checkout", "-q", "behind")
        got = lint.bash_shape_findings(root, base_ref="base")
        assert not any("runtime/loop.sh is added" in f for f in got), ("judged as forked, not against the tip", got)

def case_a_dollar_anchored_pattern_is_not_called_with_match() -> None:
    """`$` also matches before one final newline, so `.match` accepts
    "abc\n"; .fullmatch does not. The rule reads each tracked .py file."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        write(os.path.join(root, "tools", "bad.py"),
              "import re\n"
              "A = re.compile(r\"^[a-z]+$\")\n"            # line 2
              "B: re.Pattern = re.compile(r'^x$', re.I)\n"  # line 3
              "def f(s):\n"
              "    if A.match(s) or B.match(s):\n"            # line 5
              "        return re.match(r'^y$', s)\n")         # line 6
        write(os.path.join(root, "tools", "good.py"),
              "import re\n"
              "A = re.compile(r\"^[a-z]+$\")\n"
              "M = re.compile(r\"^[a-z]+$\", re.M)\n"
              "N = re.compile(r\"(?m)^[a-z]+$\")\n"
              "L = re.compile(r\"^[a-z]+\\$\")\n"        # an escaped dollar is a literal
              "Z = re.compile(r\"^[a-z]+\\Z\")\n"
              "P = re.compile(r\"^[a-z]+\")\n"
              "def f(s):\n"
              "    return (A.fullmatch(s), M.match(s), N.match(s), L.match(s), Z.match(s), P.match(s), A.search(s),\n"
              "            re.match(r'^y', s), re.match(r'^y$', s, re.M), re.fullmatch(r'^y$', s))\n")
        write(os.path.join(root, "tools", "notes.txt"), "A.match(s) and re.match(r'^y$', s)\n")
        g("init", "-q", "-b", "main")
        g("add", "-A")
        got = lint.regex_dollar_findings(root)
        assert [f.split(" ")[0] for f in got] == ["tools/bad.py:5:", "tools/bad.py:5:", "tools/bad.py:6:"], got
        assert any("A.match" in f and "line 2" in f for f in got) and any("B.match" in f and "line 3" in f for f in got), got
        assert all("fullmatch" in f for f in got), got


def case_a_dollar_anchored_pattern_in_code_ruff_excludes_is_not_ours() -> None:
    """A path ruff.toml excludes (a vendored skill) is third-party code: the
    rule skips it as ruff does, and still reads the file beside it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    bad = "import re\ndef f(s):\n    return re.match(r'^y$', s)\n"
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        write(os.path.join(root, "ruff.toml"), 'exclude = ["vendor/skill", "old/"]\n')
        write(os.path.join(root, "vendor", "skill", "scripts", "v.py"), bad)
        write(os.path.join(root, "old", "o.py"), bad)
        write(os.path.join(root, "vendor", "skill2.py"), bad)  # a prefix of a name is not the directory
        write(os.path.join(root, "tools", "ours.py"), bad)
        g("init", "-q", "-b", "main")
        g("add", "-A")
        got = lint.regex_dollar_findings(root)
        assert sorted(f.split(" ")[0] for f in got) == ["tools/ours.py:3:", "vendor/skill2.py:3:"], got


def case_a_dollar_anchored_pattern_in_every_shape_and_scope() -> None:
    """Review of #140: an f-string pattern, an inline re.compile(...).match,
    a class attribute through self., cls. and the class's name, and a
    function's own pattern are findings; a parameter or another local that
    shares a pattern's name elsewhere is not."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        write(os.path.join(root, "tools", "shapes.py"),
              "import re\n"
              "K = 'x'\n"
              "F = re.compile(rf\"^{K}:(.*)$\")\n"                 # line 3
              "class C:\n"
              "    PAT = re.compile(r\"^y$\")\n"                    # line 5
              "    def m(self, s):\n"
              "        return self.PAT.match(s)\n"                    # line 7
              "    @classmethod\n"
              "    def n(cls, s):\n"
              "        return cls.PAT.match(s) or C.PAT.match(s)\n"  # line 10
              "def f(s):\n"
              "    pat = re.compile(r\"^z$\")\n"
              "    return (F.match(s), re.compile(r\"^w$\").match(s), pat.match(s),\n"  # line 13
              "            re.match(rf\"^{K}:(.*)$\", s))\n")    # line 14
        write(os.path.join(root, "tools", "scopes.py"),
              "import re\n"
              "pat = re.compile(r\"^a$\")\n"
              "def g(pat, s):\n"
              "    return pat.match(s)\n"                  # a parameter, not the module's pattern
              "def h(s):\n"
              "    pat = re.compile(r\"^a\\Z\")\n"
              "    return pat.match(s)\n"                  # a local that is not a $-pattern
              "def k(s):\n"
              "    q = re.compile(r\"^a$\")\n"
              "    return q.fullmatch(s), re.compile(rf\"^{s}$\", re.M).match(s)\n")
        g("init", "-q", "-b", "main")
        g("add", "-A")
        got = lint.regex_dollar_findings(root)
        lines = [f.split(" ")[0] for f in got]
        want = ["tools/shapes.py:7:", "tools/shapes.py:10:", "tools/shapes.py:10:", "tools/shapes.py:13:", "tools/shapes.py:13:",
                "tools/shapes.py:13:", "tools/shapes.py:14:"]
        assert sorted(lines) == sorted(want), got
        assert not any(f.startswith("tools/scopes.py") for f in got), got


def case_a_dollar_anchored_pattern_in_nested_scopes() -> None:
    """Re-review of #140: a closure's pattern is a finding; an enclosing
    function's parameter hides the module's pattern in a nested one; a
    nested function's binding is not its enclosing function's; a class's
    pattern is its own, not another class's; a class body's names are not
    the module's."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        write(os.path.join(root, "tools", "nested.py"),
              "import re\n"
              "M = re.compile(r\"^m$\")\n"
              "def outer(s):\n"
              "    P = re.compile(r\"^p$\")\n"
              "    def inner(t):\n"
              "        return P.match(t)\n"            # line 6: a closure, a finding
              "    return inner(s)\n"
              "def shadow(M):\n"
              "    def inner(t):\n"
              "        return M.match(t)\n"            # line 10: the outer parameter, not the module's M
              "    return inner\n"
              "def leak(s):\n"
              "    def inner(t):\n"
              "        Q = re.compile(r\"^q$\")\n"
              "        return Q.fullmatch(t)\n"
              "    Q = re.compile(r\"^q\\Z\")\n"
              "    return Q.match(s)\n"                # line 17: leak's own Q is no $-pattern
              "class A:\n"
              "    PAT = re.compile(r\"^a$\")\n"
              "class B:\n"
              "    PAT = re.compile(r\"^b\\Z\")\n"
              "    def m(self, s):\n"
              "        return self.PAT.match(s)\n"     # line 23: B's PAT, not A's
              "class D:\n"
              "    N = re.compile(r\"^n$\")\n"
              "def use(s, N):\n"
              "    return N.match(s)\n")             # line 27: a parameter; D.N is no module name
        g("init", "-q", "-b", "main")
        g("add", "-A")
        got = lint.regex_dollar_findings(root)
        assert [f.split(" ")[0] for f in got] == ["tools/nested.py:6:"], got


def case_a_dollar_anchored_pattern_through_classes_and_rebinding() -> None:
    """Review of #143: a pattern a class inherits from a base class of the
    module is followed (self. and the subclass's name); a class body's
    names, an if inside it included, are the class's and never the
    module's; a pattern bound in an if of a class body is recorded. A name
    with any $-pattern binding in its scope is reported whatever else binds
    it (over-reporting by design: fullmatch is never wrong)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        write(os.path.join(root, "tools", "classes.py"),
              "import re\n"
              "class A:\n"
              "    PAT = re.compile(r\"^a$\")\n"
              "class B(A):\n"
              "    def m(self, s):\n"
              "        return self.PAT.match(s)\n"     # line 6: inherited, a finding
              "x = B.PAT.match('a')\n"                 # line 7: inherited through the subclass's name
              "class D:\n"
              "    N = re.compile(r\"^n$\")\n"
              "    if True:\n"
              "        R = re.compile(r\"^r$\")\n"
              "    def m(self, s):\n"
              "        return self.R.match(s)\n"       # line 13: a pattern in the class body's if
              "y = N.match('n')\n"                     # line 14: D.N is not a module name
              "z = R.match('r')\n"                     # line 15: nor is D.R
              "S = re.compile(r\"^s$\")\n"
              "S = re.compile(r\"^s\\Z\")\n"
              "w = S.match('s')\n")                    # line 18: S has a $ binding; reported
        g("init", "-q", "-b", "main")
        g("add", "-A")
        got = lint.regex_dollar_findings(root)
        assert [f.split(" ")[0] for f in got] == ["tools/classes.py:6:", "tools/classes.py:7:", "tools/classes.py:13:",
                                                  "tools/classes.py:18:"], got


def case_a_dollar_anchored_pattern_follows_source_order() -> None:
    """Re-reviews of #143: scoping, not statement order, decides. A
    subclass that binds a name decides it (its non-$ binding ends what it
    inherits); a name with a $ binding anywhere in its scope is reported at
    every call (before and after a rebinding, in a function and at module
    level); a module-level alias of a pattern is followed."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        write(os.path.join(root, "tools", "order.py"),
              "import re\n"
              "class A:\n"
              "    PTN = re.compile(r\"^a$\")\n"
              "class B(A):\n"
              "    PTN = re.compile(r\"^a\\Z\")\n"
              "    def m(self, s):\n"
              "        return self.PTN.match(s)\n"     # line 7: B binds PTN without $; no finding
              "v = B.PTN.match('a')\n"                 # line 8: no finding
              "class C:\n"
              "    W = None\n"
              "    W = re.compile(r\"^w$\")\n"
              "    def m(self, s):\n"
              "        return self.W.match(s)\n"       # line 13: reported
              "S = re.compile(r\"^s$\")\n"
              "u = S.match('s')\n"                     # line 15: reported
              "A = S\n"
              "x = A.match('s')\n"                     # line 17: an alias, reported
              "S = None\n"
              "def f(t):\n"
              "    P = re.compile(r\"^p$\")\n"
              "    m = P.match(t)\n"                   # line 21: before the rebinding, reported
              "    P = None\n"
              "    return m\n")
        g("init", "-q", "-b", "main")
        g("add", "-A")
        got = lint.regex_dollar_findings(root)
        assert [f.split(" ")[0] for f in got] == ["tools/order.py:13:", "tools/order.py:15:", "tools/order.py:17:",
                                                  "tools/order.py:21:"], got


def case_a_dollar_anchored_pattern_is_followed_across_imports() -> None:
    """The pattern is bound in one file and called with .match in another:
    through `from m import NAME`, `import m` then `m.NAME`, a re-export, a
    relative import in a package. Imports that lead nowhere are skipped."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        t = lambda *p: os.path.join(root, "tools", *p)
        write(t("defs.py"), "import re\nIDENT = re.compile(r'^[a-z]+$')\nSAFE = re.compile(r'^[a-z]+\\Z')\n")
        write(t("hop.py"), "from defs import IDENT, SAFE\n")
        write(t("bad_from.py"), "from defs import IDENT\ndef f(s):\n    return IDENT.match(s)\n")        # line 3
        write(t("bad_attr.py"), "import sys, os\nsys.path.insert(0, os.path.dirname(__file__))\nimport defs\n"
                                "def f(s):\n    return defs.IDENT.match(s)\n")                              # line 5
        write(t("bad_hop.py"), "from hop import IDENT as I\ndef f(s):\n    return I.match(s)\n")          # line 3
        write(t("bad_alias.py"), "import defs\nX = defs.IDENT\ndef f(s):\n    return X.match(s)\n")      # line 4
        write(t("pkg", "__init__.py"), "")
        write(t("pkg", "pat.py"), "import re\nP = re.compile(r'^x$')\n")
        write(t("pkg", "core.py"), "from .pat import P\n")
        write(t("pkg", "use.py"), "from .core import P\nfrom . import pat as _pat\n"
                                  "def f(s):\n    return P.match(s), _pat.P.match(s)\n")                   # line 4, twice
        write(t("good.py"), "import defs, nowhere, os\nfrom defs import SAFE\nfrom hop import SAFE as S2\n"
                            "from missing import IDENT\nfrom os import path\nfrom . import nothing\n"
                            "def f(s):\n    return (SAFE.match(s), S2.match(s), defs.SAFE.match(s), IDENT.match(s),\n"
                            "            defs.IDENT.fullmatch(s), nowhere.X.match(s), os.path.match(s), path.match(s))\n")
        g("init", "-q", "-b", "main")
        g("add", "-A")
        got = lint.regex_dollar_findings(root)
        assert [f.split(" ")[0] for f in got] == [
            "tools/bad_alias.py:4:", "tools/bad_attr.py:5:", "tools/bad_from.py:3:", "tools/bad_hop.py:3:",
            "tools/pkg/use.py:4:", "tools/pkg/use.py:4:"], got
        assert any("IDENT" in f and "tools/defs.py:2" in f for f in got), got
        assert sum("tools/pkg/pat.py:2" in f for f in got) == 2, got


def case_a_generic_file_names_no_managed_project_but_the_fence() -> None:
    """A managed project's id in a generic file is a finding; the carrier's
    fenced paths, which lint.py must spell to fence them, are exempt as
    exactly those strings and nothing else of the project."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    project = lint.CARRIER_FENCE[0].split("/")[1]
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        write(OP(root, "projects", "registry.json"),
              json.dumps({"projects": {"agent-fabric": {}, project: {}}}))
        src = os.path.join(root, "tools", "fabric", "fence.py")
        write(src, "".join(f"NEVER = {p!r}\n" for p in lint.CARRIER_FENCE))
        assert lint.project_name_findings(root) == [], lint.project_name_findings(root)
        # The control: another path of the same project is still named.
        write(src, f"OTHER = 'runtime/{project}/client/x.json'\n")
        got = lint.project_name_findings(root)
        assert len(got) == 1 and got[0].startswith("tools/fabric/fence.py:1: names a managed project"), got


def case_the_operator_is_the_fabrics_own_name() -> None:
    """The fabric's operator (ADR-045 §8) is named by the engine as agent-fabric
    is; another registered project in the same file is still a finding."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    from fabric_lint_rules import docs
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        write(OP(root, "projects", "registry.json"),
              json.dumps({"projects": {"agent-fabric": {}, docs.OPERATOR_PROJECT_ID: {}, "other.proj": {}}}))
        src = os.path.join(root, "tools", "fabric", "clone.py")
        write(src, f"DIR = '{docs.OPERATOR_PROJECT_ID}'\n")
        assert lint.project_name_findings(root) == [], lint.project_name_findings(root)
        write(src, f"DIR = '{docs.OPERATOR_PROJECT_ID}'\nOTHER = 'other.proj'\n")
        got = lint.project_name_findings(root)
        assert len(got) == 1 and got[0].startswith("tools/fabric/clone.py:2: names a managed project ('other.proj')"), got


def case_the_engine_lists_stay_fenced() -> None:
    """Step A moved eight checkers' lists to tools/fabric/; each stays in
    CONTRIBUTOR_NEVER as it was under policies/. bash-allowlist.json does not:
    the port shrinks it (review of #572, F4)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    for n in ("command-names", "context-reads", "evidence-caps", "mechanisms", "process-spawns",
              "state-writers", "transport-calls", "work-writes"):
        assert f"tools/fabric/{n}.json" in lint.CONTRIBUTOR_NEVER, n
    assert "tools/fabric/bash-allowlist.json" not in lint.CONTRIBUTOR_NEVER


def case_the_read_tree_of_an_exported_operator_nested_in_the_checkout() -> None:
    """Only the checkout's own operator/ shares its index; any other directory of it that is
    exported as the operator is judged by existence (`tracked` None), not by "nothing tracked"."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    saved = os.environ.get("AGENT_FABRIC_OPERATOR")
    try:
        with tempfile.TemporaryDirectory() as root:
            for args in (("init", "-q"), ("config", "user.email", "t@e"), ("config", "user.name", "t")):
                subprocess.run(["git", "-C", root, *args], check=True, capture_output=True)
            write(os.path.join(root, "README"), "x")
            subprocess.run(["git", "-C", root, "add", "-A"], check=True, capture_output=True)
            subprocess.run(["git", "-C", root, "commit", "-qm", "base"], check=True, capture_output=True)
            nested = os.path.join(root, "exported-operator")
            os.makedirs(os.path.join(nested, "policies"))
            os.environ["AGENT_FABRIC_OPERATOR"] = nested
            assert lint._read_tree_files(root) == (nested, None), lint._read_tree_files(root)
            os.makedirs(os.path.join(root, "operator", "policies"))
            os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(root, "operator")
            assert lint._read_tree_files(root) is None, "the checkout's own operator/, nothing tracked: proves nothing"
    finally:
        if saved is None:
            os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        else:
            os.environ["AGENT_FABRIC_OPERATOR"] = saved


# What the closure walk in case_a_contributor_entry_never_reaches_a_definition knows that the syntax does not say. Each
# entry carries its reason, and an entry the tree no longer uses fails the case, so a reason cannot outlive its use.
#
# Top-level names an import finds outside tools/fabric/ and the standard library: the directory and module name Python
# finds it as (None: not in the tree), the importers that put it there (None: whoever registers the name), and why.
IMPORT_HOMES = {
    "identity": ("runtime", "identity", ("tools/fabric/guards/branch_size.py", "tools/fabric/gzcoord/paths.py",
                                         "tools/fabric/review_brief.py", "tools/fabric/review_mcp/server.py",
                                         "tools/fabric/review_rounds.py"),
                 "each of these inserts runtime/ on sys.path before it imports it, so runtime/identity.py runs"),
    "fabric_cli": ("tools/fabric", "cli", None,
                   "the name every loader of cli/ registers it under, by path with cli/ as its search path (grep fabric_cli)"),
    "fabric_lint_rules": ("tools/fabric", "lint_rules", None,
                          "the name lint.py registers its rules package under, by path, before it imports the parts"),
    "jsonschema": (None, None, ("tools/fabric/lint_rules/schema.py",),
                   "third-party, never in the tree: validate_json() falls back to its own check when it is not installed"),
}
# By-path loads whose path the walk cannot compute from constants, __file__ and os.path (a root the caller passes, or
# roots.engine_root() behind FABRIC_ROOT), keyed by the importer and the path's source text (a name's assignment; a
# helper's whole call): the file it lands on in this checkout, which is walked as any load is, and why that file.
BY_PATH_LOADS = {
    ("runtime/identity.py", "os.path.join(FABRIC_ROOT, 'tools', 'fabric', 'workingcopy.py')"):
        ("tools/fabric/workingcopy.py", "FABRIC_ROOT is $AGENT_FABRIC_ROOT, else this checkout"),
    ("tools/fabric/layout.py", "os.path.join(FABRIC_ROOT, 'runtime', 'identity.py')"):
        ("runtime/identity.py", "FABRIC_ROOT is roots.engine_root(): $AGENT_FABRIC_ROOT, else this checkout"),
    ("tools/fabric/layout.py", "os.path.join(FABRIC_ROOT, 'tools', 'fabric', 'workingcopy.py')"):
        ("tools/fabric/workingcopy.py", "FABRIC_ROOT is roots.engine_root(): $AGENT_FABRIC_ROOT, else this checkout"),
    ("tools/fabric/lint_rules/schema.py", "os.path.join(root, 'tools', 'fabric', 'routing.py')"):
        ("tools/fabric/routing.py", "availability_findings() judges the tree lint is given, this checkout's when lint "
                                    "judges itself"),
    ("tools/fabric/role.py", "_load('fabric_identity', os.path.join(layout.FABRIC_ROOT, 'runtime', 'identity.py'))"):
        ("runtime/identity.py", "layout.FABRIC_ROOT is roots.engine_root(): $AGENT_FABRIC_ROOT, else this checkout"),
    ("tools/fabric/routing.py", "os.path.join(root or FABRIC_ROOT, 'runtime', 'identity.py')"):
        ("runtime/identity.py", "_whose() and local_override_path() take the tree they are given (--fabric), else "
                                "FABRIC_ROOT, roots.engine_root()"),
}
# Edges out of the fence, accepted by name with their reason, and then not followed (j1659).
ACCEPTED_EDGES = {
    ("tools/fabric/review_brief.py", "tools/fabric/github/"):
        "checkpoint() and earlier_reviews() read a PR's reviews through devex-tooling's entry; fencing the "
        "package takes that entry whole, the owner's decision (j1660)",
    ("tools/fabric/review_brief.py", "tools/fabric/gh.py"):
        "earlier_reviews() asks GitHub for the PR's author; follows github/ (j1660)",
    ("tools/fabric/review_mcp/runner.py", "tools/fabric/process.py"):
        "the one owner of process lifetime, which every spawning module calls; follows github/ (j1660)",
    ("tools/fabric/review_mcp/sandbox.py", "tools/fabric/python_pin.py"):
        "CONTRIBUTOR_SUPPLY: a contributor writes it only on a for/ branch this role folds and merges",
}
# The one accepted edge onto a directory: every other entry names a single file, so that accepting an edge never
# accepts its neighbours too (#946 review round 2 §2 item 1).
ACCEPTED_DIRECTORY_EDGES = {("tools/fabric/review_brief.py", "tools/fabric/github/")}
# importlib.import_module and __import__ calls whose name the walk cannot read as a constant, keyed by the importer
# and the argument's source text: the dotted name it imports in this checkout, which is walked as any import is, and
# why that name. None is needed today.
DYNAMIC_IMPORTS: dict[tuple[str, str], tuple[str, str]] = {}
# The calls that execute a file by path, and where their path is: the argument's position and keyword. load_by_path
# (gzcoord/paths.py) and load_package (by_path.py, a directory) are the fabric's own, called across modules.
BY_PATH_LOADERS = {"spec_from_file_location": (1, "location"), "SourceFileLoader": (1, "path"),
                   "load_by_path": (1, "file"), "load_package": (1, "directory"), "run_path": (0, "path_name")}


def case_a_contributor_entry_never_reaches_a_definition() -> None:
    """ADR-018 §5 rule 8: a contributor's entry names a catalogued role, is
    whole, and admits nothing that defines a role — however broad its
    rules are spelled."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        write(OP(root, "identities", "roles", "catalog.json"),
              json.dumps({"roles": [{"id": "fabric-coordinator"}, {"id": "python-dev"}]}))

        def findings(*entries: dict) -> list[str]:
            write(OP(root, "policies", "authority.json"),
                  json.dumps({"role_definitions": {"role": "fabric-coordinator"}, "contributors": list(entries)}))
            return lint.contributor_findings(root)

        excl = [n for n in (*lint.CONTRIBUTOR_NEVER, *lint.CONTRIBUTOR_SUPPLY) if n.startswith(("tools/", "tests/"))]
        good = {"role": "python-dev", "paths": ["tools/", "tests/"], "excluding": excl}
        for d in ("tools", "tests"):
            os.makedirs(os.path.join(root, d))
        assert findings(good) == [], findings(good)
        got = findings({**good, "paths": good["paths"] + ["runtime/github/"]})
        assert got == ["policies/authority.json: contributors[0] (python-dev): path 'runtime/github/' is not in "
                       "the tree; drop it or say where its files went"], got
        assert findings() == [], "no contributor, nothing to say"
        assert findings({**good, "merges": True}) == [], "a boolean merges is whole"
        got = findings({**good, "merges": "yes"})
        assert any("contributors[0]: not a whole entry" in f for f in got), got
        # A malformed entry beside a whole one of the same role is still
        # judged (review of the merges branch, F4), and a second entry is one.
        got = findings({**good, "merges": True}, {**good, "merges": "yes"})
        assert any("contributors[1] (python-dev): a second entry" in f for f in got), got
        # The order `alone` exists for: the malformed entry first, a whole one
        # after it, where the role's whole entry would have hidden it.
        got = findings({**good, "merges": "yes"}, {**good, "merges": True})
        assert any("contributors[0]: not a whole entry" in f for f in got), got
        got = findings({**good, "excluding": [e for e in excl if e != "tools/fabric/guards/"]})
        assert any("rule 'tools/' reaches tools/fabric/guards/" in f for f in got), got
        # The rule modules lint.py loads are the coordinator's as lint.py is:
        # a contributor entry that reaches them without excluding them is refused.
        got = findings({**good, "excluding": [e for e in excl if e != "tools/fabric/lint_rules/"]})
        assert any("rule 'tools/' reaches tools/fabric/lint_rules/" in f for f in got), got
        assert "tools/fabric/lint_rules/" in lint.CONTRIBUTOR_NEVER
        for loaded in ("tools/fabric/layout.py", "tools/fabric/workingcopy.py", "tools/fabric/adr.py",
                       "tools/fabric/secretstore/lineage.py", "tools/fabric/control/switch_policy.py",
                       "tools/fabric/gzcoord/carrier/roster.py"):
            assert loaded in lint.CONTRIBUTOR_NEVER, f"{loaded} is loaded by lint by path: it is fenced like lint.py"
        # What a guard imports from tools/fabric is fenced as the guard is (roots.py, #575 review §2: the authority
        # guards took their path from it, unfenced; the mechanism checkers commit_hooks.py imports, j1291), and so is
        # what those modules import, or load by path, in turn. The guards put tools/fabric on sys.path, so an import is
        # resolved to the files it executes there: a module, or a package's __init__.py and the submodule a dotted name
        # reaches; a guard's own directory too, where it runs as a script; a relative import against its own package. A
        # name found nowhere the walk knows (not there, not the standard library's, not IMPORT_HOMES) fails, as does a
        # load by path the walk cannot compute and BY_PATH_LOADS does not name, an import_module or __import__ of a name
        # it cannot read and DYNAMIC_IMPORTS does not name, and a loader wrapper's call it cannot tie to the wrapper's
        # module: a skipped edge is a fence walked round (#946 review F1). tools/fabric/cli/ is a package the guards load by path (commit_hooks.py and lint for checks
        # and table, the guard hooks job-copy-guard.py and post-review-shape-guard.py for canonical()): every module in it
        # but fabric.py, the command only bin/fabric runs, is a root of the walk, so a new one, or a new import anywhere
        # in the closure, is hard until listed.
        import collections
        fabric_dir = os.path.join(ROOT, "tools", "fabric")
        guards_dir = os.path.join(fabric_dir, "guards")
        cli_dir = os.path.join(fabric_dir, "cli")
        spec = importlib.util.spec_from_file_location("fabric_contributors_under_test", os.path.join(guards_dir, "contributors.py"))
        contributors = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(contributors)
        stdlib = contributors.stdlib_names()

        def rel_of(path: str) -> str:
            return os.path.relpath(path, ROOT).replace(os.sep, "/")

        def executed(base: str, dotted: str) -> list[str]:
            out, parts = [], dotted.split(".")
            for i in range(1, len(parts) + 1):
                stem = os.path.join(base, *parts[:i])
                out += [f for f in (stem + ".py", os.path.join(stem, "__init__.py")) if os.path.isfile(f)]
            return out

        homes_used, loads_used, dynamic_used = set(), set(), set()

        def absolute(importer: str, dotted: str, where: str) -> list[str]:
            """The files an absolute import of `dotted` in `importer` executes; one found nowhere the walk knows fails."""
            bases = [fabric_dir] + ([guards_dir] if os.path.dirname(importer) == guards_dir else [])
            hits = [fs for fs in (executed(b, dotted) for b in bases) if fs]
            # Found in both, which one runs is sys.path order, and the walk would judge one of two.
            assert len(hits) <= 1, f"{where}: {dotted} is found in both guards/ and tools/fabric/"
            if hits:
                return hits[0]
            top, _, rest = dotted.partition(".")
            if top in IMPORT_HOMES:
                home, name, importers, _ = IMPORT_HOMES[top]
                assert importers is None or rel_of(importer) in importers, \
                    f"{where} imports {dotted}, which IMPORT_HOMES finds only for {importers}"
                homes_used.add(top)
                if not home:
                    return []
                files = executed(os.path.join(ROOT, home), ".".join(p for p in (name, rest) if p))
                # A home the tree no longer has would resolve the import to nothing, and nothing would be followed.
                assert files, f"{where} imports {dotted}, which IMPORT_HOMES finds as {home}/{name}: the tree lacks it"
                return files
            assert top in stdlib, (f"{where} imports {dotted}: no file under tools/fabric/ or beside a guard, no "
                                   "standard-library name and no IMPORT_HOMES entry, so the walk cannot say what runs")
            return []

        def exact(base: str, dotted: str) -> str | None:
            stem = os.path.join(base, *dotted.split("."))
            return next((f for f in (stem + ".py", os.path.join(stem, "__init__.py")) if os.path.isfile(f)), None)

        def module_file(importer: str, dotted: str) -> str | None:
            """The file of the module `dotted` names, as absolute() finds it; "" for a module outside the tree, None
            where `dotted` is no module the walk knows (a name defined in one)."""
            bases = [fabric_dir] + ([guards_dir] if os.path.dirname(importer) == guards_dir else [])
            found = next((f for f in (exact(b, dotted) for b in bases) if f), None)
            top, _, rest = dotted.partition(".")
            if found or top not in IMPORT_HOMES:
                return found or ("" if top in stdlib else None)
            home, name = IMPORT_HOMES[top][:2]
            return exact(os.path.join(ROOT, home), ".".join(p for p in (name, rest) if p)) if home else ""

        def value(e: ast.expr, env: dict) -> str | None:
            """The string `e` computes from constants, the names in `env`, f-strings and os.path, or None."""
            if isinstance(e, ast.Constant) and isinstance(e.value, str):
                return e.value
            if isinstance(e, ast.Name):
                return env.get(e.id)
            if isinstance(e, ast.JoinedStr):
                parts = [value(v.value if isinstance(v, ast.FormattedValue) else v, env) for v in e.values]
                return None if None in parts else "".join(parts)
            if isinstance(e, ast.Call) and not e.keywords:
                # realpath read as abspath: the walk names a file as the tree spells it, as `walked` does.
                fn = {"os.path.join": os.path.join, "os.path.dirname": os.path.dirname,
                      "os.path.realpath": os.path.abspath, "os.path.abspath": os.path.abspath}.get(ast.unparse(e.func))
                args = [value(a, env) for a in e.args]
                return fn(*args) if fn and args and None not in args else None
            return None

        def own(scope: ast.AST):
            """The nodes of `scope` but those of the functions and classes nested in it (a lambda's are the scope's)."""
            todo = list(ast.iter_child_nodes(scope))
            while todo:
                n = todo.pop()
                yield n
                if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    todo.extend(ast.iter_child_nodes(n))

        def env_of(scope: ast.AST, outer: dict, bound: dict | None = None) -> dict:
            """`outer` with what `scope` binds: a name one plain assignment binds, to its value; a parameter, to what
            `bound` gives it; any other name the scope binds (a loop variable, a second assignment), to None."""
            env = dict(outer)
            if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                a = scope.args
                env.update({p.arg: (bound or {}).get(p.arg)
                            for p in (*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg) if p})
            stores = collections.Counter(n.id for n in own(scope) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
            env.update(dict.fromkeys(stores))
            for n in sorted((n for n in own(scope) if isinstance(n, ast.Assign) and len(n.targets) == 1
                             and isinstance(n.targets[0], ast.Name) and stores[n.targets[0].id] == 1), key=lambda n: n.lineno):
                env[n.targets[0].id] = value(n.value, env)
            return env

        def load_path(call: ast.Call) -> ast.expr | None:
            fn = call.func
            name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else None
            if name not in BY_PATH_LOADERS:
                return None
            i, kw = BY_PATH_LOADERS[name]
            return call.args[i] if len(call.args) > i else next((k.value for k in call.keywords if k.arg == kw), None)

        def source_of(e: ast.expr, chain: list) -> str:
            """The text a load's path is known by: a name's assignments in the nearest scope that binds it, so that an
            entry names the path, never a variable a second load could share."""
            if isinstance(e, ast.Name):
                for scope in chain:
                    binds = [n.value for n in own(scope) if isinstance(n, ast.Assign) and len(n.targets) == 1
                             and isinstance(n.targets[0], ast.Name) and n.targets[0].id == e.id]
                    if binds:
                        return " | ".join(map(ast.unparse, binds))
            return ast.unparse(e)

        def wrappers_of(tree: ast.Module) -> dict:
            """The module's functions whose loader takes its path from a parameter, with those loader calls, judged at
            their callers: those a call in the module makes, and the fabric's own loaders (BY_PATH_LOADERS). Any other
            is judged where its loader is, as a path the walk cannot compute."""
            local_calls = {c.func.id for c in ast.walk(tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
            # A def whose name the module binds again (an assignment, an import, a second def or class) is not what a
            # call of that name must run, so it is no wrapper: its loader is judged where it is, its callers' calls by
            # name are refused (#946 round 6 §2 item 1).
            defs = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
            rebound = {n for n in defs if defs.count(n) > 1}
            rebound |= {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            rebound |= {(a.asname or a.name).split(".")[0] for n in ast.walk(tree)
                        if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
            out = {}
            for fn in tree.body:
                if fn.__class__ is ast.FunctionDef and fn.name in rebound:
                    continue
                if isinstance(fn, ast.FunctionDef) and (fn.name in local_calls or fn.name in BY_PATH_LOADERS):
                    params = {p.arg for p in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs)}
                    calls = [c for c in ast.walk(fn) if isinstance(c, ast.Call) and load_path(c) is not None
                             and any(isinstance(n, ast.Name) and n.id in params for n in ast.walk(load_path(c)))]
                    if calls:
                        out[fn.name] = (fn, calls)
            return out

        parsed, wrapped = {}, {}

        def tree_of(path: str) -> ast.Module:
            if path not in parsed:
                parsed[path] = ast.parse(open(path, encoding="utf-8").read())
            return parsed[path]

        def wrappers_in(path: str) -> dict:
            if path not in wrapped:
                wrapped[path] = wrappers_of(tree_of(path))
            return wrapped[path]

        # Attribute calls not judged as a wrapper's (a receiver no import names or with no one home, a local, self, a
        # call's result, a module outside the tree, or one without that wrapper), by name: one whose name
        # is a wrapper of any walked module is refused once the walks are done, as the walk cannot say whose it is.
        unresolved = []

        def loads_of(path: str, tree: ast.Module, aliases: dict):
            """(line, source text, file or None) for each file `path` executes by path: a loader's call, or the call of
            a wrappers_of, with the call's arguments: one of the module's by its bare name, another module's as an
            attribute of the name `aliases` binds that module to."""
            module_env = env_of(tree, {"__file__": path})
            wrappers = wrappers_in(path)
            inner = {id(c) for _, calls in wrappers.values() for c in calls}

            def called(n: ast.Call, wrapper: tuple, env: dict, home_env: dict):
                fn, calls = wrapper
                params = [p.arg for p in (*fn.args.posonlyargs, *fn.args.args)]
                bound = {**{p: value(a, env) for p, a in zip(params, n.args)},
                         **{k.arg: value(k.value, env) for k in n.keywords if k.arg}}
                callee = env_of(fn, home_env, bound)
                for c in calls:
                    yield n.lineno, ast.unparse(n), value(load_path(c), callee), c

            def visit(scope: ast.AST, env: dict, chain: list):
                for n in own(scope):
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        yield from visit(n, env_of(n, env), [n, *chain])
                    elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in wrappers:
                        yield from called(n, wrappers[n.func.id], env, module_env)
                    elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and load_path(n) is None:
                        home = aliases.get(ast.unparse(n.func.value))
                        if home and n.func.attr in wrappers_in(home):
                            yield from called(n, wrappers_in(home)[n.func.attr], env,
                                              env_of(tree_of(home), {"__file__": home}))
                        else:
                            # Every other attribute call is recorded, whatever its receiver's home: what a home binds a
                            # name to, by def, assignment or import, is more than a parse can settle (#946 F5, round 5),
                            # and only calls named like a wrapper are refused, which a wrapper's rename ends (F4).
                            unresolved.append((f"{rel_of(path)}:{n.lineno}", ast.unparse(n), n.func.attr))
                    elif isinstance(n, ast.Call) and id(n) not in inner and load_path(n) is not None:
                        yield n.lineno, source_of(load_path(n), chain), value(load_path(n), env), n

            for line, text, target, call in visit(tree, module_env, [tree]):
                fn = call.func
                if target is not None and (fn.attr if isinstance(fn, ast.Attribute) else fn.id) == "load_package":
                    target = os.path.join(target, "__init__.py")
                yield line, text, target

        fenced = lambda rel: any(lint._rule_covers(n, rel) for n in lint.CONTRIBUTOR_NEVER)  # noqa: E731
        # An entry lands on the file its path's text ends in, so it cannot claim one its load does not name; a name
        # bound by several assignments is known by all of them, and each must end in it.
        for (who, text), (lands, _) in BY_PATH_LOADS.items():
            for alternative in text.split(" | "):
                joins = [c for c in ast.walk(ast.parse(alternative, mode="eval"))
                         if isinstance(c, ast.Call) and ast.unparse(c.func) == "os.path.join"]
                tail = []
                for a in reversed(joins[-1].args if joins else []):
                    if not (isinstance(a, ast.Constant) and isinstance(a.value, str)):
                        break
                    tail.insert(0, a.value)
                assert tail and lands.endswith("/".join(tail)), \
                    f"BY_PATH_LOADS ({who}, {text}): {alternative} does not land on {lands}"
        # An accepted edge is matched as a rule, so a directory target accepts every file under it.
        broad = {e for e in ACCEPTED_EDGES if not os.path.isfile(os.path.join(ROOT, e[1]))}
        assert broad == ACCEPTED_DIRECTORY_EDGES, (
            f"ACCEPTED_EDGES targets that are no single file: {sorted(broad)}; only {sorted(ACCEPTED_DIRECTORY_EDGES)} "
            "accepts a directory")
        todo = [(f"guards/{g}", os.path.join(guards_dir, g)) for g in sorted(os.listdir(guards_dir)) if g.endswith(".py")]
        todo += [(f"cli/{f} (loaded by path by the guards)", os.path.join(cli_dir, f)) for f in sorted(os.listdir(cli_dir))
                 if f.endswith(".py") and f != "fabric.py"]
        # Lint is a root too: its rules run in its process with tools/fabric on sys.path, so what they import, or load
        # by path (the carrier's roster module, alone), is lint (#941 review §2 item 1).
        rules_dir = os.path.join(fabric_dir, "lint_rules")
        todo += [("lint.py", LINT)]
        todo += [(f"lint_rules/{f}", os.path.join(rules_dir, f)) for f in sorted(os.listdir(rules_dir)) if f.endswith(".py")]
        # The one import in the closure that is not followed, because lint never runs it: memory_check.main()'s
        # --flags mode, the drain's flag phase that sends (memory_flagrun and gzmsg, jobsparts behind it). Pinned to
        # that statement: the same import anywhere else in memory_check.py, on its line too, is followed like any other.
        memory_check_py = os.path.join(fabric_dir, "memory_check.py")
        not_run = set()
        for fn in ast.parse(open(memory_check_py, encoding="utf-8").read()).body:
            if isinstance(fn, ast.FunctionDef) and fn.name == "main":
                for branch in fn.body:
                    if isinstance(branch, ast.If) and ast.unparse(branch.test) == "'--flags' in argv":
                        not_run |= {(n.lineno, n.col_offset) for n in ast.walk(branch) if isinstance(n, ast.Import)
                                    and [a.name for a in n.names] == ["memory_flagrun"]}
        assert len(not_run) == 1, "memory_check.main's --flags branch no longer imports memory_flagrun: re-judge the cut"
        walked = {path for _, path in todo}
        for _, path in todo:
            assert fenced(rel_of(path)), \
                f"{rel_of(path)} is a guard, or in the package guards load by path: CONTRIBUTOR_NEVER does not fence it"

        def no_wrapper(module: str, node: ast.ImportFrom, where: str):
            # Refuses `from module import wrapper`. loads_of judges a wrapper's call by its bare name in its own module
            # and as `module.wrapper(...)` elsewhere; a from-import binds it under a name in another module, whose bare
            # calls neither matches. A fabric loader (BY_PATH_LOADERS) passes: load_path judges it wherever it is called.
            theirs = wrappers_in(module)
            for a in node.names:
                assert a.name not in theirs or a.name in BY_PATH_LOADERS, (
                    f"{where} imports {a.name}(), which loads by path from its parameters in {rel_of(module)}: call "
                    "a loader of its own, or add it to BY_PATH_LOADERS")

        def edges_of(path: str):
            """Each file `path` executes: what its imports run, but the one cut above, and what it loads by path."""
            who = rel_of(path)
            tree = tree_of(path)
            # The name each import binds to the module it names ("" outside the tree), for loads_of's attribute calls.
            # Every home a name is bound to is kept: the map is one per file, so a second binding elsewhere in it would
            # otherwise decide what a call in another scope reaches (#946 F6).
            bindings: dict[str, set] = {}

            def bind(pairs):
                for k, f in pairs:
                    bindings.setdefault(k, set()).add(f)
            for node in ast.walk(tree):
                where = f"{who}:{getattr(node, 'lineno', 0)}"
                if isinstance(node, ast.Call) and (node.func.attr if isinstance(node.func, ast.Attribute)
                                                   else getattr(node.func, "id", None)) in ("import_module", "__import__"):
                    # An import by name is an import: a constant is resolved as one, anything else is named.
                    arg = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "name"), None)
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and not arg.value.startswith("."):
                        yield from absolute(path, arg.value, where)
                        continue
                    text = ast.unparse(arg) if arg is not None else ast.unparse(node)
                    assert (who, text) in DYNAMIC_IMPORTS, (
                        f"{where} imports {text} by name, which the walk cannot read: import a constant name, or name "
                        "it in DYNAMIC_IMPORTS with the module it imports")
                    dynamic_used.add((who, text))
                    yield from absolute(path, DYNAMIC_IMPORTS[(who, text)][0], where)
                if not isinstance(node, (ast.Import, ast.ImportFrom)):
                    continue
                if path == memory_check_py and isinstance(node, ast.Import) and (node.lineno, node.col_offset) in not_run:
                    continue
                if isinstance(node, ast.Import):
                    for a in node.names:
                        yield from absolute(path, a.name, where)
                        parts = a.name.split(".")
                        bound = {a.asname: a.name} if a.asname else {
                            ".".join(parts[:i]): ".".join(parts[:i]) for i in range(1, len(parts) + 1)}
                        bind((k, f) for k, d in bound.items() if (f := module_file(path, d)) is not None)
                elif node.level:
                    base = os.path.dirname(path)
                    for _ in range(node.level - 1):
                        base = os.path.dirname(base)
                    mod = node.module or ""
                    found = executed(base, mod) if mod else executed(base, "__init__")
                    assert found, f"{where}: the relative import of {'.' * node.level}{mod} executes no file"
                    no_wrapper(found[-1], node, where)
                    yield from found
                    yield from (f for a in node.names for f in executed(base, f"{mod}.{a.name}" if mod else a.name))
                    # A name that is no module is bound too, to None, so it still takes the name's one home away.
                    bind((a.asname or a.name, exact(base, f"{mod}.{a.name}" if mod else a.name) or None)
                         for a in node.names)
                else:
                    found = absolute(path, node.module, where)
                    if found:
                        no_wrapper(found[-1], node, where)
                    yield from found
                    yield from (f for a in node.names for f in absolute(path, f"{node.module}.{a.name}", where))
                    bind((a.asname or a.name, module_file(path, f"{node.module}.{a.name}")) for a in node.names)
            # A name bound to two homes, or also assigned or a parameter somewhere in the file, has no one home: it is
            # left out, so a wrapper's name called on it is unknown and refused, never judged against the wrong module.
            local = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            local |= {a.arg for n in ast.walk(tree) if isinstance(n, ast.arguments)
                      for a in (*n.posonlyargs, *n.args, *n.kwonlyargs, n.vararg, n.kwarg) if a is not None}
            # And what a statement binds by a string field, not a Name: def, class, except, match (#946 F6, round 5).
            local |= {n.name for n in ast.walk(tree)
                      if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler,
                                        ast.MatchAs, ast.MatchStar)) and n.name}
            local |= {n.rest for n in ast.walk(tree) if isinstance(n, ast.MatchMapping) and n.rest}
            if any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in ast.walk(tree)):
                bindings.clear()  # a star import binds names no parse can list: no alias has one home
            aliases = {k: f for k, fs in bindings.items() if len(fs) == 1 and k not in local and (f := next(iter(fs))) is not None}
            for line, text, target in loads_of(path, tree, aliases):
                if target is None:
                    assert (who, text) in BY_PATH_LOADS, (
                        f"{who}:{line} loads {text} by path, which the walk cannot compute: build it from constants and "
                        "__file__, or name it in BY_PATH_LOADS with the file it lands on")
                    loads_used.add((who, text))
                    target = os.path.join(ROOT, BY_PATH_LOADS[(who, text)][0])
                assert os.path.isfile(target), f"{who}:{line} loads {text} by path, and {rel_of(target)} is no file"
                yield os.path.normpath(target)

        while todo:
            who, path = todo.pop()
            for f in edges_of(path):
                rel = rel_of(f)
                assert fenced(rel), f"{who} imports or loads {rel}, which CONTRIBUTOR_NEVER does not fence"
                if f not in walked:
                    walked.add(f)
                    todo.append((rel, f))
        assert os.path.join(cli_dir, "table.py") in walked and os.path.join(fabric_dir, "agent_text.py") in walked, walked
        for reached in ("memory_check.py", "agentd_unit.py", os.path.join("assembler", "links.py"),
                        os.path.join("gzcoord", "carrier", "roster.py")):
            assert os.path.join(fabric_dir, reached) in walked, f"lint's walk never reached {reached}"
        assert os.path.join(fabric_dir, "memory_flagrun.py") not in walked, "the --flags cut was not applied"
        assert not fenced("tools/fabric/cli/fabric.py"), "no guard loads cli/fabric.py: it stays a contributor's"
        # Every fenced module under tools/fabric is a root as well (j1659): what a fenced module imports runs in its
        # process, so a fence that stops at the file is a fence a contributor walks round. Unlike the guards' and lint's
        # walk above, an edge out of the fence may be accepted here, in ACCEPTED_EDGES by name and with its reason, and
        # is then not followed; an entry no import still makes is stale and fails, so a justification cannot outlive
        # its edge.
        roots = sorted(path for dp, _, fs in os.walk(fabric_dir) for path in (os.path.join(dp, f) for f in fs)
                       if path.endswith(".py") and fenced(rel_of(path)))
        assert LINT in roots and os.path.join(fabric_dir, "review_brief.py") in roots, "the fenced roots were not found"
        used, seen, todo = set(), set(roots), list(roots)
        while todo:
            path = todo.pop()
            who = rel_of(path)
            for f in edges_of(path):
                rel = rel_of(f)
                if fenced(rel):
                    if f not in seen:
                        seen.add(f)
                        todo.append(f)
                    continue
                edge = [e for e in ACCEPTED_EDGES if e[0] == who and lint._rule_covers(e[1], rel)]
                assert edge, f"{who}, fenced, imports or loads {rel}, which CONTRIBUTOR_NEVER does not fence: fence it or accept the edge"
                used.update(edge)
        assert used == set(ACCEPTED_EDGES), f"accepted edges no import makes any more: {set(ACCEPTED_EDGES) - used}"
        assert homes_used == set(IMPORT_HOMES), f"IMPORT_HOMES entries no import uses any more: {set(IMPORT_HOMES) - homes_used}"
        assert loads_used == set(BY_PATH_LOADS), f"BY_PATH_LOADS entries no load makes any more: {set(BY_PATH_LOADS) - loads_used}"
        assert dynamic_used == set(DYNAMIC_IMPORTS), \
            f"DYNAMIC_IMPORTS entries no import makes any more: {set(DYNAMIC_IMPORTS) - dynamic_used}"
        names = {}
        for f in sorted(walked | seen):
            for n in set(wrappers_in(f)) - set(BY_PATH_LOADERS):
                names.setdefault(n, []).append(rel_of(f))
        hidden = {}
        for where, text, attr in unresolved:
            if attr in names:
                hidden.setdefault(attr, set()).add((where, text))
        # By wrapper name, with the modules that define it first: a name a common method shares (json.load beside a
        # wrapper named load) is answered by renaming that wrapper, which the message has to name (#946 F4, round 6).
        assert not hidden, "; ".join(
            f"{attr}() is a loader wrapper in {', '.join(names[attr])}, and {len(calls)} call(s) of that name are on a "
            f"receiver the walk does not follow to one of its defs (a module outside the tree, one without the wrapper, "
            f"or a name with no one home), so it cannot say what they load: {sorted(calls)[:5]}"
            f"{' …' if len(calls) > 5 else ''}; call the wrapper on the module an import binds, or rename it in "
            f"{', '.join(names[attr])} if those calls are another method of that name"
            for attr, calls in sorted(hidden.items()))
        # And the exception list each fenced checker reads as data, the path its POLICY names (roots_bypass.json was
        # missed by a hand-kept list). A fenced module that is gone is said, never skipped: its POLICY would drop out.
        policies = set()
        for rel in (n for n in lint.CONTRIBUTOR_NEVER if n.startswith("tools/fabric/") and n.endswith(".py")):
            assert os.path.exists(os.path.join(ROOT, rel)), f"{rel}: CONTRIBUTOR_NEVER names a module the tree lacks"
            for node in ast.parse(open(os.path.join(ROOT, rel), encoding="utf-8").read()).body:
                if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "POLICY" for t in node.targets)
                        and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
                    policies.add(node.value.value)
        assert "tools/fabric/roots_bypass.json" in policies and "tools/fabric/command-names.json" in policies, policies
        for p in sorted(policies):
            assert any(lint._rule_covers(n, p) for n in lint.CONTRIBUTOR_NEVER), \
                f"{p} is the exception list a fenced checker reads: CONTRIBUTOR_NEVER does not fence it"
        # The supply tier carves nothing hard out: no supply rule sits above
        # a never-rule, and what the guards load or the managed settings run
        # is in no supply rule (hook_entry.py GUARDS, hook_jq, the seal).
        for s in lint.CONTRIBUTOR_SUPPLY:
            assert not (s.endswith("/") and any(n.startswith(s) for n in lint.CONTRIBUTOR_NEVER)), s
            assert s not in lint.CONTRIBUTOR_NEVER, f"{s} is in both tiers"
        hooks = os.path.join(ROOT, "runtime", "claude-code", "hooks")
        entry_spec = importlib.util.spec_from_file_location(
            "fabric_hook_entry_under_test", os.path.join(ROOT, "runtime", "claude-code", "managed", "hook_entry.py"))
        hook_entry = importlib.util.module_from_spec(entry_spec)
        entry_spec.loader.exec_module(hook_entry)
        hard = [m for m, _, _ in hook_entry.GUARDS.values()] + [
            "runtime/claude-code/hooks/hook_jq.py", "runtime/claude-code/hooks/session-seal.py"]
        hard += [f"runtime/claude-code/hooks/{h}" for h in os.listdir(hooks) if "guard" in h or "fence" in h]
        # And every sibling a hard hook loads by path, as the hook runs it (#941 review §2 item 2: inbox-pipe-guard.py
        # and self-kill-guard.py run inbox-watch.py for canonical_module() and NODE_SHIM). A sibling is named by a
        # string in the hook's source, with or without its .py (inbox-pipe-guard.py appends it): any string that names
        # a file beside it counts, walked until nothing new is named.
        siblings = {f for f in os.listdir(hooks) if os.path.isfile(os.path.join(hooks, f))}
        pending = [h for h in hard if h.startswith("runtime/claude-code/hooks/") and h.endswith(".py")]
        while pending:
            src = open(os.path.join(ROOT, pending.pop()), encoding="utf-8").read()
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    for name in (node.value, node.value + ".py"):
                        rel = f"runtime/claude-code/hooks/{name}"
                        if name in siblings and name.endswith(".py") and rel not in hard:
                            hard.append(rel)
                            pending.append(rel)
        assert "runtime/claude-code/hooks/inbox-watch.py" in hard, "inbox-pipe-guard.py loads inbox-watch.py by path"
        for h in hard:
            assert not any(lint._rule_covers(s, h) for s in lint.CONTRIBUTOR_SUPPLY), f"{h} is a guard: hard"
        for s in lint.CONTRIBUTOR_SUPPLY:
            assert os.path.exists(os.path.join(ROOT, s)), f"{s}: a supply rule names a path the tree lacks"
        got = findings({**good, "paths": good["paths"] + ["policies/"]})
        assert any("rule 'policies/' reaches policies/" in f for f in got), got
        # Step B's operator/ twin of the never-list: without it a contributor claiming the moved
        # files passes as reaching nothing fenced.
        os.makedirs(os.path.join(root, "operator", "policies"), exist_ok=True)
        got = findings({**good, "paths": good["paths"] + ["operator/policies/"]})
        assert any("rule 'operator/policies/' reaches operator/policies/" in f for f in got), got
        # Each never-list instance tree has its operator/ twin since step B (#692 F8): a twin dropped would let a
        # contributor entry reach the moved definitions with no finding.
        for moved in ("identities/", "routing/", "policies/", "docs/adr/", "memory/"):
            assert moved in lint.CONTRIBUTOR_NEVER and "operator/" + moved in lint.CONTRIBUTOR_NEVER, moved
        # The carrier's pin and roster and GitHub's host keys: held by lint,
        # not only by the entry's own exclusions (review of #376, §2).
        host_keys = ("runtime/provisioning/github-host-keys", "runtime/provisioning/github-host-keys.fingerprints")
        for pinned_set in (lint.CARRIER_FENCE, host_keys):
            parent = os.path.dirname(pinned_set[0])
            os.makedirs(os.path.join(root, parent), exist_ok=True)
            fenced = {**good, "paths": good["paths"] + [parent + "/"], "excluding": excl + list(pinned_set)}
            assert findings(fenced) == [], findings(fenced)
            for pinned in pinned_set:
                got = findings({**fenced, "excluding": [e for e in fenced["excluding"] if e != pinned]})
                assert got == [f"policies/authority.json: contributors[0] (python-dev): rule '{parent}/' reaches "
                               f"{pinned}, which defines what a role is or enforces the fence (ADR-018 §5 rule 8)"], got
        # Review of #75: rules narrower than any sample file, each one a
        # definition or a guard.
        for narrow in ("identities/roles/python-dev/", "identities/roles/python-dev/charter.md",
                       "policies/githooks/commit-msg", "tools/fabric/guards/common.py",
                       "tools/fabric/lint_rules/", "tools/fabric/lint_rules/docs.py",
                       "identities/roles/catalog.json", "routing/effort.json",
                       # Re-review of #75: what registers the hooks, the
                       # workspace prompt, the suite runner.
                       "runtime/claude-code/workspace/settings.json", "runtime/claude-code/workspace/CLAUDE.md",
                       "runtime/claude-code/", "tests/run.py", "tools/fabric/review_brief.py",
                       "bin/fabric-review"):
            got = findings({**good, "paths": [narrow]})
            assert any(f"rule {narrow!r} reaches" in f for f in got), (narrow, got)
        got = findings({**good, "excluding": excl + ["tools/fabric/guards/x.py"],
                        "paths": ["tools/"]})
        assert not any("reaches tools/fabric/guards/" in f for f in got), "an exclusion covering the prefix suffices"
        got = findings({**good, "excluding": [e for e in excl if e != "tools/fabric/guards/"] + ["tools/fabric/guards/x.py"]})
        assert any("reaches tools/fabric/guards/" in f for f in got), "an exclusion of one file under it does not"
        got = findings({**good, "paths": [""]})
        assert any("not a whole entry" in f for f in got), got
        # The supply tier (A 2026-11-07): a `paths` rule above a supply path
        # must exclude it, one inside is told to name it under `supplies`,
        # and a `supplies` rule outside the tier is refused.
        got = findings({**good, "excluding": [e for e in excl if e != "tools/fabric/bootstrap.py"]})
        assert any("rule 'tools/' reaches tools/fabric/bootstrap.py, a supply path" in f for f in got), got
        # …and is never told it reached the fence (review of #501, F1).
        assert not any("bootstrap.py" in f and "enforces the fence" in f for f in got), got
        got = findings({**good, "paths": good["paths"] + ["tools/fabric/bootstrap.py"]})
        assert any("name it under `supplies`" in f for f in got), got
        write(os.path.join(root, "tools", "fabric", "bootstrap.py"), "")
        write(os.path.join(root, "runtime", "claude-code", "hooks", "statusline.sh"), "")
        supplying = {**good, "supplies": ["tools/fabric/bootstrap.py", "runtime/claude-code/hooks/statusline.sh"]}
        assert findings(supplying) == [], findings(supplying)
        for outside_tier in ("tools/fabric/guards/common.py", "runtime/claude-code/hooks/review-fence.py",
                             "runtime/claude-code/hooks/", "tools/fabric/"):
            got = findings({**supplying, "supplies": [outside_tier]})
            assert any(f"supplies rule {outside_tier!r} is outside the supply tier" in f for f in got), (outside_tier, got)
        got = findings({**good, "supplies": "tools/fabric/bootstrap.py"})
        assert any("not a whole entry" in f for f in got), got
        got = findings({**good, "role": ["python-dev"]})
        assert any("not a whole entry" in f for f in got), got
        got = findings({**good, "role": "web-dev"})
        assert any("not in identities/roles/catalog.json" in f for f in got), got
        got = findings({**good, "role": "fabric-coordinator"})
        assert any("the owner role needs no entry" in f for f in got), got
        write(OP(root, "identities", "roles", "catalog.json"), "{")
        got = findings(good)
        assert any("catalog.json: unreadable" in f for f in got), got
        write(OP(root, "policies", "authority.json"), json.dumps({"contributors": {"role": "x"}}))
        assert lint.contributor_findings(root) == ["policies/authority.json: `contributors` is not a list"]


def case_no_tracked_path_shadows_a_fenced_or_stdlib_module() -> None:
    """ADR-018 §5 rule 8 (review of #941, §2 item 1): tracked bytecode anywhere, or a tracked path Python would
    import in place of a fenced module of CONTRIBUTOR_NEVER, or of the standard library's at a directory fenced code
    puts first, is a finding, judged from the listing alone, one per path; the fabric's own tree has none."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    planted = {
        "tools/fabric/cli/checks/__init__.py": "in place of tools/fabric/cli/checks.py",
        "tools/fabric/agent_text/__init__.py": "in place of tools/fabric/agent_text.py",
        "tools/fabric/hidden_unicode.cpython-314-x86_64-linux-gnu.so": "in place of tools/fabric/hidden_unicode.py",
        "tools/fabric/ast.py": "standard library",
        "tools/fabric/guards/json/__init__.py": "standard library",
        "tests/os.pyc": "bytecode",
        "tools/fabric/cli/__pycache__/checks.cpython-314.pyc": "bytecode",
        "runtime/deep/x.pyc": "bytecode",
    }
    near = ("tools/fabric/agent_text.py", "tools/fabric/roots_bypass.json", "tools/fabric/control/queue.py",
            "tools/fabric/agent_text_helpers.py", "tools/fabric/ast/notes.md", "operator/policies/authority.json",
            "runtime/deep/x.pyo", "tools/__pycache__/notes.txt")
    with tempfile.TemporaryDirectory() as root:
        for p in (*planted, *near):
            write(os.path.join(root, p), "x\n")
        subprocess.run(["git", "-C", root, "init", "-q"], check=True, env=git_env())
        subprocess.run(["git", "-C", root, "add", "-A", "-f"], check=True, env=git_env())
        got = lint.import_shadow_findings(root)
        for p, said in planted.items():
            assert any(f.startswith(f"{p}: ") and said in f for f in got), (p, got)
        assert len(got) == len(planted), got
    got = lint.import_shadow_findings(ROOT)
    assert got == [], got


def case_the_drain_holder_is_one_of_the_holders() -> None:
    """ADR-034 §7 step 3 (A 2026-12-22): `drain_holder` absent is every holder; present, it must be a login among
    `holders`, so an account change that drops the holder is said by lint, not by a week with no drain."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        def findings(definitions: dict) -> list[str]:
            write(OP(root, "policies", "authority.json"), json.dumps({"role_definitions": definitions}))
            return lint.drain_holder_findings()

        base = {"role": "fabric-coordinator", "holders": ["alpha", "beta"]}
        assert findings(base) == [], "no drain_holder: every holder collects, nothing to say"
        assert findings({**base, "drain_holder": "beta"}) == []
        got = findings({**base, "drain_holder": "gamma"})
        assert got and "'gamma' is not among its holders" in got[0], got
        got = findings({**base, "holders": ["alpha"], "drain_holder": "beta"})
        assert got and "'beta' is not among its holders" in got[0], "the account change the rule exists for"
        for bad in ("", None, ["beta"]):
            got = findings({**base, "drain_holder": bad})
            assert got and "is not a login" in got[0], (bad, got)
        write(OP(root, "policies", "authority.json"), "{")
        assert lint.drain_holder_findings() == [], "not JSON is contributor_findings' to say, once"

def case_the_fallback_validator_agrees_with_jsonschema() -> None:
    """On the pinned interpreter (standard library only) the structural
    fallback is the validator: each keyword it claims gives jsonschema's
    verdict on a planted pass and a planted fail, and a schema using a
    keyword it does not check is refused by name."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    cases = [
        ({"type": "object", "propertyNames": {"pattern": "^[a-z]+$"}}, {"ok": 1}, {"Bad": 1}),
        ({"type": "object", "minProperties": 1}, {"a": 1}, {}),
        ({"const": "x"}, "x", "y"),
        ({"oneOf": [{"type": "string"}, {"type": "integer"}]}, "s", 1.5),
        # anyOf, unlike oneOf, holds when more than one branch matches.
        ({"anyOf": [{"type": "integer"}, {"type": "number"}]}, 1, "s"),
        ({"type": "object", "patternProperties": {"^n_": {"type": "integer"}}}, {"n_a": 1}, {"n_a": "s"}),
        ({"type": "array", "minItems": 1, "maxItems": 2}, [1], []),
        ({"type": "array", "maxItems": 1}, [1], [1, 2]),
        ({"type": "string", "minLength": 2, "maxLength": 3}, "abc", "a"),
        ({"type": "string", "maxLength": 2}, "ab", "abc"),
        ({"type": "integer", "minimum": 1, "maximum": 3}, 2, 0),
        ({"type": "integer", "maximum": 3}, 3, 4),
        ({"if": {"properties": {"k": {"const": "a"}}}, "then": {"required": ["x"]}, "else": {"required": ["y"]}},
         {"k": "a", "x": 1}, {"k": "a", "y": 1}),
        ({"if": {"properties": {"k": {"const": "a"}}}, "then": {"required": ["x"]}, "else": {"required": ["y"]}},
         {"k": "b", "y": 1}, {"k": "b", "x": 1}),
        # Review of #77: Python's True == 1 is not JSON's, and both kinds of
        # property schema apply to one key.
        ({"const": 1}, 1, True),
        ({"const": False}, False, 0),
        ({"enum": [1, 2]}, 2, True),
        ({"type": "integer"}, 1.0, True),
        ({"type": "number"}, 0.5, False),
        ({"properties": {"a": {"type": "string"}}, "patternProperties": {"^a": {"minLength": 3}}}, {"a": "xyz"}, {"a": "x"}),
        # Re-review of #77: 1 and 1.0 are one value to JSON; true and 1 are two.
        ({"uniqueItems": True}, [1, True], [1, 1.0]),
    ]
    try:
        import jsonschema  # type: ignore
    except ImportError:
        jsonschema = None
    for schema, good, bad in cases:
        assert lint._structural_check(schema, good, "w") == [], (schema, good)
        assert lint._structural_check(schema, bad, "w") != [], (schema, bad)
        if jsonschema is not None:
            v = jsonschema.Draft202012Validator(schema)
            assert v.is_valid(good) and not v.is_valid(bad), ("jsonschema disagrees with the case", schema)
    assert set(k for schema, _, _ in cases for k in schema) <= lint.SCHEMA_KEYWORDS
    with tempfile.TemporaryDirectory() as root:
        g = lambda *a: subprocess.run(["git", "-C", root, *a], check=True, capture_output=True, env=git_env())
        write(os.path.join(root, "x.schema.json"),
              json.dumps({"type": "object", "properties": {"n": {"type": "integer", "multipleOf": 2}}}))
        g("init", "-q")
        g("add", "-A")
        got = lint.schema_keyword_findings(root)
        assert any("'multipleOf' is not checked without jsonschema" in f for f in got), got
        assert not any("'type'" in f or "'n'" in f for f in got), ("a property name is not a keyword", got)


def case_the_python_pin_is_checkable_and_what_ci_runs() -> None:
    """runtime/python.json names a version, https URLs that name it, 64-hex
    hashes; CI's matrix carries its minor version."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    good = {"python": "3.13.15", "release": "r", "builds": {"x86_64": {"url": "https://h/cpython-3.13.15%2Br-x.tgz", "sha256": "a" * 64}}}
    with tempfile.TemporaryDirectory() as root:
        write(os.path.join(root, ".github", "workflows", "ci.yml"), "          - { section: python, python: '3.13', node: '22' }\n")
        def got(doc):
            write(os.path.join(root, "runtime", "python.json"), json.dumps(doc))
            return lint.python_pin_findings(root)
        assert got(good) == [], got(good)
        assert any("must be https" in f for f in got({**good, "builds": {"x86_64": {**good["builds"]["x86_64"], "url": "http://h/3.13.15"}}}))
        assert any("64 hex" in f for f in got({**good, "builds": {"x86_64": {**good["builds"]["x86_64"], "sha256": "xyz"}}}))
        assert any("does not name Python" in f for f in got({**good, "python": "3.13.16"}))
        assert any("does not name Python" in f for f in got({**good, "python": "3.13.1"})), "3.13.1 is not 3.13.15's prefix match"
        wheel = {"name": "Brotli", "version": "1.2.1", "url": "https://h/brotli-1.2.1-cp313-x.whl", "sha256": "b" * 64}
        def with_wheel(**w):
            return {**good, "imports": ["brotli"], "builds": {"x86_64": {**good["builds"]["x86_64"], "wheels": [{**wheel, **w}]}}}
        assert any("a pinned wheel is a third-party package" in f for f in got(with_wheel())), got(with_wheel())
        assert got(good) == [] or not any("third-party" in f for f in got(good)), "no wheel, no such finding"
        assert any("an https .whl" in f for f in got(with_wheel(url="http://h/brotli.whl")))
        assert any("an https .whl" in f for f in got(with_wheel(url="https://h/brotli.tar.gz")))
        assert any("wheel Brotli: the sha256 must be 64 hex" in f for f in got(with_wheel(sha256="")))
        assert any("needs a name and a version" in f for f in got(with_wheel(version="")))
        assert any("imports must be a list" in f for f in got({**with_wheel(), "imports": "brotli"}))
        os.remove(os.path.join(root, "runtime", "python.json"))
        write(os.path.join(root, "tools", "fabric", "python_pin.py"), "")
        assert any("runtime/python.json: missing" in f for f in lint.python_pin_findings(root))
        assert any("not a 3.x.y" in f for f in got({**good, "python": "3.13"}))
        assert any("no matrix leg on Python 3.14" in f for f in got({**good, "python": "3.14.0",
                   "builds": {"x86_64": {"url": "https://h/cpython-3.14.0+r", "sha256": "a" * 64}}}))


def case_the_fabrics_own_claude_settings_are_the_workspace_template() -> None:
    """agent-fabric's .claude/settings.json is the workspace template with
    the root at $CLAUDE_PROJECT_DIR: a hand edit or a template change not
    re-rendered is a finding."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        write(os.path.join(root, "runtime", "claude-code", "workspace", "settings.json"),
              json.dumps({"_comment": "c", "statusLine": {"type": "command", "command": "bash \"$AGENT_FABRIC_ROOT/s.sh\""}}))
        assert any("not runtime/claude-code/workspace/settings.json rendered" in f for f in lint.fabric_settings_findings(root))
        spec2 = importlib.util.spec_from_file_location("fs_under_test", os.path.join(os.path.dirname(LINT), "fabric_settings.py"))
        fs = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(fs)
        rendered = fs.render(root)
        assert '"$CLAUDE_PROJECT_DIR/s.sh' in rendered and "_comment" not in rendered, rendered
        write(os.path.join(root, ".claude", "settings.json"), rendered)
        assert lint.fabric_settings_findings(root) == []
        write(os.path.join(root, ".claude", "settings.json"), rendered.replace("s.sh", "other.sh"))
        assert lint.fabric_settings_findings(root), "a hand edit is a finding"


def case_a_projects_claude_settings_reach_the_fabric_from_any_worktree() -> None:
    """fabric_settings.py --project: a managed project's copy reaches the
    fabric through ${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}, never
    $CLAUDE_PROJECT_DIR/../agent-fabric (a worktree not beside the fabric
    asked on every Bash call, j162); the project's own keys survive, the
    template's hooks replace its stale ones."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fs_project_under_test", os.path.join(os.path.dirname(LINT), "fabric_settings.py"))
    fs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fs)
    with tempfile.TemporaryDirectory() as root:
        write(os.path.join(root, "runtime", "claude-code", "workspace", "settings.json"),
              json.dumps({"_comment": "c", "env": {"A": "1"}, "statusLine": {"type": "command", "command": "$AGENT_FABRIC_ROOT/sl.sh"},
                          "hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": "bash \"$AGENT_FABRIC_ROOT/g.sh\""}]}]}}))
        stale = json.dumps({"enabledPlugins": {"p": True}, "env": {"B": "2", "A": "0"},
                            "statusLine": {"type": "command", "command": "own.sh"},
                            "hooks": {"PreToolUse": [{"hooks": [{"type": "command",
                                                                 "command": "bash \"$CLAUDE_PROJECT_DIR/../agent-fabric/g.sh\""}]}]}})
        got = json.loads(fs.render_project(stale, root))
        cmd = got["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        assert cmd == 'bash "${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}/g.sh"', cmd
        assert got["enabledPlugins"] == {"p": True} and got["env"] == {"B": "2", "A": "1"}, got
        assert got["statusLine"]["command"] == "${AGENT_FABRIC_ROOT:-$HOME/projects/agent-fabric}/sl.sh", got["statusLine"]
        assert json.loads(fs.render_project(None, root))["hooks"] == got["hooks"], "no file renders the hooks alone"
        assert fs.render_project(fs.render_project(stale, root), root) == fs.render_project(stale, root), "idempotent"
        try:
            fs.render_project("[]", root)
        except ValueError:
            pass
        else:
            raise AssertionError("a non-object settings file is refused, not replaced")
        import contextlib
        import io
        fs.FABRIC = root
        proj = os.path.join(root, "d")
        os.makedirs(os.path.join(proj, ".git"))
        target = os.path.join(proj, ".claude", "settings.json")

        def run(*args):
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                return fs.main(list(args)), err.getvalue()
        write(target, stale)
        assert run("--project", proj, "--check")[0] == 1, "drift"
        assert run("--project", proj, "--write")[0] == 0
        assert run("--project", proj, "--check")[0] == 0, "written, then clean"
        write(target, "[]")
        code, err = run("--project", proj, "--check")
        assert code == 2 and target in err, ("non-object file", code, err)
        write(target, json.dumps({"env": []}))
        code, err = run("--project", proj, "--write")
        assert code == 2 and target in err, ("non-dict env", code, err)
        write(target, "{")
        code, err = run("--project", proj, "--check")
        assert code == 2 and target in err, ("malformed JSON", code, err)
        # A shared event's own group is dropped as surely as a foreign event; the template's own
        # group in the sibling form is not a loss.
        mine = {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}
        for flag, want_code in (("--check", 1), ("--write", 0)):
            write(target, json.dumps({"hooks": {"Own": [], "PreToolUse": [mine, json.loads(stale)["hooks"]["PreToolUse"][0]]},
                                      "statusLine": "x"}))
            code, err = run("--project", proj, flag)
            assert code == want_code, (flag, code, err)
            assert 'hook event "Own"' in err and "statusLine" in err, (flag, err)
            assert 'hook group under "PreToolUse"' in err and "echo mine" in err, (flag, err)
            assert err.count("hook group under") == 1, (flag, "the template's own group is no loss", err)
        ghost = os.path.join(root, "ghost")
        assert run("--project", ghost, "--write")[0] == 2 and not os.path.exists(ghost), "no DIR is made"
        # An existing directory with no .git: the half of the guard a missing DIR does not reach.
        plain = os.path.join(root, "plain")
        os.makedirs(plain)
        code, err = run("--project", plain, "--write")
        assert code == 2 and plain in err and os.listdir(plain) == [], ("a directory that is no working copy", code, err)
        assert run("--project", "", "--write")[0] == 2 and not os.path.exists(os.path.join(root, ".claude")), \
            "an empty DIR is refused, never read as fabric mode"

        def write_bytes(path, data):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
        write_bytes(target, b"\xff\xfe{}")
        code, err = run("--project", proj, "--check")
        assert code == 2 and target in err, ("a non-UTF-8 project file is a named refusal, not drift", code, err)
        own = os.path.join(root, ".claude", "settings.json")
        write_bytes(own, b"\xff{")
        code, err = run("--check")
        assert code == 1 and own in err, ("fabric mode reports a non-UTF-8 file as drift, naming it", code, err)
        assert run("--write")[0] == 0 and json.loads(open(own, encoding="utf-8").read()), "--write repairs it"
        write(target, "{}")
        write(os.path.join(root, "runtime", "claude-code", "workspace", "settings.json"), "{")
        code, err = run("--project", proj, "--check")
        assert code == 2 and "workspace/settings.json" in err, (code, err)


def case_project_tools_are_declared_and_never_retired() -> None:
    """projects/registry.json `tools` (bin/fabric-tools): each entry well formed,
    and a fabric cleanup (runtime/claude-code/retire-*.py RETIRED) never names a
    declared tool — the Doppler CLI was once taken from every account so."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root, operator_at(root):
        write(OP(root, "identities", "roles", "catalog.json"), json.dumps({"roles": [{"id": "flutter-dev"}]}))
        good = {"name": "doppler", "proof": "doppler --version", "why": "w", "where": "host", "optional": True}

        def findings(tools, retired=None, spelling="RETIRED = {!r}\n"):
            write(OP(root, "projects", "registry.json"),
                  json.dumps({"projects": {"p": {"tools": tools}}}))
            script = os.path.join(root, "runtime", "claude-code", "retire-x.py")
            if retired is None:
                if os.path.exists(script):
                    os.remove(script)
            else:
                write(script, spelling.format(retired))
            return lint.project_tools_findings(root)
        assert findings([good]) == [], findings([good])
        assert findings([{**good, "roles": ["flutter-dev"]}]) == []
        got = findings([{"name": "x", "proof": "x '", "where": "moon", "roles": ["nobody"], "optional": "yes"}])
        for needle in ("why missing", "where is 'moon'", "roles must be", "optional is not", "not a command line"):
            assert any(needle in f for f in got), (needle, got)
        assert findings([good], (".config/agent-fabric/secrets-source",)) == []
        got = findings([good], (".doppler", ".local/bin/doppler"))
        assert len(got) == 2 and all("a tool a project declares" in f for f in got), got
        got = findings([good], (".doppler",), "RETIRED: tuple[str, ...] = {!r}\n")
        assert len(got) == 1 and "a tool a project declares" in got[0], ("an annotated RETIRED is checked too", got)
        got = findings([good], ".doppler", "BASE = ({!r},)\nRETIRED = BASE + ()\n")
        assert len(got) == 1 and "not a literal" in got[0], ("a computed RETIRED is refused, never skipped", got)
        got = findings([good], ".doppler", "RETIRED = ()\nRETIRED += ({!r},)\n")
        assert any("not a literal" in f for f in got), ("an augmented RETIRED is refused, never skipped", got)


def case_locales_carry_the_same_files() -> None:
    """Every locale of a role carries what any other has; the dictionary
    is matched by role, each named by its own tag (the owner, 2026-10-07)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    with tempfile.TemporaryDirectory() as root:
        role = os.path.join(root, "role")
        for suffix, tag in (("ru", "ru-RU"), ("ge", "ka-GE")):
            write(os.path.join(role, "locale", suffix, "locale.json"), json.dumps({"tag": tag}))
            write(os.path.join(role, "locale", suffix, "team.md"), "x")
        write(os.path.join(role, "locale", "ru", "ru-RU.json"), "{}")
        write(os.path.join(role, "locale", "ru", "brief.md"), "x")
        got = lint.locale_alignment_findings("demo", role)
        assert len(got) == 2 and all("/ge/" in g for g in got), got
        assert any("dictionary" in g and "ru has" in g for g in got), got
        assert any("brief.md" in g for g in got), got
        write(os.path.join(role, "locale", "ge", "ka-GE.json"), "{}")
        write(os.path.join(role, "locale", "ge", "brief.md"), "x")
        assert lint.locale_alignment_findings("demo", role) == [], "aligned: clean"
        write(os.path.join(role, "locale", "ge", "worker.md"), "x")
        got = lint.locale_alignment_findings("demo", role)
        assert got and "/ru/" in got[0] and "worker.md" in got[0], "either direction"



def case_the_source_locale_translates_nothing() -> None:
    """An en-US locale is the fleet's source: it carries locale.json alone,
    asks no translation of the others, and its English text is in its
    locale (the owner, 2026-10-07: language-culture-en)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fabric_lint_under_test", LINT)
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    english = {"tag": "en-US", "timezone": "Asia/Tbilisi",
               "brave": {"country": "ALL", "label": "second index", "tool_description": "Global web search."}}
    with tempfile.TemporaryDirectory() as root:
        role = os.path.join(root, "role")
        write(os.path.join(role, "locale", "ru", "locale.json"), json.dumps({"tag": "ru-RU"}))
        write(os.path.join(role, "locale", "ru", "team.md"), "x")
        write(os.path.join(role, "locale", "en", "locale.json"), json.dumps(english))
        assert lint.locale_alignment_findings("demo", role) == [], "en asks nothing, and is asked nothing"
        write(os.path.join(role, "locale", "en", "team.md"), "x")
        got = lint.locale_alignment_findings("demo", role)
        assert len(got) == 1 and "/en/" in got[0] and "translates nothing" in got[0], got
        os.remove(os.path.join(role, "locale", "en", "team.md"))
        assert lint.locale_file_findings("demo", role) == [] or not any(
            "/en/" in f for f in lint.locale_file_findings("demo", role)), lint.locale_file_findings("demo", role)
        # The same English text in a translated locale is not in that locale.
        write(os.path.join(role, "locale", "ru", "locale.json"), json.dumps({**english, "tag": "ru-RU"}))
        got = lint.locale_file_findings("demo", role)
        assert any("/ru/" in f and "not in the locale" in f for f in got), got
        write(os.path.join(role, "locale", "en", "locale.json"), json.dumps({**english, "reminder": "Think in English"}))
        assert any("/en/" in f and "reminder in the source locale" in f
                   for f in lint.locale_file_findings("demo", role))


def case_one_section_over_budget_warns_its_author() -> None:
    """An over-budget slice of one section with an origin is one memory only its author can split: a warning naming
    each author's address, exit 0. Two sections, or none named, stay a finding (j447, owner 2026-12-22). Kills: the
    warning widened to several sections, to none, to a fenced heading counted, or to a slice with no author, no host
    or the assembler's placeholder origin; the author unnamed; or the finding kept."""
    origin = ('origin:\n  - agent: "web-dev-07"\n    host: "host-a"\n'
              '  - agent: "web-dev-07"\n    host: "host-a"\n  - agent: "web-dev-09"\n    host: "host-b"\n')
    filler = ("A claim with provenance, long enough to pass the slice budget. " * 200) + "\n"
    one = SLICE.replace("derived_from:", origin + "derived_from:").replace(
        "A claim with provenance.\n", "## One claim\n\n" + filler)
    two = one.replace(filler, filler[: len(filler) // 2] + "\n## Another claim\n\n" + filler[len(filler) // 2:])
    authorless = SLICE.replace("A claim with provenance.\n", "## One claim\n\n" + filler)
    headless = one.replace("## One claim\n\n", "")
    hostless = one.replace('    host: "host-a"\n', "").replace('    host: "host-b"\n', "")
    # the assembler's placeholders for what it could not attribute (assembler.core.origin_of_row), each alone
    no_agent = authorless.replace("derived_from:", 'origin:\n  - agent: "unresolved"\n    host: "host-a"\nderived_from:')
    no_host = authorless.replace("derived_from:", 'origin:\n  - agent: "web-dev-07"\n    host: "unknown"\nderived_from:')
    fenced = one.replace(filler, filler + "```\n## not a section\n```\n")
    entry = f"- [`{F}memory/domains/web-dev/domain/big.md`]({F}memory/domains/web-dev/domain/big.md) — A well-formed slice, shaped like the real ones\n"
    with tempfile.TemporaryDirectory() as root:
        fabric = make_base(root)
        write(proj(fabric, "INDEX.md"), index_for(entry))
        write(dom(fabric, "domain", "big.md"), one)
        code, out = run_lint(fabric)
        warned = [ln for ln in out.splitlines() if "domain/big.md" in ln and "exceeds the" in ln]
        assert code == 0 and len(warned) == 1 and "warning:" in warned[0], out
        assert "only its author (host-a/web-dev-07, host-b/web-dev-09) can split it" in warned[0], warned
        write(dom(fabric, "domain", "big.md"), fenced)
        code, out = run_lint(fabric)
        assert code == 0 and "budget in its one section" in out, f"a heading in a fence is no section:\n{out}"
        for text, why in ((two, "two sections"), (authorless, "no origin"), (headless, "no section"),
                          (hostless, "no host"), (no_agent, "the assembler's unresolved agent"),
                          (no_host, "the assembler's unknown host")):
            write(dom(fabric, "domain", "big.md"), text)
            code, out = run_lint(fabric)
            assert code == 1 and "domain/big.md: ~" in out and "budget; split the slice" in out, f"{why}:\n{out}"


def main() -> int:
    cases = [
        case_clean_base_passes,
        case_locales_carry_the_same_files,
        case_project_tools_are_declared_and_never_retired,
        case_the_source_locale_translates_nothing,
        case_decision_records_are_lint_findings,
        case_bash_is_a_forwarder_or_on_the_allowlist,
        case_a_base_before_step_a_holds_the_allowlist_at_policies,
        case_arm_boundary_cases_only_leave_retired,
        case_arm_boundary_history_reads_a_base_from_before_the_move,
        case_arm_boundary_history_reads_the_stored_layout_with_an_operator_outside,
        case_arm_boundary_history_reads_the_operator_repository_after_step_d,
        case_arm_direct_block,
        case_every_registered_project_declares_an_arm_json,
        case_every_registered_project_declares_a_gzcoord_config,
        case_a_cited_fabric_document_must_resolve,
        case_a_cited_operator_record_resolves_in_the_operator_tree,
        case_a_cited_operator_record_is_a_finding_while_the_engine_keeps_operator,
        case_a_committed_agent_key_needs_its_lineage,
        case_a_committed_agent_source_may_not_pin_effort,
        case_index_description_drift_is_caught,
        case_a_sibling_working_copy_is_linted_unasked,
        case_index_lists_domain_slices,
        case_project_index_needs_no_fabric_coordinator_domain_slice,
        case_agent_fabrics_own_index_still_needs_fabric_coordinators_domain_slice,
        case_an_index_links_the_operators_files_through_its_clone_or_the_old_way,
        case_a_bound_project_without_a_fabric_coordinator_directory_is_not_asked_to_index_its_domain,
        case_fabric_ref_is_one_full_commit_id,
        case_quoted_description_round_trips,
        case_the_callers_operator_is_not_part_of_a_fixture,
        case_instance_files_are_read_from_the_operator_tree,
        case_presence_is_judged_in_the_tree_the_file_is_read_from,
        case_read_tree_listing_and_its_two_edges,
        case_payload_is_exempt,
        case_hygiene_still_runs_over_payload,
        case_secrets_are_refused_by_shape,
        case_a_projects_own_name_is_held_to_its_own_set,
        case_an_own_scoped_name_is_refused_in_its_own_projects_corpus_only,
        case_a_persons_name_is_refused_everywhere,
        case_slices_are_still_linted,
        case_one_derived_from_set_twice_is_refused,
        case_one_section_over_budget_warns_its_author,
        case_a_stale_section_is_a_warning_never_a_finding,
        case_a_dead_link_is_a_warning_never_a_finding,
        case_a_section_a_slice_names_and_its_target_lacks_is_a_warning_never_a_finding,
        case_a_cue_in_another_script_is_refused,
        case_exemption_is_anchored_at_the_role_root,
        case_payload_shape_is_asserted,
        case_index_need_not_list_payload,
        case_authored_classes_only_in_identities,
        case_brief_is_identity_too,
        case_prompt_templates_are_linted,
        case_knowledge_not_in_identities,
        case_taxonomy_roles_are_catalogued,
        case_domain_bound_by_an_unseen_project_is_not_judged,
        case_locale_translation_is_a_charter_with_a_digest,
        case_translation_lag_is_reported,
        case_a_locale_charter_needs_every_shared_piece_in_that_locale,
        case_locale_brief_translates_like_the_charter,
        case_locale_worker_shape_and_hygiene,
        case_protected_tokens_must_match,
        case_each_translation_names_its_source_and_lags_when_it_moves,
        case_harness_translation_shape_digest_and_tokens,
        case_harness_source_shape,
        case_prompt_templates_carry_their_placeholders,
        case_locale_file_shape,
        case_i18n_dictionary_is_complete_and_keeps_its_identifiers,
        case_non_latin_translation_budget_is_stricter,
        case_model_profiles_layered_file_passes,
        case_model_profiles_cheap_review_is_refused,
        case_model_profiles_agents_are_logins,
        case_model_profiles_unknown_role_is_refused,
        case_model_profiles_schema_is_enforced,
        case_model_profiles_without_an_engine_column_are_not_judged_on_it,
        case_model_profiles_take_an_openai_layer_for_the_review_only,
        case_the_repository_is_one_license,
        case_every_client_with_a_project_names_a_settings_repository,
        case_every_project_names_a_defined_client,
        case_a_generic_file_names_no_managed_project_but_the_fence,
        case_the_operator_is_the_fabrics_own_name,
        case_the_engine_lists_stay_fenced,
        case_a_registry_with_projects_and_no_clients_is_a_finding,
        case_the_class_list_a_reader_sees_is_the_real_one,
        case_a_skill_carries_rules_not_occasions,
        case_the_host_registry_is_one_host_per_id_and_placements_are_known,
        case_the_agentd_unit_has_one_exec_start_that_runs_the_control_agent,
        case_a_bound_and_held_role_is_not_a_candidate,
        case_a_moved_path_link_points_at_the_operators_copy_and_nowhere_else,
        case_a_managed_projects_name_stays_out_of_generic_files,
        case_review_lenses_are_named_described_and_bounded,
        case_a_dollar_anchored_pattern_is_not_called_with_match,
        case_a_dollar_anchored_pattern_in_code_ruff_excludes_is_not_ours,
        case_a_dollar_anchored_pattern_is_followed_across_imports,
        case_a_dollar_anchored_pattern_in_every_shape_and_scope,
        case_a_dollar_anchored_pattern_in_nested_scopes,
        case_a_dollar_anchored_pattern_through_classes_and_rebinding,
        case_a_dollar_anchored_pattern_follows_source_order,
        case_the_read_tree_of_an_exported_operator_nested_in_the_checkout,
        case_a_contributor_entry_never_reaches_a_definition,
        case_the_drain_holder_is_one_of_the_holders,
        case_no_tracked_path_shadows_a_fenced_or_stdlib_module,
        case_the_fallback_validator_agrees_with_jsonschema,
        case_the_python_pin_is_checkable_and_what_ci_runs,
        case_the_fabrics_own_claude_settings_are_the_workspace_template,
        case_a_projects_claude_settings_reach_the_fabric_from_any_worktree,
    ]
    failures = 0
    for case in cases:
        try:
            case()
            print(f"  ok   {case.__name__}")
        except AssertionError as exc:
            failures += 1
            print(f"  FAIL {case.__name__}: {exc}")
    print(f"\n{len(cases) - failures}/{len(cases)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
