# fabric-branches --sweep: the landed rule of #776, read back (j1190)

Measured by fabric-coordinator (login `user`) on 2026-12-05 between 08:30Z and 09:30Z on develop-qzapp, in
the control-plane main checkout `/home/user/projects/agent-fabric` at 3876ffb45 (#776's c2e9f4b98 is an
ancestor), after a plain `git fetch origin`. Reads back ADR-022 §5 rule 11 as amended 2026-12-03, and
decides its 2026-12-05 amendment.

1. `fabric-branches` (report only): exit 0. Ancestry and the pull-request rule fire: on origin,
   `develop-qzapp/user/fix/suite-assumes-the-default-locale` and `develop-qzapp/user/effort-live-readback`
   are deleted as heads of merged #30 and #31; `gh pr view` shows each head equal to the origin tip
   (`f6a5d942a`, `443d5a37c`). Locally, `worktree-agent-ae9f3d2f9d59e5a64` (2 commits) is judged landed
   by the cherry rule.
2. Control: this job's branch, with 048ca221e on no default branch, is kept, as is
   `worktree-agent-a0ea5876a195b0ba2` (`git cherry` shows `+`).
3. Defect: eight more `worktree-agent-*` branches (a37c4f7c, a455644a, a58baacf, a6ac642c, a8997a4a,
   aac1da1a, ace9f02f, af4c01ab; 1 to 3 commits each, three of them clean worktrees) have `git cherry`
   all `-` and no merge commit, and are kept: `git merge-tree --write-tree origin/main <tip>` exits 1 for
   every one, a conflict with code main changed after the patch landed. 8 of 9 cherry-landed branches
   kept.
4. The replacement test: for each commit of each of the nine, `git show <c> | git patch-id --verbatim`
   is among the ids of `git log -p --no-merges <merge-base>..origin/main | git patch-id --verbatim`.
   All nine pass (0 missing). The controls of 2 fail it: 1b049134d (a0ea) and 048ca221e are missing.
5. Whitespace, binary and offset, measured on synthetic diffs through `git patch-id` (git 2.56.1): an
   indentation-only twin is equal under the default id and unequal under `--verbatim`; binary twins
   with different blobs are unequal; the same hunk at another `@@` offset is equal under `--verbatim`
   (the residual the amendment names).

Not measured: the deletion itself (`--sweep` was not run; the three clean worktrees above are kept as
the fixture for the worktree leg once the rule is changed); the 23 branches in rust-ui-dev-02's
InterWeave checkout that started j1190 (its read-back, j212, sent nothing found here); the cost of the
`--verbatim` scan on a long range (the report alone took over 120 s here).

## The implementation, read back before it merged (10:10Z to 10:25Z)

python-dev-04's c08f3d752 on #787 (j188), run as `fabric-branches` (report only) from a detached copy of that
head against the same main checkout, beside the installed `fabric-branches` of main, after a plain fetch.

6. Landed: 2 branches by main's code, 18 by c08f3d752's, each with the reason "every commit has the same
   patch-id (git patch-id --verbatim) as a commit on origin/main since the merge base". None that main
   judged landed is lost. The three clean worktrees of item 3 (a37c, a455, a58b) are among the 18, and
   so are all eight branches of item 3.
7. Control, by another road than patch-id: each of the 16 newly landed branches' 25 commits has a
   commit on origin/main with the same subject (`git log --fixed-strings --grep`). No commit lacks one.
8. Time: both runs took several minutes, spent in `gh` (one read per kept branch), which main's code
   does as well; the `--verbatim` scan was not timed apart.

Not measured: `--sweep` itself, which waits for #787 to merge and the fleet upgrade (the three clean
worktrees stay as its fixture), and rust-ui-dev-02's 23 branches.
