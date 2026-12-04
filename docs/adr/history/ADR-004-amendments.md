# ADR-004 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-04 — A project's program names

A project whose id is also the name of its own program (a fork named after the binary it builds) made rule 2 refuse every generic file that names the program: a terminal setting, a process name, a host runbook. The registry entry gains `programs`, the names of the project's own binaries and config; the rule drops a declared name from a line before it looks for ids, matched as an id is, so an id that continues a program's name is still seen. A program that is another project's id or old id is refused by lint, since its exemption would hide that project. An id a project was renamed from (ADR-002 §5 rule 10) is not added to the rule: it is often upstream's name for a fork, which a generic file may still name. Written with python-dev-02's j206.
