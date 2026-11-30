# Pipeline

## Goal

One JSON-LD graph that brings together every Kulturpool record with its normalised time span, its places with coordinates, its persons, themes and collections, and the relations between records. Every statement in the graph carries its origin and status as defined in [data-model.md](data-model.md). The cube, the network views and the knowledge layer are all built from this graph and from nothing else.

## Principles

- Deterministic before generative. Each enrichment step first uses what the record and the authority files say, and only then lets an LLM propose for the remainder. The share each step contributes is reported, so the value of the LLM step is measured before it is paid for.
- One stage, one input, one output. Every stage reads files of the previous stage and writes its own, so it can be rerun alone and checked on its own output.
- Samples first. Every stage runs on S0, then S1, then S2, and only then on S3 (see [plan.md](plan.md)). A stage moves to the next sample when its tests pass and its report shows no unexplained loss.
- Frozen external lookups. Authority lookups and LLM answers are cached with their input hash, so a rerun needs no network and gives identical output.

## Stages

| # | Stage | Module | Input | Output | Owner |
|---|---|---|---|---|---|
| 0 | acquire and sample | `scripts/sample.py` | `data/raw/records_export_full.tar.gz` | `data/samples/S0…S3` | orchestrator |
| 1 | normalise | `pipeline/normalise.py` | a sample in export form | `data/spacetime/<sample>/records.jsonl`: canonical records with institution statements | backend |
| 2 | clean places | `pipeline/places.py` | distinct place labels of stage 1 | `data/spacetime/<sample>/places.jsonl`: label, cleaned form, placeholder flag, granularity | backend |
| 3 | time | `pipeline/timespan.py` | date strings of stage 1 | time span per record with EDTF form, original string, rule id | backend |
| 4 | reconcile | `pipeline/reconcile.py` | cleaned place labels, person labels | entities with authority id and coordinates, frozen lookups | backend |
| 5 | text places | `pipeline/extract.py` | records without a structured place | proposals from a deterministic gazetteer match, then from the cluster LLM | backend |
| 6 | relations | `network/build.py` | records and entities of stages 1 to 5 | `data/network/<sample>/relations.jsonl`, groups, hubs | backend |
| 7 | merge and validate | `pipeline/build.py` | stages 1 to 6 | `data/graph/<sample>/*.jsonld` shards plus `summary.json` | backend |
| 8 | layer | `network/build_vault.py` | `data/network/` | entity notes in `vault/` | backend |
| 9 | site | `site/build_site_data.py` | graph | `site/data/` bins and per-bin records | frontend |

Stages 2 to 5 run in this order because each narrows what the next has to do: cleaning removes placeholders before any lookup, reconciliation resolves what a label already says, and the text step only sees records still without a place.

## Enrichment in detail

Places take the first source that applies, and the statement records which one:

1. An authority URI the institution delivers in the place field (origin `institution`).
2. A cleaned place label resolved against GND, Wikidata or GeoNames. A link a registered rule makes, such as `rule:gnd-exact-unique-label` (the label has exactly one GND place and no competing homonym), carries origin `rule`; a link read from an authority record carries origin `authority`. Both stay `proposal`: only a person confirms, because no rule has been adopted as confirming (`ADOPTED_RULES` in `schema/producers.py`).
3. A place name found in title, description or subject by a deterministic gazetteer match against the places the sample's own labels resolved to (origin `rule`, producer `rule:gazetteer-text`, status `proposal`; the authority supplies only the coordinates). The match skips person origins ("aus X", "geb. in X"), quoted work titles, imprints and publishers, provenance and holding phrases, "Theater an der Wien", a Land after a municipality, and building names without their settlement nearby; within one value the finest place wins.
4. A place proposed by the cluster LLM from title or description, as a verbatim span (origin `llm-agent`, status `proposal`). Known gap: stage 5 runs after reconciliation and nothing reconciles its labels afterwards, so an LLM place stays an entity without coordinates and cannot yet position a record. A reconcile pass over extracted labels is the upgrade, testable once the LLM step runs live.

`kp:placedBy` takes the finest place, then the strongest origin (institution > authority > rule > llm-agent); a country never places a record that has another place. `kp:placementOrigin` is the weakest origin along statement, sameAs link and coordinate, and `kp:placementLink` names the link the coordinate came from (contract in [data-model.md](data-model.md)). Enclosing places (`kp:within`) come from Wikidata P131, the GeoNames parent chain or GND broader terms, so the cube can aggregate by district, settlement, region and country.

The role of a place statement comes from a per-provider table in `pipeline/roles.py`, as decided in [plan.md](plan.md): `spatial` and subject places default to the neutral `kp:place`, because the spatial values of local museums are often find or holding places ([data.md](data.md)); Wienbibliothek and Franziskanerkloster Graz give the publication place.

Time spans parse every date field with documented rules, keep the original string and the EDTF form, give each span a role and mark spans derived from centuries, open bounds ("vor 1900") or vague expressions with their rule id. Which span is the record's primary one is fixed in [data-model.md](data-model.md).

## Measured contribution of the stages, 2026-11-30 (historical)

These figures describe the graph of commit c79dccd, before the stricter label and gazetteer rules; current figures stand in `data/spacetime/<sample>/report.md` and `data/graph/<sample>/summary.json`. From `data/spacetime/<sample>/report.md` (commit c79dccd) and a fresh-context agentic review (fresh-context agent, not a person) of `data/graph/S2`. The samples take the smallest hashes per provider and are dominated by easier providers, so the error rates are probably optimistic for MAK, WIFAR, Volkskundemuseum and Wien Museum.

- Before any LLM, the rule stages place about 40 % of records with coordinates (S1 374 of 924, S2 3,237 of 7,892): an institution URI about 11–13 %, a resolved place label about 24 %, the gazetteer about 4–6 %.
- The gazetteer finds a place in 6.8 % (S1) and 9.4 % (S2) of the records without a structured place; its precision before tightening was 81 % (20 false of 106: imprints, provenance, "aus X", holding institutions, homonyms). The tightening removed those 20, but a fresh-context agentic review of 42 further S2 matches outside that sample again found 34 correct (81 %, Wilson 95 % 67–90 %): the rules fit the judged sample, and imprints, provenance phrases and a Land in brackets after a multi-word place still slip through. A second round generalised these classes (imprint with year, printer words across separators, holding words inside compounds, offices held at a place); a fresh-context review then judged 50 random S2 matches as 45 correct (90 %, Wilson 95 % 78.6–95.7 %; 42 of 50, 84 %, when matches picked from long place lists count as wrong). The remaining errors are reference places ("zwischen Wien und …", "nächst Klagenfurt"), surnames, use and provenance phrases.
- About 59 % of records remain without a place for the LLM step. Their texts are short (about 214 characters), about 466 requests per 10,000 records at ten records per request.
- `currentLocation` holds mostly shelfmarks and never places a record.
- Agentic review (fresh-context agent, not a person) on S2: time spans 0 of 100 wrong, 6 imprecise; placements 4 of 100 wrong, 2 uncertain homonyms, 8 coarse.
- In S3, 82 % of records get a time span (spacetime's stage report on S3 time spans; the S3 graph is not yet built); 18 % of these are OÖ collecting dates. MAK's `coverage` periods are the largest single gain.

## Reconciliation test of frequent place labels, 2026-11-30

`pipeline/recontest.py` resolved the 929 spatial labels that cover 90 % of the non-placeholder spatial values of the whole export (plus frequent `coverage` labels) against lobid-GND and Wikidata, with GeoNames read by id through Wikidata P1566. All answers are frozen in `data/spacetime/recontest/cache/`; results in `data/spacetime/recontest/summary.json`, `report.md` and `labels.jsonl`. Shares are of tested values.

| | GND | Wikidata | Either |
|---|---|---|---|
| Unique candidate with coordinates | 38.8 % | 5.7 % | 41.9 % |
| One candidate after the region rules | 81.1 % | 82.5 % | 88.4 % |
| More than one candidate | 53.4 % | 87.0 % | – |

- The region rules decide a homonym by the provider's Land, then Austria, then the only candidate inside the map extent. In GND they settle most ambiguous values; "Wien" against "Wien (Fluss)" alone accounts for most of them. Berlin, München and Weimar stay ambiguous in GND; Wikidata resolves Berlin but not München, Weimar or Marburg.
- Wikidata holds most Austrian places twice (municipality and cadastral community), so it needs a co-location step that GND does not.
- Where both services pick a place, they agree for 390 of 472 labels, mostly through a GND sameAs or P227 link. GeoNames points lie a median 0.55 km from Wikidata's.
- Labels that join several places with commas (READ-COOP, Künstlerhaus-Archiv) resolve in neither service; splitting them is the open upgrade.
- Marburg in Viennese letters may mean Maribor; no rule can decide that case.

Consequence for stage 4: lobid-GND first, because its qualifiers and state codes make the region rule direct and it covers every Vienna district; Wikidata second, for coordinates GND lacks, for labels GND leaves ambiguous, and as an agreement check.

## Merge and validation

Stage 7 writes one record node per line, entity nodes, relation nodes and run nodes, all with `schema/context.jsonld`. It fails when a statement has no origin, a coordinate has no authority origin, a verbatim value is not found in the raw export line (an institution value as a whole list item, an LLM value as a token-bounded span), a producer is not registered or a rule-made value claims more than `proposal`, or a relation points to a record, statement or place outside the graph. Its summary reports per provider how many records have a place and a time span, by origin, and how many relations of each type exist.

## Running

The network step reads the merged graph, and the merge includes the relations, so the merge runs twice. This is safe because relations never change records. The first merge runs without relations, because stage 7 fails on relations whose evidence cites statements of an older graph:

```
python scripts/sample.py
python -m pipeline.run --source S1 --stage normalise,places,time,reconcile,extract
python -m pipeline.run --source S1 --stage build --without-relations
python network/build.py --graph data/graph/S1 --source S1 --out data/network/S1
python network/check_relations.py --graph data/graph/S1 --network data/network/S1
python -m pipeline.run --source S1 --stage build,report
python network/build_vault.py --network data/network/S1
python site/build_site_data.py --graph data/graph/S1
```

The `--source` names follow the samples; `graz-museum` stays as an alias of S0. Relations cite statement ids of the merged graph; values the graph has no statements for yet (persons, themes, periods) are cited as `kp:sourceValues`.
