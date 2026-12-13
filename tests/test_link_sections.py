#!/usr/bin/env python3
"""A section a slice names in prose ("the section X in [[Z]]", "... in this file") must be a `### X` heading of Z
(assembler/links.unresolved_sections, j209). Every phrasing the check reads, present and missing; what it does not read
(a code span, a fence, a dead target, another phrasing); and the readers a link has. Each case plants its slices under its
own temp dir with names no engine slice carries."""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "fabric"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import roots  # noqa: E402
from assembler import links  # noqa: E402

TARGET = "---\nname: zed\ntopic: zed\n---\n\n## Merged\n\n### alpha\n\nText.\n\n### beta-2\n\nText.\n\n### gamma.one\n\nText.\n"


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def slice_with(body: str, name: str = "src") -> str:
    return f"---\nname: {name}\n---\n\n## Claim\n\n{body}\n"


class Tree:
    """An engine, its operator (fabric field memory) beside it and named, and a project corpus, with no engine override
    in the environment: unexported, the operator would be the login's clone."""

    def __enter__(self):
        self.saved = {k: os.environ.pop(k, None) for k in ("AGENT_FABRIC_OPERATOR", "AGENT_FABRIC_ROOT")}
        self._tmp = tempfile.TemporaryDirectory()
        self.eng = os.path.join(self._tmp.name, "engine")
        self.field = roots.memory_dir(root=os.path.join(self.eng, "operator"), environ={})
        self.proj = os.path.join(self._tmp.name, "proj", ".agent-fabric", "memory")
        os.makedirs(self.field)
        os.makedirs(self.proj)
        os.environ["AGENT_FABRIC_OPERATOR"] = os.path.join(self.eng, "operator")
        return self

    def __exit__(self, *exc):
        os.environ.pop("AGENT_FABRIC_OPERATOR", None)
        self._tmp.cleanup()
        for k, v in self.saved.items():
            if v is not None:
                os.environ[k] = v

    def project_rows(self, body: str, target: str = TARGET) -> list[dict[str, str]]:
        write(os.path.join(self.proj, "p", "solution", "zed.md"), target)
        write(os.path.join(self.proj, "p", "solution", "src.md"), slice_with(body))
        return links.unresolved_sections(["p/solution/src.md"], [self.proj], self.eng, self.proj)


def missing(rows: list[dict[str, str]]) -> list[tuple[str, str]]:
    return [(r["target"], r["section"]) for r in rows]


def case_one_section_present_and_missing() -> None:
    with Tree() as t:
        assert t.project_rows("See the section alpha in [[zed]].") == []
        rows = t.project_rows("See the section nope in [[zed]].")
        assert rows == [{"slice": "p/solution/src.md", "heading": "Claim", "target": "zed", "section": "nope", "why": "no such section"}], rows


def case_two_and_three_sections_one_row_per_missing_name() -> None:
    with Tree() as t:
        assert t.project_rows("the sections alpha and beta-2 in [[zed]]; the sections alpha, beta-2 and gamma.one in [[zed]]") == []
        assert missing(t.project_rows("the sections alpha and nope in [[zed]]")) == [("zed", "nope")]
        assert missing(t.project_rows("the sections lost, beta-2 and gone in [[zed]]")) == [("zed", "lost"), ("zed", "gone")]
        # The serial comma is the same list.
        assert missing(t.project_rows("the sections alpha, lost, and gone in [[zed]]")) == [("zed", "lost"), ("zed", "gone")]


def case_the_word_section_is_case_insensitive_and_a_wrapped_line_is_one_phrase() -> None:
    with Tree() as t:
        assert missing(t.project_rows("The Section nope in [[zed]] and THE SECTIONS alpha and lost in [[zed]]")) == [("zed", "nope"), ("zed", "lost")]
        assert missing(t.project_rows("the sections alpha and\nlost in\n[[zed]]")) == [("zed", "lost")]


def case_in_this_file_reads_the_slice_itself() -> None:
    with Tree() as t:
        own = slice_with("the section mine in this file; the sections mine and other in this file; The Section gone in This File.\n\n### mine")
        write(os.path.join(t.proj, "p", "solution", "src.md"), own)
        rows = links.unresolved_sections(["p/solution/src.md"], [t.proj], t.eng, t.proj)
        assert missing(rows) == [("this file", "other"), ("this file", "gone")], rows


def case_code_spans_and_fences_are_not_read_and_a_heading_there_is_no_section() -> None:
    with Tree() as t:
        body = "`the section nope in [[zed]]` and ``the sections a and b in this file``\n\n```\nthe section fenced in [[zed]]\n```\n"
        assert t.project_rows(body) == []
        # A `### x` written in a fence is an example, not a heading of the target.
        fenced = TARGET + "\n```\n### only-in-a-fence\n```\n"
        assert missing(t.project_rows("the section only-in-a-fence in [[zed]]", fenced)) == [("zed", "only-in-a-fence")]
        # Positive control: the same phrase outside code is read.
        assert missing(t.project_rows("the section nope in [[zed]]")) == [("zed", "nope")]


def case_a_dead_target_is_the_links_row_alone() -> None:
    with Tree() as t:
        body = "the sections a and b in [[no-such-slice]]."
        assert t.project_rows(body) == []
        link_rows = links.unresolved_links(["p/solution/src.md"], [t.proj], t.eng, t.proj, [], set())
        assert [(r["target"], r["why"]) for r in link_rows] == [("no-such-slice", "no such topic")], link_rows


def case_a_target_is_known_by_stem_topic_and_class_prefix() -> None:
    with Tree() as t:
        write(os.path.join(t.proj, "p", "solution", "solution-by-stem.md"), "---\ntopic: by-topic\n---\n\n## S\n\n### only\n")
        for name in ("solution-by-stem", "by-topic", "by-stem"):
            assert t.project_rows(f"the section only in [[{name}]] and the section lost in [[{name}]]") != [], name
            assert missing(t.project_rows(f"the section only in [[{name}]] and the section lost in [[{name}]]")) == [(name, "lost")], name


def case_readers_a_project_slice_reads_both_corpora_a_field_slice_the_fabrics_alone() -> None:
    with Tree() as t:
        write(os.path.join(t.field, "domains", "x", "domain", "fz.md"), "---\nname: fz\n---\n\n## S\n\n### in-field\n")
        write(os.path.join(t.proj, "p", "solution", "pz.md"), "---\nname: pz\n---\n\n## S\n\n### in-project\n")
        body = "the sections in-field and lost in [[fz]]; the section in-project in [[pz]]"
        write(os.path.join(t.proj, "p", "solution", "src.md"), slice_with(body))
        rows = links.unresolved_sections(["p/solution/src.md"], [t.proj], t.eng, t.proj)
        assert missing(rows) == [("fz", "lost")], rows
        # A field slice cannot see pz: its target is dead for it (the link row), so no section row, though pz lacks `absent`
        # (the control: the project slice above reads pz and would be told).
        fieldrel = os.path.relpath(os.path.join(t.field, "domains", "x", "domain", "fs.md"), t.eng)
        write(os.path.join(t.eng, fieldrel), slice_with(body + " The section absent in [[pz]].", "fs"))
        rows = links.unresolved_sections([fieldrel], [t.eng], t.eng, t.proj)
        assert missing(rows) == [("fz", "lost")], rows


def case_a_name_two_slices_share_has_the_sections_of_both() -> None:
    with Tree() as t:
        write(os.path.join(t.field, "domains", "x", "domain", "dup.md"), "---\nname: dup\n---\n\n## S\n\n### from-field\n")
        write(os.path.join(t.proj, "p", "solution", "dup.md"), "---\nname: dup\n---\n\n## S\n\n### from-project\n")
        assert missing(t.project_rows("the sections from-field and from-project in [[dup]], and lost in [[dup]]")) == []
        assert missing(t.project_rows("the section lost in [[dup]]")) == [("dup", "lost")]


def case_other_phrasings_are_not_read() -> None:
    with Tree() as t:
        assert t.project_rows("See nope in [[zed]]; [[zed#nope]]; the heading nope in [[zed]]; the section nope of [[zed]].") == []


def main() -> int:
    cases = [v for k, v in globals().items() if k.startswith("case_")]
    failures = 0
    for case in cases:
        try:
            case()
            print(f"  ok   {case.__name__}", flush=True)
        except AssertionError as exc:
            failures += 1
            print(f"  FAIL {case.__name__}: {exc}", flush=True)
    print(f"\n{len(cases) - failures}/{len(cases)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
