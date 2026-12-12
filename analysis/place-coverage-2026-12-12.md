# Place coverage by provider and catalogue wording, 12 December 2026

Internal comparison for author review. The [value experiment](value-selection-2026-12-12.md) holds the graph fixed. Its alternative selects an ID only when a single matching catalogue value supplies one supported canonical ID among the node candidates. All selections remain disputed.

## Reproduce

From the repository root with the frozen Kulturpool S3 sample of 8 December, graph and export `ced31085697fc0346ea94570` available locally, run `python -m analysis.place_coverage "%TEMP%\crash-place-review"` in cmd.exe with a fresh destination. Open the generated index.html. The [generator](place_coverage.py) uses the [same decision](value_selection.py) and [record join](_place_audit.py) as the replay. It checks unique statement references, partitions and totals. The [figure](place_coverage.html) shows the six largest originally linked groups per column in both modes. The columns overlap. The downloads include the other groups.

## Two comparisons

- Coverage on all 217,705 spatial statements falls from 168,399 to 8,277. Of the original links 160,122 disappear (95.1%). Another 49,306 statements already lacked a selection. The withheld group comprises 154,231 without a supported ID at the value, 5,821 ambiguous matches and 70 with multiple IDs. Local identifiers can exist even in the first category.
- Reverse the node candidate list on the same 8,277 statements linked by both rules. The shared node changes ID on 3,545 (42.8%), the alternative on zero. At original order the two rules disagree on 1,764 of these statements. Of the 100,424 original reversals, 96,879 concern statements now withheld. Abstentions cannot count as stable IDs.
- Across all fields the original and alternative select 279,862 and 119,740 of 338,851 statements. The paired reversal counts are 6,939 and zero out of 119,740. All losses occur in `spatial`. Across 770,282 records, 251,670 and 104,635 have at least one selection. Thus 147,035 records lose their last selection. Their descriptions remain available.

## Provider concentration

Wienbibliothek im Rathaus loses 97,007 of 100,243 spatial links and Wien Museum all 42,096. Together they account for 139,103 of 160,122 losses (86.9%). WIFAR loses 3,229 of 3,229 and the Academy collections in Vienna 1,864 of 1,864. READ-COOP SCE starts with zero links on 6,157 spatial statements, so its loss rate is undefined.

Wien Museum had no reversals before exclusion. Internationale Gustav Mahler Gesellschaft loses only 4 of 1,551, yet 1,195 of the 1,547 paired statements change under reversal at the shared node. Stability alone cannot establish source attribution. At Volkskundemuseum Wien 14,483 of 17,630 spatial links disappear, while only 3,498 of 17,283 previously linked records lose their last selection across fields.

## Regional wording

Use exact trimmed spatial wording in [REGIONS](../pipeline/places.py), independent of the selected identifier. The vocabulary includes historical names and continents. Of 2,426 matches, 2,246 originally had a link. Loss is lower overall than for spatial links (2,010 of 2,246, 89.5%). The paired reversal counts are 15 and zero out of 236.

Galizien loses 798 of 809 (98.6%) and Bukowina 518 of 520 (99.6%), both above the spatial rate. Niederösterreich loses 51 of 127 (40.2%). No original ID for Galizien or Bukowina changes on reversal. All losses for both labels lack a supported ID at the value. Volkskundemuseum Wien accounts for 797 losses on 797 linked Galizien statements and 518 on 519 for Bukowina. Wienbibliothek loses one of twelve and zero of one respectively. Removing surrounding brackets and question marks in a separate check gives 802 of 813 and 524 of 526. Provider concentration limits geographic interpretation. These observations cannot establish a territorial effect, identity accuracy or reader understanding.

## Reading the exports

In statements.csv select one scope at a time. `provider` includes all fields, `spatial` groups that field by provider, `labels` pools exact vocabulary matches, `region-provider` splits each label by provider and `sensitivity` broadens spelling only. Divide `withheld` by `before` and `switch_common` by `kept`. A zero denominator has no rate. `different` compares the rules at original order. `switch_withheld` counts original reversals outside the paired set. The alternative is checked for order independence on every statement. In records.csv each record counts once under its source dataProvider across all fields.
