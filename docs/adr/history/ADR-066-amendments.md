# ADR-066 — amendments

The full notes; the ADR's body reads current and its Amendments table lists them.

### Amendment 2026-12-31 — Harvested defects proposed for seeded recall

develop-qzapp/user's ideas list held a calibration replay (j1338, taken over by the coordinator as j151 on REQUEST 01a25610-7eb1): merged PRs whose later `Answers:` or fix commit shows a real defect, reviewed again on the pre-fix range as recall cases. §3 rejected natural misses as the measure, because whether a review could have seen a defect that surfaced later is a judgement. The proposal in §7 keeps that reason and removes the judgement: the fix's own test fails before it and passes after, and blame at the fix's parent puts every changed line inside the range, so code decides both that the defect is real and that it was the range's.

It is written as Future Evolution, not as rule 7, because a new direction stays Proposed until the owner accepts it (ADR-001 §5 rule 2). It matters now because rule 7's set is empty: `tests/review-calibration/defects/` does not exist on main, so no seeded recall has been measured and rule 9's comparisons have nothing to pair. Real fixes are a supply of defects that needs no planting.

Three safeguards come with it. The review pins its tools to the session clone, and `review_log` and `review_show` resolve any revision the clone holds, so the replay runs in a clone fetched only to `head`. A full-review brief lists a PR's earlier open findings (ADR-065 §5 rule 5), so the brief names no PR. And defects fixed after merge were selected for having been missed, so they are reported apart from planted ones and from those a review raised before merge, never pooled.

### Amendment 2026-12-31 — Harvested defects accepted into seeded recall

The owner accepted the harvested-defects proposal on 2026-12-31, asked at the terminal with the proposal's text. It moves from Future Evolution into §5 rule 7 as written there, with one addition the move needs: a harvested defect is pinned as a planted one is, its fix's sha standing where the planted patch stands, and split by the same rule 4 hash, so held-out and dev stay apart across both kinds. §3's natural-misses bullet now names the case it no longer covers. The harvester, which finds candidates, runs the fix's test both ways and checks blame, is requested of python-dev; until it lands the stratum is empty, as the planted set still is.

### Amendment 2026-12-31 — A fix that only adds lines is not harvested

Building the harvester, python-dev-02 asked how blame decides a fix that only adds lines (QUESTION 01a2ccec, j275): it changes no line of `head`, so "every line the fix changes" holds over an empty set, and the alternative of blaming the context either side names whoever last touched the neighbouring lines rather than who left the check out. Rule 7 now says which lines count, the lines of `head` the fix removes or rewrites outside its test's files, comments and blank lines included, and that a fix with none of them is not harvested. It narrows what code may decide, never widens it, so the owner's acceptance of the stratum stands; the harvester drops such a fix with its reason counted (REPLY 01a2ccee-9180, j572).

### Amendment 2027-01-02 — The lines are the fix's parent's; when a finding names a harvested defect

The review of #973 at d9734bfb found two gaps in rule 7 as the amendment before this one left it. It said the lines blame must attribute are "the lines of `head`" the fix removes or rewrites, but blame runs at the fix's parent, which is a descendant of `head` whenever the fix came after other commits, and the harvester blames the old side of the fix's diff there (`tools/fabric/review_harvest.py`, `old_ranges` and `attribute`). A line a later commit added would be outside "the lines of `head`" and so let a candidate through that the harvester refuses; the rule now names the old side of the fix's diff, which is what the harvester reads and what "every line the fix changes" meant as accepted (F2).

Rule 7 also let harvested defects join seeded recall without saying when a finding names one, while §2 rate 3 says that is decided by code, and decided it only for a planted hunk. A harvested defect's lines are those blame attributes to the range, so each stands at `head`, carried there by the diff from `head` to the fix's parent; a finding names the defect when its path and line at `head` fall on one of them. §2's ground truth, rate 3 and §4 now name both kinds (F3). This states how rate 3's existing rule applies to the kind the owner accepted; it decides nothing a person would. The pin does not yet carry those lines, and the reader takes `found` as given, so computing it is requested of python-dev; §8 says so, and records that the reader and the harvester (#976) are on main, which its text still called requested.

### Amendment 2027-01-02 — The fix's test files left out of blame, accepted

The review of #973 at d9734bfb found that the amendment "A fix that only adds lines is not harvested" did more than it said (F1). Rule 7 as the owner accepted it on 2026-12-31 had blame attribute "every line the fix changes" to the range. That amendment counts only lines outside the fix's test files. So a fix that rewrites an old line of an existing test, as well as a line the range wrote, is now harvested where the accepted text refused it. Its note said it "narrows what code may decide, never widens it". That was wrong. It narrows in one way, dropping a fix that only adds lines, and widens in another, not blaming the fix's test files.

The widening is what makes the stratum usable. The test is how a defect is proved, not where it lives. A fix that corrects an old assertion to prove the new behaviour would otherwise never qualify. The harvester on main (#976) already leaves test-path files out of blame. The owner was asked with this finding and accepted the test-file exclusion on 2027-01-02, in the coordinator's session.
