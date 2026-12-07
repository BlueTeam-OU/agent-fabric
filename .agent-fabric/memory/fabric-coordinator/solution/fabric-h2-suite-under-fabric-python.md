---
role: "fabric-coordinator"
class: solution
topic: "fabric-h2-suite-under-fabric-python"
description: why tests/run.sh is red on an AlmaLinux 10 host, and how to run the suite there
tier: 2
knowledge_scope: full
distilled_at: "2026-12-07"
origin:
  - agent: "operator-fabric-h2"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - f39bc0bbae64d61c
---

## why tests/run.sh is red on an AlmaLinux 10 host, and how to run the suite there

On AlmaLinux 10 (fabric-h2), `/usr/bin/python3` is 3.12. The platform file accepts this ("the pin is the Python, not it"). But `tests/run.sh` runs whatever `python3` is on PATH, and CI tests only 3.13 and 3.14 (ci.yml, ADR-040 rule 1). Under 3.12, test_start_imports fails: 3.12's `email._parseaddr` imports `calendar` eagerly, through control.gzcoord → http.client. On this host, run the suite as `AGENT_FABRIC_RUNNER=tests/run.sh fabric-python tests/run.py`.

j17, re-run 2026-12-04 at origin/main ae5c4f83e: with tar present and a lighter load, 6 of the 10 earlier reds passed. 3 failed even under fabric-python, each a test reading a host fact:
- persist_host_settings: firewall-cmd is in /usr/bin.
- cpu_lease: J>1 is asserted with nproc 2.
- moveto_cli: the real prompt contains "fabric-".

Those three went to python-dev-03 as REQUEST 01a23fa0. Related: [[fabric-h2-setup-lane]].

j33, 2026-12-04: the ENOSPC in test_bootstrap_cli was not noise. tests/run.py put its scratch in XDG_RUNTIME_DIR, which on fabric-h2 is a 768 MB tmpfs (logind gives it 10% of 7.5 GB RAM). test_bootstrap_cli alone peaks at 924 MB because it keeps one ~21 MB fabric copy per account it builds. Fixed in 941cebd2c: short_dir uses the runtime dir only when it has SCRATCH_FLOOR_MB (2048) free, else /tmp, and says so. With the scratch on /home, 11 reds became 5: the three above, the corpus lint (oversized slices in sibling copies), and test_leak_check. test_leak_check is not load. Its env() drops FABRIC_CPU_SLOT, so the nested run waits on the single cpu slot the outer run holds. Sent to python-dev-03 as REQUEST 01a2424d.

j17 closed 2026-12-05: with #785 (the three host-fact tests) and #788 (test_leak_check inherits FABRIC_CPU_SLOT) merged, the full run at 6b834e97c is green here, read as CI reads it. All ten suites j17 named pass. The run still ends "1 suite(s) FAILED" (FAILED_SUITES=1), which is the corpus lint on oversized slices in sibling working copies; `lint.py --no-siblings` is clean. Two lines in a green log look like failures and are not: a `FAIL: acme/m@preset/acme2claude-shim` printed inside test_shim (6/6 passed), and a `FileNotFoundError … stripped…/projects/registry.json` printed inside test_stripped_run (all passed). Find the red block by computing each `== ` block's last line, never by grepping FAIL.

*References: fabric-h2-setup-lane*

*Anchors: `runtime/provisioning/platform/almalinux.sh::python3 is 3.12 here`, `tests/test_start_imports.py::calendar`*

*Observed 2026-12-04 (fabric-coordinator)*
