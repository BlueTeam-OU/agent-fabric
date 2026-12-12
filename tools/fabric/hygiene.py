#!/usr/bin/env python3
"""tools/fabric/hygiene.py — `fabric-hygiene`: the engine's hashes of the operator's literals (agent-fabric ADR-050 §5
rule 12, A 2026-12-12; bin/fabric-hygiene is its shim).

CONTRACT
  argv      export-hashes [--operator DIR] [--engine DIR]
            check-hashes --engine DIR [--operator DIR]
            add LITERAL [--label TEXT] [--refer-as TEXT] [--operator DIR] [--engine DIR]
  env       AGENT_FABRIC_OPERATOR (through roots: the operator tree when --operator is not given), PATH (git, for the
            stamp). GIT_* is dropped at the start: a hook's GIT_DIR would stamp another repository's commit.
  stdin     not read
  stdout    what was written, or the counts check-hashes compares; never a literal, never a hash
  stderr    every refusal, prefixed `fabric-hygiene: `
  exit      0 written, unchanged or in step; 1 check-hashes found the engine's file out of step; 2 refused (a bad
            argument, an operator file missing or malformed, an engine file check-hashes cannot read)

What each verb does:
  export-hashes  reads the operator's projects/registry.json and policies/hygiene.json and writes the engine's
                 tools/fabric/hygiene-hashes.json whole: per kind (names, projects, programs) the sorted sha256 of each
                 literal's normalised token (a program's exact spelling) (lint_rules/hygiene_hashes.py, the one definition the lint reads too), the
                 longest literal's word count, the scheme, and a stamp: the operator commit that last touched the two
                 files, and whether either differs from it. No time, no host, no path: the same operator files give
                 the same bytes.
  check-hashes   builds the same document from the operator tree and compares its hashes with the engine's file,
                 for blueteam-fabric's CI: `missing N` (in the operator, not in the engine's file), `stale M` (in the
                 file, in no operator literal). Counts only: a CI log is no place for which name drifted. The stamp is
                 not compared, so an unrelated registry commit does not turn it red.
  add            appends one entry to the operator's list, a pattern built from the literal in the spellings the
                 hashes match (any case, words joined by any separator or none, a digit tail) with the literal in its
                 `literals`, then exports the hashes: the one way a literal is added, so the list and the hashes never
                 learn it apart. A literal already on the list writes nothing.

Which literals: every project id, old id (`renamed_from`) and repository name (`remotes`, `moved_from`) in the
registry, less agent-fabric's own and the operator's own (as project_name_findings exempts them); every declared
`programs` name, as the exemption it is (hashed as spelled, not normalised); and every `literals` word of the hygiene
list's entries.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import layout  # noqa: E402
import roots  # noqa: E402
from lint_rules import hygiene_hashes as hh  # noqa: E402
from lint_rules.docs import OPERATOR_PROJECT_ID  # noqa: E402

PROG = "fabric-hygiene"
EXEMPT_IDS = (layout.FABRIC_PROJECT_ID, OPERATOR_PROJECT_ID)
DEFAULT_LABEL = "a name on the fleet's hygiene list -- name a person by role, an account by whose it is"
GIT_TIMEOUT_S = 30


class Refused(Exception):
    pass


def say(msg: str) -> None:
    print(f"{PROG}: {msg}", file=sys.stderr)


def _read_json(path: str, what: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        raise Refused(f"{what} not found at {path}") from None
    except OSError as exc:
        raise Refused(f"{what} at {path} cannot be read ({exc.strerror or exc})") from None
    except ValueError as exc:
        raise Refused(f"{what} at {path} does not parse ({exc})") from None
    if not isinstance(doc, dict):
        raise Refused(f"{what} at {path} is not an object")
    return doc


def repo_name(remote: str) -> str:
    """git@host:owner/name.git, https://host/owner/name -> name."""
    return re.sub(r"\.git$", "", remote.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1])


def literals(operator: str) -> dict[str, list[str]]:
    """{kind: [literal, ...]} as the operator's two files hold them, before hashing."""
    projects = _read_json(roots.projects_registry(root=operator), "the projects registry").get("projects")
    if not isinstance(projects, dict):
        raise Refused("the projects registry has no \"projects\" object")
    out: dict[str, list[str]] = {"names": [], "projects": [], "programs": []}
    for pid, entry in projects.items():
        entry = entry if isinstance(entry, dict) else {}
        found = [pid, *(entry.get("renamed_from") or [])]
        found += [repo_name(r) for r in (entry.get("remotes") or []) + (entry.get("moved_from") or []) if isinstance(r, str)]
        out["projects"] += [x for x in found if isinstance(x, str) and x and x not in EXEMPT_IDS]
        out["programs"] += [p for p in (entry.get("programs") or []) if isinstance(p, str) and p]
    hygiene = _read_json(roots.policy("hygiene.json", root=operator), "the fleet's hygiene list")
    patterns = hygiene.get("patterns")
    if not isinstance(patterns, list):
        raise Refused("the fleet's hygiene list has no \"patterns\" list")
    for i, entry in enumerate(patterns):
        lits = entry.get("literals") if isinstance(entry, dict) else None
        if lits is None:
            continue
        if not isinstance(lits, list) or not all(isinstance(x, str) for x in lits):
            raise Refused(f"the fleet's hygiene list: patterns[{i}].literals is not a list of strings")
        out["names"] += lits
    for kind, values in out.items():
        for v in values:
            if not hh.normalise(v):
                raise Refused(f"a {kind} literal has no letter or digit to hash (the {kind} list, entry {values.index(v)})")
    return out


def _git(operator: str, *argv: str) -> str | None:
    try:
        p = subprocess.run(["git", "-C", operator, *argv], capture_output=True, text=True, timeout=GIT_TIMEOUT_S,
                           stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def stamp(operator: str) -> dict:
    """The operator commit that last touched the two files read, and whether the tree differs from it there. Not HEAD:
    before step D the operator sits inside agent-fabric, whose HEAD moves on every commit, and the file would never be
    the same twice. A tree that is no git checkout (a fixture) stamps no commit."""
    inputs = [os.path.relpath(p, operator) for p in (roots.projects_registry(root=operator), roots.policy("hygiene.json", root=operator))]
    commit = _git(operator, "log", "-1", "--format=%H", "--", *inputs)
    if not commit:
        return {"operator_commit": None, "differs": None}
    status = _git(operator, "status", "--porcelain", "--", *inputs)
    return {"operator_commit": commit, "differs": bool(status)}


def build(operator: str) -> dict:
    found = literals(operator)
    doc: dict = {
        "_comment": ("Written by fabric-hygiene export-hashes, never by hand (agent-fabric ADR-050 §5 rule 12): the sha256 of "
                     "\"<scheme>:<normalised literal>\" for each project, repository and program name in the operator's "
                     "registry and each literal of its hygiene list, read by lint (lint_rules/hygiene_hashes.py). An unkeyed "
                     "hash confirms a guess and lists nothing; the owner accepted that trade."),
        "scheme": hh.SCHEME,
        "built_from": stamp(operator),
        "max_words": max([hh.word_count(v) for values in found.values() for v in values] or [1]),
    }
    for kind in hh.KINDS:
        doc[kind] = sorted({hh.token_hash(v) if kind == "programs" else hh.literal_hash(v) for v in found[kind]})
    return doc


def render(doc: dict) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def hashes_path(engine: str) -> str:
    return os.path.join(engine, hh.HASHES_FILE)


def export(engine: str, operator: str) -> bool:
    """Write the engine's file from the operator tree; True when its bytes changed."""
    text = render(build(operator))
    path = hashes_path(engine)
    try:
        with open(path, encoding="utf-8") as fh:
            if fh.read() == text:
                return False
    except OSError:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)
    return True


def check(engine: str, operator: str) -> tuple[int, int, list[str]]:
    """(missing, stale, other differences said in words that name no literal)."""
    try:
        have = hh.load(hashes_path(engine))
    except hh.HashesError as exc:
        raise Refused(f"{hh.HASHES_FILE} in {engine}: {exc}") from None
    want = build(operator)
    missing = sum(len(set(want[k]) - have[k]) for k in hh.KINDS)
    stale = sum(len(have[k] - set(want[k])) for k in hh.KINDS)
    other = []
    if have["max_words"] != want["max_words"]:
        other.append(f"max_words {have['max_words']} in the file, {want['max_words']} from the operator")
    return missing, stale, other


def literal_pattern(literal: str) -> str:
    """The spellings the hashed rule matches for a name, as a pattern the literal rule applies with the "i" flag: the
    words, joined by one `-`, `_` or `.`, by spaces or by nothing (hygiene_hashes.NAME_GAP), a digit tail, and no letter
    or digit on either side."""
    words = hh.WORD_RE.findall(literal)
    return r"(?<![^\W_])" + r"(?:[-_.]|[^\S\n]+)?".join(re.escape(w) for w in words) + r"[0-9]*(?![^\W_])"


def add(literal: str, label: str, refer_as: str | None, engine: str, operator: str) -> bool:
    """Append the entry and export; False (nothing written) when the literal's token is already listed."""
    if not hh.normalise(literal):
        raise Refused("the literal has no letter or digit")
    path = roots.policy("hygiene.json", root=operator)
    found = literals(operator)
    if hh.literal_hash(literal) in {hh.literal_hash(v) for v in found["names"]}:
        return False
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    doc = json.loads(raw)
    entry: dict = {"pattern": literal_pattern(literal), "flags": "i", "label": label}
    if refer_as:
        entry["refer_as"] = refer_as
    entry["literals"] = [literal]
    # The list is hand-formatted, one entry per line; a re-dump would rewrite every line of it. The entry goes in as
    # text before the closing bracket, and the result must parse to the old document plus this entry.
    lines = raw.split("\n")
    try:
        close = lines.index("  ]")
    except ValueError:
        raise Refused(f"{path} does not end its patterns as one line \"  ]\"; add the entry by hand") from None
    if doc["patterns"]:
        lines[close - 1] = lines[close - 1].rstrip() + ","
    lines.insert(close, "    " + json.dumps(entry, ensure_ascii=False))
    new_raw = "\n".join(lines)
    expected = {**doc, "patterns": [*doc["patterns"], entry]}
    try:
        if json.loads(new_raw) != expected:
            raise ValueError("changed beyond the new entry")
    except ValueError as exc:
        raise Refused(f"{path}: the insertion would not parse as the list plus one entry ({exc}); nothing written") from None
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(new_raw)
    os.replace(tmp, os.path.realpath(path))
    export(engine, operator)
    return True


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=PROG, description="The engine's hashes of the operator's hygiene literals.")
    sub = ap.add_subparsers(dest="verb", required=True)
    for verb in ("export-hashes", "check-hashes", "add"):
        p = sub.add_parser(verb)
        p.add_argument("--operator", help="the operator tree (default: roots.operator_root of the engine)")
        p.add_argument("--engine", required=verb == "check-hashes",
                       help="the engine checkout whose tools/fabric/hygiene-hashes.json is meant (default: this one)")
        if verb == "add":
            p.add_argument("literal")
            p.add_argument("--label", default=DEFAULT_LABEL)
            p.add_argument("--refer-as")
    return ap


def run(argv: list[str]) -> int:
    args = parser().parse_args(argv)
    engine = os.path.abspath(args.engine) if args.engine else roots.code_root()
    operator = os.path.abspath(args.operator) if args.operator else roots.operator_root(engine=engine)
    if args.verb == "export-hashes":
        changed = export(engine, operator)
        print(f"{hh.HASHES_FILE}: {'written' if changed else 'unchanged'}")
        return 0
    if args.verb == "check-hashes":
        missing, stale, other = check(engine, operator)
        print(f"{hh.HASHES_FILE}: missing {missing}, stale {stale}" + "".join(f"; {o}" for o in other))
        if missing or stale or other:
            print(f"out of step with the operator: {PROG} export-hashes in the engine, then commit the file there")
            return 1
        return 0
    if add(args.literal, args.label, args.refer_as, engine, operator):
        print(f"added one entry to the operator's policies/hygiene.json; {hh.HASHES_FILE} regenerated; nothing committed")
    else:
        print(f"already on the operator's policies/hygiene.json; nothing written")
    return 0


def main() -> int:
    for name in [k for k in os.environ if k.startswith("GIT_")]:
        del os.environ[name]
    try:
        return run(sys.argv[1:])
    except Refused as exc:
        say(str(exc))
        return 2
    except OSError as exc:
        say(f"write failed: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
