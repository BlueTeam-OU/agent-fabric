---
role: "fabric-coordinator"
class: workflow
topic: "grep-tests-before-rewording-a-string"
description: "Before changing an i18n value or a printed string, grep tests/ for its old wording — a test that pins it turns CI red (#859 F8)"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 5b3c7becf9cd77b0
---

## Before changing an i18n value or a printed string, grep tests/ for its old wording — a test that pins it turns CI red (#859 F8)

2026-12-10, #859: I changed en-US `cap.more-for-you-history` from "lists them with their MESSAGE-IDs" to "lists each
with its MESSAGE-ID" to clear a locale-lint finding (the ru/ka texts carried "MESSAGE-ID", en "MESSAGE-IDs", and the
lint wants identifiers byte-identical). I ran four suites but not tests/test_gzcoord_protocol.py, which pinned the old
wording at :1306; the next review raised it as F8 (P2) and python-dev-01 fixed it.

**Why:** a string's wording is a contract its tests may hold; running only the suites I thought related missed it.
**How to apply:** before rewording any dictionary value or printed text, `grep -rn "<distinctive old words>" tests/`
and run every file it lists. Related: the locale lint compares UPPER_SNAKE identifiers byte for byte across en, ru and
ka — a plural "-IDs" in one language counts as a different identifier.

*Anchors: `communication/gzcoord/i18n/en-US.json::cap.more-for-you-history`*

*Observed 2026-12-10 (fabric-coordinator)*
