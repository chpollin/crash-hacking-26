# Kulturpool selection and the provenance of dates and places

CRASH work packages 1 and 2, 12 December 2026. The unit is a catalogue record unless stated otherwise. The results describe the December snapshot and the offline graph. They do not measure historical frequencies, catalogue correctness or reader behaviour.

## AP 1. Which material enters the graph?

The [date and selection audit](date-evidence-2026-12-12.md) fixes the 8 December archive and provider weights. Aggregation rights (CC0 or Public Domain Mark) retain 770,282 of 2,662,452 records and 36 of 178 provider labels. IMAGE increases from 55.73% to 76.62%. S3 contains only IMAGE and TEXT. The provider mix matters even when year detection appears stable (80.82% and 80.63%).

| Record measure | Full export | Full provider rates at S3 weights | S3 |
|---|---:|---:|---:|
| Multiple date fields with labels | 8.43% | 3.18% | 2.97% |
| Non-placeholder spatial label | 35.73% | 28.78% | 26.55% |
| GeoNames URI pattern across four fields | 4.44% | 0.27% | 0.26% |

Weighting is descriptive. It cannot isolate a causal effect of licensing. GeoNames patterns include creator, subject and dcType alongside spatial. A URI can identify an entity other than the object’s place.

### Joint coverage in the graph

| Place statements in the record | With primary time span | Without | Total |
|---|---:|---:|---:|
| None | 345,287 | 123,427 | 468,714 |
| Current location only | 86,205 | 4,873 | 91,078 |
| Other place, role unspecified only | 74,192 | 6,243 | 80,435 |
| Other place, specific roles only | 126,215 | 3,733 | 129,948 |
| Other place, both kinds | 93 | 14 | 107 |
| Total | 631,992 | 138,290 | 770,282 |

The last three categories ignore any additional current location. Of 210,490 records with a place beyond current location, 200,500 have a primary interval (26.03% of S3). This combination does not establish one event. The graph reads places from spatial, coverage, subject and currentLocation. Its primary interval follows the pipeline rules. These measures differ from the export label and year heuristics.

The offline build has no authority coordinates eligible for placement. Normalised spatial values contain institutional coordinates in 1,609 records, currentLocation in 82,077. These counts can overlap. Zero plotted records describes the offline reconciliation conditions. A missing authority cache precludes a positive placement comparison.

## AP 2. What does the record establish?

### Repeated dates and event roles

At Salzburg Museum and Keltenmuseum Hallein identical date and temporal values yield creation and depicted roles in 4,350 records. All 6,157 selected READ-COOP cadastral records pair the single year with a period starting in that year. At Kulm the catalogue supplies 1822 and 1822–1828. The mapping assigns creation. A concentration of first years alone does not date the production of individual items. See the [paired cases](date-evidence-2026-12-12.md).

### A role inferred across a provider

Of 338,851 place statements, 91,777 refer to current location and 113,686 have no specific role. A label prefix supplies evidence for 1,195 creation and 1,577 depicted statements. A provider rule assigns the remaining 130,616 publication statements. The graph marks all of them stated-by-source. The producer distinguishes the routes.

At Wienbibliothek, 93,133 of 118,097 records whose graph title starts with “Brief an ” have a publication place (78.86%). This is a title filter, not a genre assessment or an error rate. In 881ce82c-41f1-48e0-a86a-492927b58579 the spatial field says “Marseille”. The provider rule supplies publication. The field alone establishes neither writing nor publication there. A reader should be able to inspect the rule separately from the supplied name.

### A link inherited from a shared place

The 338,851 detail entries contain 279,862 disputed identities and 58,989 unknown identities. There are no accepted matches in this build. It ran offline with an incomplete authority cache, and every doubted link in its report carries the reason `unreadable`. Disputed here therefore means unchecked and not contradicted. Of the 279,862 links, 113,762 occur in the corresponding raw field. For 166,100 (59.35%) the URI is absent there, comprising 161,248 in spatial, 4,306 in coverage and 546 in subject. The latter group of 166,100 affects 162,507 distinct records (21.10% of S3).

The comparison checks all nested HTTP(S) strings in the named field, ignoring scheme and trailing slashes. A match can concern another value of that field. Absence does not rule out an equivalent identifier or a statement elsewhere. Neither result decides whether the identification is correct. The detail export can select a disputed link from the shared node when a local link is missing (site/workspace_evidence.py, _identity). The count measures field evidence, not the frequency of that code path.

- 0ed340d7-f050-477f-af4d-316be1bf9c94. The Academy print names Basel as place of manufacture and Alexandria as depicted. The title qualifies Alexandria with “möglicherweise”. The spatial labels supply no URI.
- 392e6bee-d783-4de0-8241-14a68b05f8c5. The concert record supplies Basel with GeoNames 2661604 and coordinates. Its spatial field leaves the role open.
- Both details show GeoNames 2661604 as disputed with institutional origin. The Basel node includes several disputed identifiers. The first record does not establish that its institution supplied this link. The comparison does not establish which record first introduced it.

### Consequences for the interface study

Use Kulm, Marseille and the Basel pair as tasks in the [planned comparison](../knowledge/plan.md#interface-experiment). Score attribution of the value, role and identifier separately. Preserve the wording and uncertainty. Distinguish a link found in this field from a candidate at a shared node. Defer the accepted-match task until an export with checked links exists. These are design implications. No reader experiment or external authority verification was performed.

## Reproduction

Run from the CRASH root on the same S3 snapshot and workspace build ced31085697fc0346ea94570.

- Run the commands in the date audit for export and date measures.
- Run `python -m analysis.place_roles` for record classes and statement combinations. It pairs normalised rows and graph nodes in order, rejects duplicate or unpaired IDs and checks the selection size. Cross-check totals against data/graph/S3/summary.json.
- Run `python -m analysis.place_links` for the field test. It checks each detail pack version, matches raw S3 and workspace IDs exactly once and counts records with at least one absence. Source fields remain unchanged.
