# ADR-004 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-04 — A project's program names

A project whose id is also the name of its own program (a fork named after the binary it builds) made rule 2 refuse every generic file that names the program: a terminal setting, a process name, a host runbook. The registry entry gains `programs`, the names of the project's own binaries and config; an id match that lies wholly inside a declared program's match is exempt, and any other is refused, so an id that continues a program (`proj-part`, `proj.part` after `proj`) is still seen, and a program followed by a suffix (`deck-bin.service`) exempts the shorter id inside it. A program that is another project's id or old id is refused by lint, since its exemption would hide that project; the project's own old id may be one. An id a project was renamed from (ADR-002 §5 rule 10) is not added to the rule: it is often upstream's name for a fork, which a generic file may still name. Written with python-dev-02's j206.
