---
role: "python-dev"
class: solution
topic: "agentd-status-identity-leak-j254"
description: "j254/#889 — agentd still grew after #852 because routing.local_override_path exec'd identity.py per running session per status; how it was found, the fixture trap, review/arm traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 2343878f1aee5222
---

## j254/#889 — agentd still grew after #852 because routing.local_override_path exec'd identity.py per running session per status; how it was found, the fixture trap, review/arm traps

Second leak after [[agentd-module-per-request-leak-j244]]: `routing.local_override_path` (reached by status via ops._session -> launched.section -> resolved_now -> load_local, once per running session pid) executed runtime/identity.py per call; #889 routes it through `paths.load_by_path("fabric_runtime_identity", file)` (the name gzmsg and opsutil use, or the daemon holds two copies). Found by hooking `SourceFileLoader.exec_module` over a loop of `agentd.answer({"op":"status"}, ctx)` and listing what executes per request after warm-up: one line, routing.py:589. RSS (no tracemalloc, whose snapshots inflate RSS): 56 -> 116 MB over 360 requests before, 47 -> 48 after.

Traps: (1) `import routing` in a loop run from the worktree still loaded the control-plane checkout's routing.py until AGENT_FABRIC_ROOT was set to the worktree. (2) routing.py runs from fixture trees without gzcoord (guard with -E -s, launcher, install_agent_files): a bare `from gzcoord import paths` broke three suites; fallback to the old exec on ImportError. (3) A status test passes with the leak back on a host with no running session (CI): inject `session_opts={"pids":[os.getpid()],"env_of":...}` and `who`, and assert the wrapped call count. (4) routing.py is outside python-dev's entry: both hunks went as REQUEST with the exact diff and landed as coordinator commits on my branch; the commit hook refuses it. (5) A first commit needs `Kind: work`/`Kind: review-fix` + `Answers:`. (6) `git stash push` failing on a lock followed by `stash pop` pops someone else's entry: use cp of the file for mutations. (7) post-review refuses labels already used by another engine's review (renumber past the highest), refuses a header whose dispatch_id has no ledger row (the prompt must carry the dispatch block), and arm refuses while the other engine's findings are open in its chain: a `--adjudicate <base>` dispatch judging them by number closes it. Arm below 8 work commits: AUTHORIZES in the reply header, `--authorization <id> --basis`.

Unverified at merge: agentd's tools-report/pressure/usage-resets timers under tracemalloc; control/hold.py:41 loads identity.py under another name (cached once, not per request).

*References: agentd-module-per-request-leak-j244*

*Anchors: `tools/fabric/routing.py::local_override_path`, `tests/test_module_load_bound.py`*

*Observed 2026-12-13 (python-dev)*
