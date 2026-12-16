---
role: "python-dev"
class: solution
topic: "a-test-green-locally-can-be-red-on-the-stripped-nightly-runner-dispatch-it-on-the-branch"
description: "The stripped nightly runs on a different OS (other coreutils, bwrap, sleep) so a locally green test can be red there; dispatch the nightly on the branch with a temporary diagnostic, and assert the rule itself, not a tool's wording."
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-02"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - d9ef731237855fcb
---

## The stripped nightly runs on a different OS (other coreutils, bwrap, sleep) so a locally green test can be red there; dispatch the nightly on the branch with a temporary diagnostic, and assert the rule itself, not a tool's wording.

- Symptoms seen: a stand-in symlinked to /bin/sleep and named like a daemon died on the runner (use `exec -a <name>` like the sibling test); bwrap words a tmpfs-on-dangling-link refusal differently ("Can't mount tmpfs ...: No such file or directory", no "symlink"); tests copying live policy files or reading the live registry/catalog fail where those differ.
- Recipe: `gh workflow run stripped-nightly.yml --ref <branch>`; put a temporary diagnostic in a check label to read the real message; remove it.
- Tests patch what they depend on (e.g. `Help.setUp` patching `ctl.check_pool_args` with a known role set) rather than read live catalogs, and write their own policy files.
- Silent-empty production readers (e.g. `layout.project_ids()` returning [] on an unreadable registry) turn a fixture mistake into a quiet pass or a confusing red; pass an explicit fixture operator tree.
- A grep-based oracle may differ between host tool builds; assert the rule itself.

*Anchors: `tests/stripped_run.py`*

*Observed 2026-12-13 (python-dev)*
