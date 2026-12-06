# Step C's filter, run dry on scratch clones (j767)

Measured by fabric-coordinator on 2026-12-05, on develop-qzapp, as user. The input was agent-fabric `main` at
3876ffb45, a fresh `--no-local --no-tags --single-branch` clone. The tool was git-filter-repo a40bce548d2c,
run with the commit callback that `docs/split/move-plan.md` §3 step C prints. This reads back step C before
anything is pushed. Nothing was pushed, and blueteam-fabric was only fetched.

1. **The tree.** The filtered `HEAD^{tree}` is `2b2deffc91b4c4e86037220ee7072f066f57cf63`.
   `git rev-parse 3876ffb45:operator` gives the same hash, so the operator tree comes over whole and nothing
   else comes with it. The source has 8410 commits; 1386 remain, 350 of them merges.
2. **Determinism.** A second run on a second fresh clone gave the same tip, `6a002a301f6f`. A re-run at a
   later `main` therefore extends the same history, which is what step D's re-sync relies on.
3. **No shim survives.** `git ls-tree -r` of every filtered commit shows no mode-120000 entry.
4. **Step B's commit.** 79cdac314 maps to `d3527d8a`, whose tree equals `79cdac314:operator`
   except for one file, `policies/forge-keys/968479A1….asc`. That file was still at its old path at
   79cdac314 and moved later on the same pull request (ADR-045 A 2026-11-22). A file's history runs across
   step B: `git log --follow identities/roles/fabric-coordinator/charter.md` shows 11 commits, against 12
   in the source across both paths. The one missing is step B's own rename, which is a no-op once
   `operator/` is the root.
5. **The merge into blueteam-fabric.** `git merge-tree --write-tree --allow-unrelated-histories` of
   blueteam-fabric `main` (b6d0d92, 18 commits: `legal/` and `.agent-fabric/`) with the filtered tip exits 0.
   The result keeps the filtered tree intact outside `.agent-fabric/` and `legal/`, and blueteam-fabric's
   intact inside them. Neither tree names a path of the other.

Found on the way: the three shell readers of the hosts registry prefer the operator clone over the engine's
`operator/` as soon as the clone holds the file. After step C that would be a stale copy (move-plan §2,
precondition 7).

Not measured: the real merge commit and its pull request on blueteam-fabric. The job-copy guard refuses a
commit outside this job's working copy, and the pull request needs the owner's word for the filtered
commits' count. Also not measured: the gate's count of a merged unrelated history (`fabric-pr arm --dry-run`
needs the pull request).
