#!/usr/bin/env python3
"""Where a project's memory corpus is (agent-fabric ADR-075): the registry's `memory` value and the in-tree pointer
(tools/fabric/corpus_place.py), layout.project_memory_place and the readers built on it (list_projects,
sibling_working_copies, the logical-name mapping corpus_key / corpus_file, project_of_corpus, corpus_tree).

Every case builds its own operator tree and names it in AGENT_FABRIC_OPERATOR (ADR-045 rule 3); the project ids are
fixtures no live registry holds."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from instance_fixtures import own_instance_tree  # noqa: E402
own_instance_tree()
import corpus_place  # noqa: E402
import layout  # noqa: E402
import roots  # noqa: E402
import workingcopy  # noqa: E402

PUB, PRIV, OLD = "fixture-pub", "fixture-priv", "fixture-old"
FAILS = 0


def check(label: str, good: bool, detail: object = "") -> None:
    global FAILS
    print(f"  {'ok  ' if good else 'FAIL'} {label}" + ("" if good else f": {detail}"))
    FAILS += not good


def write(path: str, text: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def registry(op: str, projects: dict) -> None:
    write(roots.projects_registry(root=op), json.dumps({"version": 1, "projects": projects}))


def raises(fn, kind) -> str | None:
    try:
        fn()
    except kind as exc:
        return str(exc)
    return None


def main() -> int:
    saved = {k: os.environ.get(k) for k in (roots.ENV_OPERATOR, "AGENT_FABRIC_WORKING_COPY")}
    os.environ.pop("AGENT_FABRIC_WORKING_COPY", None)
    with tempfile.TemporaryDirectory() as tmp:
        op = os.path.join(tmp, "operator")
        os.environ[roots.ENV_OPERATOR] = op
        pub_wc, priv_wc = os.path.join(tmp, "ws", "pub"), os.path.join(tmp, "ws", "priv")
        os.makedirs(os.path.join(priv_wc, ".agent-fabric", "memory", "role-a"))
        os.makedirs(os.path.join(pub_wc, ".agent-fabric"))
        registry(op, {PUB: {"memory": corpus_place.operator_value(PUB)}, PRIV: {"memory": corpus_place.DEFAULT},
                      "fixture-moved": {"renamed_from": [OLD], "memory": corpus_place.operator_value("fixture-moved")}})
        os.makedirs(roots.project_memory(PUB, "role-a"))
        try:
            print("corpus_place: the two declarations")
            check("an entry without `memory` is the working copy", corpus_place.registry_form({}, PUB) == corpus_place.WORKING_COPY)
            check("projects/<own id>/memory is the operator",
                  corpus_place.registry_form({"memory": f"projects/{PUB}/memory"}, PUB) == corpus_place.OPERATOR)
            check("another id's operator path is misdeclared",
                  raises(lambda: corpus_place.registry_form({"memory": f"projects/{PRIV}/memory"}, PUB), corpus_place.Misdeclared))
            check("any third value is misdeclared",
                  raises(lambda: corpus_place.registry_form({"memory": "memory/elsewhere"}, PUB), corpus_place.Misdeclared))
            check("the pointer line round-trips", corpus_place.parse_pointer(corpus_place.pointer_line(PUB) + "\n") == PUB)
            check("a pointer of two lines is refused",
                  raises(lambda: corpus_place.parse_pointer(corpus_place.pointer_line(PUB) + "\nmore\n"), corpus_place.Misdeclared))
            check("a corpus directory is no pointer", corpus_place.read_pointer(priv_wc) is None)

            print("project_memory_place")
            layout.set_working_copy(PRIV, priv_wc)
            check("default: the working copy's .agent-fabric/memory",
                  layout.project_memory_place(PRIV) == (os.path.join(priv_wc, ".agent-fabric", "memory"), corpus_place.WORKING_COPY))
            check("operator form with no working copy known: the operator's projects/<id>/memory",
                  layout.project_memory_place(PUB) == (roots.project_memory(PUB), corpus_place.OPERATOR))
            layout.set_working_copy(PUB, pub_wc)
            write(corpus_place.pointer_file(pub_wc), corpus_place.pointer_line(PUB) + "\n")
            check("operator form with a working copy and its pointer: still the operator",
                  layout.project_memory_root(PUB) == roots.project_memory(PUB))
            check("an old id (renamed_from) resolves as the current one",
                  layout.project_memory_root(OLD) == roots.project_memory("fixture-moved"), layout.project_memory_root(OLD))
            check("a caller's own working copy outranks the run's for the default form",
                  layout.project_memory_root(PRIV, os.path.join(tmp, "job-copy")) == os.path.join(tmp, "job-copy", ".agent-fabric", "memory"))

            print("the pointer against the registry (ADR-075 §5 rule 3)")
            write(corpus_place.pointer_file(priv_wc + "-ptr"), corpus_place.pointer_line(PRIV) + "\n")
            why = raises(lambda: layout.project_memory_root(PRIV, priv_wc + "-ptr"), layout.CorpusElsewhere)
            check("a pointer with the registry at the default is CorpusElsewhere, naming the registry", bool(why)
                  and roots.projects_registry() in why, why)
            check("…and it is a LookupError, which readers already take as no corpus",
                  issubclass(layout.CorpusElsewhere, LookupError))
            write(corpus_place.pointer_file(priv_wc + "-bad"), "nonsense\n")
            check("a file there that is no pointer is CorpusElsewhere too",
                  raises(lambda: layout.project_memory_root(PRIV, priv_wc + "-bad"), layout.CorpusElsewhere))
            registry(op, {"other": {}})
            why = raises(lambda: layout.project_memory_root(PUB), layout.CorpusElsewhere)
            check("a registry without the project and a pointer: CorpusElsewhere, never the working copy", bool(why), why)
            os.remove(roots.projects_registry(root=op))
            why = raises(lambda: layout.project_memory_root(PUB), layout.CorpusElsewhere)
            check("no registry and a pointer: CorpusElsewhere, the registry said unreadable",
                  bool(why) and "cannot be read" in why, why)
            registry(op, {PUB: {"memory": "projects/elsewhere/memory"}})
            why = raises(lambda: layout.project_memory_root(PUB), LookupError)
            check("a misdeclared registry value is a LookupError naming it", bool(why) and "elsewhere" in why, why)
            registry(op, {PUB: {"memory": corpus_place.operator_value(PUB)}, PRIV: {}})

            print("list_projects")
            layout.set_working_copy(PUB, None)
            listed = layout.list_projects()
            check("an operator-held project is listed with no working copy known", PUB in listed, listed)
            check("a default project with its working copy known is listed (control)", PRIV in listed, listed)
            layout.set_working_copy(PRIV, priv_wc + "-ptr")
            check("a project whose place cannot be said is not listed", PRIV not in layout.list_projects())
            layout.set_working_copy(PRIV, priv_wc)

            print("the logical name (ADR-075 §5 rule 4)")
            slice_file = roots.project_memory(PUB, "role-a", "solution", "x.md")
            key = layout.corpus_key(slice_file, PUB)
            check("an operator-held slice keys as .agent-fabric/memory/<rest>", key == ".agent-fabric/memory/role-a/solution/x.md", key)
            check("…and the key maps back to its file", layout.corpus_file(PUB, key) == slice_file, layout.corpus_file(PUB, key))
            wc_file = os.path.join(priv_wc, ".agent-fabric", "memory", "role-a", "x.md")
            check("a working-copy slice keys the same way (control)",
                  layout.corpus_key(wc_file, PRIV) == ".agent-fabric/memory/role-a/x.md")
            check("a file outside the corpus has no key", layout.corpus_key(os.path.join(priv_wc, "README.md"), PRIV) is None)
            check("a name outside the corpus has no file", layout.corpus_file(PRIV, ".agent-fabric/roles/x.md") is None)

            print("project_of_corpus and corpus_tree")
            check("the operator's projects/<id>/memory is that project's", layout.project_of_corpus(roots.project_memory(PUB)) == PUB)
            check("a working copy's corpus is no operator-held one",
                  layout.project_of_corpus(os.path.join(priv_wc, ".agent-fabric", "memory")) is None)
            check("an operator-held corpus with no checkout known has no tree", layout.corpus_tree(roots.project_memory(PUB)) is None)
            layout.set_working_copy(PUB, pub_wc)
            check("…and with one, its tree is that checkout", layout.corpus_tree(roots.project_memory(PUB)) == pub_wc)
            check("a working copy's corpus's tree is the working copy",
                  layout.corpus_tree(os.path.join(priv_wc, ".agent-fabric", "memory")) == priv_wc)

            print("sibling_working_copies")
            engine = os.path.join(tmp, "ws", "engine")
            os.makedirs(engine)
            # Imported, never drained: .agent-fabric/ with its taxonomy and no memory/ at all.
            bare_wc = os.path.join(tmp, "ws", "bare")
            os.makedirs(os.path.join(bare_wc, ".agent-fabric"))
            write(os.path.join(bare_wc, ".agent-fabric", "taxonomy.json"), "{}")
            registry(op, {PUB: {"memory": corpus_place.operator_value(PUB)}, PRIV: {}, "bare": {}})
            for wc, pid in ((pub_wc, PUB), (priv_wc, PRIV), (bare_wc, "bare")):
                subprocess.run(["git", "init", "-q", wc], check=True, timeout=60)
                write(os.path.join(wc, workingcopy.MARKER), pid)
            found = workingcopy.sibling_working_copies(engine)
            check("a sibling whose .agent-fabric/ holds only the pointer is found", found.get(PUB) == pub_wc, found)
            check("a sibling with a corpus directory is found (control)", found.get(PRIV) == priv_wc, found)
            check("a sibling with .agent-fabric/ and no memory/ is not found, as before the corpus could move",
                  "bare" not in found, found)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    print(f"test_corpus_place: {'FAILED ' + str(FAILS) if FAILS else 'ok'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
