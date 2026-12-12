# Value-level place link selection on S3

The [replay](place-replay-2026-12-12.md) showed that reversing the order of disputed candidates changes the URI selected for a place statement. This experiment evaluates a separate display rule. It keeps the graph, existing website, reader instrument and all input records fixed.

## Method

Run `python -m analysis.value_selection --record f2d0e389-7480-42c0-90f8-3a00719f6e8a` with the local files used by the replay. Omit the record option for aggregate results and the two pilot traces. The [implementation](value_selection.py) joins the 8 December 2026 S3 sample, graph and full-open build ced31085697fc0346ea94570. For each of 338,851 statements in 770,282 records, check the exported URI and status against the original selector before comparing alternatives. No statement in this snapshot has its own reconciliation link. The linked observations are all disputed.

The unit is the place statement. A record can contribute several statements. A link means a URI selected for possible display. No external authority record or historical object was checked.

1. Read the statement's original field in aggregatedCHO. Exclude extracted spans and runs. Inspect single values in delivered order, keeping the zero-based position. Skip TimeSpan entities. For subject, require an entity with an ID.
2. Use the existing preferred-label policy and trim external whitespace. Require the exact wording. Abstain on multiple matches, including competing values with the same cleaned place label outside subject. This conservative guard can reject translations of one place.
3. Inspect only id, exactMatch and sameAs on the matched entity. Preserve original URI spellings and normalise with [the pipeline](../pipeline/values.py). Count distinct supported identifiers across GND, GeoNames and Wikidata before looking at the node.
4. Require one such identifier and membership in the node's authority candidates. Return that disputed ID or abstain with a reason. The rule depends on membership, so any permutation of these candidates yields the same answer for fixed input. Test reversal on every statement. The [Basel tests](../tests/test_value_selection.py) also enumerate all six permutations of a three-ID node.

## Observations

| Source field | Same URI | Different URI | Selection withheld | Already unlinked |
|---|---:|---:|---:|---:|
| spatial | 6,513 | 1,764 | 160,122 | 49,306 |
| coverage | 3,993 | 313 | 0 | 90 |
| currentLocation | 82,184 | 0 | 0 | 9,593 |
| subject | 24,427 | 546 | 0 | 0 |
| Total | 117,117 | 2,623 | 160,122 | 58,989 |

The original selector changes 103,818 of 279,862 links on reversal. The variant changes zero and retains a selection on 119,740 statements (42.79% of previously linked statements). Comparing the methods only where both select a URI, the baseline changes 6,939 times on reversal and the variant zero times. Of those 6,939 baseline changes, 4,316 start at the same URI as the variant and 2,623 start at another one. The other 96,879 baseline changes occur where the variant abstains. Report the common subset alongside the full comparison to expose the effect of abstention.

Records with a selection fall from 251,670 to 104,635. The variant withholds 154,231 selections with no supported identifier at the matched value, 5,821 with ambiguous value assignment and 70 with multiple supported identifiers. All withheld links occur in spatial. Only 8,277 of 168,399 previously linked spatial statements retain a selection. Current location accounts for 82,184 of all 119,740 retained selections. Do not interpret that location as an object’s place of creation.

## Field occurrence versus value assignment

Apply the [normalised field test](place_replay.py) to the same 279,862 disputed links. A field can hold several place entities, dates and unrelated identifiers.

| Candidate evidence anywhere in field | Same URI | Different URI | Selection withheld |
|---|---:|---:|---:|
| Original selected ID occurs | 117,117 | 0 | 1,041 |
| Exactly one other node candidate | 0 | 2,623 | 3,841 |
| Several other node candidates | 0 | 0 | 69 |
| No matching node candidate | 0 | 0 | 155,171 |

The field test and the value test answer different questions. Among 118,158 occurrences of the selected ID after normalisation, 1,041 fail the stricter selection rule. Among 6,464 cases with exactly one alternative candidate anywhere in the field, only 2,623 qualify at the value level. These are differences between procedures. Their historical correctness remains open.

## Three Basel traces

- Print 0ed340d7-f050-477f-af4d-316be1bf9c94. Both manufacture labels reduce to Basel. The guard abstains on the bilingual group. Neither literal supplies an ID. The wording still supports manufacture.
- Concert 392e6bee-d783-4de0-8241-14a68b05f8c5. The value at spatial[0] supplies GeoNames 2661604 via sameAs[1]. The rule keeps this disputed identifier. The role remains unspecified.
- Record f2d0e389-7480-42c0-90f8-3a00719f6e8a. The fourth coverage value supplies GeoNames 7285161 on the www host. The baseline selects 2661604. The variant preserves the identifier at coverage[3] after host normalisation. The other three place selections in this record remain unchanged.

## Interpretation for review

Use value evidence for the source attribution label. Keep other graph candidates available in a separate exploration layer with their status. This is a proposal. A change to the production cascade requires review. The experiment changes only the display choice on a fixed graph. It cannot settle prior entity merges, the reliability of a catalogue identifier, reader performance or geographical accuracy. Existing candidates are still disputed. A future reference assessment should include unchanged, switched and withheld cases, stratified by field and provider, with the supplied identifier, referent and role judged separately.

## Local visual check

Run `python -m analysis.basel_check <new-local-directory>` with the same S3 files. Serve only that directory on loopback. Keep the page outside the reader study because it discloses answers. This review page illustrates the three Basel records above. It is not a frequency estimate or a manuscript figure.

The generator requires three distinct records, checks their metadata rights and verifies each exported selection and reversal. Each record occupies one row. The open print and two supplied IDs exhaust the three records. The shared proposal is a comparison over those same records. Lines join each delivered identifier to the same candidate in both orders. The first candidate is the shared proposal. Open a row for wording, position and identifier property. The concert supplies `spatial[0].sameAs[1]`, the album `coverage[3].id`. Both paths start at `content.aggregatedCHO`. The print names Basel without an ID. Run `python -m analysis.check_basel <new-local-directory>` on the generated directory with Chrome and Playwright. It checks keyboard interaction, line endpoints and both orders down to 320 pixels. The selection status remains disputed even where the identifier is supplied.
