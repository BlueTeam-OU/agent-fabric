---
role: "edge-hosting"
class: workflow
topic: "deploy-sh-dry-run-is-gated"
description: "Running blueteam.ee deploy/deploy.sh, even a credential-less dry run, can be refused by auto mode as a production deploy; verify a deploy-tool change by its parts"
tier: 1
knowledge_scope: full
distilled_at: "2026-12-14"
origin:
  - agent: "edge-hosting"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
  - agent: "edge-hosting"
    host: "fabric-h2"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 57d6aa49291625e9
  - 9501b6298abca123
---

## Running blueteam.ee deploy/deploy.sh, even a credential-less dry run, can be refused by auto mode as a production deploy; verify a deploy-tool change by its parts

On 2026-10-19 (blueteam.ee PR #15, the check-dist port) a second run of
`deploy/deploy.sh` with no `BLUETEAM_DEPLOY_*` in the environment was refused
by the auto-mode classifier as "[Production Deploy]"; the first run had gone
through. Without host and user set, `site_upload.py` does a dry run that never
contacts the host (`site_upload.py` "dry run without the host" line), but the
classifier does not know that.

**Why:** the refusal covers the outcome, not the command; retrying another
way counts as working around it.

**How to apply:** verify a change to the deploy chain by its parts —
`npm ci && npm run build`, `npm run check`, `bash -n deploy/deploy.sh`, the
`deploy/tests/` suite — and run `deploy.sh` itself at most once, saying why.
A live deploy still needs the owner's word in session
([[publish-needs-owner-word-in-session]]).

**Update, 2026-11-12:** the credentialed dry run (`fabric-secret-run BLUETEAM_DEPLOY_HOST,BLUETEAM_DEPLOY_USER,BLUETEAM_DEPLOY_PASSWORD -- deploy/deploy.sh`) was refused too, even though the same shape had passed on 11-10 and 11-11. The classifier is not consistent from run to run. The owner granted that one run through /permissions. I asked fabric-coordinator for a policy entry rather than handing the command to the owner. The entry is now on agent-fabric main (policies/auto-mode.json `allow`, from #575): an edge-hosting session, a blueteam.ee copy clean at origin/main, a dry run always, and `--live` only when the owner's word to publish that exact commit is in the session's transcript. If a deploy is refused despite it, check the entry against what was run (the repo is clean, HEAD is origin/main, the owner's word is in this transcript) before asking again. A refusal that the entry should have covered is a finding for fabric-coordinator.

*References: publish-needs-owner-word-in-session*

*Anchors: `blueteam.ee:deploy/site_upload.py::dry run without the host`, `blueteam.ee:deploy/deploy.sh::check_dist.py`*

*Observed 2026-10-19 (edge-hosting)*
