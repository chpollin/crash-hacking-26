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
Lane ID: CUBE-01, cube (frontend after MERGE-01), Space-Time Cube
State: RUN
Result: site/ in design B with the decided hue scheme, split into site/shared/ (core, view registry) and site/geo/ (Karte, Würfel, Liste, semantic zoom over kp:within). site/build_site_data.py reads kp:placedBy, kp:placementOrigin, kp:placementRuleKind and kp:placementLink and never chooses or recomputes a placement; it refuses kp:currentPlace placements, placed records (dated or not) without origin or rule kind, and every record without schema:url, schema:provider, kp:objectRightsUri or kp:metadataRights or a CC image without attribution. Origin slots: institution (no chip, decided), authority, llm-agent (off), rule-link "Link durch Regel" (on), rule-text "Ort aus Text" (off). Drawer: Kulturpool (id), Institution, provider, Metadaten CC0, Rechte, attribution, shared-image note; no-derivatives images never cropped. "Nur Ort" counted and listed by place under every filter. UI-01: start page (figures and example walk from meta), main view in three layers with the collapsible sidebar "Auswahl" (facets with live counts), filter chips, grey composition summary, map controls with zoom breadcrumb, band with brushing only, "Ohne Ort" as its own view through views.js, credits in an info dialog.
Evidence: commits 85ef88a (design B), 516496c (shared/geo, zoom), 1a67b8e, db6898c (graph-read origin), b322859 (hues, tests/site/test_palette.py), 0b3e7f4 (licence and origin round), the UI-01 commit; site/DESIGN.md (contract, colour semantics, decisions, operator feedback); tests/site (23 passed, 1 skipped: pipeline sample until it meets the record contract).
Verification: UI-01 geprüft: independent fresh-context walk-through 2026-11-30 on the S2 harness (brief items, counts recomputed from the bins, keyboard, deep links, fresh-reader test, density ok on start page and main view at 1280 and 360); no HIGH; of three MEDIUM, two fixed since (start-page label, search counts) and one open by data (records without place are not exported one by one, so "Nur Datum" leads to the matrix; record files come with TILES-01); LOW points listed in site/DESIGN.md › Open points. Licence and origin round geprüft: independent check of this round, 2026-11-30, on a test-harness copy of S2 (scratchpad s2patched: S2 plus only kp:objectRightsUri, kp:metadataRights, kp:placementRuleKind): export recount exact (authority 1289, rule-link 733, rule-text 256; composition 2278/2795/681/2138), chips and defaults, "Auf der Karte" 1872 = 2278 − 150 publication − 256 text, drawer source and licence links, "Nur Ort" list. Its two MEDIUM findings ("Nur Ort" ignored origin and role filters; undated placements not validated) and three LOW ones are fixed since, behauptet (tests, density check ok at 1280 and 360 px, browser by me). Not exercised on real data: no-derivatives and shared images (none in S2; unit test only).
Deviation: relations are not built (FR-03, US-08). The list view exceeds the text-element limit of the density check (a table text equivalent; predates this round; UI-01 reworks the layout).
Next action (order of the human operator): (1) REFACTOR-01 with TILES-01 (tiles loaded on demand for the whole holding; exporter reads backend's STORE-01 shards; fresh-context audit first, behaviour-preserving steps, review of the final diff; check: S2 tiles give today's counts, report start payload, largest tile, load time). (2) UI feedback session with the human operator (server on real S2 or the harness, one numbered screenshot per screen and state; record each point in site/DESIGN.md › Operator feedback). (3) LAB-01. Also Rebuild site/data from the real S2 after backend's fix round 2 (German names, placementRuleKind, rights fields), `python -X utf8 site/build_site_data.py --graph data/graph/S2`, `python -m pytest -q tests/site`, serve with `python -m http.server 8772 --bind 127.0.0.1` and reload with the cache cleared. Exporter cut agreed with backend (exporter stays frontend; linkOrigin, finer_proposal, resolve_within stay derived here). For the real S2 after fix round 2: every time span has origin rule (no time-origin filter, nothing hidden); kp:dateGap feeds the undated groups of band and list; creator life spans never place, drawer only; statement ids become content hashes.
LAB-01 (decided, after UI-01, before REFACTOR-01): view "LLM-Labor" (run overview, single case with highlighted spans A/B/gold, annotation mode exporting gold.jsonl lines for download). Input shapes agreed with backend 2026-11-30: tests/fixtures/benchmark/sample.jsonl {record, caseGroup, title, description, fields}; run files data/benchmark/runs/<runId>.json {run, promptVersion, promptHash, model, setting, createdAt, items[gold item shape + producer, status "proposal", verbatimOk, edtf for time; span = character offsets into the sample field], perRecord[tokensIn, tokensOut, ms], scores[caseGroup, verbatimHitRate, precision, recall, tokensPerRecord, n]}; data/benchmark/runs/index.json lists runs and "comparisons" [{runs:[a,b], promptVersion, perCaseGroup:[{caseGroup, agreement, n}]}] (agreement per model pair; none for one model); a committed small set (3–5 records, 2 runs, one comparison) in tests/fixtures/benchmark/runs/; gold in tests/fixtures/benchmark/gold.jsonl (data-model.md › Gold standard). data/ is unversioned, so the site build copies the runs. Build against tests/fixtures/benchmark/runs/ until backend reports real runs (after fix round 2 and the case catalogue).
Attention: none open with the human operator. Browser caches the ES modules of the local server: after a rebuild, reload with the cache cleared, or stale modules show wrong counts or no view switch (cause of the coordinator's observations 3 and 4).
Blocker: none; the real S2 is refused by the exporter until fix round 2 delivers kp:placementRuleKind and the rights fields.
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
Lane ID: spacetime, Place and Time (SPACETIME-02), continued as backend (BACKEND-01) after MERGE-01
State: RUN
Result: fix round 2 committed together with this report.
  - Content-hash statement ids, and the samePlace evidence must state its basis.
  - The rights gate of plan.md › Material, and stage 7 refuses records without source or rights.
  - PRINCIPLES-01: own date parse incl. spreadsheet serials; creator life spans as role lifetime; kp:dateGap; default role kp:place; kp:placementRuleKind; kp:institutionGeo.
  - Provider-region rule (rule:gnd-provider-region, proposal).
  - Relation-rule register.
  - Streaming stage 7.
  - German place names.
  - Fixes for the aedd622 review findings.
  S2 before -> after:
  - coordinates 2,970 -> 2,966 (2,807 without the region rule);
  - time spans 5,073 -> 5,014;
  - kp:depictedPlace 2,599 -> 67;
  - previews shown 7,591 -> 7,891, hidden 301 -> 1 (InC);
  - stage-7 heap 56 -> 18 MB.
  Reconciliation test of the labels covering 90 % of spatial values: one candidate after the region rules GND 81.1 %, Wikidata 82.5 %, either 88.4 %; lobid first (knowledge/pipeline.md).
Evidence: commits 8f3994c, d3e5683, c79dccd, aedd622, this commit; data/graph/S0-S2/summary.json; data/spacetime/S2/; data/spacetime/recontest/; knowledge/pipeline.md.
Verification: geprüft by a fresh-context agentic review of fix round 2, 2026-11-30, no blocking finding. Suite 425 passed, ruff clean, S0-S2 offline reruns byte-identical.
  - Gazetteer: an independent sample of 50 S2 matches gave 45 correct (90 %, Wilson 95 % 78.6-95.7 %; 84 % strict).
  - Provider-region rule: 25 of 29 correct (69.4-94.5 %).
  - Rights recomputed from raw: all match.
  - German names: 30 of 30 correct identities.
  - No confirmed status anywhere.
Deviation: should-fix findings, in the follow-up round:
  - duplicate LLM proposals would collide on the content id;
  - parallel GeoNames/GND/Wikidata hierarchies (e.g. Kärnten x3);
  - same-name skip runs before the German renaming;
  - 4 granularity inversions;
  - wrong institution URIs (Aldeburgh -> Buenos Aires, Palestina -> Palestine IL) placed with origin authority, to be marked doubted;
  - Austria tier wrong for publication places (Meiningen, Sankt Gallen, Hafning, Mödling);
  - Berlin, Rom and Paris lost to qualified competitors;
  - kp:correspondence with person endpoints rejected;
  - kp:concerns not yet emitted;
  - rule:date-serial-day not limited to Künstlerhaus;
  - streaming commit not atomic.
  Known gap: LLM places get no coordinates.
Next action, in order:
  1. follow-up round on these findings;
  2. network/build.py emits rule:<id> and imports the register (rule:same-period withdrawn, rule:graz-gnd-entity-type added);
  3. rerun relations S0-S2, build,report with relations, vault trial;
  4. case catalogue (running);
  5. STORE-01;
  6. PROV-01 within REFACTOR-01;
  7. LLM-01/BENCH-01.
Attention: läuft.
Blocker: none
Proposal: none open; data-model.md defines every emitted field. Open with the human operator: which rules may confirm (ADOPTED_RULES); the role table in pipeline/roles.py.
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
Lane ID: network, Relations and Knowledge Layer (NETWORK-02, includes A5, CURATE-02, PRINCIPLES-01)
State: DONE, handed over to backend (MERGE-01)
Result:
  - Measures: every candidate relation type measured as a Metadata Record Graph on S2 and S3, one table per type
    with a real example, and a recommendation: knowledge/relations.md, "Measures per relation type".
  - Relations on the graph: network/build.py --graph data/graph/<S> --source <S> writes relations whose kp:evidence
    ids and place bases resolve in the stage-7 graph; persons, themes, periods and isPartOf/isShownBy values are cited
    in kp:sourceValues (interim, data-model.md).
  - Relation set (principle 6): the build writes the recommended set by default and counts the rest in summary.json
    "relation_set"; --candidates writes every type. No decade link (principle 3). samePlace keeps every role except
    publication and current place below country/region level (derived reading, relations.md › Recommendation).
  - Origin: shared-key relations and correspondence carry origin rule (or llm-agent) and status proposal; only
    kp:references stays institution (data-model.md › Relation, amended by the orchestrator).
  - Graz Museum concepts with GND take their GND entity type from the spacetime lobid cache (rule
    graz-gnd-entity-type, 102 of 194 on S2); the 92 without GND keep the label rule.
  - Vault: network/build_vault.py --network data/network/<S> builds notes and embeds the data operator's figures
    (knowledge/figures/index.json); vault/HOME.md names build date and source.
Evidence: commits 4206193 (measures), a4b6344 (REL-IDS), 17d10cf, 73950bd, 87632e2 (vault and figures), 6eb8853,
  8efecc0 (citation), 389d163 (CURATE-02), 1e75abe (PRINCIPLES-01), 80ac426 (curate); pytest tests/network 18 passed;
  ruff clean; check_relations.py on S0, S1, S2 (graphs before aedd622): no failures.
Verification: geprüft by fresh-context subagents on 2026-11-30: per-type measures; REL-IDS output on S2; CURATE-02
  (origin/status on S2, relation_set recomputed); PRINCIPLES-01 (default and candidates builds on S2 recounted,
  byte-identical rebuild, GND classification recomputed from the sample, check_relations). behauptet: the vault from
  merged output (own test and S2 trial, 35 collection notes, figures none missing).
Deviation: persons, themes and periods keep network ids, and sameSubject relations on an authority URI keep the URI as
  basis, because the graph has no such entities.
Next action: backend, see Handover to backend.
Attention: reden, the human operator confirms the relation set and decides whether persons, themes and periods
  become graph entities.
Blocker: none for the handover; the final relations wait on spacetime's fix round 2 (content-stable statement ids).
Proposal: see Handover to backend.
```

### Handover to backend

Rerun after spacetime's fix round 2 (statement ids change once more), from the repository root:

```
for S in S0 S1 S2:
  python network/build.py --graph data/graph/<S> --source <S> --out data/network/<S>
  python network/check_relations.py --graph data/graph/<S> --network data/network/<S>   # exit 1 on any failure
python network/build_vault.py --network data/network/S2          # trial; vault/HOME.md is versioned, the notes are not
python -m pytest -q tests/network
```

S3, once data/graph/S3 exists (data/samples/S3.jsonl is the full OPEN export):

```
python network/build.py --graph data/graph/S3 --source S3 --out data/network/S3   # run in the background
python network/check_relations.py --graph data/graph/S3 --network data/network/S3
python network/build_vault.py --network data/network/S3    # regenerates vault/HOME.md from the merged graph; commit it
```

Then have a fresh-context subagent check the S3 vault (notes cite record, field and verbatim; figures not missing;
HOME names data/graph/S3). `--candidates` writes every candidate type for measuring; the default is the recommended set.

Run order in pipeline.md is still circular (relations read the merged graph, the merge takes the relations): merge,
relations, merge again, vault.

Relation-rule register: the 15 ids of network/build.py RULES with predicate and description went to spacetime on
2026-11-30 (9 relation rules reach stage 7; 6 interim adapter rules). When spacetime commits them to
schema/producers.py as rule:<id>, switch network/build.py to emit rule:<id> and import the register from schema
instead of its own RULES dict, in the same commit that turns on validate_relation's kp:rule check; then rerun
check_relations on S0–S2. The rule same-period is withdrawn; graz-gnd-entity-type is new and must be added to the list
sent.

Open with the human operator (knowledge/relations.md › Open questions): confirm the relation set; the derived
samePlace role reading (a per-role measure on S2/S3 would settle it); whether persons, themes and periods become graph
entities (then kp:sourceValues falls away); whether a validated rule may confirm a relation.

Verified and how: see Verification above. Not verified: the vault from merged output by a fresh-context check, and
anything on S3.

## CUBE-02

Completed; contract and final report in [lanes-history.md](lanes-history.md#cube-02).

## REGESTA-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#regesta-01).

### Report (follow-up A6, 2026-11-30)

```
Lane ID: regesta, Cube Reference Analysis (REGESTA-01, follow-up A6: uncapped WebGL frame rate)
State: DONE
Result: WebGL draws all points at the full display rate at full scale: 223,000 and 770,000 points each at 8.3 ms median / 8.6 ms p95 per turning frame (about 120 fps, Intel Arc integrated GPU, mains power), JavaScript at most 0.1 ms per frame, 241 frames per cell, repeated three times per size. Valid intervals up to 50,000 points for the other renderers: Canvas fillRect 8.3 ms up to 10,000, 25 ms at 20,000, 50 ms at 50,000; SVG 16.5 ms at 2,000, 50 ms at 10,000.
Evidence: knowledge/cube-reference.md (Addendum 2026-11-30, later; Addendum 2026-11-30, evening); reference/cube/results/browser-2026-11-30-webgl-fullscale.json, browser-2026-11-30-mains.json; earlier commits 7770b70, 2b050a6, 20591fe, cd672e8.
Verification: frame intervals read from the result JSON in this session, visibility visible at start and end of every counted cell; no independent check of the addenda.
Deviation: Chrome's occlusion detection reported the operator's front window as hidden, so Chrome ran with occlusion detection and background throttling switched off.
Next action: none for this lane. For the cube: point mode with WebGL plus grid or id-buffer picking, measured again once marks carry colour by origin and size.
Attention: läuft, the full-scale question is answered.
Blocker: none
Proposal: none
```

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

1. Answered: the time axis is the creation time, other times appear in the detail view (answered by the human operator's principles (plan.md › Principles, journal.md 2026-11-30)). Time roles and the z value. Date strings and fields carry distinct times of one object (design, photograph, edition, sketchbook span, depicted period, publication, collecting). Decide whether the cube draws only the creation time, or shows the other roles too, and accept or change the proposed role list.
2. Still with the human operator (print date proposed by default, plan.md). Reproductions. At the Wien Museum `created` is the date of the print or reproduction and `date` the depicted or original state ("Anno 1529" against 1869), and Vorlage dates at the Volkskundemuseum name the reproduced original. Decide which of the two times places such an object on the time axis.
3. Answered: gazetteer places from titles and subjects appear as rule proposals, off by default (answered by the human operator's principles (plan.md › Principles, journal.md 2026-11-30)). Places from titles. A gazetteer match of titles and subjects against the holding's own places would place about 6 % of the unplaced records correctly at 69 % precision (OÖ excluded). Decide whether such proposals appear in the cube marked as rule proposals, or only after LLM or human review.

### Handoff of the data session, 2026-11-30

State of everything the `data` operator did after DATA-03, so that a compacted session can continue from files.

```
Lane ID: data operator, DATA-04, FIGURES-01/02, CURATE-01, REVIEW-01/02
State: DONE
Result:
- DATA-04 undated records: analysis/undated.py; data.md › Time › Records without a date; figure 12-undated.svg.
  235,115 OPEN records without dateMin = 103,288 with a date Kulturpool did not derive + 19,279 placeholder only
  + 2,180 period name only + 110,368 no date field; 131,827 truly undated, 42,962 (33 %) with a route to a date
  other than the inventory number, mostly via the creator.
- FIGURES-02: analysis/figures.py renders 14 overview SVGs plus 108 collection folders into knowledge/figures/
  with index.json (network reads it; keys kp:collection/<slug> from pipeline/_common.py slugify, plus "provider").
  Material: data/samples_licensed (1,538,719 OPEN + CC BY/BY-SA/BY-NC/BY-NC-SA records, 108 collections), analysis
  names L3 (data/analysis/eda_L3.json, detail_L3.json). German slide PNGs 1920x1080 in
  C:\Users\chris\Downloads\crash-figures\slides\ (00-bestand-je-institution-nach-lizenz.png ... 12-undatierte-datensaetze.png).
  Colour semantics fixed in site/DESIGN.md by cube (f8ad169).
- REVIEW-02: v2 search counts 770,192 OPEN (36 providers), legacy search, harvest and export 770,175 (35); the 17
  records (10 Mahler, 7 UNESCO-Kommission) have several rights statements whose first is not open. Explained in
  data.md › Holding overview and api.md › Facet counts.
- CURATE-01 and REVIEW-01 done (field syntax in api.md, legacy sections merged, image rule marked as recommendation).
Evidence: commits 414e0fb (DATA-04), d5e021a (REVIEW-02), 910714a/20e8f86/eebd5cf/4b33058 (FIGURES-01),
  0112a24 (FIGURES-02), 87e9606 (REVIEW-01), 2df1245 (CURATE-01); tests/data (69 tests green, ruff clean with
  analysis/ruff.toml).
Verification: DATA-01 and DATA-03 independently checked (see their reports). DATA-04: agentic review by a fresh-context subagent
  reproduced S2 exactly and every S3 group within 0.1 % with its own classifier; it found a regex bug that missed
  years closing a day date in titles and descriptions (fixed, a test added; routes 42,875 -> 42,962) and group
  boundary errors of a few hundred records (now stated in data.md); 40 route hits judged. FIGURES-02: rendered and inspected by eye (slides 00, 01, 08); not independently checked.
Deviation: figures cover the licensed material, data.md text counts the OPEN records (stated in data.md header);
  12-undated.svg stays OPEN because the licensed records have no dateMin. In L3, licence_class counts 770,196 OPEN
  against 770,175 in data/samples (21 records, not yet explained).
Next action: none in this lane. Open: the 21-record OPEN difference in L3; figure colours wait on the human operator.
Attention: none; DATA-04 and DATA-03 questions 1 and 3 answered by plan.md › Principles, reproductions and the place role table stay with the human operator.
Blocker: none
Proposal: none new
```

Decisions from DATA-04, all answered by the human operator's principles (plan.md › Principles, journal.md 2026-11-30):

1. Answered: own parse yes, origin rule. Time from our own parse. Should `pipeline/timespan.py` parse the date fields instead of relying on Kulturpool's dateMin? This dates the 103,288 OPEN records whose date Kulturpool did not derive (MAK coverage, "16. - 17. Jahrhundert", "01.01.1900 - 31.12.1900").
2. Answered: life spans as wide rule spans, off by default. Creator life spans. Should a creator's lifetime (18,535 records with life dates in the record, 36,995 with an authority id) appear as a coarse, visibly wide time proposal, or should these records stay in the undated view?
3. Answered: undated split into stated and unknown, inventory years out. Stated and unknown undated. Should "undated by the institution" (placeholder, 19,279) be shown apart from "no date given" (110,368) in the undated view, and should inventory-number years (5,096, mostly acquisition) stay out?

### Handover to backend, 2026-11-30

The `data` operator merges into backend (MERGE-01). Everything below is committed; the canonical findings are in `knowledge/data.md` (section Open points lists what is not settled) and `knowledge/api.md`.

```
Lane ID: data operator, handover to backend
State: DONE
Result: knowledge/data.md and knowledge/api.md curated (decisions marked as decided with plan.md › Principles,
  settled duplicates removed, open points collected); figures and German slide JPGs over every record (A3:
  2,662,345 records, 177 collections) in plan.md › Colours; the 21-record OPEN difference explained (Akademie
  statements chaining CC0 with CC BY; eda.licence_class now lets the most restrictive part decide, as scripts/sample.py).
Evidence: analysis/eda.py, time_place_detail.py, undated.py, figures.py; data/analysis/{eda,detail}_A3.*, undated_S3.*;
  knowledge/figures/ (14 overview SVGs, 177 collection folders, index.json); tests/data (72 tests), ruff clean with
  analysis/ruff.toml.
Verification: DATA-01, DATA-03 and DATA-04 by agentic review of fresh-context subagents (re-run, own recount, judged
  samples; see the reports above). Figures and slide JPGs: every JPG inspected by eye at slide size after the final
  render; no independent check. The licence fix: unit test plus the stats.json rights listing (20 + 1 Akademie records).
Deviation: text counts in data.md stay on the 770,175 OPEN records; only the figures cover every record. The undated
  profile stays OPEN-only (needs dateMin). JPG output uses Pillow, the one exception to the standard library in analysis/.
Next action (backend, in content order):
  1. pipeline/timespan.py: own parse of the date fields with origin rule (data.md › Formats, Roles inside date
     strings, Records without a date), including the spreadsheet-serial rule for 120 Künstlerhaus values and role
     prefixes split into the time role.
  2. pipeline/places.py: role prefixes, cataloguer brackets, comma hierarchies and historical names (data.md › Cleaning
     place labels); gazetteer title matches as rule proposals, off by default, OÖ excluded (data.md › Places named in
     title or subject).
  3. If the text counts must cover every record: rerun eda/detail on data/samples_all (commands below) and recount
     the decision inputs in data.md.
  4. Open with the human operator: image rule, institution coordinates without authority, reproductions, place role
     table (plan.md).
Commands:
  python analysis/eda.py --samples data/samples_all --stage S3 --name A3 --no-plots
  python analysis/time_place_detail.py --samples data/samples_all --stage S3 --name A3
  python analysis/undated.py --stage S3
  python analysis/figures.py --stage A3 --slides "C:/Users/chris/Downloads/crash-figures/slides"
  python -m pytest tests/data ; python -m ruff check --config analysis/ruff.toml analysis tests/data
Attention: figures.py writes only its own file names into the slide folder and deletes nothing.
Blocker: none
Proposal: none new
```
