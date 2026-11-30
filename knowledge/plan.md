# Plan

## Principle

Understand the data before fixing place roles, time semantics and relation types. Every processing step is first developed on a small sample and extended stepwise, in the stage order of [pipeline.md](pipeline.md). S1 is contained in S2 and S2 in S3, so results stay comparable across steps; S0, the whole Graz Museum, stands apart as the dense reference slice (S1 holds only 30 of its records).

## Material

The material is every Kulturpool record whose digital object carries an admitted licence, read from the `edmRights` of the record's aggregation. Admitted since 2026-11-30 are OPEN (Public Domain Mark, CC0) and the Creative Commons licences without a no-derivatives clause (CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA). Metadata are CC0 for every record. The sample stages below are still built from OPEN alone; `scripts/sample.py --licensed` builds the same stages over the widened selection into `data/samples_licensed/` (counts in its `stats.json`). Whether the pipeline moves to the widened selection is open.

## Sample stages

| Stage | Content | Records | Purpose |
|---|---|---|---|
| S0 | Graz Museum, all OPEN records | 315 | end-to-end test on a dense, well-described collection |
| S1 | up to 30 OPEN records per provider | 924 | inventory of place, time and relation patterns |
| S2 | up to 300 OPEN records per provider | 7,892 | fill rates, error rates, tuning, LLM tokens per record |
| S3 | all OPEN records | 770,175 | full run |

Selection is deterministic: within each provider, records are ordered by the SHA-256 of their Kulturpool id, and a stage takes the first n. `scripts/sample.py` builds the stages from the nightly export into `data/samples/`.

## Decisions

The register of decisions of the human operator. Each entry is dated; the journal records how they came about.

| Date | Subject | Decision |
|---|---|---|
| 2026-11-30 | Material | Only records with an openly licensed digital object (OPEN: Public Domain, CC0). Superseded by the widening below. |
| 2026-11-30 | Source | The Kulturpool nightly export is the source; the search API serves checks. |
| 2026-11-30 | Map | Central Europe, extendable to Europe; places outside are compressed towards the edge. |
| 2026-11-30 | Records without place | Part of the result, with their own view next to the map and their time distribution. |
| 2026-11-30 | Placement | The finest place with authority coordinates positions a record, also when an LLM proposed it. Every statement records how it was made (origin, producer, run, verbatim span, status), and the cube marks LLM-made placements visibly. |
| 2026-11-30 | Time axis | A record stands at the begin year of its span; the span is drawn as a vertical line. |
| 2026-11-30 | Specimens | OÖ Landes-Kultur specimens stay in the graph and are filtered out of the cube by default. |
| 2026-11-30 | Publication places | Places a provider uses as publication places (Wienbibliothek) get the role `kp:publicationPlace` and their own switchable layer. |
| 2026-11-30 | Design | Variant B (map with time band) with C's composition bar and dashed proposal ring. |
| 2026-11-30 | Cluster | Set up after place cleaning, reconciliation and the gazetteer step run on S1 and S2; until then the LLM step runs dry. |
| 2026-11-30 | Repository | Public at `chpollin/crash-hacking-26`; pushing stays with the human operator. |
| 2026-11-30 | Material, widened | Records under CC BY-NC may be used as well. Read by the orchestrator as admitting the Creative Commons licences without a no-derivatives clause (CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA) next to OPEN; `scripts/sample.py --licensed` builds this selection into `data/samples_licensed/`. Still outside: ND licences, rightsstatements NoC-NC and InC (open question below). |
| 2026-11-30 | Placement origin | The coordinate counts in the weakest-origin chain (statement, link, coordinate). Since every coordinate comes from an authority record, no placement has origin `institution`; the strongest placement origin is `authority`. Whether the institution delivered the place statement or the authority link stays visible as statement and link origin. |
| 2026-11-30 | API load | The Kulturpool API is used sparingly: the export and local data first, API calls only for checks, sequential with pauses, never in parallel bursts. |

## Open

- Relation types in the graph (basis: [relations.md](relations.md), Recommendation).
- Full set of place roles, including event places for concerts and exhibitions.
- Rendering technology (WebGL points, see [architecture.md](architecture.md), Scale).
- Time semantics: field order, time roles in date strings, finer dates from descriptions, display of uncertain spans (basis: [data.md](data.md), Time). Three questions from DATA-03: draw only creation time or also design, photograph, edition, sketchbook, depicted and publication times (role list in data.md, Roles inside date strings); for reproductions such as Wien Museum prints, which date places the object (`created` print date against `date` depicted state); whether gazetteer places from titles (about 6 % of unplaced records; the analysis gazetteer of data reached 69 % precision without OÖ, the pipeline rule `rule:gazetteer-text` 81 % before tightening, see [pipeline.md](pipeline.md)) appear in the cube as rule proposals or only after LLM or human review.
- A further cube next to the geographic one, following the parallel space-time cubes of Windhager et al.: a categorial cube (collection, object type or theme as treemap base) that also shows the records without place, and a relational cube for the correspondence network.
- Place role table per provider, as `spacetime` applies it (basis: [data.md](data.md), Place roles per provider).
- The open questions of the site design (`site/DESIGN.md`) and of the relations ([relations.md](relations.md), Open questions).
- Persons, themes and object types as entities in the graph.
- Whether the widened material also takes CC BY-ND, CC BY-NC-ND and rightsstatements NoC-NC (No Copyright, non-commercial use only), and whether the S-stages of the pipeline move to the widened selection or stay OPEN.
- Image rule by the rights of the digital object (`isShownBy`), and institution-delivered coordinates.
- External sources: PeriodO, street geocoders, ZOBODAT; a GeoNames account.
- Whether a matching rule (such as `rule:gnd-exact-unique-label`) is validated and adopted so that its links count as confirmed; until then they are proposals.
- Which sample the Trust demo on 1 December runs on (S1, S2 or S3), with the LLM step still dry.
- Who judges the scholarly sample for Trust check 3, and when.
