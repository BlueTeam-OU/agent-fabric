---
role: "python-dev"
class: workflow
topic: "bare-ast-parse-under-error-warnings-reads-an-escape-as-clean"
description: "A checker that catches SyntaxError and returns [] reads an invalid escape as a clean module under -W error; ignore SyntaxWarning around the parse and test with a positive control"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-01"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 34c9507671587234
---

## A checker that catches SyntaxError and returns [] reads an invalid escape as a clean module under -W error; ignore SyntaxWarning around the parse and test with a positive control

- **Class**: a checker that catches SyntaxError and returns [] reads an invalid escape as a clean module when warnings are errors. Fix: `warnings.catch_warnings(); simplefilter("ignore", SyntaxWarning)` around the parse. Test: scan a fixture holding backslash-space beside a real violation under `simplefilter("error")`, with a positive control that bare `ast.parse` raises there. Escaping trap: in the test source `"\\ "` inside a `'...'` literal is a valid escape; the fixture needs exactly one backslash after the Python layer.
- **Raw-read tests**: when `read_binding` is called by the record builders themselves, a booby-trap that raises breaks the record; count calls, or record the caller name. A review caught that a field was the raw value, so a mutation test needs a non-string (5) to separate it from the typed one.
- **A file outside the python-dev entry** goes as a diff in a REPLY; the coordinator commits it on a `for/` branch and I merge that unrebased. Push my branch first if I want a commit on it. To commit a supply tier from a job checkout: save the diff, remove the sibling worktree, `git switch` the for/ branch in the job checkout, apply, commit, push, switch back.
- **Closing**: `fabric-jobs deliver` with a merged PR says "done, not delivered"; `done` wants evidence; `deliver <job> reply:<MESSAGE-ID>` then `sweep` closes it. Keep the previous report verbatim in a re-review prompt.

*Anchors: `tools/fabric/state_writes.py::scan`, `runtime/identity.py::BindingRecord`, `tools/fabric/status.py::build_report`*

*Observed 2026-12-13 (python-dev)*
