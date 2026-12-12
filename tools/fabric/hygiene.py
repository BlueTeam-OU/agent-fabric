#!/usr/bin/env python3
"""tools/fabric/hygiene.py — `fabric-hygiene`: the engine's hashes of the operator's literals (agent-fabric ADR-050 §5
rule 12, A 2026-12-12; bin/fabric-hygiene is its shim).

CONTRACT
  argv      export-hashes [--operator DIR] [--engine DIR]
            check-hashes --engine DIR [--operator DIR]
            add LITERAL [--label TEXT] [--refer-as TEXT] [--operator DIR] [--engine DIR]
  env       AGENT_FABRIC_OPERATOR (through roots: the operator tree when --operator is not given)
  stdin     not read
  stdout    what was written, or the counts check-hashes compares; never a literal, never a hash
  stderr    every refusal, prefixed `fabric-hygiene: `
  exit      0 written, unchanged or in step; 1 check-hashes found the engine's file out of step; 2 refused (a bad
            argument, an operator file missing or malformed, an engine file check-hashes cannot read)

What each verb does:
  export-hashes  reads the operator's projects/registry.json and policies/hygiene.json and writes the engine's
                 tools/fabric/hygiene-hashes.json whole: per kind (names, name_prefixes -- the names of two words or
                 more, which also match glued to a tail --, projects, programs) the sorted sha256 of each
                 literal's normalised token (a program's exact spelling) (lint_rules/hygiene_hashes.py, the one
                 definition the lint reads too), the longest literal's word count and the scheme. Nothing else: no
                 commit, time, host or path, so the bytes are a function of the hashed content alone, and a re-export
                 after the operator's change is committed writes the same file. No commit stamp: both writers export
                 before the change they make is committed, so a stamp would always name the commit before it.
  check-hashes   builds the same document from the operator tree and compares its hashes with the engine's file,
                 for blueteam-fabric's CI: `missing N` (in the operator, not in the engine's file), `stale M` (in the
                 file, in no operator literal). Counts only: a CI log is no place for which name drifted.
  add            appends one entry to the operator's list, a pattern built from the literal in the spellings the
                 hashes match (any case, words joined by any separator or none, a digit tail, any tail after two
                 words) with the literal in its `literals`, and the hashes with it: the one way a literal is added, so
                 the list and the hashes never learn it apart. Both are written to temporary files first and replaced
                 only once both are written, the hashes first: a failed write leaves both as they were; a failed
                 second replace leaves the hashes ahead of the list, which a rerun repairs. A literal already on the
                 list adds no entry and still exports, so a rerun repairs hashes that fell behind the list.

Which literals: every project id and repository name (`remotes`, `moved_from`) in the registry, less agent-fabric's
own and the operator's own (as project_name_findings exempts them); not an old id (`renamed_from`), which the literal
rule does not count either: upstream's name for a fork stays writable (policies/repo-lifecycle/SKILL.md), unless it is
also a repository name the registry lists (a `remotes` or `moved_from` entry's, any project's), which is hashed as that
and stays refused; every declared `programs` name, as the exemption it is (hashed as spelled, not normalised); and every
`literals` word of the hygiene list's entries.
"""
from __future__ import annotations

import argparse
import json
import os
import re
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


def literals(operator: str, hygiene: dict | None = None) -> dict[str, list[str]]:
    """{kind: [literal, ...]} as the operator's two files hold them, before hashing; `hygiene` stands for the list
    when given (add's list with the new entry, not yet on disk)."""
    projects = _read_json(roots.projects_registry(root=operator), "the projects registry").get("projects")
    if not isinstance(projects, dict):
        raise Refused("the projects registry has no \"projects\" object")
    out: dict[str, list[str]] = {"names": [], "name_prefixes": [], "projects": [], "programs": []}
    for pid, entry in projects.items():
        entry = entry if isinstance(entry, dict) else {}
        found = [pid]
        found += [repo_name(r) for r in (entry.get("remotes") or []) + (entry.get("moved_from") or []) if isinstance(r, str)]
        out["projects"] += [x for x in found if isinstance(x, str) and x and x not in EXEMPT_IDS]
        out["programs"] += [p for p in (entry.get("programs") or []) if isinstance(p, str) and p]
    if hygiene is None:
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
        out["name_prefixes"] += [x for x in lits if hh.word_count(x) >= 2]
    for kind, values in out.items():
        for v in values:
            if not hh.normalise(v):
                raise Refused(f"a {kind} literal has no letter or digit to hash (the {kind} list, entry {values.index(v)})")
    return out


def build(operator: str, hygiene: dict | None = None) -> dict:
    found = literals(operator, hygiene)
    doc: dict = {
        "_comment": ("Written by fabric-hygiene export-hashes, never by hand (agent-fabric ADR-050 §5 rule 12): the sha256 of "
                     "\"<scheme>:<normalised literal>\" for each project, repository and program name in the operator's "
                     "registry and each literal of its hygiene list, read by lint (lint_rules/hygiene_hashes.py). An unkeyed "
                     "hash confirms a guess and lists nothing; the owner accepted that trade."),
        "scheme": hh.SCHEME,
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
    words, joined by one `-`, `_` or `.`, by spaces or by nothing (hygiene_hashes.NAME_GAP), no letter or digit before;
    after a one-word name a digit tail and no letter or digit, after a longer one any tail of letters and digits
    (hygiene_hashes `name_prefixes`)."""
    words = hh.WORD_RE.findall(literal)
    tail = r"[^\W_]*" if len(words) >= 2 else r"[0-9]*(?![^\W_])"
    return r"(?<![^\W_])" + r"(?:[-_.]|[^\S\n]+)?".join(re.escape(w) for w in words) + tail


def add(literal: str, label: str, refer_as: str | None, engine: str, operator: str) -> tuple[bool, bool]:
    """Append the entry and write the hashes with it: (entry added, hashes file changed). A literal whose token is
    already listed adds nothing and is still exported, so a rerun after hashes that fell behind the list repairs them."""
    if not hh.normalise(literal):
        raise Refused("the literal has no letter or digit")
    path = roots.policy("hygiene.json", root=operator)
    found = literals(operator)
    if hh.literal_hash(literal) in {hh.literal_hash(v) for v in found["names"]}:
        return False, export(engine, operator)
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
    # Both files are written beside their places before either is replaced: an engine whose file cannot be written
    # must not leave the list holding a literal the hashes do not, as a rerun would then find it listed. The hashes go
    # in first; should the list's replace fail after, a rerun adds the entry again and rewrites the same hashes.
    targets = [(hashes_path(engine), render(build(operator, expected))), (os.path.realpath(path), new_raw)]
    written: list[str] = []
    try:
        for target, text in targets:
            tmp = target + ".tmp"
            written.append(tmp)
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(text)
        for target, _text in targets:
            os.replace(target + ".tmp", target)
    finally:
        for tmp in written:
            # A list's leftover temporary file holds the literal, untracked: it is never left behind.
            if os.path.lexists(tmp):
                os.remove(tmp)
    return True, True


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
    added, changed = add(args.literal, args.label, args.refer_as, engine, operator)
    if added:
        print(f"added one entry to the operator's policies/hygiene.json; {hh.HASHES_FILE} regenerated; nothing committed")
    else:
        print(f"already on the operator's policies/hygiene.json; {hh.HASHES_FILE}: {'written' if changed else 'unchanged'}")
    return 0


def main() -> int:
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
