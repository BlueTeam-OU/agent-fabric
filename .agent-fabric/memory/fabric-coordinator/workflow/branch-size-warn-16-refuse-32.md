---
role: "fabric-coordinator"
class: workflow
topic: "branch-size-warn-16-refuse-32"
description: "owner 2026-11-24: a branch warns at 16 work commits (folds counted) and is refused at 32 without the owner's word; land first; reverses 11-12 \"16 is not a limit\""
tier: 1
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: user
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - eff08ae67a1fe2ca
---

## owner 2026-11-24: a branch warns at 16 work commits (folds counted) and is refused at 32 without the owner's word; land first; reverses 11-12 "16 is not a limit"

On 2026-11-24 the owner asked "how could this ever happen" about InterWeave#752: 220 work and 34 fix commits, 37 merges, 482 files, folded from five roles for five days before its PR opened. My own #692 had 48 work commits and 33 fixes. The owner chose: **warn at 16 work commits, refuse at 32.**

Why it happened:
- 4f0a14475 (10-15) moved the PR rules into the pull-requests skill. The team section kept "the next work is another commit" and dropped "stops being addable at sixteen, then land".
- The rulings of 10-05, 11-12 and 11-13 made 16 advice only (`commits.advice_over`).
- arm prints a single "smaller batches next time" line, and only at arming.
- Nothing measures a branch before its PR exists.

**Why:** a PR past one reviewer's budget cannot be reviewed. #752's six partial reviews did not count, and its chain hit post-review's 250-commit cut.

**How to apply:**
- At 16 work commits, land before adding more, folds included.
- Past 32, nothing is added without the owner's word.
- A change that must land together opens its PR at the first fold, and each fold is reviewed as its own range.
- Say the count in every status.

**Configuration (owner 2026-11-24):** its own setting, `commits.refuse_over`, fleet default 32 in operator/policies/arming.json, overridable per repository like `advice_over` (settings repos, the owner's); the schema requires refuse_over > advice_over; not a computed double.

**Timing (owner 2026-11-24):** build it only after InterWeave#752 is on main; job j1078, blocked on that PR.

**Telling the agent (owner 2026-11-24):** a session-start hook line computed from the repo's policy and the branch's count (not a generated row in AGENTS.md, which is committed and, in managed projects, architect-cto's), plus one static sentence in AGENTS.md for other harnesses; part of j1078.

Related: [[sixteen-work-commits-not-a-limit]] (superseded), [[next-work-rides-the-open-pr]].

**Policy shape (owner 2026-11-24, "extend arming.json"):**
- The rule extends `operator/policies/arming.json` `commits` (beside `min`, `advice_over`). It is no separate branch policy: one count, one file, one per-repo override, one reader (arm_policy) for the commit hook, fabric-pr gate, the session-start jobs line and arm.
- The `commits` description gets one sentence saying it also governs commits.
- No file rename until a second non-arming setting needs a home.
- Kind trailer, no machine attribution and the heredoc rule stay guards plus team.md prose, never policy data: nothing per repository to tune.
- This is job j1078. j1086 (git discipline into identities/prompt/team.md) rides the same PR, and both start when InterWeave#752 merges.

**git.md scope (owner 2026-11-24): one PR, j1078 + j1086, started when InterWeave#752 merges.**
- **The new file holds the git, branch, PR, arm and merge prose.** It takes AGENTS.md's "Git discipline", team.md's PR paragraph, and the numbers now in the pull-requests skill and the charter. AGENTS.md keeps only agent-fabric's own rules plus a pointer. The skill and charter name the settings instead of repeating the numbers.
- **Three layers, first found wins, the whole file replaced (never merged):**
  1. the repository's `repos/<repo>.git.md` in the client's settings repo, beside `repos/<repo>.json`. The owner writes it. It is read from the settings repo's default branch, never from a working copy or PR head, by the same client lookup as arm_policy.
  2. `operator/prompt/git.md`
  3. `identities/prompt/git.md`, the engine default.
- **Placeholders** such as {commits.min}, {commits.advice_over}, {commits.refuse_over}, the review lists, method and force_push are filled from THAT repository's merged arming.json. A placeholder with no value is an error, never a blank.
- **An unreadable repository layer** shows the operator default and says the repository's own text could not be read. Prose never blocks a session.
- **Delivery is by hook, not the launch prompt.** The session-start hook follows the working copy, as the remit does. The UserPromptSubmit hook re-injects when the working copy changes. A session outside any registered project gets the operator default.
- **No locale copies for now.** Translating hook output is its own later question.
- **Tests:** the rendered numbers equal arming.json for each layer; precedence; unreadable fallback; a missing placeholder errors.
- **Also in the same PR:** `commits.refuse_over` in arming.json plus the schema; the ADR-019 amendment and DIGEST; the hook and guard pieces python-dev supplies via for/.

**Survey of the repos' prose (2026-11-24), owner decisions the same day:**
- **git.md renderer sources:** merged arming policy + registry default_branch + projects/<id>/integration/gh/arm.json + policies/signing.json.
- **Policy reader:** the hooks get a local merged-policy reader (no GitHub API call at commit or session start).
- **Contradictions:**
  - gateway, gzapp, gzapi.ge: the policy wins and the prose is fixed.
  - herdr: repos/<repo>.git.md says our side never merges upstream; herdr's AGENTS.md is upstream's and stays untouched.
  - gzapp.decks: the deck rule goes in its git.md override.
  - gzapi.brand and blueteam.brand switch to mode auto. That is the owner's settings-repo change, and it gets a REQUEST.
- **Each managed repo's git section is REMOVED entirely, not cut to a pointer** (owner: git.md is injected at session start). It goes as a REQUEST to each project's role after the PR lands. The gzapp/InterWeave "16 is never a refusal" wording goes with it.

**Three answers (owner 2026-11-24, j1078 session), superseding "one PR" above:**
- **Owner's word past refuse_over** is an `Owner-Word: <date> "<words>"` trailer on each work commit past it; the hook and CI check it is present (a claim, the trust of arm's "the owner's word" basis).
- **Hook policy source:** a per-account cache, written by every API read of a repo's policy (gate, arm, session start); no cache → the fleet value, said so. CI reads the live policy.
- **Two PRs, rule first:** j1078 = refuse_over, schema, ADR-019, hook + CI + suite, gate warning, session-start line, skill/charter. j1086 = git.md three layers, renderer, hook delivery, AGENTS.md move, after j1078 merges.

**Progress (2026-11-24, j1078 branch develop-qzapp/user/feat/j1078-branch-size-rule-warn-at-commits):** ADR-019 A 2026-11-24 (398d1c0c); tools/fabric/guards/branch_size.py is the one count (0e039582); commit-msg hook + CI step `branch_size.py ci` (1479fcf9); prose in skill/team/charter/AGENTS.md (d110155b). REQUEST 01a20ec7 to python-dev-01 (their j273): arm_policy refuse_over + cache write, pr_gate, session-start line, on for/user/j1078-refuse-over. Still mine after their fold: refuse_over in operator/policies/arming.json + schema (validate refuses unknown keys, so after the fold), open the PR at the fold, ge/ru team.md re-render REQUEST after merge. CI reads the fleet value at the PR base, not the repo override (no token for settings repos); the gate holds the override.

**Owner 2026-11-24 (later):** j1090 (the two inbox-watch gaps from python-dev-01's self-report) rides j1078's PR. Gap 2's guard (drain piped into a filter) is mine in pipe-status-guard.py; gap 1's PostToolUse re-arm nudge is supply tier, REQUESTed to python-dev-03.
j1090 on the branch: gap 2 guard 3247e47f0 (pipe-status-guard denies a gzcoord-inbox consumer piped; inbox-watch.is_consumer; command-names.json entry). Gap 1 REQUEST 01a20f14 to python-dev-03: watch-nudge.py PostToolUse on for/user/j1090-watch-nudge; registration in settings is mine after the fold. Branch: 6 work commits before the folds.
PR #703 opened 2026-11-24 (j1078+j1090); next: fold python-dev-03 for/user/j1090-watch-nudge, register watch-nudge.py in settings, full suite, review, arm.

**Landed 2026-11-25:**
- **#703 merged** at 8d11aff1 (main 1ee581cf) on the owner's word, after 5 review rounds, then distributed to all 30 accounts.
- **#705**, the watch-nudge supply entry, merged first.
- **The drain guard is out**, on the owner's word: four rounds, each with new bypasses. It is j1095, to be designed against a real-bash oracle.
- **Next:** j1086 (git.md) and j1089 (the ge/ru team.md re-render) are unblocked.
- **Close on the next switch:** j1090 (gap 1 landed, gap 2 is now j1095), j1091 (the supply path, landed via #705) and j1094 (flutter-dev-01, fixed live).

**j1086 started 2026-11-25 on #706 (j921's branch; the owner's below-minimum arm ask for #706 is withdrawn since the head moved):**
- ADR-019 §5 rule 9 + identities/prompt/git.md: 6f153bffb.
- AGENTS.md "## Git" pointer, team.md one paragraph, commit-msg refusal text names git.md: next commit.
- REQUEST 01a213dc-2cb8 to python-dev-02 (their j187): renderer, bin/fabric-git-rules, whole-policy + repos/<repo>.git.md copy in arm_policy's cache write, session-start.py + freshness.py delivery, on for/user/j1086-git-md based on #706's head.
- Re-injection rides freshness.py, which is already on UserPromptSubmit, so there is no new hook file and no settings change.
- **After the merge:**
  - one locale REQUEST for ge/ru team.md (j1089, which absorbs the new paragraph);
  - REQUESTs to the managed projects' roles to remove their git sections;
  - the brand repos' mode=auto change to the owner.

**j1086 landed 2026-11-25:** #706 merged (main cfd65a1e) with j921 and j983, then distributed to all 30 accounts.
- Review: 4 claude rounds, 6064034559 → 6065145979, the last clean; F10–F27 all answered. Codex was absent.
- CI: one test_gzcoord_carrier_inbox flake on fedora, which passed alone and on rerun.
- Follow-ups:
  - j1089: blocked on REQUESTs 01a214a2-8f7f (ge, plus legal-expert ge) and 01a214a2-9ed2 (ru).
  - j1099: managed projects remove their git sections.
  - j1100: the brand repos' mode=auto, the owner's change.
- **Read-back:** fabric-git-rules on main renders 0 unfilled placeholders. Until a fabric-pr read rewrites an account's arming-cache, the copy is "not in the current shape", so the rules come out on the fleet values, and the output says so.

*References: next-work-rides-the-open-pr, sixteen-work-commits-not-a-limit*

*Observed 2026-11-25 (fabric-coordinator)*
