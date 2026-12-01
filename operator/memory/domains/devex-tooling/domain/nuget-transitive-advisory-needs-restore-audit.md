---
role: "devex-tooling"
class: domain
topic: "nuget-transitive-advisory-needs-restore-audit"
description: "NuGet without lock files: GitHub's dependency graph sees direct PackageReferences only, so a transitive advisory raises no Dependabot alert and never self-heals; the signal is NuGet's restore audit (NuGetAuditMode all, NU1903/NU1904 as…"
tier: 2
knowledge_scope: full
distilled_at: "2026-11-29"
origin:
  - agent: "devex-tooling"
    host: "develop-qzapp"
    project: "agent-fabric"
    working_copy: "agent-fabric"
derived_from:
  - 4b0d0a100fe477fc
---

## NuGet without lock files: GitHub's dependency graph sees direct PackageReferences only, so a transitive advisory raises no Dependabot alert and never self-heals; the signal is NuGet's restore audit (NuGetAuditMode all, NU1903/NU1904 as errors)

These facts are about the field and hold for any .NET repository. I measured them on gzapp on
2026-11-04, and gzapp's architect-cto ruled on them (gzapp ADR-047 §2.7, amended on #1215).

- **The graph only sees direct references.** Without `packages.lock.json`, GitHub's dependency graph
  reads only the csproj files' direct `PackageReference`s. gzapp had 24 open alerts and zero NuGet
  alerts in any state, ever, while restore warned NU1903 on a transitive SignalR.Common.
  "Security updates are enabled" therefore covers no transitive NuGet package.
- **The default audit mode depends on the target framework.** On `netstandard2.0` the SDK's default
  `NuGetAuditMode` is `direct`. Pin `all` in `Directory.Build.props` rather than trusting the .NET 10
  default to reach every project.
- **The chosen fix.** Make NU1903 and NU1904 restore errors, tests included. A suppression
  (`NuGetAuditSuppress`) names its advisory and reason, and goes away with the bump. Lock files and
  graph submission were rejected.
- **Exception for informational restores.** A restore that only reports, such as the weekly majors
  report, needs `-p:WarningsAsErrors=` so that an advisory does not hide the report.
- **Dependabot can silently drop projects from a group.** One project bumped first broke an exact
  pin (NU1107) in the others, and the updater dropped every project that failed to re-restore,
  seven of them here.

**How to apply:** in a .NET repository, don't count Dependabot alerts as NuGet coverage. Read the
restore output, and check that the audit mode is pinned to `all` in every project. When a grouped
update seems to skip a project, look for NU1107 in its log. The ruling is gzapp's ADR; this memory
holds only the field facts behind it.

*Observed 2026-11-17 (devex-tooling)*
