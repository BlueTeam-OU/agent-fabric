---
role: "python-dev"
class: solution
topic: "agentd-module-per-request-leak-j244"
description: "j244/#852 — agentd grew 300-430 MB because by-path loads re-executed identity.py per request; load_by_path cache, the .pyc traps, review/arming traps"
tier: 2
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "python-dev-03"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - ec1a924841115aaa
---

## j244/#852 — agentd grew 300-430 MB because by-path loads re-executed identity.py per request; load_by_path cache, the .pyc traps, review/arming traps

Cause: every execution of runtime/identity.py registers an `os.register_at_fork` hook that keeps that execution's globals for the life of the process, so loading it by path per call (gzmsg._identity_module, opsutil.state_dir/binding_session, deaf.load_is_watch) kept a copy: about 180 KB per whoami(), 33 MB per 40 status requests. A freshly executed workingcopy.py is collected (the review measured it); only identity.py pins. Found by tracemalloc `compare_to` on a loop of `agentd.answer` and by `gc` class counts, not by reading code: a per-request `exec_module` is the class to grep (`spec_from_file_location` in tools/ and runtime/).

Fix and its traps: `paths.load_by_path` caches by (mtime_ns, size, ino, ctime_ns). A reload must compile from source (a SourceFileLoader whose get_code compiles `get_data`) and unlink the `__pycache__` entry, or a same-size same-mtime replacement (cp -p, rsync -a) and a chmod 000 are served from a stale .pyc, and a restarted daemon then trusts that .pyc for its whole life. A first load must keep importlib's loader: compiling identity.py cost a cold whoami() 35 ms. Stat-keyed tests under bytecode-on need child interpreters (`-B` writes no .pyc, so a precondition on the .pyc fails there); a fixture identity module needs a name per test or the cache returns the first test's FABRIC_ROOT.

Process: runtime/identity.py and tools/fabric/workingcopy.py are outside python-dev's entry; each hunk went to fabric-coordinator in a REQUEST with the exact text (a patch pasted in a message loses the blank context lines' leading space and does not `git apply`). A security-boundary PR under 8 work commits arms on the coordinator's relayed owner word: a REPLY with `AUTHORIZES: <repo>#<n>@<head8>` in the header, then `fabric-pr arm N --authorization <id> --basis "..."`; the word holds for that head only. `fabric-pr post-review` is refused when the review's base is not an ancestor of the head (merge main before the first review, not after). A re-review brief comes from `fabric-review save N <round> < report` then `fabric-review next <request with a pinned range, card_base and pr> --pr N --head <sha>`. A `pgrep -f tests/run.py` wait loop matches its own shell and never ends; `fabric-lease` timing out after 25 min means the suite never ran.

*Anchors: `tools/fabric/gzcoord/paths.py::load_by_path`, `runtime/identity.py::_workingcopy`, `tests/test_module_load_bound.py`*

*Observed 2026-12-10 (python-dev)*
