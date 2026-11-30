# Lanes

One section per lane. The contract stays fixed once approved; the operator keeps its report block current.

## DATA-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#data-01).

## SPACETIME-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#spacetime-01).

## NETWORK-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#network-01).

## CUBE-01

- Operator: `cube`, Space-Time Cube
- Zweck: You can explore the objects on a good map with time rising above it, open any point to its record, and see whether its place came from the institution, an authority file or an LLM.
- Abnahme: inhaltlich
- Inputs: `knowledge/data-model.md`, `knowledge/architecture.md`, the fixture and outputs of `spacetime` and `network`, the cube of `chpollin/regesta-assertive-edition` (clone it read-only with `gh repo clone chpollin/regesta-assertive-edition` into your scratchpad; code MIT).
- Goal: a static web application under `site/` that ports the regesta cube (projection, camera, facets in the URL, design tokens) and draws build-time aggregates of place and time bins instead of one SVG element per record, opens a bin to its records, shows network relations of a selected record, and offers a view of only the LLM-placed points. Follow the skill `web-style`; no runtime CDN, vendored libraries only.
- Outputs: `site/`, the export builder for `site/data/`, tests in `tests/site/`.
- Verification: the cube renders the fixture in a browser; a fresh-context subagent walks through opening a point and checks the record link and origin display.
- Next action: clone the regesta cube, read its `knowledge/design.md` and `js/itinerary.js`, and render the fixture or a stub of it.

### Report

```
Lane ID: CUBE-01, cube, Space-Time Cube
State: RUN
Result: The site under site/ follows design B with C's elements (composition bar, map with time band and provider × decade matrix, origin chips as key, hollow rings for proposals, drawer with provenance); the exporter follows the decision register (finest place, origins institution/authority/agent/rule, role publication, specimens hidden by default) and reads the real graph data/graph/S1 (924 records, 290 on the map at 70 places).
Evidence: commits b20b0bd … 85ef88a (design B), 2ba00ac (composition fix), ca6b206 and 0cb05ec (DESIGN.md, origin rule); tests/site 13 passed; screenshots data/site/design/app-b-*.png and app-b-s1-*.png; site/DESIGN.md.
Verification: geprüft by two independent walk-throughs 2026-11-30 (stub: 315 records against the harvest; S1: 290 bin records against records/entities/runs and raw EDM, zero mismatches). Open from the second: one mark per place in the Karte, provenance in words ("per Regel …"), the "Nur Ort" matrix; being fixed, not yet re-verified.
Deviation: site/data is built from S1 by hand; the default input of the builder is still the stub until S2 exists.
Next action: integrate the fixes of the second walk-through, re-check them, then switch to data/graph/S2 when it exists.
Attention: läuft, fixes in progress.
Blocker: none
Proposal: none
```

## SPACETIME-02

- Operator: `spacetime`, Place and Time
- Zweck: The enrichment runs as one clean pipeline over growing samples, and you can see how much each step adds before the LLM is used.
- Abnahme: Freigabe
- Inputs: `knowledge/pipeline.md`, `knowledge/data-model.md`, `data/samples/S0…S3` (export form, built by `scripts/sample.py`), the findings of DATA-01 in `knowledge/data.md`, the overview in `data/overview/summary.json`.
- Goal: readers in `pipeline/normalise.py` for the sample files (S0 as alias `graz-museum`); stage 2 `pipeline/places.py` that deduplicates all place values (all values, not only the first), flags placeholders (`o.O.`, `unbekannt`, `[S.l.]`, bracketed forms) and classifies granularity; stage 3 time spans with EDTF form, original string and rule id; stage 4 reconciliation of cleaned labels with frozen lookups; stage 5 first as a deterministic gazetteer match in title and description, the LLM in dry mode; stage 7 merge of records, entities, runs and the relations of `network` into `data/graph/<sample>/`, with the validation rules of `knowledge/pipeline.md`.
- Measurement: a report per stage and sample with the share of records that gain a place or a time span at that step, per provider and by origin. The share found by the gazetteer step in records without a structured place estimates what the LLM step can still add.
- Verification: pytest per stage; a fresh-context subagent checks a sample of cleaned labels, time spans and gazetteer matches against the records.
- Added 2026-11-30 (approved by the human operator): carry over the existing coordinates of Freud Museum (GeoNames), Mahler, Franziskanerkloster and ACDH (ARCHE); a reconciliation test on the most frequent labels covering about 90 % of place values against GeoNames, Wikidata and lobid-GND, measuring hit rate, ambiguity and granularity of the match; ambiguous names (Baden, Neustadt …) and whether the provider's region decides them; gazetteer precision on a 100-record sample of titles and subjects; time normalisation with data's string classes, rerouting MAK dates from `coverage`, a separate time role for OÖ collecting dates; a fresh-context hand check of 100 time spans and 100 place assignments with error rate and error types. Report the error rates and what remains without a place after the rule stages, as the estimate of what the LLM step can add.
- Next action: add the sample reader and run stages 1 to 4 on S1.

### Report

```
Lane ID: spacetime, Place and Time (SPACETIME-02), interim report 2026-11-30 on request REPORT-NOW
State: RUN
Result: the pipeline reads the sample files (S0 as alias graz-museum) and runs stages 1 to 5 and 7 into data/spacetime/<sample>/ and data/graph/<sample>/ for S0, S1 and S2. S1: 924 records, 417 with a place (45 %), 374 with authority coordinates (40 %), 507 without place, 552 with a creation or collecting time span (60 %). S2: 7,892 records, 3,675 with a place (47 %), 3,224 with coordinates (41 %), 4,217 without place, 5,234 with a time span (66 %). Gain in place with coordinates per step on S2: institution URI 11.0 %, resolved label 24.0 %, gazetteer 5.9 %; the gazetteer places 9.2 % of the records without a structured place.
Evidence: data/spacetime/S0|S1|S2/report.md and report.json, data/graph/S0|S1|S2/; nothing of SPACETIME-02 is committed yet (last pipeline commit d3e5683 is SPACETIME-01).
Verification: claimed only. The S1 output on disk passes GRAPH-S1-FIX (previews and urls are strings, every statement has an @id and kp:producer, 3 run nodes); the S2 output on disk is older and still has 913 preview objects, 1,822 url objects, no kp:producer and no run nodes, so it must be rebuilt. No independent check yet; the hand check of 100 time spans and 100 places is planned after the build.
Deviation: none against the contract so far; additional fields are listed below as proposals.
Next action: the building subagent finishes the extension items (coordinate carry-over for Freud, Mahler, Franziskanerkloster and ACDH; time classes; MAK dates from coverage; OÖ collecting role; gazetteer sample), rebuilds S2 and runs the tests; a separate subagent runs the reconciliation test of frequent labels and ambiguous names (pipeline/recontest.py).
Attention: reden, the role table needs a decision (below).
Blocker: none
Proposal: kp:placedBy on Record (the statement that positions the record); kp:edtf, kp:original, kp:rule and kp:timeRole (collecting) on kp:timeSpan; kp:institutionGeo for institution coordinates without an authority link.
```

## NETWORK-02

- Operator: `network`, Relations and Knowledge Layer
- Zweck: You see, with numbers, which kinds of connection really link objects across collections, and the chosen ones flow into the shared JSON-LD graph.
- Abnahme: inhaltlich for the measurements in `knowledge/relations.md`, Freigabe for the code
- Inputs: `knowledge/pipeline.md`, `knowledge/data-model.md` (section Relation, added 2026-11-30), `data/samples/`, the records and entities of `spacetime` once `data/graph/<sample>/` exists.
- Goal: Metadata Record Graph measures (Phillips et al. 2019) per candidate relation type on S1 and S2 (unconnected nodes, density, degree distribution, largest component, components spanning providers, after excluding generic values and placeholders); relations written as `kp:Relation` nodes to `data/network/<sample>/relations.jsonl` for the merge in stage 7; the vault built from the merged graph.
- Verification: measures reproducible by script; a fresh-context subagent checks a sample of relations against the records.
- Next action: read the samples in export form and compute the measures on S1.

### Report

```
Lane ID: network, Relations and Knowledge Layer (NETWORK-02)
State: RUN
Result: every candidate relation type is measured as a Metadata Record Graph on S2 and S3, with place measures split by
  role (kp:place, kp:publicationPlace), one table per type, one real example each and a recommendation in
  knowledge/relations.md section "Measures per relation type". Separating publication places cuts cross-provider place
  components from 215 to 56 and shared place values from 503 to 118. Recommended for the graph: sameCreator (GND URI
  across providers), correspondence (person-person), samePlace for role kp:place below country level, partOf as group
  membership, sameCollectingEvent; sameSubject within providers only; not samePeriod, references, sameDigitalObject.
  kp:Relation nodes for S0 to S2 in data/network/<sample>/relations.jsonl, place relations joined only within one role.
Evidence: commits 1e6f2fc, ffe37c3, 359bf22, 4206193; network/record_graph.py, network/build.py; data/network/
  record_graph_S0..S3.json (unversioned); pytest tests/network 14 passed; ruff clean.
Verification: geprüft by fresh-context subagents on 2026-11-30: the NETWORK-01 state, then the per-type measures (all 34
  table rows against the JSON, S2 types re-implemented with identical results, S3 place graphs by role recomputed by
  streaming all records within 2 to 3 records, all 18 example records traced). One wrong sentence on sameDigitalObject
  was corrected before commit.
Deviation: none
Next action: build relations and the vault from data/graph/<sample>/ once spacetime's stage 7 delivers it.
Attention: reden, the human operator decides the relation set from the recommendation.
Blocker: data/graph/<sample>/ does not exist yet
Proposal: kp:placeRole on kp:samePlace relations; open NETWORK-01 proposals 2 to 9 stand.
```

## CUBE-02

Completed; contract and final report in [lanes-history.md](lanes-history.md#cube-02).

## REGESTA-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#regesta-01).

## DATA-03

- Operator: `data`, Data and API
- Zweck: You can decide how dates and places are normalised, because you see with numbers and examples where the fields conflict, what roles they carry and where better values sit in the text.
- Abnahme: inhaltlich
- Inputs: `data/samples/S1…S3`, `knowledge/data.md`, `knowledge/plan.md`, `knowledge/examples/ten-records.jsonl`.
- Goal: (1) date-field conflicts: per provider, how often `created`, `date`, `temporal` and `issued` disagree in one record, with examples; (2) roles inside date strings (Akademie prefixes such as "Entwurf"/"Aufnahme"/"Drucklegung", Albertina sketchbooks and similar), with counts and a proposal of time roles; (3) dates in the description that are finer than the date field, per provider; (4) place-label cleaning: prefixes that carry a role, cataloguer brackets, comma hierarchies, historical names, language variants, with counts and examples; (5) records without a place field that name a place in title or subject, per provider.
- Report: per item a small table with numbers and three to five real examples, plus a one-sentence recommendation for the pipeline, in `knowledge/data.md` (sections Time and Place); in the chat report the three findings that need a decision of the human operator.
- Verification: every figure reproducible by a script in `analysis/`; a fresh-context subagent re-runs one script and checks a sample of the classifications.
- Next action: finish DATA-01's report, then start with item 1 on S2.

### Report

```
Lane ID: DATA-03, Data and API
State: DONE
Result: knowledge/data.md, Time and Place, has five new subsections with tables, real examples and one recommendation each: Roles inside date strings (with a proposed closed list of time roles), Conflicts between date fields, Dates in descriptions, Cleaning place labels, Places named in title or subject.
Evidence: analysis/time_place_detail.py (reuses eda.py readers), data/analysis/detail_S2.* (patterns) and detail_S3.* (counts), tests/data/test_time_place_detail.py (62 tests in tests/data green), commits d00632e, 37caa9b.
Verification: fresh-context subagent re-ran the script on S2 (identical), recounted conflicts, roles, Graz description dates and historical names with its own code (equal after one fix: 12 two-line Akademie values with two roles), judged 30 description-date hits (8 creation, 22 other events, 0 misparsed) and 100 title/subject place matches (strict precision 69 % weighted, OÖ 0 %), and checked quotes (two corrected to verbatim).
Deviation: item 5 uses the holding's own place labels as gazetteer, so it finds only names the institutions already use; precision is stated in data.md.
Next action: CURATE-01 (data.md/api.md overlap, legacy sections, volatile counts).
Attention: Richtung, three decisions below.
Blocker: none
Proposal: kp:timeRole on time spans with the closed list creation, design, reproduction, original of a reproduction, edition, container, event, publication, depicted, collecting (data.md, Roles inside date strings); goes to the orchestrator for data-model.md.
```

Decisions for the human operator:

1. Time roles and the z value. Date strings and fields carry distinct times of one object (design, photograph, edition, sketchbook span, depicted period, publication, collecting). Decide whether the cube draws only the creation time, or shows the other roles too, and accept or change the proposed role list.
2. Reproductions. At the Wien Museum `created` is the date of the print or reproduction and `date` the depicted or original state ("Anno 1529" against 1869), and Vorlage dates at the Volkskundemuseum name the reproduced original. Decide which of the two times places such an object on the time axis.
3. Places from titles. A gazetteer match of titles and subjects against the holding's own places would place about 6 % of the unplaced records correctly at 69 % precision (OÖ excluded). Decide whether such proposals appear in the cube marked as rule proposals, or only after LLM or human review.
