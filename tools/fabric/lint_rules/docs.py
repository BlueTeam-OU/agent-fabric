"""tools/fabric/lint_rules/docs.py — the rules over the corpus's text: ADRs, doc paths, hygiene, licence, skills, project names, review lenses, key lineage, payload shape.
A part of tools/fabric/lint.py, the entry point."""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import warnings
from typing import Any

from . import hygiene_hashes
from .base import FRONTMATTER_RE, PAYLOAD_DIRS, layout, lint_environ, roots


# The generic patterns plus every visible project's own list (its working
# copy's .agent-fabric/hygiene.json), loaded in main() once the working
# copies are known: layout.load_hygiene_patterns.
BANNED_PATTERNS: list = []


PROJECT_PATTERNS: dict[str, list] = {}   # project id -> the set its own slices are held to
HYGIENE_PROJECTS: list[str] = []         # the projects whose lists this run reads, set in main() beside PROJECT_PATTERNS
CARRIED_PATTERNS: dict[tuple[str, str], list] = {}   # (project, carried_from) -> carried_patterns(), emptied with the list above


def carried_patterns(project: str, carried_from: str) -> list:
    """What a claim re-homed into `project` out of `carried_from` is held to beyond `project`'s own set: `carried_from`'s
    "own" names follow the claim (layout.load_hygiene_patterns), the same difference the assembler screens a re-home with
    (assembler/intake.py load_hygiene). Loaded on first use, per pair: most runs meet no re-homed slice. A list that does
    not load was main()'s finding already, and the slice is then held to what did."""
    key = (project, carried_from)
    if key not in CARRIED_PATTERNS:
        try:
            own = PROJECT_PATTERNS.get(project) or []
            CARRIED_PATTERNS[key] = [p for p in layout.load_hygiene_patterns(HYGIENE_PROJECTS, for_project=project,
                                                                     carried_from=carried_from) if p not in own]
        except layout.HygieneError:
            CARRIED_PATTERNS[key] = []
    return CARRIED_PATTERNS[key]


# The engine's hashes of the fleet list's names (lint_rules/hygiene_hashes.py), loaded in main() only where that list is
# absent: there they stand in for its literal patterns in every text hygiene_findings judges (a slice, a payload, a
# prompt section). agent-fabric's own corpus is among them only where an operator is present without that list: with no
# operator its tree holds only the pointer (ADR-075) and lint reads no slice of it. Where the list is present, its
# patterns judge those texts and this stays empty.
HASHED_NAMES: dict = {}


ITALIAN_MARKERS = re.compile(
    r"(?<![a-z])(perch[eé]|per[oò]|quindi|anche|questo|questa|quello|quella|"
    r"dovrebbe|bisogna|abbiamo|siamo|essere|molto|senza|nella|nelle|negli|"
    r"dello|della|delle|degli)(?![a-z])",
    re.I,
)


# runtime/claude-code/harness/en.md: the harness's own system prompt,
# captured from a live build, kept as the English source a locale
# translates (runtime/claude-code/harness/README.md). Fabric-wide, not a
# role's; absent in a fixture fabric, present in this one.
HARNESS_SOURCE = os.path.join("runtime", "claude-code", "harness", "en.md")


HARNESS_PLACEHOLDER = "{memory_dir}"


# The one adr finding about the pair rather than a tree (adr.check), worded
# alike from either side; matched at its start so no other text can pass for it.
BOTH_TREES = re.compile(r"ADR-\d{3} has a record in both trees ")


def adr_findings(root: str | None = None, operator_absent: bool = False) -> list[str]:
    """docs/adr/: tools/fabric/adr.py's check, as lint findings (agent-fabric
    ADR-001). Absent in a fixture fabric that has no records, which is fine.
    `operator_absent`: the run has no operator by design (roots.operator_checks_elsewhere): the engine's own records
    are checked alone, less the two judgements that need the operator's data (adr.check's `operator_absent`)."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import adr  # noqa: E402 — a sibling module, loaded only when there are records
    import roots  # noqa: E402
    # The records are instance data (ADR-045 rule 2): the operator's tree
    # when one is exported, else the fabric this lint was handed.
    engine = root or layout.FABRIC_ROOT
    tree = roots.operator_root()
    if operator_absent:
        if not os.path.isdir(roots.adr_dir(root=engine)):
            return []
        return [f"adr (engine tree): {f}" for f in adr.check(engine, operator_absent=True)]
    if not os.path.isdir(roots.adr_dir(root=tree)):
        return []
    if not os.path.isdir(roots.adr_dir(root=engine)) or (
            os.path.realpath(roots.adr_dir(root=tree)) == os.path.realpath(roots.adr_dir(root=engine))) or (
            not adr.divided(roots.adr_dir(root=tree), roots.adr_dir(root=engine))):
        return [f"adr: {f}" for f in adr.check(tree)]
    # Two trees hold one numbering (ADR-045 rule 4): each is checked with the
    # other named, since an explicit root alone is "only that tree" and would
    # call every number the other holds missing. Only the one finding about
    # the pair itself, a number recorded in both, is worded alike from either
    # side and said once; every other finding names a tree's own defect, and
    # the same text from both (a stale index in each) is two defects.
    ours = adr.check(tree, other=engine)
    theirs = [f for f in adr.check(engine, other=tree) if not (f in ours and BOTH_TREES.match(f))]
    return [f"adr: {f}" for f in ours] + [f"adr (engine tree): {f}" for f in theirs]


# A path to one of the fabric's own documents, cited from any tracked text
# file, must resolve — from the repository root or from the citing file's
# own directory: a moved relay-setup note left a dangling pointer in
# inbox.mjs for weeks, and nothing looked. A finding: the notes have moved
# into decision records and every citation in the tree resolves, so a new
# dangling one is a defect. The evidence (live checks), the amendment
# history, knowledge slices (they cite what was true when written) and test
# fixtures are exempt.
# Where the fabric keeps documents: a note at docs/<name>.md, the decision
# records and the live checks, the policies, the protocol and its transports.
# A deeper docs/ path (docs/scratchpad/…) is a project's, named in an example.
DOC_PATH_RE = re.compile(r"(?<![\w/.-])((?:docs/(?:adr/(?:history/|sources/)?|live-checks/)?|policies/(?:[\w-]+/)?|communication/gzcoord/(?:protocol|docs)/)[A-Za-z0-9_.-]+\.md)(?![\w/-])")


FABRIC_ADR_RE = re.compile(r"agent-fabric ADR-(\d{3})(?!\d)")


DOC_PATH_EXEMPT = ("docs/live-checks/", "docs/adr/history/", "docs/adr/ADR-TEMPLATE.md", "memory/", ".agent-fabric/memory/", "tests/", "communication/gzcoord/history/")


def doc_path_findings(root: str | None = None, operator_absent: bool = False) -> list[str]:
    """`operator_absent`: the run has no operator by design (roots.operator_checks_elsewhere). A citation of a
    live check that is not in this tree then cannot be judged, since past move-plan step D the live checks are the
    operator's alone; it is left out here and lint says so. Every other citation is judged as always."""
    root = root or layout.FABRIC_ROOT
    try:
        files = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return []
    # "agent-fabric ADR-NNN" is one numbering held by two trees (ADR-045 rule 4): the operator's records, the
    # engine's, and the numbers the engine keeps reserved for the ones that moved. Either tree alone calls the
    # other's citations dangling.
    numbers: set[str] = set()
    for adr_dir in {roots.adr_dir(), roots.engine_adr_dir(engine=root)}:
        if os.path.isdir(adr_dir):
            numbers |= {f[4:7] for f in os.listdir(adr_dir) if f.startswith("ADR-") and f[4:7].isdigit()}
            try:
                with open(os.path.join(adr_dir, "reserved.json"), encoding="utf-8") as fh:
                    numbers |= set(json.load(fh).get("reserved", {}))
            except (OSError, ValueError, AttributeError):
                pass
    # The exemptions name instance paths as the repository stores them, and since move-plan step B those sit
    # under the operator's prefix (operator/memory/..., operator/docs/live-checks/...), not only at the shims.
    # The files are listed from this repository, so its own operator/ (the fallback) stays exempt whatever is
    # exported: an operator exported outside it leaves that copy here, and lost the exemption when only the
    # exported prefix was asked (test_roots_readers, an operator copy beside the checkout).
    prefixes = {roots.operator_prefix(root, environ={})}
    try:
        prefixes.add(roots.operator_prefix(root))
    except ValueError:
        pass
    exempt = DOC_PATH_EXEMPT + tuple(pre + p for pre in sorted(prefixes - {""}) for p in DOC_PATH_EXEMPT)
    # A cited live check or decision record may be the operator's: after move-plan step D the engine keeps
    # neither directory nor a shim to them, so such a citation also resolves in the operator's tree. Only then:
    # while the engine tracks operator/, its docs/adr/ is its own, and a citation found only under operator/
    # stays a finding as it always was (review of #870, F5).
    operator_dirs = () if any(f.startswith("operator/") for f in files) else (
        ("docs/live-checks/", roots.live_checks_dir()), ("docs/adr/", roots.adr_dir()))
    out: list[str] = []
    for rel in files:
        if rel.startswith(exempt) or "/test_" in f"/{rel}" or "/tests/" in f"/{rel}":
            continue
        if not rel.endswith((".md", ".py", ".sh", ".mjs", ".js", ".json", ".service")) and "/" in rel and not rel.startswith("bin/"):
            continue
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        here = os.path.dirname(os.path.join(root, rel))
        for m in DOC_PATH_RE.finditer(text):
            target = m.group(1)
            if not (os.path.exists(os.path.join(root, target)) or os.path.exists(os.path.join(here, target))
                    or any(target.startswith(lead) and os.path.exists(os.path.join(where, target[len(lead):]))
                           for lead, where in operator_dirs)
                    or (operator_absent and target.startswith("docs/live-checks/"))):
                out.append(f"{rel}: cites {target}, which does not exist")
        for m in FABRIC_ADR_RE.finditer(text):
            if m.group(1) not in numbers:
                out.append(f"{rel}: cites agent-fabric ADR-{m.group(1)}, which does not exist")
    return sorted(set(out))


def harness_source_findings(root: str | None = None, live_checks: bool = True) -> list[str]:
    """The capture's shape: frontmatter with its class, the build and model
    it was captured on, the date, and the live check it came from (which must
    exist — the capture is a claim about a build, and the live check is
    its evidence); the memory-directory placeholder exactly once; hygiene. Without `live_checks` (no operator
    here by design, roots.operator_checks_elsewhere) the live check's existence is not judged, and lint says so;
    the rest of the shape still is."""
    root = root or layout.FABRIC_ROOT   # at call time: --fabric may have moved it
    path = os.path.join(root, HARNESS_SOURCE)
    if not os.path.isfile(path):
        return []
    out: list[str] = []
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    meta = parse_frontmatter(text)
    if meta is None:
        return [f"{HARNESS_SOURCE}: no frontmatter — class, build, model, captured_at, source"]
    if meta.get("class") != "harness-source":
        out.append(f"{HARNESS_SOURCE}: class {meta.get('class')!r}; the capture is class harness-source")
    for key in ("build", "model", "captured_at", "source"):
        if not meta.get(key):
            out.append(f"{HARNESS_SOURCE}: no `{key}` — the build and model it was captured on, when, and the live check that shows it")
    source = str(meta.get("source") or "")
    if source and (not source.startswith("docs/live-checks/") or live_checks and not os.path.isfile(os.path.join(roots.live_checks_dir(), source[len("docs/live-checks/"):]))):
        out.append(f"{HARNESS_SOURCE}: source {source!r} is not an existing docs/live-checks/ note")
    body = FRONTMATTER_RE.sub("", text)
    n = body.count(HARNESS_PLACEHOLDER)
    if n != 1:
        out.append(f"{HARNESS_SOURCE}: {HARNESS_PLACEHOLDER} appears {n} time(s); the memory directory is the one login-specific span and must be the placeholder exactly once")
    out += hygiene_findings(HARNESS_SOURCE, body)
    return out


def hygiene_findings(where: str, text: str, patterns: list | None = None) -> list[str]:
    """Banned patterns and the language check — for slices AND payload.

    Payload is exempt from the slice judgements; it is never exempt from
    this. lint.py is the only CI pass over the corpus, and role.py copies
    payload verbatim into `.claude/` in every workspace that adopts the role, so
    this is the only thing between a pasted credential and every one of them.
    """
    out: list[str] = []
    # The label and the place, never the hit: a finding lands in CI's log,
    # and a credential pattern's hit is the credential.
    for pattern, label, _refer_as in (BANNED_PATTERNS if patterns is None else patterns):
        if pattern.search(text):
            out.append(f"{where}: {label}")
    if HASHED_NAMES and any(hygiene_hashes.line_hits(line, HASHED_NAMES, ("names",)) for line in text.splitlines()):
        out.append(f"{where}: a name or handle on the fleet's hygiene list, found by its hash in "
                   f"{hygiene_hashes.HASHES_FILE}: name a person by role, an account by whose it is")
    italian = {w.lower() for w in ITALIAN_MARKERS.findall(text)}
    if len(italian) >= 3:
        out.append(
            f"{where}: reads as non-English ({sorted(italian)[:5]}) — translate it"
        )
    return out


FABRIC_REF_NAME = "fabric-ref"


FABRIC_REF_RE = re.compile(r"^[0-9a-f]{40}$")


def fabric_ref_findings(pid: str, wc: str) -> list[str]:
    """<working copy>/.agent-fabric/fabric-ref names the agent-fabric commit
    the project's indexes were assembled against — the one its CI checks
    out, so the fabric moving cannot turn the project's check red
    (memory/README.md, "Landing a drain"; 2026-09-18, after three reds in
    a day). Optional; when present it is one line, one full commit id."""
    path = os.path.join(wc, layout.PROJECT_DIRNAME, FABRIC_REF_NAME)
    if not os.path.isfile(path):
        return []
    where = f"{pid}:{layout.PROJECT_DIRNAME}/{FABRIC_REF_NAME}"
    try:
        text = open(path, encoding="utf-8").read()
    except OSError as e:
        return [f"{where}: unreadable ({e})"]
    lines = text.split("\n")
    if len(lines) != 2 or lines[1] != "":
        return [f"{where}: must be exactly one line ending in a newline"]
    if not FABRIC_REF_RE.fullmatch(lines[0]):
        return [f"{where}: {lines[0]!r} is not a full lowercase commit id (40 hex)"]
    return []


def payload_shape_findings(role: str, role_path: str) -> list[str]:
    """Assert what role.py can actually install, where it is authored.

    role.py installs a DIRECTORY under skills/ and a .md FILE under
    commands/, and skips anything else without a word. Exempting payload
    from the slice checks would otherwise make misplaced payload invisible
    twice over: silent here, silently dropped at install time.
    """
    out: list[str] = []
    if role == "shared":
        for name in sorted(PAYLOAD_DIRS):
            if os.path.isdir(os.path.join(role_path, name)):
                out.append(
                    f"shared/{name}/: shared ships no payload — role.py "
                    "resolves it as no role and never installs from it"
                )
        return out
    skills_dir = os.path.join(role_path, "skills")
    if os.path.isdir(skills_dir):
        for name in sorted(os.listdir(skills_dir)):
            entry = os.path.join(skills_dir, name)
            if not os.path.isdir(entry):
                out.append(
                    f"{role}/skills/{name}: not a directory — role.py "
                    "installs only directories here, and skips the rest silently"
                )
            elif not os.path.isfile(os.path.join(entry, "SKILL.md")):
                out.append(f"{role}/skills/{name}/: no SKILL.md to be discovered by")
    commands_dir = os.path.join(role_path, "commands")
    if os.path.isdir(commands_dir):
        for name in sorted(os.listdir(commands_dir)):
            entry = os.path.join(commands_dir, name)
            if not (os.path.isfile(entry) and name.endswith(".md")):
                out.append(
                    f"{role}/commands/{name}: not a .md file — role.py "
                    "installs only .md files here, and skips the rest silently"
                )
    return out


def parse_frontmatter(text: str) -> dict[str, Any] | None:
    """Parse the small YAML subset the assembler emits (no external dep)."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return None
    meta: dict[str, Any] = {}
    key: str | None = None
    for raw in match.group(1).split("\n"):
        if not raw.strip():
            continue
        if raw.startswith("  - ") or raw.startswith("    "):
            if key is None:
                continue
            item = raw.strip().lstrip("- ").strip()
            if ":" in item and not item.startswith('"'):
                sub, _, value = item.partition(":")
                value = value.strip()
                if value.startswith('"'):
                    try:
                        value = json.loads(value)
                    except json.JSONDecodeError:
                        pass
                # "  - k: v" opens a mapping and "    k: v" continues it: two origins are two records, never one with
                # the second's fields over the first's (slices.py origin_projects reads every record's project).
                if raw.startswith("    ") and isinstance(meta.get(key), list) and meta[key] and isinstance(meta[key][-1], dict):
                    meta[key][-1][sub.strip()] = value
                else:
                    meta.setdefault(key, []).append({sub.strip(): value})
            else:
                try:
                    item = json.loads(item)
                except json.JSONDecodeError:
                    pass
                meta.setdefault(key, []).append(item)
            continue
        if ":" in raw:
            key, _, value = raw.partition(":")
            key = key.strip()
            value = value.strip()
            if value == "":
                meta[key] = []
            else:
                try:
                    meta[key] = json.loads(value)
                except json.JSONDecodeError:
                    # MATCH assembler/slices.py decode_scalar's fallback, which strips the
                    # outer quotes when json.loads fails. Keeping them here made
                    # the two parsers disagree about the same file: a
                    # description written with unescaped inner quotes — which
                    # yaml_scalar would never emit, so it is hand-edited or
                    # pre-dates the current assembler — came back quoted to lint
                    # and unquoted to assemble. Every length, pattern and
                    # equality judgement lint makes on that field was therefore
                    # made on a different string than the index was generated
                    # from. Found because the INDEX description check below fired
                    # on three slices that were not actually drifted.
                    meta[key] = value.strip('"') if value.startswith('"') else value
    return meta


SESSION_TEMP_REFERENCE = re.compile(r"(^|/)(tmp/claude|scratchpad/)|^/tmp/")


def check_durable_references(role: str, crossref: dict[str, Any]) -> list[str]:
    """A crossref key must still resolve after its session is gone.

    The index's whole value is outliving the observation buffer: ADRs,
    PRs, commits and migrations resolve against git and GitHub. A path
    into a session scratchpad resolves against nothing — it names a
    directory belonging to one session on one machine, dead by the
    time anyone reads it, yet still shaped like a file to open. Three
    such keys reached the repo from other sessions before this check
    existed; `assembler/core.py normalize_artifact` now collapses them to a
    `scratch:` pseudo-path on the way in, and this catches any that
    arrive by another route (a hand edit, an older generator).

    Both `scratch:name` and `scratch:name#<digest>` are valid. The
    digest was added later, to keep two dead paths that share a basename
    from merging into one node; it hashes the ORIGINAL path, which no
    buffer still holds for the keys written before it, so those keep the
    bare form permanently. This check is about the session path being
    gone, which is true of both.
    """
    findings: list[str] = []
    for kind, values in (crossref.get("index") or {}).items():
        for value in values:
            if SESSION_TEMP_REFERENCE.search(value):
                findings.append(
                    f"{role}/crossref.json: index.{kind} key {value!r} is a "
                    "session-local temp path and will not resolve for anyone "
                    "else — use the 'scratch:' form"
                )
    return findings


def project_tools_findings(root: str) -> list[str]:
    """projects/registry.json `tools` (bin/fabric-tools): each a name, a
    proof that is a command line, a reason, where it lives (host or
    account), roles the catalogue knows, optional a boolean. And no
    fabric cleanup may remove a declared tool: runtime/claude-code/
    retire-*.py's RETIRED names none, so a fabric change cannot take a
    project's tool away again as it once took the Doppler CLI (the owner,
    2026-10-07)."""
    import ast
    import glob
    import shlex
    out: list[str] = []
    try:
        projects = (json.load(open(roots.projects_registry(), encoding="utf-8"))
                    .get("projects") or {})
    except (OSError, ValueError):
        return out
    try:
        roles = {r["id"] for r in json.load(open(roots.role_catalog(),
                                                 encoding="utf-8"))["roles"]}
    except (OSError, ValueError, KeyError, TypeError):
        roles = None
    declared: set[str] = set()
    for pid, entry in sorted(projects.items()):
        tools = entry.get("tools")
        if tools is None:
            continue
        where = f"projects/registry.json: {pid}.tools"
        if not isinstance(tools, list):
            out.append(f"{where}: not a list")
            continue
        for i, tool in enumerate(tools):
            at = f"{where}[{i}]"
            if not isinstance(tool, dict):
                out.append(f"{at}: not an object")
                continue
            for key in ("name", "proof", "why"):
                if not isinstance(tool.get(key), str) or not tool[key].strip():
                    out.append(f"{at}: {key} missing")
            if tool.get("where") not in ("host", "account"):
                out.append(f"{at}: where is {tool.get('where')!r}; host or account")
            if "optional" in tool and not isinstance(tool["optional"], bool):
                out.append(f"{at}: optional is not a boolean")
            if "roles" in tool and (not isinstance(tool["roles"], list) or (roles is not None
                                    and any(r not in roles for r in tool["roles"]))):
                out.append(f"{at}: roles must be catalogued role ids")
            try:
                argv0 = shlex.split(tool.get("proof") or "")[:1]
            except ValueError:
                argv0 = []
                out.append(f"{at}: proof is not a command line")
            for n in (tool.get("name"), *(os.path.basename(a) for a in argv0)):
                if isinstance(n, str) and n:
                    declared.add(n)
    for script in sorted(glob.glob(os.path.join(root, "runtime", "claude-code", "retire-*.py"))):
        try:
            with open(script, encoding="utf-8") as fh, warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)   # the script's own invalid escape is ruff's to report
                tree = ast.parse(fh.read())
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            targets = (node.targets if isinstance(node, ast.Assign)
                       else [node.target] if isinstance(node, (ast.AnnAssign, ast.AugAssign)) else [])
            if any(getattr(t, "id", "") == "RETIRED" for t in targets):
                try:
                    # An augmented RETIRED += (...) adds to what the lint
                    # cannot see whole: it is refused as computed.
                    if isinstance(node, ast.AugAssign):
                        raise ValueError("augmented")
                    paths = ast.literal_eval(node.value)
                except ValueError:
                    # A computed RETIRED cannot be checked, so it is refused,
                    # never skipped: the check is the reason it is a literal.
                    out.append(f"{os.path.relpath(script, root)}: RETIRED is not a literal; the lint cannot see what it removes")
                    continue
                for path in paths:
                    base = os.path.basename(str(path).rstrip("/")).lstrip(".")
                    if base in declared:
                        out.append(f"{os.path.relpath(script, root)}: RETIRED removes {path!r}, a tool a project "
                                   "declares (projects/registry.json tools) — a fabric cleanup never takes one away")
    return out


def client_findings() -> list[str]:
    """Every project names a client that projects/clients.json defines
    (ADR-045 §5 rule 5): a working copy resolves remote -> project ->
    client, and a client missing there resolves to nothing. Beside the
    registry, so an operator tree carries both. Every tree whose registry has
    projects is judged: deleting clients.json and every client field must not
    pass lint."""
    reg_path = roots.projects_registry()
    clients_path = os.path.join(os.path.dirname(reg_path), "clients.json")
    if not os.path.exists(reg_path):
        return []
    try:
        projects = json.load(open(reg_path, encoding="utf-8")).get("projects") or {}
    except (OSError, ValueError):
        return []  # the registry's own parse is reported elsewhere
    try:
        clients = json.load(open(clients_path, encoding="utf-8")).get("clients") or {}
    except FileNotFoundError:
        clients = {}
    except (OSError, ValueError) as e:
        return [f"projects/clients.json: unreadable ({e.__class__.__name__})"]
    findings = []
    for pid, entry in sorted(projects.items()):
        client = entry.get("client") if isinstance(entry, dict) else None
        if not client:
            findings.append(f"projects/registry.json: project {pid!r} names no client (ADR-045 §5 rule 5)")
        elif client not in clients:
            findings.append(f"projects/registry.json: project {pid!r} names client {client!r}, "
                            "which projects/clients.json does not define")
    return findings


def _registry_projects() -> dict[str, Any] | None:
    try:
        with open(roots.projects_registry(), encoding="utf-8") as fh:
            projects = json.load(fh).get("projects") or {}
    except (OSError, ValueError, AttributeError):
        return None  # the registry's own parse is reported elsewhere
    return projects if isinstance(projects, dict) else None


def project_rename_findings() -> list[str]:
    """`renamed_from` (the ids a project had) and `programs` (the names of the project's own binaries, which a generic file may
    name) of projects/registry.json. An old id resolves to exactly one project (workingcopy.canonical_project), so it is a
    well-formed id, no project's current id (a new project registered under it would be shadowed, or would shadow), not the
    project's own and not another project's `renamed_from`. A program is a name, listed once, and never another project's id or
    old id: the exemption it gives a generic file must not cover a project that did not declare it. The project's own id or
    old id may be a program (a binary keeps the name it shipped under): it is that project's name, and old ids are not
    counted by the generic-file rule."""
    projects = _registry_projects()
    if not projects:
        return []
    from registry_id import REGISTRY_ID
    findings: list[str] = []
    owner_of_old: dict[str, str] = {}
    for pid, entry in sorted(projects.items()):
        olds = entry.get("renamed_from") if isinstance(entry, dict) else None
        if olds is None:
            continue
        if not isinstance(olds, list) or not all(isinstance(o, str) for o in olds):
            findings.append(f"projects/registry.json: project {pid!r}: renamed_from is not a list of ids")
            continue
        for old in olds:
            if not REGISTRY_ID.fullmatch(old):
                findings.append(f"projects/registry.json: project {pid!r}: renamed_from {old!r} is not a project id")
            elif old == pid:
                findings.append(f"projects/registry.json: project {pid!r}: renamed_from lists its own id")
            elif old in projects:
                findings.append(f"projects/registry.json: project {pid!r}: renamed_from {old!r} is the current id of another project")
            elif old in owner_of_old and owner_of_old[old] != pid:
                findings.append(f"projects/registry.json: renamed_from {old!r} is listed by {owner_of_old[old]!r} and {pid!r}")
            elif olds.count(old) > 1:
                findings.append(f"projects/registry.json: project {pid!r}: renamed_from lists {old!r} twice")
            owner_of_old.setdefault(old, pid)
    def holder(name: str) -> str | None:
        return name if name in projects else owner_of_old.get(name)
    for pid, entry in sorted(projects.items()):
        programs = entry.get("programs") if isinstance(entry, dict) else None
        if programs is None:
            continue
        if not isinstance(programs, list) or not all(isinstance(p, str) and PROGRAM_NAME.fullmatch(p) for p in programs):
            findings.append(f"projects/registry.json: project {pid!r}: programs is not a list of program names ({PROGRAM_NAME.pattern})")
            continue
        for program in programs:
            if programs.count(program) > 1:
                findings.append(f"projects/registry.json: project {pid!r}: programs lists {program!r} twice")
            if holder(program) not in (None, pid):
                findings.append(f"projects/registry.json: project {pid!r}: program {program!r} is the id of another project, "
                                "which a program's exemption would hide from the generic-file rule")
    return findings


# A binary or config name: what a command line or a unit file spells, no path and no space.
PROGRAM_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _settings_repo_name(v: str) -> bool:
    # Same test as arm_policy.is_repo_name (REPO_NAME, no "." or ".." part).
    return re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", v) is not None and all(x not in (".", "..") for x in v.split("/"))


def settings_repo_findings() -> list[str]:
    """Every client some registered project names has a `settings_repo` in
    projects/clients.json, an <owner>/<repo>: from step C (the reader in
    tools/fabric/github/arm_policy.py) fabric-pr arm reads a repository's
    arming policy, repos/<repo>.json, from its client's settings repository,
    so a project whose client has none would be armed under no policy at
    all. Not read by anything today. The name is judged by the regex of
    arm_policy.REPO_NAME and its is_repo_name (`.` and `..` are no part),
    copied here because lint does not import tools/fabric/github. A client
    without projects needs none. A client missing from clients.json
    is client_findings' to report."""
    reg_path = roots.projects_registry()
    clients_path = os.path.join(os.path.dirname(reg_path), "clients.json")
    try:
        projects = json.load(open(reg_path, encoding="utf-8")).get("projects") or {}
        clients = json.load(open(clients_path, encoding="utf-8")).get("clients") or {}
    except (OSError, ValueError):
        return []  # an unreadable file is reported by its own check
    used = {e.get("client") for e in projects.values() if isinstance(e, dict)}
    findings = []
    for name in sorted(c for c in used if isinstance(c, str) and c in clients):
        entry = clients[name]
        repo = entry.get("settings_repo") if isinstance(entry, dict) else None
        if not (isinstance(repo, str) and _settings_repo_name(repo)):
            findings.append(f"projects/clients.json: client {name!r} has projects and no settings_repo "
                            "<owner>/<repo> (its arming policies would be read from nowhere)")
    return findings


def license_findings(root: str, registry: bool = True) -> list[str]:
    """This repository is one license, Apache-2.0, throughout — REUSE.toml
    assigns nothing else, but for code ported from elsewhere, which keeps
    its upstream notice beside ours: `Apache-2.0 AND <its license>`, with
    the upstream named in SPDX-FileContributor (agent-fabric ADR-066 §5
    rule 10, gavel's MIT). Every identifier it uses has its text under
    LICENSES/. projects/registry.json names each project's OWN
    license as information about that project's tree; it is required (a
    project with no stated license cannot be reasoned about) but binds
    nothing here. A project's knowledge never lives here at all."""
    findings: list[str] = []
    reg_path = roots.projects_registry()
    reuse_path = os.path.join(root, "REUSE.toml")
    # Without `registry` (no operator here by design, roots.operator_checks_elsewhere) the registry's half is
    # lint's to say skipped, and this repository's own licence below is still judged.
    if registry and not os.path.exists(reg_path):
        return findings
    try:
        registry_doc = json.load(open(reg_path, encoding="utf-8")) if registry else {}
    except (OSError, ValueError):
        return findings  # the registry's own parse is reported elsewhere
    for pid, entry in sorted((registry_doc.get("projects") or {}).items()):
        lic = entry.get("license")
        if not isinstance(lic, str) or not lic:
            findings.append(f"projects/registry.json: project {pid!r} names no license")
        if os.path.isdir(roots.memory_dir("projects", pid)):
            findings.append(f"memory/projects/{pid}/: a project's knowledge lives in the project's repository "
                            "(<working copy>/.agent-fabric/memory/), not here")
    if not os.path.exists(reuse_path):
        findings.append("REUSE.toml: missing; the repository states its license there")
        return findings
    try:
        import tomllib
        reuse = tomllib.load(open(reuse_path, "rb"))
    except Exception as exc:  # noqa: BLE001 - any parse failure is the finding
        return [f"REUSE.toml: does not parse ({exc})"]
    licenses_dir = os.path.join(root, "LICENSES")
    for ann in reuse.get("annotations") or []:
        lic = ann.get("SPDX-License-Identifier", "")
        terms = lic.split(" AND ") if isinstance(lic, str) else []
        ported = len(terms) > 1 and "Apache-2.0" in terms and bool(ann.get("SPDX-FileContributor"))
        if lic != "Apache-2.0" and not ported:
            findings.append(f"REUSE.toml: assigns {lic!r} to {ann.get('path')}; this repository is Apache-2.0 throughout, "
                            "or 'Apache-2.0 AND <license>' for a port that names its upstream in SPDX-FileContributor")
        for term in terms if lic else []:
            if not os.path.exists(os.path.join(licenses_dir, term + ".txt")):
                findings.append(f"REUSE.toml: {term!r} has no LICENSES/{term}.txt")
    return findings


CLASS_DOCS = {
    # Where the class list is written out for a reader; each must name every
    # class in routing/capabilities.json and nothing that is not one — the
    # README said `review` for a class named code-review until 2026-09-16.
    "README.md": r"`routing/capabilities.json` classes:([^|\n]*)",
    "CLAUDE.md": r"name a capability class in `subagent_type`[^.]*?the five\s+are (.*?)— and",
}


def class_doc_findings(root: str) -> list[str]:
    """The capability class names a document lists must be exactly the
    classes routing/capabilities.json defines."""
    findings: list[str] = []
    cap_path = os.path.join(root, "routing", "capabilities.json")
    try:
        classes = set((json.load(open(cap_path, encoding="utf-8")).get("classes") or {}).keys())
    except (OSError, ValueError):
        return findings  # the file's own parse is reported by the routing check
    if not classes:
        return findings
    for rel, pattern in CLASS_DOCS.items():
        path = os.path.join(root, rel)
        try:
            text = open(path, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(pattern, text, flags=re.S)
        if not m:
            findings.append(f"{rel}: the capability class list was not found (lint looks for {pattern!r})")
            continue
        named = set(re.findall(r"`([a-z][a-z0-9-]*)`", m.group(1)))
        for extra in sorted(named - classes):
            findings.append(f"{rel}: names capability class {extra!r}, which routing/capabilities.json does not define "
                            f"(classes: {', '.join(sorted(classes))})")
        for missing in sorted(classes - named):
            findings.append(f"{rel}: does not name capability class {missing!r} (routing/capabilities.json defines it)")
    return findings


def agent_source_findings(root: str) -> list[str]:
    """A committed agent definition carries no routed value.

    `model:` and `effort:` are written into the installed copy by
    runtime/claude-code/install-agent-files.sh, from routing/. A value
    hand-written into the source here would be the second place a class's
    model or thinking is decided, and the one nobody updates — the source's
    `model:` is the tier alias the class rides, never a resolved id."""
    findings: list[str] = []
    # Every committed source of an INSTALLED agent file, not only the
    # class files: the locale worker is installed the same way and was
    # outside this scan, so a hand-written level there had no second
    # writer to refuse it (review of 2026-09-23).
    sources: list[tuple[str, str]] = []
    agents = os.path.join(root, "runtime", "claude-code", "agents")
    for name in sorted(os.listdir(agents)) if os.path.isdir(agents) else []:
        if name.endswith(".md"):
            sources.append((os.path.join("runtime", "claude-code", "agents", name),
                            os.path.join(agents, name)))
    locales = os.path.join(roots.role_dir("language-culture"), "locale")
    for suffix in sorted(os.listdir(locales)) if os.path.isdir(locales) else []:
        worker = os.path.join(roots.locale_dir("language-culture", suffix), "worker.md")
        if os.path.isfile(worker):
            sources.append((f"identities/roles/language-culture/locale/{suffix}/worker.md", worker))
    for rel, path in sources:
        try:
            text = open(path, encoding="utf-8").read()
        except OSError:
            continue
        head = text.split("---", 2)[1] if text.startswith("---") and "---" in text[3:] else text
        if re.search(r"^effort:", head, flags=re.M):
            findings.append(f"{rel}: carries a hand-written 'effort:'. The level is routing/effort.json's and is "
                            "written into the installed copy by install-agent-files.sh; a second source here is "
                            "the one that goes stale.")
    return findings


# Generic surfaces: what every managed project shares. A project's name
# there is project truth in the control plane — the review of 2026-09-16
# found one project's port variable in a role skill, its gpg wrapper in
# the provisioner, its channel as a GZCoord default.
GENERIC_DIRS = ("identities/roles", "runtime/provisioning", "runtime/claude-code", "runtime/hostexec",
                "runtime/openrouter", "tools/fabric", "bin",
                "communication/gzcoord/skills")


# tools/fabric/gzcoord/carrier/ is ADR-064's carrier: the managed project it names
# there is the transport the package drives, a dependency, not that project's truth.
# The adapters outside it name it through the package's constant, so the exemption
# stays this one directory.
GENERIC_SKIP = ("history/", "/test_", "/tests/", "README.md", "tools/fabric/gzcoord/carrier/")


# The shared skills under policies/ are generic too (ADR-016 rule 1). The
# rest of policies/ is not walked: its authority texts and guards describe
# the fabric's own history with the projects it serves.
GENERIC_FILES = ("policies/*/SKILL.md",)


# The fabric's own remote is not a managed project's name: under gzapi-org
# until the move to BlueTeam-OU, both while clones still name the old one.
FABRIC_SELF = ("gzapi-org/agent-fabric", "BlueTeam-OU/agent-fabric")


# An engine name the hashed rule (hashed_findings) reads as a repository's, which it is not: the variable is the
# arming guard's (guards/model_pins.py), named for agent-fabric's own settings file before any repository took the
# spelling. As FABRIC_SELF, exempt as exactly this string, so the repository's name anywhere else is still refused.
HASHED_SELF = ("AGENT_FABRIC_SETTINGS_FILE",)


# The fabric's own operator (agent-fabric ADR-045 §8): the engine clones it
# beside itself and resolves the hosts registry through it, so its name is
# the fabric's own, as agent-fabric's is, until a later step of the move
# makes the operator a setting. Spelled here, in a file lint fences, not
# read from operator_checkout.OPERATOR_DIR, which a contributor's entry holds.
OPERATOR_PROJECT_ID = "blueteam-fabric"


# The carrier's pin and roster, fenced in lint.py's CONTRIBUTOR_NEVER: every
# account installs what they name. Spelled out here, in a file lint fences,
# rather than built from the carrier package's CARRIER_NAME, which sits in a
# contributor's entry and would move the fence with it. Exempt from the
# project-name rule as exactly these strings, as FABRIC_SELF is.
CARRIER_FENCE = ("runtime/interweave/roster.json", "runtime/interweave/release.json")


# A skill carries rules, not the occasion that produced them (ADR-016 §5):
# no dates, no pull-request numbers, no one account's login — the reader
# cannot check them and they read as stale the week after. Its description
# is the only thing a session sees before loading it, so it must say WHEN
# to load it. Held by review until now (ADR-016 §6); these are the
# mechanical halves. A numbered login (backend-dev-01) names one account;
# a login that is also a role slug or a word ("user", "db-admin") cannot be
# told from the role or the word, and is left to review.
SKILL_DATE_RE = re.compile(r"\b20\d\d-\d\d-\d\d\b")


# "#57", "PR 57", "pull request 57", and a number glued to a word
# ("PR#57", "repo#12") — the last escaped the first pattern's lookbehind.
SKILL_PR_RE = re.compile(r"(?<![\w/&])#\d{2,}\b|\b[A-Za-z][\w.-]*#\d+\b|\bPR \d+\b|\bpull request #?\d+\b", re.I)


SKILL_CUE_RE = re.compile(r"\b(when|before|whenever)\b", re.I)


def skill_findings(root: str) -> list[str]:
    findings: list[str] = []
    try:
        placement = (json.load(open(roots.hosts_registry(environ=lint_environ()),
                                    encoding="utf-8")).get("placement") or {})
    except (OSError, ValueError):
        placement = {}
    logins = sorted(lg for lg in placement if re.search(r"-\d+$", lg))
    for top in ("policies", "communication", "identities"):
        for dirpath, dirnames, filenames in os.walk(os.path.join(root, top)):
            dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "locale")]
            if "SKILL.md" not in filenames:
                continue
            path = os.path.join(dirpath, "SKILL.md")
            rel = os.path.relpath(path, root)
            try:
                text = open(path, encoding="utf-8").read()
            except OSError:
                continue
            fm = parse_frontmatter(text) or {}
            desc = str(fm.get("description") or "")
            if not SKILL_CUE_RE.search(desc):
                findings.append(f"{rel}: the description names no occasion to load the skill "
                                "(\"when …\", \"before …\") — it is all a session sees before loading it")
            # The description is scanned too: it is the one part of a skill
            # every session sees, and an occasion there is the likeliest.
            body = desc + "\n" + re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.DOTALL)
            for label, rx in (("a date", SKILL_DATE_RE), ("a pull-request number", SKILL_PR_RE)):
                m = rx.search(body)
                if m:
                    findings.append(f"{rel}: carries {label} ({m.group(0)!r}) — a skill carries the rule, "
                                    "the occasion goes in the commit or a record (ADR-016)")
            for lg in logins:
                if re.search(rf"(?<![\w/-]){re.escape(lg)}(?![\w-])", body):
                    findings.append(f"{rel}: names the account {lg!r} — a skill is for whoever holds the role (ADR-016)")
    return findings


def declared_programs() -> list[re.Pattern]:
    """One pattern per program name a project's registry entry declares (`programs`): the name as a word, whatever follows it
    that is no letter or digit (`deck-bin.service`, `deck-bin_x`). The pattern only finds where a program is named; what it
    exempts is decided in `project_name_findings`, by span, so a program never hides an id that continues it.
    A malformed `programs` declares nothing: project_rename_findings reports it, and a name nobody can read is no exemption."""
    out: dict[str, None] = {}
    for entry in (_registry_projects() or {}).values():
        programs = entry.get("programs") if isinstance(entry, dict) else None
        if isinstance(programs, list):
            out.update((p, None) for p in programs if isinstance(p, str) and PROGRAM_NAME.fullmatch(p))
    return [re.compile(r"(?<![A-Za-z0-9])" + re.escape(p) + r"(?![A-Za-z0-9])") for p in sorted(out)]


def generic_files(root: str, roles: bool = True):
    """(path, root-relative path) of every generic file project_name_findings reads: GENERIC_DIRS and GENERIC_FILES, less
    GENERIC_SKIP, the tests and the binaries. `roles=False` leaves out identities/roles, the operator's since move-plan
    step B: the hashed rule judges the engine's own text, and the operator's is its literal rules' to judge."""
    def walked():
        for rel in GENERIC_DIRS:
            if rel == "identities/roles" and not roles:
                continue
            # The roles are the operator's (move-plan step B), read where roots puts them, not through a shim.
            base = roots.roles_dir() if rel == "identities/roles" else os.path.join(root, rel)
            if not os.path.isdir(base):
                continue
            for dirpath, dirnames, filenames in os.walk(base):
                dirnames[:] = sorted(d for d in dirnames if d not in ("node_modules", "__pycache__", ".git"))
                for name in sorted(filenames):
                    yield dirpath, name
        for pattern in GENERIC_FILES:
            for full in sorted(glob.glob(os.path.join(root, pattern))):
                yield os.path.dirname(full), os.path.basename(full)
    for dirpath, name in walked():
        full = os.path.join(dirpath, name)
        relpath = os.path.relpath(full, root)
        if any(x in relpath + ("/" if os.path.isdir(full) else "") for x in GENERIC_SKIP) or name.startswith("test_") or name.endswith((".png", ".jpg", ".txt", ".lock")):
            continue
        yield full, relpath


def generic_probe(line: str) -> str:
    """The line less the fabric's own remote and the carrier's fence paths, which name a project as the fabric's own."""
    for exempt in FABRIC_SELF + CARRIER_FENCE:
        line = line.replace(exempt, "")
    return line


def project_name_findings(root: str) -> list[str]:
    """A managed project's id (projects/registry.json) must not appear in
    a generic file: a role's skills, the provisioning, the harness
    adapters, the tools, the GZCoord runtime. What a project needs said
    goes in its own integration (projects/<id>/) or its working copy's
    .agent-fabric/ remit. The fabric's own id and remote are exempt; so
    are tests, READMEs and history.

    A program a project declares (`programs`, agent-fabric ADR-004 §5 rule 2) is not the project's name: an id match that
    lies wholly inside a program's match is exempt, and any other is not. So an id that continues a program (`gz-decks`
    past a program `gz`, `proj.part` past `proj`) is still refused, and a program followed by a suffix (`deck-bin.service`)
    hides the shorter id inside it (`deck`). Old ids (`renamed_from`) are not counted here: nothing writes one."""
    findings: list[str] = []
    try:
        ids = sorted((json.load(open(roots.projects_registry(), encoding="utf-8")).get("projects") or {}).keys())
    except (OSError, ValueError):
        return findings
    ids = [i for i in ids if i not in (layout.FABRIC_PROJECT_ID, OPERATOR_PROJECT_ID)]
    if not ids:
        return findings
    programs = declared_programs()
    pats = []
    for pid in ids:
        pats.append(re.compile(r"(?<![A-Za-z0-9])" + re.escape(pid) + r"(?![A-Za-z0-9.])", re.I))
        pats.append(re.compile(r"\b" + re.escape(re.sub(r"[^A-Za-z0-9]", "_", pid).upper()) + r"_"))
    for full, relpath in generic_files(root):
        try:
            with open(full, encoding="utf-8") as fh:
                for n, line in enumerate(fh, 1):
                    probe = generic_probe(line)
                    spans = [m.span() for rx in programs for m in rx.finditer(probe)]
                    for pat in pats:
                        # Every match, not the first: an exempt one must not hide a later one on the line.
                        m = next((m for m in pat.finditer(probe)
                                  if not any(a <= m.start() and m.end() <= b for a, b in spans)), None)
                        if m:
                            findings.append(f"{relpath}:{n}: names a managed project ({m.group(0)!r}) in a generic file; "
                                            "project truth goes in projects/<id>/ or the project's .agent-fabric/ remit")
                            break
        except (OSError, UnicodeDecodeError):
            continue
    return findings


def load_hashed_names(root: str) -> None:
    """HASHED_NAMES from the engine's hashes, when the fleet's own list is absent; a missing or broken hashes file leaves
    it empty, and hashed_findings says so."""
    HASHED_NAMES.clear()
    if os.path.lexists(roots.policy("hygiene.json")):
        return
    try:
        HASHED_NAMES.update(hygiene_hashes.load(os.path.join(root, hygiene_hashes.HASHES_FILE)))
    except hygiene_hashes.HashesError:
        pass


def hashed_findings(root: str) -> list[str]:
    """The operator's literals in the engine's own text, found by their hashes (lint_rules/hygiene_hashes.py; agent-fabric
    ADR-050 §5 rule 12, A 2026-12-12): a project id or repository name in a generic file, as project_name_findings reads
    one, and a name or handle from the fleet's hygiene list there or in the launch-prompt sections. Run with the operator
    present too, not only where its checks run elsewhere: every account has an operator, so a rule run only without one
    would meet its first false positive as a red public CI, and blueteam-fabric's CI would never judge what agent-fabric's
    does. A tree that carries the engine's code and no hashes file, or a broken one, is a finding: it judges nothing."""
    path = os.path.join(root, hygiene_hashes.HASHES_FILE)
    if not os.path.lexists(path):
        if os.path.isfile(os.path.join(root, roots.ENGINE_MARKER)):
            return [f"{hygiene_hashes.HASHES_FILE}: missing; the engine's text is judged against it "
                    "(fabric-hygiene export-hashes writes it from the operator's tree)"]
        return []
    try:
        doc = hygiene_hashes.load(path)
    except hygiene_hashes.HashesError as exc:
        return [f"{hygiene_hashes.HASHES_FILE}: {exc}"]
    findings: list[str] = []
    prompt_dir = os.path.join(root, "identities", "prompt")
    prompts = [(os.path.join(d, n), os.path.relpath(os.path.join(d, n), root))
               for d, _dirs, names in sorted(os.walk(prompt_dir)) for n in sorted(names)] if os.path.isdir(prompt_dir) else []
    for full, relpath, kinds in [*((f, r, ("projects", "names")) for f, r in generic_files(root, roles=False)),
                                 *((f, r, ("names",)) for f, r in prompts)]:
        try:
            with open(full, encoding="utf-8") as fh:
                lines = fh.readlines()
        except (OSError, UnicodeDecodeError):
            continue
        for n, line in enumerate(lines, 1):
            probe = generic_probe(line)
            for spelled in HASHED_SELF:
                probe = probe.replace(spelled, "")
            hits = hygiene_hashes.line_hits(probe, doc, kinds)
            if not hits:
                continue
            kind, text = hits[0]
            # A person's name is never echoed: lint output is a CI log, which outlives a force-push that takes the name
            # off the branch. The line is enough to find it; a column is not given, as the hit's offsets are in the
            # probe, which lost the exempt strings before it. A project's id is no person's and is said as written.
            if kind == "projects":
                findings.append(f"{relpath}:{n}: {text!r} is a managed project or repository (projects/registry.json); "
                                "project truth goes in projects/<id>/ or the project's .agent-fabric/ remit "
                                f"(matched by its hash in {hygiene_hashes.HASHES_FILE})")
            else:
                findings.append(f"{relpath}:{n}: a name or handle on the fleet's hygiene list; name a person by role, "
                                f"an account by whose it is (matched by its hash in {hygiene_hashes.HASHES_FILE})")
    return findings


LENS_BODY_CAP = 1500


LENS_DESCRIPTION_CAP = 120


LENS_NAME_RE = re.compile(r"^[a-z][a-z0-9-]*$")


def review_lens_findings(root: str) -> list[str]:
    """runtime/claude-code/review/lenses/<name>.md: the review lens
    vocabulary IS this directory (bin/fabric-review lenses lists it, the
    brief renderer inlines a named one). Each file: `name:` equal to the
    filename, a one-line `description:`, a body under the cap — a lens
    biases a review and is paid on every dispatch that names it."""
    findings: list[str] = []
    base = os.path.join(root, "runtime", "claude-code", "review", "lenses")
    if not os.path.isdir(base):
        return findings
    names = sorted(os.listdir(base))
    if "general.md" not in names:
        findings.append("runtime/claude-code/review/lenses/: no general.md — the renderer adds `general` to every brief")
    for fn in names:
        rel = f"runtime/claude-code/review/lenses/{fn}"
        if not fn.endswith(".md"):
            findings.append(f"{rel}: not a lens (.md)")
            continue
        text = open(os.path.join(base, fn), encoding="utf-8").read()
        m = FRONTMATTER_RE.match(text)
        if not m:
            findings.append(f"{rel}: no frontmatter (name:, description:)")
            continue
        meta = dict(line.split(":", 1) for line in m.group(1).split("\n") if ":" in line)
        meta = {k.strip(): v.strip() for k, v in meta.items()}
        stem = fn[:-3]
        if meta.get("name") != stem or not LENS_NAME_RE.fullmatch(stem):
            findings.append(f"{rel}: name {meta.get('name')!r} must equal the filename and be a lowercase slug")
        desc = meta.get("description", "")
        if not desc or len(desc) > LENS_DESCRIPTION_CAP:
            findings.append(f"{rel}: description missing or over {LENS_DESCRIPTION_CAP} characters (one line, shown by fabric-review lenses)")
        body = text[m.end():]
        if len(body.encode()) > LENS_BODY_CAP:
            findings.append(f"{rel}: body is {len(body.encode())} bytes; the cap is {LENS_BODY_CAP} (a lens is paid on every dispatch that names it)")
        if not body.strip():
            findings.append(f"{rel}: empty body")
    return findings


def key_lineage_findings() -> list[str]:
    """ADR-038 §5 rule 2: every committed agent key is the one its
    lineage records and carries its parent's certification. Read by
    tools/fabric/secretstore/lineage.py in a throwaway keyring: a module of
    the standard library alone, fenced from contributors, so that no
    contributor change makes this answer clean (review of #106). No keys
    committed yet is clean; a host without gpg is said, not passed silently."""
    if not os.path.isdir(roots.keys_dir()):
        return []
    if not shutil.which("gpg"):
        return ["identities/keys/: gpg is not installed here, so no key's lineage could be checked"]
    spec = importlib.util.spec_from_file_location(
        "fabric_secret_lineage",
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "secretstore", "lineage.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    # Keys are instance data (ADR-045): verify takes the tree that holds identities/keys.
    return mod.verify(roots.operator_root())
