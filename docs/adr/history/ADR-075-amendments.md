# ADR-075 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-21 — Every project of the operator's own client, not only a public one

§5 rule 2 required the operator form of a project whose repository is public. It now requires it of
every project of the operator's own client, public or private, the operator repository itself excepted,
and lint warns on one still on the default form; a customer's project never declares it, as before.
The title, the Scope line, §1, §2, §3, §4, §6, §7 and §8 read accordingly (§3 keeps "public repositories
only" as a rejected alternative, §8 no longer narrates the widening): a drain's project halves become commits on the operator's
one drain pull request, the public repositories move first and the private ones after, and the way
back to the default is a project passing to another client. The owner's word, 2026-12-21, before
acceptance: only the operator is an operator, a customer is not, and a customer's memory keeps the
organisation ADR-045 §5 rule 6 already gives it. Visibility is a setting a repository can change, and
the guard already ignored it.
