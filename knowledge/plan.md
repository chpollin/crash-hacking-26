# Plan

## Principle

Understand the data before fixing place roles, time semantics and relation types. Every processing step is first developed on a small sample and extended stepwise. Each larger sample contains the smaller one, so results stay comparable across steps.

## Sample stages

| Stage | Content | Purpose |
|---|---|---|
| S0 | Graz Museum, all OPEN records (complete EDM, place, date, GND links) | end-to-end test of every step on a dense, well-described collection |
| S1 | up to 30 OPEN records per provider, about 1,000 records | inventory of place, time and relation patterns across all providers |
| S2 | up to 300 OPEN records per provider, about 10,000 records | measure fill rates and error rates, tune normalisation and reconciliation, measure LLM tokens per record |
| S3 | all OPEN records | full run |

Selection is deterministic: within each provider, records are ordered by the SHA-256 of their Kulturpool id, and a stage takes the first n. S0 is added in full. `scripts/sample.py` builds the stages from the export into `data/samples/<stage>.jsonl`.

## Processing order

1. Acquire the nightly export into `data/raw/` with its headers and a local SHA-256; filter to OPEN records.
2. Build the samples.
3. Profile S1 and S2 (`data`): which places, which granularities, which time formats, which candidate relations, how many records lack a place.
4. Decide place roles, time semantics and the relation types to build, from that profile (orchestrator with the human operator).
5. Normalise time and institution places deterministically, reconcile places to authorities (`spacetime`).
6. Enrich with the cluster LLM where structured places are missing (`spacetime`, once cluster access is set up).
7. Build relations and the knowledge layer (`network`).
8. Build the cube export and views (`cube`).

## Decisions so far

- The map covers Central Europe, extendable to Europe; outliers are compressed.
- Records without a place are part of the result and get their own view next to the map, with their time distribution.
- Place role, time semantics and relation types are decided after the profile of S1 and S2.
- Cluster access follows later; until then every step runs deterministically or in dry mode. It is set up once place cleaning, reconciliation and the gazetteer step run on S1 and S2.
- Placement (2026-11-30): the finest place with authority coordinates positions a record, also when an LLM proposed it. Every statement records how it was made, with origin, producer, run, verbatim span and status in the JSON-LD, as in Klawiter-Rescue, and the cube marks LLM-made placements visibly.
- Time axis (2026-11-30): a record stands at the begin year of its span, the span is drawn as a vertical line.
- Natural history specimens of OÖ Landes-Kultur stay in the graph and the holding, and are filtered out of the cube by default.
- Places that a provider uses as publication places (Wienbibliothek) get the role `kp:publicationPlace` and their own switchable layer in the cube.
- Deferred to a later discussion: the relation types in the graph and the full set of place roles.
