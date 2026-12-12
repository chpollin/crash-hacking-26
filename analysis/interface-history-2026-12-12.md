# Evidence from building the two CRASH layouts

Question for the paper. Which distinctions are documented before the layout comparison, and which checks appeared later? Read the local history through dc64255. Use commit order to date the surviving implementation or report. It cannot date an idea in a person's mind, recover unsaved iterations or isolate the effect of using an agent.

## Evidence sequence

| Local date in 2026 | Revision and location | Observable change |
|---|---|---|
| 30 November | c79dccd, pipeline/roles.py | Label prefixes, provider rules and unspecified roles are distinct. |
| 30 November | bc81448, tests/site/test_build_site_data.py, test_placement_link_is_the_records_own | The placement test already guards against taking another record's link. Its subject is placement. |
| 30 November | 72062ce, site/workspace_evidence.py, _identity and tests/site/test_workspace_evidence.py | The detail projection explicitly allows a shared node to contain another record's link. Tests separate the institution's place assertion from identity and the catalogue date from normalisation. |
| 1 December | 60f45cf, site/workspace/record-detail.js | A check for doubted meets the earlier export's disputed. The mismatch is visible retrospectively in code. |
| 12 December, 11:14 | 0eeafa3, analysis/date-evidence-2026-12-12.md | Kulm documents a supplied year with a role assigned in processing. |
| 11:30 | df8e6d5, knowledge/plan.md | The brief already asks whether the institution supplied the shared link. |
| 11:39 | edbbd75, analysis/place-evidence-2026-12-12.md | The field comparison quantifies missing URI occurrences and names the Basel pair. |
| 12:14 | d4af623, analysis/evidence_study.py and analysis/evidence_ui/study.js | The pilot checks field membership against raw values and displays it alongside the disputed match. |
| 12:51 | c62b630, analysis/evidence-study-2026-12-12.md | The procedure scores discovery before providing both objects to everyone for attribution. |
| 13:17 | 3024565, analysis/reader_study.py | The instrument fixes the allocation of cases, layouts and order. |
| 13:45 | dc64255, analysis/ui-audit-2026-12-12.md | The Explore audit connects the absent warning to the status vocabulary. The separate comparison discloses the attribution solution. |

Times use UTC+1. Reproduce with `git log --reverse --format="%h %ai %s" dc64255 -- analysis site/workspace_evidence.py site/workspace/record-detail.js pipeline/roles.py tests/site knowledge/plan.md`, then inspect each file with `git show REV:PATH`. Compare `git diff d4af623 c62b630 -- analysis/evidence-study-2026-12-12.md`. These local revisions may be absent from a remote checkout.

## What can be tested

The source distinction predates the two layouts. The comparison gives it a visible trace and a scoring rule. A separate [Explore check](ui-audit-2026-12-12.md) documents a discrepancy in the existing application. The sequence cannot show that the layouts were necessary to discover it.

A limitation follows from the actual interaction. In study.js, row places the field membership hint and the navigation link inside the same disclosure. A reader following that route during B1 can encounter part of the B2 evidence before both records are presented. Preserve the recorded path when interpreting B2. Separate scores do not establish independent exposure. No participant behaviour was observed. The frozen instrument is unchanged.

The [implementation log](evidence-study-2026-12-12.md) reports a shared renderer, a revision after feedback and 42 versus 33 words for the print on the narrow screen. These measures describe the layouts. The documented interval of 13 minutes 43 seconds also includes parallel writing and checks. No human-only baseline or separate active labour measurements exist. Assess any claim about speed or improved understanding separately.
