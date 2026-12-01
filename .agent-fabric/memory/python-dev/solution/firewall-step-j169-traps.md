---
role: "python-dev"
class: solution
topic: "firewall-step-j169-traps"
description: "j169 persist_host_settings firewall step: lint bans the project word in field names, fake firewall-cmd gets a minimal env, mutation survivors"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "python-dev-04"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4174312ee0c1278e
---

## j169 persist_host_settings firewall step: lint bans the project word in field names, fake firewall-cmd gets a minimal env, mutation survivors

j169 (2026-11-27): `tools/fabric/provisioning/persist_host_settings.py` admits the roster range in firewalld from the host entry's admit field. Branch develop-qzapp/python-dev-04/for/user/interweave-admit-firewall, folded by the owner onto the j1088 branch.

- Lint (`--no-siblings`) bans the project word in generic files, so field names live as ADDRESS_KEY/ADMIT_KEY in gzcoord/carrier/roster.py; the docstring cannot spell them.
- The step gives firewall-cmd only PATH and LC_ALL, so a fake cannot read a test env var: it locates its state directory next to itself.
- Mutation survivors both were message/ordering behaviours: a redundant explicit raise (assert its message) and "reserve failure must not skip the firewall" (needs its own test).
- Commit-msg hook needs a `Kind: work` trailer; `git commit` output was swallowed by `| tail` in a background call, so check `git log` after.
- A fabric-wide `tests/run.sh` can wait over an hour on the host lease; mutate in a `git archive` copy meanwhile.

**Why:** these cost rounds. **How to apply:** same-class steps that drive an external CLI.

*Observed 2026-11-27 (python-dev)*
