#!/usr/bin/env python3
"""tools/fabric/lint.py

>>> help
Guard the committed corpus the way the contract validators guard the
wire surface.

    tools/fabric/lint.py                 # lints this agent-fabric checkout
    tools/fabric/lint.py --fabric PATH

The corpus is written by tools and read by sessions, so the failures
worth catching are the quiet ones: an index that no longer matches the
slices it points at, a slice that grew past what a session can afford to
load, provenance that points at nothing, or content that should never
have been committed at all.

Checks:
  schemas    the role catalogue, every project taxonomy, the routing
             capability column and profiles, and every slice's
             frontmatter validate
  identity   every role directory is catalogued; charter, brief and recall
             are the only authored classes; payload is well-shaped
  index      every (project, role) index lists every slice the role has —
             its domain slices (fabric-coordinator's only in agent-fabric's
             own index), its project slices, its charter and recall,
             its shared slices — and every index line resolves
  budgets    no slice exceeds its token budget
  shared     a shared slice really is shared (two or more owners)
  profiles   every review-grade gate in routing/profiles.json holds, and
             every role row names a catalogued role
  switch     routing/policies/account-switch.json has its schema's shape and
             passes the judge the switch controller runs (ADR-052 §5 rule 10)
  hygiene    no person's name (people by role: the CEO, the owner, an
             agent by its login — policies/hygiene.json), no city or
             country names, no external project names (each project's
             .agent-fabric/hygiene.json), no credentials, no non-English
             prose; no address, home or scratch path, share link or
             personal GitHub owner (tools/fabric/hygiene-generic.json, with
             or without an operator)
  hashed     no managed project, repository or listed name in the engine's
             generic files and prompt sections, judged by its hash in
             tools/fabric/hygiene-hashes.json, with or without an operator
  agentd     runtime/control/agent-fabric-agentd.service has one ExecStart,
             and it runs tools/fabric/control/agentd.py
  prompt     the launch-prompt sections (identities/prompt/) exist, carry
             the {role} placeholder, are hygiene-clean and within budget

Exit 0 clean, 1 on findings, 2 on usage error. Uses jsonschema when it is
importable and falls back to a built-in structural check otherwise, so a
clean machine can still run it.
<<< help
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from collections import defaultdict
from typing import Any

# The rule modules, a package loaded BY PATH as fabric_lint_rules, as
# launch.py loads its parts: lint runs as a script and as a module the tests
# load under another name, and a directory on sys.path would let a fixture
# fabric answer for its imports. A second lint.py in one process loads its
# own parts, never the first one's from sys.modules: the cached package is
# dropped first.
for _name in [n for n in sys.modules if n == "fabric_lint_rules" or n.startswith("fabric_lint_rules.")]:
    del sys.modules[_name]
_spec = importlib.util.spec_from_file_location(
    "fabric_lint_rules", os.path.join(os.path.dirname(os.path.realpath(__file__)), "lint_rules", "__init__.py"),
    submodule_search_locations=[os.path.join(os.path.dirname(os.path.realpath(__file__)), "lint_rules")])
sys.modules["fabric_lint_rules"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sys.modules["fabric_lint_rules"])
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import roots  # noqa: E402
# Every name the parts define, from here as before: tests and the memory-write
# hook reach them as lint.<name>.
from fabric_lint_rules.base import layout, workingcopy  # noqa: E402, F401
from fabric_lint_rules.base import FRONTMATTER_RE, PAYLOAD_DIRS, _git, _tracked, begin_run, end_run  # noqa: E402, F401
from fabric_lint_rules.base import sibling_working_copies  # noqa: E402, F401
from fabric_lint_rules.corpus import pointer_findings as corpus_pointer_findings  # noqa: E402
from fabric_lint_rules.corpus import registry_findings as corpus_registry_findings  # noqa: E402
from fabric_lint_rules.docs import BANNED_PATTERNS, CARRIER_FENCE, CLASS_DOCS, DOC_PATH_EXEMPT, DOC_PATH_RE  # noqa: E402, F401
from fabric_lint_rules.docs import FABRIC_ADR_RE, FABRIC_REF_NAME, FABRIC_REF_RE, FABRIC_SELF  # noqa: E402, F401
from fabric_lint_rules.docs import GENERIC_DIRS, GENERIC_FILES, GENERIC_SKIP, HARNESS_PLACEHOLDER  # noqa: E402, F401
from fabric_lint_rules.docs import HARNESS_SOURCE, ITALIAN_MARKERS, LENS_BODY_CAP  # noqa: E402, F401
from fabric_lint_rules.docs import (  # noqa: E402, F401
    CARRIED_PATTERNS, HYGIENE_PROJECTS, LENS_DESCRIPTION_CAP, LENS_NAME_RE, PROJECT_PATTERNS)
from fabric_lint_rules.docs import SESSION_TEMP_REFERENCE, SKILL_CUE_RE, SKILL_DATE_RE  # noqa: E402, F401
from fabric_lint_rules.docs import SKILL_PR_RE, adr_findings, agent_source_findings  # noqa: E402, F401
from fabric_lint_rules.docs import check_durable_references, class_doc_findings, doc_path_findings  # noqa: E402, F401
from fabric_lint_rules.docs import fabric_ref_findings, harness_source_findings, hashed_findings, hygiene_findings, load_hashed_names  # noqa: E402, F401
from fabric_lint_rules.docs import client_findings, key_lineage_findings, license_findings, parse_frontmatter, project_tools_findings, settings_repo_findings  # noqa: E402, F401
from fabric_lint_rules.docs import payload_shape_findings, project_name_findings, project_rename_findings  # noqa: E402, F401
from fabric_lint_rules.docs import review_lens_findings, skill_findings  # noqa: E402, F401
from fabric_lint_rules.prompts import BUDGET_TOKENS, BUDGET_TOLERANCE, CHARS_PER_TOKEN  # noqa: E402, F401
from fabric_lint_rules.prompts import HARNESS_BUDGET_TOKENS, LOCALE_BUDGET_FACTOR, LOCALE_DIRNAME  # noqa: E402, F401
from fabric_lint_rules.prompts import LOCALE_TRANSLATIONS, NON_LATIN_CHARS_PER_TOKEN  # noqa: E402, F401
from fabric_lint_rules.prompts import PLACEHOLDER_RE, PROTECTED_PATTERNS, TIER1_BUDGET_TOKENS  # noqa: E402, F401
from fabric_lint_rules.prompts import WARNINGS, WORKER_TOOL, _is_mostly_non_latin, _locale_budget  # noqa: E402, F401
from fabric_lint_rules.prompts import _protected_tokens, _source_digest, prompt_template_findings  # noqa: E402, F401
from fabric_lint_rules.prompts import protected_token_findings  # noqa: E402, F401
from fabric_lint_rules.schema import SCHEMA_KEYWORDS, _SCHEMA_MAPS, _json_equal, _json_type  # noqa: E402, F401
from fabric_lint_rules.schema import _structural_check, fabric_settings_findings, load_json  # noqa: E402, F401
from fabric_lint_rules.schema import load_schema, model_profile_findings, python_pin_findings  # noqa: E402, F401
from fabric_lint_rules.schema import account_switch_findings, availability_findings, personas_findings  # noqa: E402, F401
from fabric_lint_rules.schema import schema_keyword_findings, validate_json  # noqa: E402, F401
from fabric_lint_rules.regex import regex_dollar_findings  # noqa: E402, F401
from fabric_lint_rules.state import state_write_findings  # noqa: E402, F401
from fabric_lint_rules.mechanisms import mechanism_findings  # noqa: E402, F401
from fabric_lint_rules.context import context_read_findings  # noqa: E402, F401
from fabric_lint_rules.evidence import evidence_cap_findings  # noqa: E402, F401
from fabric_lint_rules.process import process_spawn_findings  # noqa: E402, F401
from fabric_lint_rules.work import work_write_findings  # noqa: E402, F401
from fabric_lint_rules.command_names import command_name_findings  # noqa: E402, F401
from fabric_lint_rules.transport import transport_call_findings  # noqa: E402, F401
from fabric_lint_rules.roots import roots_bypass_findings  # noqa: E402, F401
from fabric_lint_rules.shape import BASH_LINE_LIMIT, BASH_SHEBANG, _is_bash, bash_shape_findings, bash_size_findings, forwarder_shape  # noqa: E402, F401
from fabric_lint_rules.shape import agentd_unit_findings, candidate_role_findings, host_registry_findings, operator_shim_findings  # noqa: E402, F401
from fabric_lint_rules.locales import AGENT_FRONTMATTER_RE, I18N_DEFAULT_REL  # noqa: E402, F401
from fabric_lint_rules.locales import I18N_EXTRA_PATTERNS, I18N_SCHEMA_REL, LOCALE_ENGINES  # noqa: E402, F401
from fabric_lint_rules.locales import LOCALE_FILE_OPTIONAL, LOCALE_FILE_RE, _i18n_key_re  # noqa: E402, F401
from fabric_lint_rules.locales import i18n_default_dictionary_findings, i18n_dictionary_findings  # noqa: E402, F401
from fabric_lint_rules.locales import (locale_coverage_findings, locale_file_findings,  # noqa: E402, F401
                                       locale_translation_findings, shared_prompt_locale_findings)
from fabric_lint_rules.locales import locale_alignment_findings  # noqa: E402, F401
from fabric_lint_rules.locales import locale_worker_findings  # noqa: E402, F401
from fabric_lint_rules.hidden import hidden_unicode_findings  # noqa: E402, F401
from fabric_lint_rules.card import review_card_findings  # noqa: E402, F401
from fabric_lint_rules.signing import signing_findings  # noqa: E402, F401
from fabric_lint_rules.slices import CLASS_DIRS, flat_and_dir_findings, link_warnings, lint_slices, staleness_warnings  # noqa: E402, F401


# What a boundary record must cite so its approval can be checked: a GZCoord
# MESSAGE-ID (a UUID), a pull request (#N or owner/repo#N), or a relay seq.
# lint cannot authenticate an approval; it refuses one nobody could look up
# (#91's review: "removed" passed as a reason).
BOUNDARY_LOCATOR = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
                              r"|(?:^|[\s(])(?:[\w.-]+/[\w.-]+)?#\d+\b|\bseq \d+\b", re.I)

# An INDEX entry is one line: the writer makes each break a frontmatter
# description decodes to (a YAML `\n`) one space (assembler/core.one_line), so
# lint reads it the same way or calls the entry drift (j670). Copied, not
# imported, because lint loads no assembler module; a test pins the two equal.
LINE_BREAK_RE = re.compile(r"\s*[\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]+\s*")

# Where a project index's link reaches the operator's tree (the fabric-side slices it lists), as the link spells it:
# after its ../blueteam-fabric/ lead (move-plan step D), or the ../agent-fabric/ lead an index rendered before then
# keeps, if any. The move list's corpus and roles (docs/split/move-plan.md §1).
OPERATOR_LINK_PREFIXES = ("identities/roles/", "memory/domains/", "memory/shared/", "memory/agents/")


def _operator_link(target: str) -> bool:
    if target.startswith(layout.OPERATOR_LINK_PREFIX + "/"):
        return True
    lead = layout.FABRIC_LINK_PREFIX + "/"
    rel = target[len(lead):] if target.startswith(lead) else target
    return rel.startswith(OPERATOR_LINK_PREFIXES)


def _boundary_record_ok(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and BOUNDARY_LOCATOR.search(value) is not None


def _catalog_roles() -> set[str] | None:
    """The catalogue's role ids; None when it cannot be read, so the
    finding names the catalogue, not the role (review of #92)."""
    try:
        with open(roots.role_catalog(), encoding="utf-8") as f:
            return {r["id"] for r in json.load(f).get("roles", [])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def arm_direct_findings(root: str) -> list[str]:
    """arm.json's optional `direct` block lets a role push to the default
    branch without a PR, so everything that keeps a change on the PR path
    must be checkable here: roles the catalogue knows, a pr_paths that
    compiles, and cases (paths that must need a PR) it actually matches.
    A project without the key is not judged."""
    findings = []
    for rel in _arm_jsons_in_read_tree(root):
        try:
            project = rel.split("/")[1]
            doc = json.load(open(roots.project_integration(project, "gh", "arm.json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue  # arm_boundary_findings says the file is unusable
        if not isinstance(doc, dict) or "direct" not in doc:
            continue
        d = doc["direct"]
        if not isinstance(d, dict):
            findings.append(f"{rel}: direct must be an object (roles, pr_paths, cases)")
            continue
        dr = d.get("roles")
        if not isinstance(dr, list) or not dr or not all(isinstance(x, str) and x for x in dr):
            findings.append(f"{rel}: direct.roles must be a non-empty list of role names")
        else:
            catalogued = _catalog_roles()
            if catalogued is None:
                findings.append(f"{rel}: direct.roles cannot be checked: identities/roles/catalog.json "
                                "is missing or unreadable")
            else:
                for x in dr:
                    if x not in catalogued:
                        findings.append(f"{rel}: direct role {x!r} is not a role in identities/roles/catalog.json")
        pr_paths = None
        try:
            pr_paths = re.compile(d["pr_paths"], re.I)
        except (KeyError, TypeError, re.error) as e:
            findings.append(f"{rel}: direct.pr_paths must be a regular expression ({type(e).__name__}: {e})")
        cases = d.get("cases")
        if not isinstance(cases, list) or not cases or not all(isinstance(c, str) and c for c in cases):
            findings.append(f"{rel}: direct.cases must list the paths that must need a pull request")
        elif pr_paths is not None:
            for c in cases:
                if not pr_paths.search(c):
                    findings.append(f"{rel}: direct case {c!r} is not a PR path under direct.pr_paths")
        # The opposite floor: a pattern that grows wide enough to send a
        # style, a token file or a decision record to a PR is caught here,
        # not by the first push that is refused.
        not_cases = d.get("not_cases")
        if not_cases is not None:
            if not isinstance(not_cases, list) or not all(isinstance(c, str) and c for c in not_cases):
                findings.append(f"{rel}: direct.not_cases must be a list of paths that must go direct")
            elif pr_paths is not None:
                for c in not_cases:
                    if pr_paths.search(c):
                        findings.append(f"{rel}: direct not_case {c!r} matches direct.pr_paths but must go direct")
        findings += _record_path_findings(rel, doc, d, pr_paths)
    return findings


def _record_path_findings(rel: str, doc: dict, d: dict, pr_paths: re.Pattern | None) -> list[str]:
    """`direct.record_paths` names the records a PR arms on the owner's ruling with no review-class review
    (agent-fabric ADR-019 §5 rule 1, A 2026-11-05). It drops a review gate, so its cases are a floor held here:
    each must be a record by the pattern, and none may be a PR path or inside the security boundary — a pattern
    grown over a script or a secret-shaped name is caught by lint, not by the first PR it arms unreviewed."""
    if "record_paths" not in d and "record_cases" not in d:
        return []
    try:
        record = re.compile(d["record_paths"], re.I)
    except (KeyError, TypeError, re.error) as e:
        return [f"{rel}: direct.record_paths must be a regular expression ({type(e).__name__}: {e})"]
    cases = d.get("record_cases")
    if not isinstance(cases, list) or not cases or not all(isinstance(c, str) and c for c in cases):
        return [f"{rel}: direct.record_cases must list the paths that are records under direct.record_paths"]
    b = doc.get("boundary") if isinstance(doc.get("boundary"), dict) else {}
    try:
        # As arm_rules.load_config reads them: the boundary case-insensitive, the exemption as written.
        inside = re.compile(b["paths"], re.I) if b.get("paths") else None
        exempt = re.compile(b["exempt"]) if b.get("exempt") else None
    except (TypeError, re.error):
        inside = exempt = None  # arm_boundary_findings names the unusable pattern
    findings = []
    for c in cases:
        if not record.search(c):
            findings.append(f"{rel}: direct record_case {c!r} is not a record under direct.record_paths")
        if pr_paths is not None and pr_paths.search(c):
            findings.append(f"{rel}: direct record_case {c!r} matches direct.pr_paths, which a record never does")
        if inside is not None and inside.search(c) and not (exempt and exempt.search(c)):
            findings.append(f"{rel}: direct record_case {c!r} is inside the security boundary, which a record never is")
    return findings


def arm_boundary_findings(root: str, base_ref: str = "origin/main") -> list[str]:
    """A project's arm.json (fabric-pr arm's rules) names, beside
    its boundary patterns, the cases that MUST stay boundary: each case is
    a path the patterns match and the exemptions do not, and a case the
    branch forked with leaves only into boundary.retired, with why and
    whose word. And the patterns themselves change only with a new
    boundary.changes entry: the cases are a floor, and a regex can lose an
    alternative no case depends on (review of #91). Narrowing or widening
    then needs a visible record, which the fold and the blind review see;
    before, a shrunk regex failed nothing (reviews of #89 and #90)."""
    findings = []
    at_base = None   # _operator_base, asked once, at the first file that needs it
    for rel in _arm_jsons_in_read_tree(root):
        try:
            # The tracked list names the project; its integration/ is instance data (ADR-045).
            project = rel.split("/")[1]
            doc = json.load(open(roots.project_integration(project, "gh", "arm.json"), encoding="utf-8"))
            b = doc["boundary"]
            paths = re.compile(b["paths"], re.I)
            exempt = re.compile(b["exempt"]) if b.get("exempt") else None
        except (OSError, ValueError, KeyError, TypeError, re.error) as e:
            findings.append(f"{rel}: not a usable arm.json ({type(e).__name__}: {e})")
            continue
        role = doc.get("waiver_role")
        if role is not None:
            catalogued = _catalog_roles()
            if catalogued is None:
                findings.append(f"{rel}: waiver_role {role!r} cannot be checked: identities/roles/catalog.json "
                                "is missing or unreadable")
            elif role not in catalogued:
                findings.append(f"{rel}: waiver_role {role!r} is not a role in identities/roles/catalog.json")
        # Every record cites an approval anyone can look up, whether or not
        # the patterns moved and whether or not there is a base to compare:
        # a record lands uncited once, and the history rule then keeps it
        # so (review of #92). Retired entries are checked again below, per
        # dropped case.
        for key in ("changes", "retired"):
            rec = b.get(key)
            if rec is not None and not isinstance(rec, dict):
                findings.append(f"{rel}: boundary.{key} must map a name to its record")
                continue
            for k, v in sorted((rec or {}).items()):
                if not _boundary_record_ok(v):
                    findings.append(f"{rel}: boundary.{key} entry {k!r} cites no approval (why, and whose word, "
                                    "citing a message id, a PR #N or a relay seq)")
        cases = b.get("cases")
        if not isinstance(cases, list) or not cases or not all(isinstance(c, str) and c for c in cases):
            findings.append(f"{rel}: boundary.cases must list the paths that must stay boundary")
            continue
        for c in cases:
            if (exempt and exempt.search(c)) or not paths.search(c):
                findings.append(f"{rel}: boundary case {c!r} is not boundary under these patterns")
        if at_base is None:
            at_base = _operator_base(root, base_ref)
        git_dir, mb, at, env, _ = at_base
        since = mb or (base_ref if git_dir == root else "")
        # `rel` is relative to the operator's tree; an object is named from the repository's top, where
        # the base stores that tree (_operator_base: this checkout's operator/, or the operator repository).
        base = _git().run(git_dir, "show", f"{since}:{at}{rel}", check=False, timeout=60, env=env) if since else None
        # No base, no comparison, and no finding: a managed project's CI runs
        # this lint on a depth-1 checkout of the fabric at its pinned ref,
        # with no origin/main, and a finding there would fail every project
        # PR. The fabric's own CI fetches full history, so a branch here is
        # always compared (#91's review asked; carried to the next PR).
        if base is not None and base.returncode == 0:
            try:
                before = json.loads(base.stdout)["boundary"].get("cases") or []
            except (ValueError, KeyError, TypeError, AttributeError):
                before = []
            try:
                base_doc = json.loads(base.stdout)
                base_b = base_doc["boundary"]
                base_role = base_doc.get("waiver_role")
            except (ValueError, KeyError, TypeError, AttributeError):
                base_b, base_role = {}, None
            # The cases are a floor, not the boundary: a regex loses an
            # alternative no case depends on, or an exemption widens, and
            # every case still matches (review of #91). So any change to the
            # patterns themselves, widening included, is recorded as a new
            # boundary.changes entry: why, and whose word.
            # Who may waive the gate loosens it as much as an exemption does:
            # a waiver_role change is a boundary change too (review of #92).
            if isinstance(base_b, dict) and (base_b.get("paths") != b.get("paths")
                                             or base_b.get("exempt") != b.get("exempt")
                                             or base_role != doc.get("waiver_role")):
                now_changes = b.get("changes") if isinstance(b.get("changes"), dict) else {}
                old_changes = base_b.get("changes") if isinstance(base_b.get("changes"), dict) else {}
                added = {k: v for k, v in now_changes.items() if k not in old_changes}
                # Every entry cites its approval (the all-records loop at
                # the top of this file's checks); here, the change needs one
                # of its own.
                if not added:
                    findings.append(f"{rel}: boundary.paths, boundary.exempt or waiver_role changed with no new "
                                    "boundary.changes entry (why, and whose word, citing a message id, a PR #N "
                                    "or a relay seq)")
            # A record is history: the approval a reviewer checked stays as it
            # was. Rewriting one would carry a new change under an old
            # citation, which the all-new-entries rule above never sees.
            for key in ("changes", "retired"):
                old_rec = base_b.get(key) if isinstance(base_b, dict) else None
                new_rec = b.get(key)
                if isinstance(old_rec, dict):
                    new_rec = new_rec if isinstance(new_rec, dict) else {}
                    for k in sorted(old_rec):
                        if new_rec.get(k) != old_rec[k]:
                            findings.append(f"{rel}: boundary.{key} entry {k!r} is "
                                            f"{'removed' if k not in new_rec else 'rewritten'}; a record "
                                            "stays as it was, and a new decision is a new entry")
            retired = b.get("retired") or {}
            for c in sorted(set(before) - set(cases)):
                why = retired.get(c) if isinstance(retired, dict) else None
                if not _boundary_record_ok(why):
                    findings.append(f"{rel}: boundary case {c!r} is dropped; a narrowing moves it to "
                                    "boundary.retired with why and whose word (the project's architect-cto), "
                                    "citing the approval: a message id, a PR #N or a relay seq")
    # A project's arm.json deleted takes its boundary, its cases and its
    # records with it, and the per-file rules above never see a file that
    # is gone (review of #92). It leaves only with its project: a removal
    # while projects/registry.json still names the project is a finding.
    # No base (a project CI's depth-1 checkout): nothing to compare.
    git_dir, since, at, env, unread = at_base if at_base is not None else _operator_base(root, base_ref)
    if unread:
        # Once, here, where it is reached whether or not the read tree holds an arm.json: every history rule
        # above passed for want of a base, and passing is no answer when the operator's base is unread (#870 F2).
        findings.append(f"arm.json history cannot be compared: {unread}")
    if since:
        listed = _git().run(git_dir, "ls-tree", "-r", "--name-only", since, "--", f"{at}projects/", check=False,
                            timeout=60, env=env)
        before = {r[len(at):] for r in listed.stdout.splitlines()
                  if re.fullmatch(r"projects/[^/]+/integration/gh/arm\.json", r[len(at):])} if listed.returncode == 0 else set()
        now = set(_arm_jsons_in_read_tree(root))
        removed = sorted(before - now)
        try:
            with open(roots.projects_registry(), encoding="utf-8") as fh:
                registered = set((json.load(fh).get("projects") or {}))
        except (OSError, ValueError, AttributeError) as e:
            # Unknown is not "no project": an unreadable registry would
            # let every deletion through (review of #96).
            if removed:
                findings.append(f"projects/registry.json: unreadable ({type(e).__name__}), so the deletion of "
                                f"{', '.join(removed)} cannot be judged")
            registered = set()
            removed = []
        for rel in removed:
            project = rel.split("/")[1]
            if project in registered:
                findings.append(f"{rel}: deleted while projects/registry.json still names {project!r}; a project's arm "
                                "rules leave only with the project (its boundary, cases and records go with the file)")
    return findings


def _operator_base(root: str, base_ref: str) -> tuple[str, str, str, dict | None, str]:
    """(git_dir, base, prefix, env, unread): where the arm.json history rules read the operator's tree as the base
    has it. `base` is the merge-base of HEAD and the base ref in git_dir, "" when there is none (a project CI's
    depth-1 checkout of the fabric: nothing to compare, and no finding). `unread` is "" or, when the base is the
    operator repository's (after step D) and cannot be read, why: the caller's finding, never a pass.

    roots.operator_git at the engine's merge-base answers where: this checkout's operator/ (move-plan steps B
    to D), its top level for a base from before step B (#692 F13: read at operator/ there, every rule compared
    nothing), and after step D the operator repository, the checkout AGENT_FABRIC_OPERATOR_GIT names or the
    login's clone, where the base is the merge-base of that checkout's HEAD and its main: the engine's commit
    means nothing there, and a clone behind its main would read as records removed. Asked with the operator git
    variables only, never AGENT_FABRIC_OPERATOR: git stores what it stores whichever tree that makes lint read,
    and an operator outside the repository once raised here and skipped every history rule. An operator
    repository that cannot be read compares nothing, and says why in `unread`."""
    mb = _git().run(root, "merge-base", "HEAD", base_ref, check=False, timeout=60)
    since = mb.stdout.strip() if mb.returncode == 0 and mb.stdout.strip() else ""
    environ = {k: os.environ[k] for k in (roots.ENV_OPERATOR_GIT, roots.ENV_OPERATOR_REF) if os.environ.get(k)}
    try:
        og = roots.operator_git(root, since or base_ref, environ)
    except ValueError as e:
        # Raised only where operator_git would read the login's clone (the environment here names no
        # AGENT_FABRIC_OPERATOR): the foreign case, whose base is unread.
        return root, "", "", None, f"the operator's base cannot be named ({e})"
    if not og.foreign:
        return root, since, og.prefix, None, ""
    # The rules read the operator tree roots names (an exported AGENT_FABRIC_OPERATOR included); its base is
    # only this repository's when that tree is a checkout of it. Another tree compared against the login's
    # clone would read as patterns changed and records removed.
    read = os.path.realpath(roots.operator_root())
    repo = os.path.realpath(og.git_dir)
    if read != repo and not read.startswith(repo + os.sep):
        return og.git_dir, "", "", None, (f"the operator tree read ({read}) is no checkout of the operator "
                                          f"repository {og.git_dir}")
    env = og.env()
    mb = _git().run(og.git_dir, "merge-base", "HEAD", og.ref, check=False, timeout=60, env=env)
    if mb.returncode != 0 or not mb.stdout.strip():
        why = (mb.stderr.strip().splitlines() or [f"git exit {mb.returncode}"])[-1]
        return og.git_dir, "", "", env, f"no base of the operator repository {og.git_dir} at {og.ref} ({why})"
    return og.git_dir, mb.stdout.strip(), og.prefix, env, ""


def _read_tree_files(root: str):
    """(tree, tracked) for the tree roots.* reads instance data from (the
    operator's when AGENT_FABRIC_OPERATOR is exported, ADR-045), never the
    engine's index: an operator that declares a project's files the engine
    lacks is not missing them (#352 review). `tracked` is that tree's git
    index when the tree is a git checkout, meaning its own work tree's root
    (`rev-parse --show-toplevel`): a tree untracked inside a larger repository
    would read every file as missing, so it is judged by existence, `tracked`
    None. None altogether when absence proves nothing: the engine that is
    not a checkout, or a checkout (its operator/ too) whose index is empty
    (nothing tracked proves nothing; the answer before j147)."""
    tree = roots.operator_root()
    top = _git().run(tree, "rev-parse", "--show-toplevel", check=False, timeout=60)
    real_tree, real_root = os.path.realpath(tree), os.path.realpath(root)
    # The engine's own tree, or the checkout's own operator/ (step B): one checkout, whose index lists a
    # subdirectory's files relative to it, and which proves nothing when it has none. Only that one
    # subdirectory: an exported operator nested elsewhere in the checkout is a tree of its own, judged
    # by existence like any untracked one.
    in_engine = real_tree in (real_root, os.path.join(real_root, "operator"))
    if top.returncode == 0:
        toplevel = os.path.realpath(top.stdout.strip())
        if real_tree == toplevel or (in_engine and toplevel == real_root):
            r = _git().run(tree, "ls-files", "-z", check=False, timeout=60)
            if r.returncode == 0:
                tracked = {f for f in r.stdout.split("\0") if f}
                return (tree, tracked) if tracked else None
    if in_engine:
        return None
    return tree, None


def _present_in_read_tree(root: str):
    """A predicate over the absolute paths a roots.* call returned: is the
    file there, in the tree those calls read from (_read_tree_files)? None
    when absence proves nothing."""
    read = _read_tree_files(root)
    if read is None:
        return None
    tree, tracked = read
    if tracked is None:
        return os.path.isfile
    return lambda path: os.path.relpath(path, tree) in tracked


def _arm_jsons_in_read_tree(root: str) -> list[str]:
    """Every projects/<p>/integration/gh/arm.json of the tree the rules open
    them from, as paths relative to it, sorted. [] when absence proves nothing."""
    read = _read_tree_files(root)
    if read is None:
        return []
    tree, tracked = read
    if tracked is None:
        try:
            projects = os.listdir(roots.projects_dir())
        except OSError:
            return []
        tracked = {f"projects/{p}/integration/gh/arm.json" for p in projects
                   if os.path.isfile(roots.project_integration(p, "gh", "arm.json"))}
    return sorted(r for r in tracked if re.fullmatch(r"projects/[^/]+/integration/gh/arm\.json", r))


def arm_declared_findings(root: str) -> list[str]:
    """Every project in projects/registry.json has an arm.json. Without one
    fabric-pr arm refuses to arm any PR of the project ("the security
    boundary cannot be judged"), which a project learns only when its first
    PR is ready; arm_boundary_findings above checks the files that exist and
    never sees the one that was not written."""
    try:
        with open(roots.projects_registry(), encoding="utf-8") as fh:
            registered = sorted((json.load(fh).get("projects") or {}))
    except (OSError, ValueError, AttributeError):
        # An unreadable registry is host_registry_findings' and the
        # registry's own checks' to report; naming every project missing
        # from a registry nobody could read would bury that.
        return []
    present = _present_in_read_tree(root)
    if present is None:
        return []   # not a git checkout: nothing is tracked, so absence proves nothing
    declared = {p for p in registered
                if present(roots.project_integration(p, "gh", "arm.json"))}
    return [f"projects/registry.json: project {p!r} has no projects/{p}/integration/gh/arm.json; "
            "fabric-pr arm refuses to arm a PR of a project whose security boundary it cannot read"
            for p in registered if p not in declared]

def gzcoord_declared_findings(root: str) -> list[str]:
    """Every project in projects/registry.json has a GZCoord integration
    with a relay and a channel. Since W15-A (#723) the send and the inbox
    read none of it; until the relay is retired (cutover plan W16) control
    under dual (ctl.py, agentd.py, queue.py) and the send's presence ask
    outside carrier-only find the relay token's file through it. The rule
    began when the inbox failed closed without one (exit 3, gone since
    W15-A) and three projects were registered without one (devex-tooling,
    01a15cd0; j332); it stays until W16 decides the files. The control channel is
    assert_not_control_channel's to refuse at run time; here a config that
    names one is a finding too, since no project's sessions may use it."""
    try:
        with open(roots.projects_registry(), encoding="utf-8") as fh:
            registered = sorted((json.load(fh).get("projects") or {}))
    except (OSError, ValueError, AttributeError):
        return []   # as arm_declared_findings: an unreadable registry is reported elsewhere
    present = _present_in_read_tree(root)
    if present is None:
        return []
    findings = []
    for p in registered:
        rel = f"projects/{p}/integration/gzcoord/config.json"
        if not present(roots.project_integration(p, "gzcoord", "config.json")):
            findings.append(f"projects/registry.json: project {p!r} has no {rel}; control under dual "
                            "and the presence ask outside carrier-only find no relay token file through it (until W16)")
            continue
        try:
            # The file integration_config reads: instance data, so the
            # operator's when one is exported (ADR-045), as arm.json is.
            with open(roots.project_integration(p, "gzcoord", "config.json"), encoding="utf-8") as fh:
                cfg = json.load(fh)
        except (OSError, ValueError) as e:
            findings.append(f"{rel}: unreadable ({type(e).__name__})")
            continue
        if not isinstance(cfg, dict) or not all(isinstance(cfg.get(k), str) and cfg.get(k) for k in ("relay_url", "channel")):
            findings.append(f"{rel}: needs a relay_url and a channel, or integration_config reads it as not configured")
        elif cfg["channel"].endswith(":control"):
            findings.append(f"{rel}: channel {cfg['channel']!r} is a control channel, which no session drains or sends on")
    return findings

# What a role IS, never a contributor's to commit (ADR-018 §5 rule 8): a rule
# ending in "/" is a directory, any other one file, as in an entry. The
# guards and what they import (git.py) or run in CI (the suite runners:
# run.sh and static.sh and the Python they forward to); the definitions; runtime/claude-code/ — the
# reviewer's agent file, the guard hooks and the settings that register
# them, the workspace prompt, bootstrap.sh — but the workspace hooks
# CONTRIBUTOR_SUPPLY carves out; the role, routing and review-brief code
# (review and re-review of #75; prompt and installer code moved to supply on
# 2026-11-07, review of #501 F2). What judges a
# contributor's own commit or its review stays here; what none of that loads
# or runs is CONTRIBUTOR_SUPPLY below (the owner, 2026-11-07).
CONTRIBUTOR_NEVER = (
    "identities/", "routing/", "policies/", "communication/gzcoord/protocol/", "docs/adr/", "memory/",
    # The same instance data where ADR-045 step B moved it (move-plan §3): the fence follows the
    # files, or a contributor entry naming operator/policies/ would pass as reaching nothing here.
    "operator/identities/", "operator/routing/", "operator/policies/", "operator/docs/adr/", "operator/memory/",
    ".agent-fabric/", ".github/", "AGENTS.md", "CLAUDE.md",
    "tools/fabric/guards/", "tools/fabric/git.py", "tools/fabric/lint.py", "tools/fabric/lint_rules/",
    # The authority guards take authority.json's path from it (git_path) and know the engine by it (ENGINE_MARKER,
    # ADR-045 rule 7): a contributor who changed what it answers would move the read that judges its own commits.
    "tools/fabric/roots.py",
    # The checkers' exception lists, engine data beside them since ADR-045 step A (move-plan §3), fenced as they were
    # under policies/. Not bash-allowlist.json: the port shrinks it, and lint holds it to shrinking (ADR-040 §5 rule 2).
    *(f"tools/fabric/{n}.json" for n in ("command-names", "context-reads", "evidence-caps", "mechanisms", "process-spawns",
                                         "roots_bypass", "state-writers", "transport-calls", "work-writes")),
    # The checkers themselves, which commit_hooks.py imports and lint asks: a contributor who made one answer clean would
    # pass its own commit through the hook it weakened (#575 review §2, j1291). cli/ file by file, a package loaded by path:
    # commit_hooks.py and lint for checks and table, the guard hooks job-copy-guard.py and post-review-shape-guard.py for
    # canonical(); fabric.py, the command bin/fabric runs, no guard loads.
    *(f"tools/fabric/{n}.py" for n in ("agent_text", "context_reads", "evidence_caps", "hidden_unicode", "process_spawns",
                                       "roots_bypass", "state_writes", "transport_calls", "work_writes")),
    *(f"tools/fabric/cli/{n}.py" for n in ("__init__", "canonical", "checks", "table")),
    # Loaded by lint by path: a contributor who made one answer clean would
    # weaken lint without touching it (review of #106).
    # The engine's generic hygiene patterns and its hashes of the operator's literals, which layout.py and lint read: an
    # emptied one passes every address, or every name, with no operator to catch it (ADR-050 §5 rule 12).
    "tools/fabric/hygiene-generic.json", "tools/fabric/hygiene-hashes.json",
    "tools/fabric/layout.py", "tools/fabric/workingcopy.py", "tools/fabric/adr.py", "tests/run.sh", "tests/static.sh",
    # lint_rules/schema.py loads it by path to judge routing/policies/account-switch.json (#941 review §2 item 2).
    "tools/fabric/control/switch_policy.py",
    # What lint's rules import, run in lint's process with tools/fabric on sys.path: the agentd unit, slice-staleness,
    # link and roster checks would answer clean for whoever changed them (#941 review §2 item 1). The carrier's roster
    # module alone, loaded by path, so the carrier package's __init__ stays a contributor's.
    *(f"tools/fabric/{n}.py" for n in ("agentd_unit", "registry_id", "memory_check", "anchors", "corrections",
                                       "assembler/__init__", "assembler/core", "assembler/slices", "assembler/links",
                                       "gzcoord/carrier/roster")),
    # Where a project's corpus is declared to be (ADR-075), which layout, lint and the commit hooks all read: a contributor
    # who changed what it answers would open the public trees to a corpus.
    "tools/fabric/corpus_place.py",
    "tests/run.py", "tests/static.py", "tests/run_python_suites.py",
    "tools/fabric/secretstore/lineage.py", "tests/test_lineage_fence.py",
    "tests/test_contributors.py", "tests/test_agent_fabric_dir_authority.py", "tests/test_charter_authority.py",
    # ci.yml's tripwire (ADR-045 rule 7): ci.yml itself is never a contributor's, but a contributor who weakened its
    # pin would let the next ci.yml change, a Dependabot bump included, land without being read against the rules.
    "tests/test_ci_operator_step_order.py",
    # The fence's own cases and the closure walk's tables (ACCEPTED_EDGES and the rest): in a contributor's tests/ they
    # could accept its own edge or drop the case (#946 review round 7 §1, j1665).
    "tests/test_lint_fence.py",
    "runtime/identity.py", "runtime/claude-code/",
    "bin/fabric-role", "tools/fabric/role.py", "tools/fabric/routing.py",
    "bin/fabric-review", "tools/fabric/review_brief.py", "tools/fabric/review_card.py",
    # Runs as root on every host and installs the fleet's guards (ADR-043 rule 2).
    "tools/fabric/managed_settings.py", "bin/fabric-managed", "runtime/claude-code/managed/",
    # Wires the fleet's hooks into a session started in this clone.
    ".claude/", "tools/fabric/fabric_settings.py",
    # Derives a re-review's brief, as review_brief.py renders one.
    "tools/fabric/review_rounds.py",
    # What review_brief.py and routing.py import, run in their process: the brief's finding lines and session lookup,
    # the review class's read tools (review_brief asks their rule; the server is the only reader a review has), and the
    # loader routing.py takes runtime/identity.py through (j1659). github/ and gh.py, which the brief asks for a PR's
    # earlier reviews, are not here: they are devex-tooling's entry. They are two of the four edges out of the fence,
    # with process.py and python_pin.py, that tests/test_lint_fence.py's ACCEPTED_EDGES names, each with its reason.
    *(f"tools/fabric/{n}.py" for n in ("review_lines", "session_proc", "gzcoord/__init__", "gzcoord/paths")),
    "tools/fabric/review_mcp/",
    # The carrier release every account installs, and who it admits (ADR-064).
    *CARRIER_FENCE,
    # GitHub's published host keys, appended to every account's known_hosts.
    "runtime/provisioning/github-host-keys", "runtime/provisioning/github-host-keys.fingerprints",
)
# The supply tier (ADR-018 §5 rule 8, A 2026-11-07): a contributor commits
# these only under its entry's `supplies`, on a for/<holder> branch the
# coordinator folds, reviews blind and merges. Each runs with an account's
# reach — as root, as every account, with its relay token or its private
# history — so it is no `paths` rule's; but no guard, lint or runner loads
# or runs it. Check that before moving a path here: identity.py, role.py,
# routing.py and fabric_settings.py went back to the hard list on it.
# A hook under runtime/claude-code/ is named file by file, so a new hook is
# hard until it is listed; what the managed settings run (hook_entry.py
# GUARDS), hook_jq.py and session-seal.py, which guards load, never are,
# nor a sibling a guard loads by path: inbox-watch.py, whose canonical_module()
# and NODE_SHIM inbox-pipe-guard.py and self-kill-guard.py read (#941 review §2 item 2).
CONTRIBUTOR_SUPPLY = (
    "tools/fabric/launch_prompt.py",
    # Runs as root on every host and installs the interpreter every tool runs on.
    "tools/fabric/python_pin.py", "runtime/python.json",
    # Bootstrap runs it as every account, and it rewrites ~/.claude.json.
    "tools/fabric/workspace_trust.py",
    # Bootstrap and the agent files it installs, ported out of runtime/claude-code/ (ADR-040).
    "tools/fabric/bootstrap.py", "tools/fabric/fabric_writes.py", "tools/fabric/install_agent_files.py",
    # Writes and reads each agent's private conversational history (ADR-041).
    "tools/fabric/episodic.py", "tools/fabric/relay.py", "tools/fabric/history.py",
    "bin/fabric-history", "tools/fabric/reflect.py", "bin/fabric-reflect",
    # The workspace hooks that refuse nothing a commit or a review depends on.
    *(f"runtime/claude-code/hooks/{h}" for h in (
        "context-sample.py", "freshness.py", "memory-write-check.py", "model-fallback-note.sh",
        "plan-hold.sh", "pr-counts.py", "session-start.py", "session-start.sh", "session-state.py", "statusline.sh",
        "subagent-ledger.py", "tab-title.sh", "watch-nudge.py", "watch-on-stop.py", "testdata/")),
)


def _rule_covers(rule: str, path: str) -> bool:
    return path.startswith(rule) if rule.endswith("/") else path == rule


def contributor_rule_findings(paths: list[str], excluding: list[str], supplies: list[str] = ()) -> list[str]:
    """Each fenced path a rule reaches, compared as prefixes rather than by
    sample files (review of #75): a `paths` rule inside a never- or supply
    prefix is refused outright, and one above either is refused unless an
    exclusion covers it. A `supplies` rule lies inside the supply tier,
    which carves nothing hard out (the suite holds the tier to that)."""
    out = []
    for r in paths:
        for n in (*CONTRIBUTOR_NEVER, *CONTRIBUTOR_SUPPLY):
            inside = _rule_covers(n, r)
            above = r.endswith("/") and n.startswith(r) and not any(_rule_covers(e, n) for e in excluding)
            if inside or above:
                why = (", a supply path: name it under `supplies`" if n in CONTRIBUTOR_SUPPLY else
                       ", which defines what a role is or enforces the fence (ADR-018 §5 rule 8)")
                out.append(f"rule {r!r} reaches {n}{why}")
    for r in supplies:
        if not any(_rule_covers(n, r) for n in CONTRIBUTOR_SUPPLY):
            out.append(f"supplies rule {r!r} is outside the supply tier (lint.py CONTRIBUTOR_SUPPLY)")
    return out


def _contributors_guard():
    """guards/contributors.py, this lint's own copy loaded by path: the fence's one decision, never a second one here."""
    spec = importlib.util.spec_from_file_location(
        "fabric_contributors", os.path.join(os.path.dirname(os.path.abspath(__file__)), "guards", "contributors.py"))
    co = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(co)
    return co


def import_shadow_findings(root: str) -> list[str]:
    """Every tracked bytecode path, and every one Python would import in place of a fenced module (a package or an
    extension beside a `.py` rule of CONTRIBUTOR_NEVER) or of a standard-library one (a top-level module at a
    directory fenced code puts first on sys.path), one finding per path, as guards/contributors.py judges a
    contributor's commit and in its words (review of #941, §2 item 1). From the
    listing alone: nothing of the judged tree is imported to decide it. An engine rule, whatever the operator: the
    shapes are the engine's own tree."""
    co = _contributors_guard()
    fenced = [n for n in CONTRIBUTOR_NEVER if n.endswith(".py")]
    out = []
    for p in _tracked(root):
        why = co.shadow_reason(fenced, p)
        if why:
            out.append(f"{p}: {why}; no contributor commits it (ADR-018 §5 rule 8)")
    return out


def contributor_findings(root: str) -> list[str]:
    """policies/authority.json `contributors`: each entry is whole
    (contributors.py drops a half-written one, which then admits nothing —
    said here rather than found at a refused commit), names a catalogued role
    other than the owner, reaches nothing in CONTRIBUTOR_NEVER, and reaches
    CONTRIBUTOR_SUPPLY only through its `supplies`."""
    path = roots.policy("authority.json")
    try:
        text = open(path, encoding="utf-8").read()
        doc = json.loads(text)
    except FileNotFoundError:
        return []
    except ValueError as e:
        return [f"policies/authority.json: not JSON ({e})"]
    raw = doc.get("contributors", [])
    if not isinstance(raw, list):
        return ["policies/authority.json: `contributors` is not a list"]
    co = _contributors_guard()
    whole = co.contributors_of(text)
    findings = []
    catalogued: set[str] | None
    try:
        catalogued = {r["id"] for r in json.load(open(roots.role_catalog(),
                                                        encoding="utf-8"))["roles"]}
    except (OSError, ValueError, KeyError, TypeError) as e:
        catalogued = None
        if raw:
            findings.append(f"identities/roles/catalog.json: unreadable ({e}), so no contributor's role can be checked")
    owner = (doc.get("role_definitions") or {}).get("role")
    seen: set[str] = set()
    for i, e in enumerate(raw):
        role = e.get("role") if isinstance(e, dict) else None
        # Each entry judged on its own: a malformed one beside a whole entry
        # of the same role was dropped by contributors_of and passed unsaid.
        alone = co.contributors_of(json.dumps({"contributors": [e]}))
        if isinstance(role, str) and role in seen:
            findings.append(f"policies/authority.json: contributors[{i}] ({role}): a second entry for the role — "
                            "one entry per role")
            continue
        if isinstance(role, str):
            seen.add(role)
        if not isinstance(role, str) or role not in alone:
            findings.append(f"policies/authority.json: contributors[{i}]: not a whole entry (a role, a non-empty "
                            "list of paths, a list of exclusions, `merges` a boolean and `supplies` a list when present) — it admits nothing")
            continue
        where = f"policies/authority.json: contributors[{i}] ({role})"
        if role == owner:
            findings.append(f"{where}: the owner role needs no entry")
        if catalogued is not None and role not in catalogued:
            findings.append(f"{where}: not in identities/roles/catalog.json")
        for f in contributor_rule_findings(whole[role]["paths"], whole[role]["excluding"], whole[role]["supplies"]):
            findings.append(f"{where}: {f}")
        # A path the tree no longer has still reads, in the entry and the remit
        # that quotes it, as a lane the role holds (runtime/github/ and
        # communication/gzcoord/scripts/ outlived their deletion by days).
        for r in whole[role]["paths"] + whole[role]["supplies"]:
            if not os.path.exists(os.path.join(root, r)):
                findings.append(f"{where}: path {r!r} is not in the tree; drop it or say where its files went")
    return findings


def drain_holder_findings() -> list[str]:
    """policies/authority.json `role_definitions.drain_holder` (ADR-034 §7 step 3, A 2026-12-22): absent, or one of
    `holders`. A holder dropped in an account change while the field still names it would leave no login collecting
    and every drain-due run saying "not the holder", so the stale field is said here, not found a week later."""
    try:
        doc = json.loads(open(roots.policy("authority.json"), encoding="utf-8").read())
    except FileNotFoundError:
        return []
    except ValueError:
        return []  # contributor_findings says it is not JSON
    definitions = doc.get("role_definitions") if isinstance(doc, dict) else None
    if not isinstance(definitions, dict) or "drain_holder" not in definitions:
        return []
    holder, holders = definitions["drain_holder"], definitions.get("holders")
    if not isinstance(holder, str) or not holder:
        return [f"policies/authority.json: role_definitions.drain_holder {holder!r} is not a login"]
    if not isinstance(holders, list) or holder not in holders:
        return [f"policies/authority.json: role_definitions.drain_holder {holder!r} is not among its holders "
                f"{holders!r}; name one of them, or drop the field and every holder collects"]
    return []

# The rules that read operator data (roles, policies, the registries, routing's overlays, the corpus): where the run
# has no operator by design (roots.operator_checks_elsewhere: agent-fabric's CI after move-plan step D), each is
# skipped with one line naming it and what it would read, and the operator repository's CI runs it against the engine
# at its engine-ref (ADR-045, A 2026-12-12). Never a silent pass: a rule that would find nothing on a missing file
# says so here instead. The engine's rules run whatever the marker says.
SKIPPED_PREFIX = "corpus lint: SKIPPED"


class OperatorRules:
    """Asked once per run: `elsewhere` (no operator tree, and the marker set), and the labels said skipped."""

    def __init__(self) -> None:
        self.elsewhere = roots.operator_checks_elsewhere()
        self.skipped: list[str] = []

    def say(self, label: str, reads: str) -> None:
        self.skipped.append(label)
        print(f"{SKIPPED_PREFIX} {label}: reads {reads}; this run has no operator tree and "
              f"{roots.ENV_CHECKS_ELSEWHERE}=1, so the operator repository's CI runs it", flush=True)

    def run(self, label: str, reads: str, rule) -> list[str]:
        """rule()'s findings, or none and the line saying it was skipped."""
        if self.elsewhere:
            self.say(label, reads)
            return []
        return rule()


def main() -> int:
    begin_run()
    try:
        return _main()
    finally:
        end_run()


def _main() -> int:
    ap = argparse.ArgumentParser(description="Lint the committed corpus.")
    ap.add_argument("--fabric", default=None, help="agent-fabric root (default: this checkout)")
    ap.add_argument("--tokens", metavar="FILE", help="print FILE's protected tokens (what a translation keeps byte-identical) and exit")
    ap.add_argument("--digest", metavar="FILE", help="print FILE's body digest (what a translation records as translates_digest) and exit")
    ap.add_argument("--working-copy", action="append", default=[], metavar="[PROJECT=]DIR",
                    help="a managed project's checkout whose corpus is linted too, and held to the place its registry entry declares "
                         "(repeatable; the project is resolved from the checkout's remote unless "
                         "named as PROJECT=DIR)")
    ap.add_argument("--no-siblings", action="store_true",
                    help="do not lint the registered working copies found beside this checkout")
    args = ap.parse_args()
    if args.fabric:
        layout.FABRIC_ROOT = os.path.abspath(args.fabric)
    root = layout.FABRIC_ROOT
    if args.tokens or args.digest:
        target = args.tokens or args.digest
        with open(target, encoding="utf-8") as fh:
            body = FRONTMATTER_RE.sub("", fh.read())
        if args.digest:
            print(_source_digest(target))
            return 0
        for (category, token), n in sorted(_protected_tokens(body).items()):
            print(f"{n:3d}  {category:16s} {token}")
        return 0
    if not os.path.isdir(os.path.join(root, "identities")):
        print(f"lint: no agent-fabric checkout at {root}", file=sys.stderr)
        return 2
    # The working copies named to this run, apart from the siblings it finds: only these are held to the corpus place their
    # registry entry declares (lint_rules/corpus.py), since a found clone is as old as its account's last pull.
    named: dict[str, str] = {}
    for wc in args.working_copy:
        pid, sep, path = wc.partition("=")
        if not sep:
            pid, path = workingcopy.resolve(wc).get("project"), wc
        if not pid:
            print(f"lint: {wc} is not a working copy of a registered project "
                  "(name it as PROJECT=DIR)", file=sys.stderr)
            return 2
        layout.set_working_copy(pid, path)
        named[pid] = os.path.abspath(path)
    # The working copies beside this checkout are linted too, unasked: a
    # project's CI lints its .agent-fabric/ against a fresh clone of this
    # repository, so a charter edited here with the project's index left
    # describing the old one passes a fabric-only run and fails every PR
    # of that project (2026-09-17, a morning of one project's CI). What sits
    # beside the fabric is what the fabric's own run must see.
    if not args.no_siblings:
        for pid, path in sibling_working_copies(root).items():
            if pid not in layout.explicit_working_copies():
                layout.set_working_copy(pid, path)

    findings: list[str] = []
    op = OperatorRules()
    schemas = os.path.join("identities", "schemas")
    # Every project whose working copy this run knows contributes its
    # hygiene list — whether or not that working copy holds memory yet.
    # A broken list withholds nothing: a finding, and nothing is judged
    # clean against it (layout.HygieneError names the file and the entry).
    hygiene_projects = sorted(set(layout.list_projects()) | set(layout.explicit_working_copies()))
    if op.elsewhere:
        op.say("the fleet's hygiene list's own patterns (texts are judged against the engine's generic patterns, "
               "its hashes of the list's literals and the working copies' lists)", "policies/hygiene.json")
    try:
        BANNED_PATTERNS[:] = layout.load_hygiene_patterns(hygiene_projects)
        # A project's own slices are held to its set: its "scope": "others"
        # names are its own to say there, and withheld everywhere else;
        # another project's "scope": "own" names are not in it.
        HYGIENE_PROJECTS[:] = hygiene_projects
        CARRIED_PATTERNS.clear()
        PROJECT_PATTERNS.clear()
        PROJECT_PATTERNS.update({pid: layout.load_hygiene_patterns(hygiene_projects, for_project=pid)
                                 for pid in hygiene_projects})
    except layout.HygieneError as exc:
        findings.append(str(exc))
    load_hashed_names(root)

    # --- the role catalogue ------------------------------------------------
    known_roles: set[str] = set()
    catalog: dict[str, Any] | None = None   # stays None when the catalogue is missing; the candidate check then has nothing to judge
    catalog_schema = load_schema(root, schemas, "catalog")
    catalog_path = layout.catalog_path()
    if op.elsewhere:
        op.say("the role catalogue", "identities/roles/catalog.json")
    elif os.path.exists(catalog_path):
        catalog = load_json(catalog_path, "identities/roles/catalog.json", findings)
        if catalog is not None:
            if catalog_schema:
                findings += validate_json(catalog_schema, catalog, "identities/roles/catalog.json")
            known_roles = {r.get("id") for r in catalog.get("roles", []) if isinstance(r, dict)}
    else:
        findings.append("identities/roles/catalog.json: missing")

    # --- project bindings --------------------------------------------------
    # A project's taxonomy lives in its working copy (.agent-fabric/
    # taxonomy.json) — the fabric's own included — or, for a project not
    # yet moved, under projects/<id>/ here. Judged for every project whose
    # taxonomy this run can reach.
    taxonomy_schema = load_schema(root, os.path.join("projects", "schemas"), "taxonomy")
    projects_root = roots.projects_dir()
    project_ids: list[str] = []
    taxonomy_roles: dict[str, set[str]] = {}   # project id -> the roles its taxonomy binds
    registry_ids: list[str] = []
    aliases: dict[str, list[str]] = {}   # project id -> the ids it was renamed from
    if op.elsewhere:
        op.say("the project bindings of registered projects (a working copy named to this run is still judged)",
               "projects/registry.json and projects/<id>/taxonomy.json")
    try:
        registry_doc = json.load(open(roots.projects_registry(), encoding="utf-8"))
        registry_ids = sorted((registry_doc.get("projects") or {}).keys())
        for old, new in workingcopy.renamed_ids(registry_doc).items():
            aliases.setdefault(new, []).append(old)
    except (OSError, ValueError):
        pass
    bound_here_ids = [d for d in (sorted(os.listdir(projects_root)) if os.path.isdir(projects_root) else [])
                      if os.path.isfile(os.path.join(projects_root, d, "taxonomy.json"))]
    for pid in sorted(set(registry_ids) | set(bound_here_ids) | set(layout.explicit_working_copies())):
        if True:
            tax_path = layout.project_taxonomy_path(pid)
            if not tax_path:
                continue
            project_ids.append(pid)
            where = (f"projects/{pid}/taxonomy.json" if tax_path.startswith(roots.operator_root())
                     else f"{pid}:{layout.PROJECT_DIRNAME}/taxonomy.json")
            wc_root = layout.working_copy_for(pid)
            if wc_root:
                findings += fabric_ref_findings(pid, wc_root)
            tax = load_json(tax_path, where, findings)
            if tax is None:
                continue
            if taxonomy_schema:
                findings += validate_json(taxonomy_schema, tax, where)
            # A taxonomy written before a rename names the id of its day; that is this project (workingcopy.canonical_project).
            if tax.get("project") not in (None, pid, *aliases.get(pid, ())):
                findings.append(f"{where}: names project {tax.get('project')!r} but lives under {pid}/")
            for r in tax.get("roles", []) or []:
                rid = r.get("id") if isinstance(r, dict) else None
                if rid:
                    taxonomy_roles.setdefault(pid, set()).add(rid)
                if known_roles and rid not in known_roles:
                    findings.append(f"{where}: role {rid!r} is not in identities/roles/catalog.json")
                for prefix in (r.get("paths") if isinstance(r, dict) else None) or []:
                    if os.path.isabs(prefix) or prefix.startswith("~"):
                        findings.append(f"{where}: role {rid!r} path {prefix!r} is machine-specific; "
                                        "paths must be repository-relative")

    # --- a candidate that a project binds and a login holds is proved ------
    findings += op.run("a candidate role's proof", "runtime/hosts/registry.json and the role catalogue",
                       lambda: candidate_role_findings(catalog, taxonomy_roles))

    # --- licenses ----------------------------------------------------------
    if op.elsewhere:
        op.say("each project's stated license (this repository's own licence is still judged)",
               "projects/registry.json")
    findings += license_findings(root, registry=not op.elsewhere)
    findings += op.run("the projects' clients", "projects/registry.json and projects/clients.json",
                       lambda: client_findings())
    findings += op.run("the projects' renames", "projects/registry.json", lambda: project_rename_findings())
    # Where each project's corpus is (ADR-075): a pointer's shape needs no operator; the rest is the registry's.
    findings += corpus_pointer_findings({f"{pid}:{layout.PROJECT_MEMORY_SUBDIR}": tree for pid, tree in
                                         {layout.FABRIC_PROJECT_ID: root, **named}.items()})
    findings += op.run("where each project's memory corpus is", "projects/registry.json",
                       lambda: corpus_registry_findings(named, (layout.FABRIC_PROJECT_ID, root)))
    findings += op.run("the clients' settings repositories", "projects/registry.json and projects/clients.json",
                       lambda: settings_repo_findings())
    findings += op.run("the projects' tools", "projects/registry.json and the role catalogue",
                       lambda: project_tools_findings(root))

    # --- the class list a reader sees --------------------------------------
    findings += class_doc_findings(root)
    if op.elsewhere:
        op.say("the language-culture locale workers among the agent sources (the engine's agent files are still judged)",
               "identities/roles/language-culture/locale/")
        op.say("the placed logins a skill must not name (the skills are still judged)",
               "runtime/hosts/registry.json placement")
    findings += agent_source_findings(root)
    findings += skill_findings(root)

    # --- the hosts and where each account lives -----------------------------
    findings += op.run("the hosts registry", "runtime/hosts/registry.json", lambda: host_registry_findings(root))
    findings += agentd_unit_findings(root)
    findings += op.run("the agent keys' lineage", "identities/keys/", lambda: key_lineage_findings())

    # --- no project's name in a generic file --------------------------------
    findings += op.run("no project's name in a generic file", "projects/registry.json and identities/roles/",
                       lambda: project_name_findings(root))
    # The same names, and the hygiene list's, by their hashes in the engine's own text: run marker or not (docs.py).
    findings += hashed_findings(root)

    # --- bash is a forwarder or on the allowlist's stays/ports (ADR-040 §5 r2) ---------
    findings += bash_shape_findings(root)
    findings += regex_dollar_findings(root)
    findings += state_write_findings(root)
    findings += mechanism_findings(root)
    findings += context_read_findings(root)
    findings += evidence_cap_findings(root)
    findings += process_spawn_findings(root)
    findings += work_write_findings(root)
    findings += command_name_findings(root)
    findings += transport_call_findings(root)
    findings += roots_bypass_findings(root)
    findings += operator_shim_findings(root)
    findings += op.run("the arm.json boundary and its history", "projects/<id>/integration/gh/arm.json and the registry",
                       lambda: arm_boundary_findings(root))
    findings += op.run("the arm.json direct paths", "projects/<id>/integration/gh/arm.json",
                       lambda: arm_direct_findings(root))
    findings += op.run("every registered project declares its arm.json", "projects/registry.json",
                       lambda: arm_declared_findings(root))
    findings += op.run("every registered project declares its GZCoord config", "projects/registry.json",
                       lambda: gzcoord_declared_findings(root))

    # --- a session started in this clone gets the workspace's hooks ---------
    findings += fabric_settings_findings(root)

    # --- the pinned Python: checkable, and what CI runs (ADR-040) ------------
    findings += python_pin_findings(root)

    # --- every schema checkable without jsonschema (the pinned Python) -------
    findings += schema_keyword_findings(root)

    # --- a contributor's entry never reaches a definition (ADR-018) ---------
    findings += op.run("the contributors' entries", "policies/authority.json", lambda: contributor_findings(root))
    findings += op.run("the drain holder", "policies/authority.json", drain_holder_findings)
    findings += import_shadow_findings(root)

    # --- the review lenses ---------------------------------------------------
    findings += review_lens_findings(root)

    findings += i18n_default_dictionary_findings()
    findings += shared_prompt_locale_findings()
    findings += op.run("the roles' locale coverage", "identities/roles/", lambda: locale_coverage_findings(layout.roles_dir()))

    # --- the capability column, against its schema ---------------------------
    # routing.py check judges each cell through its provider's adapter; the
    # schema is what says which resolutions exist (harness, model-id, engine),
    # and nothing read the column against it until the openai provider
    # added the third (2026-10-12).
    caps_schema = load_schema(root, os.path.join("routing", "schemas"), "capabilities")
    caps_path = os.path.join(root, "routing", "capabilities.json")
    if caps_schema and os.path.exists(caps_path):
        caps_doc = load_json(caps_path, "routing/capabilities.json", findings)
        if caps_doc is not None:
            findings += validate_json(caps_schema, caps_doc, "routing/capabilities.json")

    # --- routing profiles --------------------------------------------------
    profiles_schema = load_schema(root, os.path.join("routing", "schemas"), "model-profiles")
    profiles_path = roots.routing_profiles()
    if op.elsewhere:
        op.say("the routing profiles", "routing/profiles.json")
    elif profiles_schema and os.path.exists(profiles_path):
        profiles = load_json(profiles_path, "routing/profiles.json", findings)
        if profiles is not None:
            schema_findings = validate_json(profiles_schema, profiles, "routing/profiles.json")
            findings += schema_findings
            if not schema_findings:
                findings += model_profile_findings(root, profiles, known_roles)
    findings += op.run("the account-switch policy", "routing/policies/account-switch.json",
                       lambda: account_switch_findings(root, roots.routing_policy("account-switch.json")))
    findings += op.run("the availability policy", "routing/policies/availability.json",
                       lambda: availability_findings(root, roots.routing_policy("availability.json")))
    lineage_path = os.path.join(roots.keys_dir(), "lineage.json")
    findings += op.run("the personas", "identities/personas/ and identities/keys/lineage.json",
                       lambda: personas_findings(roots.personas("surnames.json"),
                                                 roots.personas("claims.json"), lineage_path))
    findings += op.run("the signing policy", "policies/signing.json, policies/forge-keys/ and the registry",
                       lambda: signing_findings(root, roots.policy("signing.json"),
                                                roots.projects_registry()))

    # --- no hidden Unicode in text an agent reads (j305) ---------------------
    findings += hidden_unicode_findings(root)
    findings += review_card_findings(root)

    # --- role identities ---------------------------------------------------
    template_schema = load_schema(root, schemas, "role-template")
    crossref_schema = load_schema(root, schemas, "crossref")
    shared_owner_count: dict[str, set[str]] = defaultdict(set)
    descriptions: dict[str, str] = {}
    identity_slices: dict[str, list[str]] = {}
    roles_dir = layout.roles_dir()
    role_ids = [d for d in sorted(os.listdir(roles_dir))
                if os.path.isdir(os.path.join(roles_dir, d))] if os.path.isdir(roles_dir) else []
    if op.elsewhere:
        op.say("the roles as adapted", "identities/roles/<role>/")
        role_ids = []
    for role in role_ids:
        role_path = os.path.join(roles_dir, role)
        if known_roles and role not in known_roles:
            findings.append(f"identities/roles/{role}: not in identities/roles/catalog.json")
        if not os.path.isfile(os.path.join(role_path, "charter.md")):
            findings.append(f"identities/roles/{role}: no charter.md — a role without a charter has no boundary")
        findings += payload_shape_findings(role, role_path)
        for sub in sorted(PAYLOAD_DIRS):
            payload = os.path.join(role_path, sub)
            if os.path.isdir(payload):
                for dirpath, _d, filenames in os.walk(payload):
                    for filename in sorted(filenames):
                        if filename.endswith(".md"):
                            full = os.path.join(dirpath, filename)
                            with open(full, encoding="utf-8") as fh:
                                findings += hygiene_findings(layout.root_rel(full), fh.read())
        identity_slices[role] = lint_slices(role_path, f"identities/roles/{role}", template_schema,
                                            findings, shared_owner_count, descriptions)
        findings += locale_translation_findings(role, role_path, template_schema)
        findings += locale_worker_findings(role, role_path)
        findings += locale_file_findings(role, role_path)
        findings += i18n_dictionary_findings(role, role_path)
        findings += locale_alignment_findings(role, role_path)
        for rel in identity_slices[role]:
            klass = (parse_frontmatter(open(layout.fabric_path(rel), encoding="utf-8").read()) or {}).get("class")
            if klass not in layout.IDENTITY_CLASSES:
                findings.append(f"{rel}: class {klass!r} is knowledge, not identity — it belongs under memory/")
    for role in known_roles - set(role_ids):
        findings.append(f"identities/roles/catalog.json: role {role!r} has no identities/roles/{role}/ directory")

    # --- domain memory -----------------------------------------------------
    domain_slices: dict[str, list[str]] = {}
    domains_root = roots.memory_dir("domains")
    if op.elsewhere:
        op.say("the domain memory", "memory/domains/")
    elif os.path.isdir(domains_root):
        for domain in sorted(os.listdir(domains_root)):
            base = os.path.join(domains_root, domain)
            if not os.path.isdir(base):
                continue
            findings += flat_and_dir_findings(base, f"memory/domains/{domain}")
            domain_slices[domain] = lint_slices(base, f"memory/domains/{domain}", template_schema,
                                                findings, shared_owner_count, descriptions)

    # --- project memory, and the indexes ------------------------------------
    # A project's memory lives in ITS repository (<working copy>/.agent-fabric/
    # memory/), or in the operator's projects/<id>/memory/ where its registry
    # entry says so (ADR-075); this run sees the projects whose working copy it
    # knows and every one the operator holds (layout.list_projects).
    # Index links are relative to the working copy; the operator's slices
    # are reached through ../blueteam-fabric/ and the engine's files through
    # ../agent-fabric/ (an index rendered before move-plan step D still
    # spells the operator's as ../agent-fabric/), and resolve_link maps each
    # onto the tree that holds it.
    indexed_domains: set[str] = set()
    staleness_skipped: list[str] = []
    if op.elsewhere:
        op.say("a project index's links to the fabric's slices (the project's own slices are still judged)",
               ", ".join(OPERATOR_LINK_PREFIXES))
    held_projects = set(layout.operator_held_projects())
    taxonomy_unread: list[str] = []
    for pid in layout.list_projects():
        pbase = layout.project_memory_root(pid)
        plabel = f"{pid}:{layout.PROJECT_MEMORY_SUBDIR}"
        # agent-fabric's own corpus is judged from the engine checkout, its working copy, though its files are the operator's
        # (ADR-075): its move-list paths are judged in the operator's tree (memory_check's TWO TREES). With no operator the
        # pointer leaves it out of list_projects, so it is not linted here at all; the operator's CI judges it.
        staleness_warnings(pbase, plabel, pid, notes=staleness_skipped)
        link_warnings(pbase, plabel, root, pbase,
                      [layout.project_memory_root(p) for p in layout.list_projects() if p != pid])
        if project_ids and pid not in project_ids:
            # An operator-held project's taxonomy, if it has one, is in its own checkout (layout.project_taxonomy_path),
            # which a run given none (the operator's CI) cannot read: unread, not unbound, and said once below. A held
            # project whose checkout this run has, and still no taxonomy, is unbound.
            if pid in held_projects and layout.working_copy_for(pid) is None:
                taxonomy_unread.append(pid)
            else:
                findings.append(f"{plabel}: no projects/{pid}/taxonomy.json binds this project")
        for role in sorted(os.listdir(pbase)):
            rbase = os.path.join(pbase, role)
            if not os.path.isdir(rbase):
                continue
            label = f"{plabel}/{role}"
            if role == "shared":
                lint_slices(rbase, label, template_schema, findings, shared_owner_count, descriptions, pid)
                continue
            if known_roles and role not in known_roles:
                findings.append(f"{label}: not a role in identities/roles/catalog.json")
            findings += flat_and_dir_findings(rbase, label)
            slices = lint_slices(rbase, label, template_schema, findings, shared_owner_count, descriptions, pid)
            # Fabric-side slices as THIS project's index links them. fabric-coordinator's domain slices (reviews of
            # external tools) are listed in agent-fabric's own INDEX only, as the assembler renders it
            # (assembler/index.py _unlisted_here): expecting them elsewhere would call every project's index drifted.
            unlisted = role == "fabric-coordinator" and pid != layout.FABRIC_PROJECT_ID
            fabric_side = {layout.link_rel(layout.fabric_path(r), pid): r
                           for r in ([] if unlisted else domain_slices.get(role, [])) + identity_slices.get(role, [])}
            expected = list(slices) + list(fabric_side)
            # An index rendered before move-plan step D spells an operator file the old way until a drain renders it
            # again (layout.legacy_link_rels): either spelling lists it.
            spellings = {rel: [rel, *layout.legacy_link_rels(layout.fabric_path(r), pid)] for rel, r in fabric_side.items()}
            indexed_domains.add(role)

            index_path = os.path.join(rbase, "INDEX.md")
            if not os.path.exists(index_path):
                if expected:
                    findings.append(f"{label}: has slices but no INDEX.md")
                continue
            with open(index_path, encoding="utf-8") as fh:
                index_text = fh.read()
            linked = set(re.findall(r"\]\(([^)]+)\)", index_text))
            listed_as = {rel: next((w for w in spellings.get(rel, [rel]) if w in linked), rel) for rel in expected}
            for rel in expected:
                if listed_as[rel] not in linked:
                    findings.append(f"{label}/INDEX.md: does not list {rel} — the index has drifted")
            for target in linked:
                if op.elsewhere and _operator_link(target):
                    continue
                if not os.path.exists(layout.resolve_link(target, pid)):
                    findings.append(f"{label}/INDEX.md: links {target}, which does not exist")

            # THE DESCRIPTION, NOT ONLY THE PATH. INDEX.md is generated from
            # slice frontmatter (assemble.py), and it is the only thing a
            # session reads before deciding whether to load a slice. Checking
            # paths alone let a slice's description change while the index
            # kept the old wording: lint reported clean and the index quietly
            # described something else. The line shape is assemble.py's:
            #     - [`path`](path) — description
            index_described: dict[str, str] = {}
            for line in index_text.splitlines():
                m = re.fullmatch(r"^- \[`([^`]+)`\]\(([^)]+)\) — (.*)$", line)
                if m and m.group(1) == m.group(2):
                    index_described[m.group(2)] = m.group(3).strip()
            for rel in sorted(expected):
                listed = index_described.get(listed_as[rel])
                described = descriptions.get(fabric_side.get(rel, rel))
                if listed is None or described is None:
                    continue
                one_line = LINE_BREAK_RE.sub(" ", described.strip())
                if listed != one_line:
                    findings.append(
                        f"{label}/INDEX.md: the entry for {rel} describes it as "
                        f"{listed!r} but the slice's frontmatter says "
                        f"{one_line!r} — the index has drifted; "
                        f"re-run tools/fabric/assemble.py"
                    )

            crossref_path = os.path.join(rbase, "crossref.json")
            if os.path.exists(crossref_path):
                crossref_doc = load_json(crossref_path, f"{label}/crossref.json", findings)
                if crossref_doc is not None:
                    if crossref_schema:
                        findings += validate_json(crossref_schema, crossref_doc, f"{label}/crossref.json")
                    findings += check_durable_references(label, crossref_doc)

    # A domain's slices are listed by the project indexes of the role that
    # owns them. That can only be judged for roles some VISIBLE project
    # files knowledge for: once a project's memory lives in its repository,
    # a lint run that cannot see that working copy sees no index for it —
    # which is absence of evidence, not drift.
    # So: judged for a domain only when some VISIBLE project's taxonomy
    # binds that role — that project's index is where the slices must be
    # listed. A project this run cannot see (another repository's CI passes
    # only its own working copy) says nothing about the roles it does not
    # bind: one project's merge queue failed on every PR the day a new
    # role's slices landed here, indexed by a repository that project's
    # lint never sees (flutter-dev's observation, relay seq 1076,
    # 2026-09-17).
    visible = [pid for pid in layout.list_projects() if pid != layout.FABRIC_PROJECT_ID]
    for domain, slices in domain_slices.items():
        bound_by = [pid for pid in visible if domain in taxonomy_roles.get(pid, set())]
        # fabric-coordinator's domain slices are listed in agent-fabric's own INDEX only (see the per-index check above),
        # and `visible` already leaves that project out: no other project's INDEX is where they must be.
        if slices and domain not in indexed_domains and bound_by and domain != "fabric-coordinator":
            findings.append(f"memory/domains/{domain}: {len(slices)} slice(s) indexed by no project — "
                            f"{', '.join(bound_by)} binds the role and its "
                            f".agent-fabric/memory/{domain}/INDEX.md does not list them")

    # --- shared ----------------------------------------------------------------
    shared_root = layout.shared_dir()
    if op.elsewhere:
        op.say("the shared memory", "memory/shared/")
    elif os.path.isdir(shared_root):
        lint_slices(shared_root, "memory/shared", template_schema, findings, shared_owner_count, descriptions)
    for where, owners in shared_owner_count.items():
        if len(owners) < 2:
            findings.append(f"{where}: shared slice owned by {len(owners)} role(s); "
                            "fold it back into its single owner")

    # --- staleness (ADR-050 rule 2) and dead links: warnings, never findings ---
    if op.elsewhere:
        op.say("the corpus's staleness and dead-link warnings", "memory/")
    else:
        # The corpus's anchors name engine paths: judged in the engine checkout this lint runs on, the move list's
        # paths in the operator's tree (memory_check.check's `engine`), wherever that tree is.
        staleness_warnings(roots.memory_dir(), "memory", engine=root, notes=staleness_skipped)
        link_warnings(roots.memory_dir(), "memory", root, "",
                      [layout.project_memory_root(p) for p in layout.list_projects()])
    if taxonomy_unread:
        print(f"{SKIPPED_PREFIX} the taxonomy binding of {', '.join(taxonomy_unread)}: the operator holds their corpus "
              "and their taxonomy, if any, is in their own checkout, which this run was not given (--working-copy); "
              "a run with it judges the binding", flush=True)
    if staleness_skipped:
        op.say("the staleness of the move-list anchors and paths of a corpus in the engine (every other one is still judged)",
               "the operator's tree: roots' move list (policies/, projects/, identities/, routing/, docs/live-checks/, …)")

    # --- launch prompt sections --------------------------------------------
    findings += prompt_template_findings()
    if op.elsewhere:
        op.say("the harness capture's live-check note (the capture's shape is still judged)", "docs/live-checks/")
    findings += harness_source_findings(live_checks=not op.elsewhere)

    # --- decision records and the paths that cite documents ----------------
    # The records are one numbering over the operator's tree and the engine's (adr_findings). With no operator by
    # design the engine's own records are still judged (ADR-045 rule 9: the marker sets no engine check aside), their
    # reserved numbers standing for the operator's; only what needs the operator's data is said skipped.
    if op.elsewhere:
        op.say("the decision records' operator half: the operator's records, and the engine records' live-check "
               "Evidence and project-named citations (the engine's own records are still judged)",
               "docs/adr/ and docs/live-checks/ in the operator's tree, and projects/registry.json")
    findings += adr_findings(operator_absent=op.elsewhere)
    if op.elsewhere:
        op.say("a citation of a live check not in this tree (every other cited path is still judged)",
               "docs/live-checks/")
    findings += doc_path_findings(operator_absent=op.elsewhere)

    for warning in WARNINGS:
        print(f"  warning: {warning}", file=sys.stderr)
    if findings:
        print(f"corpus lint: {len(findings)} finding(s)\n", file=sys.stderr)
        for finding in findings:
            print(f"  {finding}", file=sys.stderr)
        return 1
    print(f"corpus lint: clean ({len(role_ids)} roles, {len(domain_slices)} domains, "
          f"{len(layout.list_projects())} project(s)"
          + (f", {len(WARNINGS)} warning(s)" if WARNINGS else "")
          + (f", {len(op.skipped)} operator rule(s) SKIPPED, run by the operator's CI" if op.skipped else "") + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
