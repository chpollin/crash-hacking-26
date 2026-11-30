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
Result: The site under site/ renders the Graz Museum stub (315 real records, 8 places, Wikidata coordinates) on a canvas cube with Central Europe floor window and zoom, bins or single records, origin and role facets, time band, place search, Orte list as text equivalent, records panel with placement, verbatim, span and links to Kulturpool and the institution, all state in the URL. The export builder writes site/data/ from graph JSONL (stub until spacetime's graph exists; accepts --graph data/graph/<sample>). Paused for CUBE-02.
Evidence: commits b20b0bd, b3c831c, 65049f7, 778d26f; site/DESIGN.md; tests/site/test_build_site_data.py (9 passed); tests/site/fixtures/graph-stub.jsonl and wikidata-coords.json; density check at 1280 and 360 px within the work profile.
Verification: independent walk-through subagent 2026-11-30: all 315 records match the harvest in links, rights, preview, retrieval date; all 68 agent verbatims at their spans; coordinates equal the frozen Wikidata answer; pointer and keyboard opening, Escape, URL restore, LLM-only filter pass. Its main defect (a finer LLM proposal hid the institution's place) is fixed in 778d26f. Fresh-reader test passed on the core reading.
Deviation: the LLM statements of the stub are a string-match stand-in, run kp:run/stub-string-match, marked in the stub tag; network relations not shown (no relations yet); interface plan presented and built without a separate approval stop, for hackathon speed.
Next action: after the operator's CUBE-02 decision, apply the chosen design to site/ and switch the builder to data/graph/<sample>/.
Attention: Richtung, the placement rule (finest place vs most trusted place) decides whether an LLM proposal can move a record; recommendation in site/DESIGN.md.
Blocker: none
Proposal: kp:retrieved on Record (CLAUDE.md requires the retrieval date; data-model has no field); an attribution field for CC BY / CC BY-SA previews.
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

Not started.
