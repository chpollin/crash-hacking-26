# Selecting a place identifier in the December S3 export

The [earlier audit](place-evidence-2026-12-12.md) checked whether a URI occurred anywhere in a field. Here we separately check which code path selected that URI, whether the order of the candidates matters and what alternative evidence survives in the source field.

## Scope and reproduction

Run `python -m analysis.place_replay` in the CRASH root with the frozen [December source](date-evidence-2026-12-12.md), data/spacetime/S3, data/graph/S3 and data/site/full-open build ced31085697fc0346ea94570. Use the export code at dc64255. The [replay](place_replay.py) checks build IDs, joins detail entries to statements by record ID and reference, checks source field equality, and compares the selected URI and status against the export before any perturbation. Source data, graph, study and site remain unchanged.

All 338,851 place statements across 770,282 records reproduced the selection. The export supplies 279,862 disputed links and leaves 58,989 identities unknown. All linked statements use the place entity's candidates. None uses a statement-local reconciliation link. This applies even to the 113,762 links whose URI is found in the named field under the original comparison. The selection route alone cannot establish whether the institution supplied the ID.

## Keys and labels

The original 166,100 absences concern 162,507 records and 988 nodes. The original comparison ignores HTTP versus HTTPS and trailing slashes. It is intentionally retained as the denominator throughout. Join places.jsonl to resolution.json and group the distinct input keys and reconcileLabel strings by final placeId. The groups below count link occurrences at these nodes.

| Input to the node | Occurrences with URI absent |
|---|---:|
| One key | 962 |
| Several keys, one reconciliation label | 99,563 |
| Several keys, several reconciliation labels | 65,575 |
| Total | 166,100 |

In this snapshot 165,138 absences occur on nodes with several input keys. The unresolved route in [reconcile.py](../pipeline/reconcile.py) uses a slug to construct a place ID. The counts measure convergence on an ID. Different keys can denote the same place. Identical labels can denote different places. This grouping cannot certify a homonym, identify the historical referent or prove the route by which each key converged.

## Order perturbation

Reverse only the list of sameAs entries on a copy of each entity and replay [the actual selector](../site/workspace_evidence.py). This perturbation tests dependence on order. It does not estimate the probability of an error or recommend reversing the list.

- Among the 166,100 absences, 102,057 (61.44%) switch URI, affecting 101,160 records at 105 nodes. Of those switches, 37,546 occur at nodes with one reconciliation label and several keys.
- Only 2,409 of the 102,057 switches stay on the same host. A change of authority can still identify the same place. Even a change within one authority requires further inspection.
- Among 113,762 field matches, 1,761 also switch. Reversal leaves 112,017 of those 113,762 with a field match and supplies one for 1,118 earlier absences. These gains and losses use the original URI comparison.
- Affected nodes with at least one matching field account for 153,074 absences at 473 nodes. A witness anywhere on a node is insufficient to attribute that link to every record.

## Authority normalisation

Compare the earlier absences again using [canonical_authority](../pipeline/values.py) on all nested HTTP(S) strings in the same source field. Compare them with eligible URI patterns on that node, regardless of review status. Give the selected ID precedence if it occurs. Otherwise count distinct alternative candidates in the field.

| Outcome among the original absences | Link occurrences |
|---|---:|
| Same ID after authority normalisation | 4,396 |
| Exactly one other candidate in field | 6,464 |
| Several other candidates in field | 69 |
| No matching node candidate | 155,171 |
| Total | 166,100 |

The selected ID remains absent in 161,704 occurrences across 158,842 records. A record can contribute to multiple categories. The original, narrower URI convention finds at least one other candidate in 6,186 occurrences. The authority comparison finds 6,533 after excluding recovered matches to the selected ID. Neither test establishes that a URI belongs to the particular place value within its field. No authority service was queried.

## Basel as a check on the comparison

The Basel node receives four keys with the same reconciliation label. They represent the unlinked label, GeoNames 2661604, GeoNames 7285161 and GND 4004617-5. Its 87 statements in 87 records receive GeoNames 2661604. One original field matches it. Reversal selects GND 4004617-5. The Academy print names the place but supplies no URI. The concert supplies the first GeoNames ID. See the [record comparison](ui-audit-2026-12-12.md).

A direct check of graph statements against their raw fields found one match to the first GeoNames URI, three to the GND URI and 83 with none of the three under the original convention. The coverage field of f2d0e389-7480-42c0-90f8-3a00719f6e8a includes http://www.geonames.org/7285161 alongside other identifiers. The graph uses the sws host for the same numeric identifier. This is a match to another candidate after normalisation. The field contains several values, so the record needs a value-level check.

## Reconciliation proposal for author review

1. Preserve each supplied value's record ID, field and position, original URI and normalised identifier. Preserve role evidence separately.
2. Check identity at the individual value. A field-level match is a screening result. Retain all competing candidates with their origins and review status.
3. For a graph-only candidate, show the proposing node and evidence on request. With no justified selection, leave the record's identity open. No automatic promotion based on frequency, graph order or a single field hit.
4. Prioritise audit by testing nodes exposed to order changes, including examples inside and across authorities. Compare against stable nodes. Require a human judgement about referent, granularity and role before reporting correctness.
5. For a revised selector, permute candidates and require an unchanged evidence-based decision or an explicit unresolved set. Retain a test for a locally supplied ID at a shared node. Keep the existing pilot frozen.
