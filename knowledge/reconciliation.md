---
title: Reconciliation
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-12
generated-with: Claude Code (Opus 5.5), backend operator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Domain knowledge template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/domain-knowledge.md
related: [pipeline, case-catalogue, benchmark, data-model, data, plan]
---

# Reconciliation

How stage 4 of the [pipeline](pipeline.md) decides which authority place a place label of a record means, by which rules, in which order, and what is left for a person or an LLM. The cascade is the human operator's decision ([plan.md](plan.md#places-and-time), Reconciliation of all places); RECON-01 implements it. Origins, statuses and the rule that only a person or an adopted rule confirms are the contract of [data-model.md](data-model.md#statement). Coordinates come only from authority records (GND, GeoNames, Wikidata), never from a model.

## Reading a link in the December export

A shared place node can collect identifiers from several records. A disputed URI selected from that node can appear beside a statement whose source value contains no identifier. Check the [replay](../analysis/place-replay-2026-12-12.md) for node order and URI spelling, then the [value selection](../analysis/value-selection-2026-12-12.md) for the field, position and identifier path. A match elsewhere in the same field is insufficient. In the December build a disputed link mostly means that its authority record was missing from the cache of an offline run. All links it doubts carry the reason `unreadable`, and none was found to name another place. Report withheld cases with retained cases by field. A current location and a place of manufacture answer different questions. This display experiment leaves the stage 4 cascade unchanged.

### Withheld links in Graz

Run [the Graz check](../analysis/check_graz.py) with `python -m analysis.check_graz`. It reads the CC0 metadata at `content.aggregatedCHO.spatial[0]`, joins each value to its graph statement and detail export, and checks both candidate orders. All three records share `kp:place/label-graz`. The detail selects GeoNames 2778067. Reversal selects Wikidata Q13298.

| S3 record | Delivered evidence at this value | Why the experiment withholds a link |
|---|---|---|
| `4c4d28ee-f139-40d5-ab35-decb13ded68e` | `sameAs[2]` to `sameAs[4]` supply Wikidata Q13298 and GND 2028261-8 and 4021912-4 | Multiple supported IDs. The reversed choice occurs in the field, but the value gives no unique choice under this rule. |
| `eb50e5fe-eeec-408a-96eb-d46fe20647bc` | `id` is a Graz Museum URN | Local identifier outside the supported authority patterns. |
| `e074f87a-991c-41bd-a8a6-f2b1ca8430c2` | German literal Graz | No identifier in this value. |

The last two count as `no_id` in the frozen comparison. Read the code as “no supported authority ID at this value”. Preserve the local URN when inspecting the source. These examples establish neither the frequency of local identifiers nor the correct historical referent. The [Basel print](../analysis/value-selection-2026-12-12.md#three-basel-traces) illustrates another reason for abstention, competing language values.

## Cascade

Each label passes the tiers in order, and the first tier that yields exactly one place decides.

1. Institution authority link. A GND, GeoNames or Wikidata URI the institution delivers is adopted with origin `institution` and status `stated-by-source`, also where it stands in the `sameAs` of an ARCHE entity. The ARCHE id itself is not adopted, since `canonical_authority` in `pipeline/values.py` knows only the three authorities. When the authority record names a different place than the label, the link is kept and marked doubted (`rule:institution-link-doubt`).
2. GND exact unique. The label has exactly one GND place whose preferred name equals it and no competing homonym such as "Zimpel (Breslau)" against "Zimpel" (`rule:gnd-exact-unique-label`; Vienna districts rewritten to "Wien-<Bezirk>" by `rule:vienna-district-gnd`).
3. Region rule among the GND homonyms (`rule:gnd-provider-region`), in four steps:
   - the Land the record text names after the label, which decides alone, so a named Land without a candidate leaves the label unresolved;
   - the provider's Land, when every provider carrying the label sits in the same one;
   - Austria, except for a label used only as publication place, since printing and writing places are international (Meiningen, Sankt Gallen);
   - the only candidate inside the map extent (lat 34–72, lon −25–45, declared as `EXTENT` in `pipeline/reconcile.py` and again in `pipeline/recontest.py`), a box around Europe and the Mediterranean that leaves out eastern Russia and the Caucasus beyond 45° E; the map itself is decided in [plan.md](plan.md#display-and-design).

   Within a step, several candidates are settled when they are co-located or only one is a settlement. A pick inside a Land only for a historical period, such as Wien-Mödling in Groß-Wien 1938–1954, whose co-referent lies outside that Land, is rejected (reason `historic-boundary`). Where no step decides, `rule:gnd-unqualified-name` picks the unqualified GND name if it lies in the first Land or Austria tier that holds candidates.
4. Wikidata, for coordinates GND lacks and as an agreement check. Coordinates come from the Wikidata link in the GND record (`rule:gnd-sameas-wikidata`) and, for a GeoNames URI whose record cannot be read, from the one Wikidata item stating that GeoNames id in P1566 (`rule:geonames-wikidata-p1566`). Comparing GND and Wikidata where both pick a place is planned for stage 4, and so far only the reconciliation test below (`pipeline/recontest.py`) does it. A Wikidata label search for labels GND leaves ambiguous runs in the reconciliation test but not yet in stage 4, a deliberate shortcut named in `pipeline/reconcile.py` with SPARQL and a P31 class filter as its upgrade.
5. Rest. The label stays an entity without coordinates. The target is one reason per label from this list:
   - ambiguous, with the candidates the region rule could not decide between;
   - not found, no authority candidate at all;
   - compound label, several places joined in one value;
   - historical or foreign name, a name whose referent depends on period or language;
   - placeholder, a value that only says the place is missing.

   Stage 4 emits narrower codes today, in `unresolved.jsonl`: `no-unique-exact-gnd-match` with the number of exact hits (not found, or compound and historical names that GND does not know), `competing-gnd-candidates` with their number (ambiguous), `institution-link-doubted`, `gnd-label-candidates-unavailable` and `gnd-record-unavailable`. The region step adds why it made no pick: `none` (no candidate), `ambiguous`, `<tier>:still-ambiguous` for any tier including `text-state`, `text-state:no-candidate`, and `<tier>:rejected-<reason>` when a pick fails a check, with the reasons `no-tier`, `position-unknown`, `exact-name-passed-over` and `historic-boundary` (for example `map-extent:rejected-position-unknown`, `single-settlement:rejected-no-tier`, `provider-state:rejected-historic-boundary`). Two further codes mark labels that leave the cascade: `gnd-type-not-place` for a candidate-only label whose GND record is not a place, and `subject-place-by-qualifier` for a Graz Museum subject concept that becomes a place without coordinates through its resolved qualifier. Compound and historical names are not yet told apart from not found; placeholders are removed in stage 2 and never reach stage 4.

Tiers 2 and 3 adopt a GND id with origin `rule` and status `proposal`, because a rule never confirms its own match. No rule is adopted as validated: there is no human gold standard, and LLM judges estimate precision without confirming anything ([plan.md](plan.md#llm-and-benchmark), LLM judges).

## One label, one decision

Stage 4 resolves each distinct place key once. Stage 2 uses the supplied authority key when one exists and otherwise derives a key from the cleaned label. Records sharing the key share its stage 4 result. The later [qualified-label expansion](#qualified-source-labels-in-s2) checks the provider, field and exact wording of each mention. [Place keys](../pipeline/places.py), [expansion lookup](../pipeline/reconcile_expansion.py). A label's decision therefore weighs as many records as carry the label, which is why the report states shares both by labels and weighted by records, and why one wrong decision on a frequent label outweighs many on rare ones. All authority answers are cached under `data/spacetime/cache/` with URL, status and retrieval time, so a rerun sends no request.

## Report

Each run regenerates these fields:

- resolved share, by distinct labels and weighted by records;
- share per tier of the cascade;
- shares per provider and per granularity of the resolved place;
- agreement between GND and Wikidata where both pick a place, which stage 4 does not compute yet;
- the rest by reason, with the candidates of ambiguous labels;
- precision per tier, estimated by agentic review (an agent, not a person) of a sample.

The report is to live in `data/spacetime/recon/`, which is not yet built. Until then stage 4 writes `resolution.json`, `unresolved.jsonl` (with reason and hit count) and `reconcile-report.json` per sample under `data/spacetime/<sample>/`, and the reconciliation test below writes its own report.

The precision estimates so far come from one agentic review (an agent, not a person) with fresh context of commit fa2205f on 2026-11-30. In it the region rule picked the right place for 25 of 29 sampled labels (Wilson 95 % 69.4–94.5 %), and place names taken in German from the authority named the right identity in 30 of 30 cases.

## Reconciliation test of frequent place labels, 2026-11-30

`pipeline/recontest.py` ran on sample stage S3, the 770,175 records OPEN by aggregation rights ([data.md](data.md#open-by-aggregation-rights)). It resolved the 929 `spatial` labels that cover 90 % of the 223,015 non-placeholder `spatial` values of S3 (plus frequent `coverage` labels) against lobid-GND and Wikidata, with GeoNames read by id through Wikidata P1566. All answers are frozen in `data/spacetime/recontest/cache/`; results in `data/spacetime/recontest/summary.json`, `report.md` and `labels.jsonl`. Shares are of tested values.

| | GND | Wikidata | Either |
|---|---|---|---|
| Unique candidate with coordinates | 38.8 % | 5.7 % | 41.9 % |
| One candidate after the region rules | 81.1 % | 82.5 % | 88.4 % |
| More than one candidate | 53.4 % | 87.0 % | – |

- The region rules decide a homonym by the provider's Land, then Austria, then the only candidate inside the map extent. In GND they settle most ambiguous values; "Wien" against "Wien (Fluss)" alone accounts for most of them. Berlin, München and Weimar stay ambiguous in GND; Wikidata resolves Berlin but not München, Weimar or Marburg.
- Wikidata holds most Austrian places twice (municipality and cadastral community), so it needs a co-location step that GND does not.
- Where both services pick a place, they agree for 390 of 472 labels, mostly through a GND sameAs or P227 link. GeoNames points lie a median 0.55 km from Wikidata's.
- Labels that join several places with commas (READ-COOP, Künstlerhaus-Archiv) resolve in neither service; splitting them is the open upgrade.
- Marburg in Viennese letters may mean Maribor; the reconciliation test had no rule that decides it, and stage 4's `rule:gnd-unqualified-name` now picks Marburg an der Lahn, an unresolved identification listed under open cases.

The test set the order of the cascade: lobid-GND first, because its qualifiers and state codes make the region rule direct and it covers every Vienna district; Wikidata second, for coordinates GND lacks, for labels GND leaves ambiguous, and as an agreement check.

## Qualified source labels in S2

An offline S2 build applied five authority matches after the ordinary placement pass. Each match requires the exact provider, field and source wording in the frozen list. An existing placement takes precedence, and variants with question marks stay unresolved. The source statement keeps its institution origin and original wording. The identity link has rule origin and proposal status under `rule:qualified-place-label`. GeoNames and GND supply the coordinates.

Against the preceding S2 graph, the five matches placed 24 previously unplaced records, all with dates. The number of placed records rose from 3,059 to 3,083 out of 7,892. A comparison by record ID found no changes to the selected statements of previously placed records.

| Provider | Source wording | Authority place | Added placements |
|---|---|---|---:|
| Künstlerhaus-Archiv, Wien | Wien, Künstlerhaus | [Künstlerhaus building](https://sws.geonames.org/12504005/) | 18 |
| Volkskundemuseum Wien | Salzburg (Stadt) | [Salzburg city](https://sws.geonames.org/2766824/) | 3 |
| Sigmund Freud Museum, Dokumentarchiv | Baden (Niederösterreich, Österreich) | [Baden in Niederösterreich](https://d-nb.info/gnd/4004168-2) | 1 |
| READ-COOP SCE | Gemeinde Reutte, Tirol, Österreich | [Reutte](https://d-nb.info/gnd/4049661-2) | 1 |
| READ-COOP SCE | Gemeinde Hall, Tirol, Österreich | [Hall in Tirol](https://d-nb.info/gnd/4023019-3) | 1 |

The Künstlerhaus-Archiv record for *Plakat: XXXVII. Jahresausstellung* uses the building point. The READ-COOP records for *Alphabetisches Verzeichnis der Gemeinde Reutte* and *Alphabetisches Verzeichnis der Gemeinde Hall* use the municipality names and the explicit Tirol qualifier. GND supplies coordinates for both places and distinguishes Hall in Tirol from Hall in Steiermark and Schwäbisch Hall. The Volkskundemuseum value `[Salzburg (Stadt)?]` did not receive a proposal, and `Wien, Künstlerhaus und Musikverein` still names two venues.

The [frozen mapping](../pipeline/frozen/qualified-places-s2/reconciliation-expansion.json) records the five choices and identifies the cached authority responses by URL, retrieval time and digest. It also carries the authority point and selected GND response fields for the two entities absent from the baseline. [placements.json](../pipeline/frozen/qualified-places-s2/placements.json) lists the exact record IDs from the isolated build.

From an isolated checkout with the existing S2 stage outputs and raw sample in their usual paths, run the first graph merge with the frozen mapping.

```powershell
Copy-Item pipeline/frozen/qualified-places-s2/reconciliation-expansion.json data/spacetime/S2/
python -m pipeline.run --source S2 --stage build --without-relations
```

For a full graph, rebuild the relations against this result before running stage 7 with relations enabled.

## Open cases by reason

The cascade leaves the following cases open or decides them wrongly, as far as agents have found them. No person has judged them. The list is the reconciliation part of the P4 case list, which [benchmark.md](benchmark.md#prompts) links instead of repeating, and the hierarchy groups that the wording alone marks as P4 stand in [case-catalogue.md](case-catalogue.md#case-groups-per-prompt).

- Ambiguous: München and Weimar, unresolved in GND and Wikidata, and the 82 labels on which GND and Wikidata pick different places in the reconciliation test (`data/spacetime/recontest/labels.jsonl`).
- Compound label: comma-joined values of READ-COOP ("Gemeinde Magdalensberg, Kaernten, Österreich") and Künstlerhaus-Archiv ("Reichenberg, Gewerbemuseum"), which neither service resolves.
- Historical or foreign name: Mödling in Wien Museum records, inside Vienna only in Groß-Wien 1938–1954, which the region rule rejects as a historic boundary.
- Unresolved homonyms for the proposed P4 comparison. For four Wienbibliothek letters with printing or writing place "Marburg" `rule:gnd-unqualified-name` picks Marburg an der Lahn. Maribor (Marburg an der Drau) remains plausible. For an 1860 letter with "Zimpel" it picks the Saxon Zimpel, although Zimpel by Breslau is likelier. The rule takes the unqualified GND name and cannot weigh such homonyms.
- Not found: Hafning with "Steiermark" in the text, where GND knows only a Bavarian and a Lower Austrian Hafning (the region rule reports `text-state:no-candidate`).
- Wrong institution links, kept and marked doubted: Mahler Gesellschaft "Aldeburgh" links GeoNames 3435910 (Buenos Aires); ACDH "Palestina" links GeoNames 4246560 (Palestine, Illinois) beside 6254930 (State of Palestine); one "Zurich" links the canton. Links whose authority record cannot be read are doubted as well (reason `unreadable`): Belvedere files the GeoNames ids 12504005 and 13286539 under the GND prefix, and Freud Museum's GeoNames 3203301 (Brijuni) no longer exists. Institution coordinates that repeat a doubted record's point, as Aldeburgh's repeat Buenos Aires, are dropped.

## LLM for the rest

An LLM enters only after the cascade, and only for rest labels that have candidates to choose from. Ambiguous labels, compound labels and historical or foreign names, listed under [Open cases by reason](#open-cases-by-reason), join the hierarchy groups of [case-catalogue.md](case-catalogue.md#case-groups-per-prompt) in the case group of prompt P4 in [benchmark.md](benchmark.md#prompts), where the plan is to score the prompt against the region rule and the other alternatives listed there. A label without any candidate gives P4 nothing to choose and stays without coordinates. Every LLM choice is a proposal with origin `llm-agent`, and its coordinate still comes from the chosen authority record.
