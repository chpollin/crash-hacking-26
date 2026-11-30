# Pipeline fixtures

## graph-sample.jsonl

Fifty real Graz Museum records as built by the Place-and-Time pipeline, in the shape of `knowledge/data-model.md`. One JSON-LD node per line, in this order:

1. record nodes (`schema:CreativeWork`) with their time span and place statements;
2. the place entities those statements reference (`schema:Place`), with granularity, sameAs links and, where an authority gives them, coordinates;
3. the collection node (`schema:Collection`) named by `schema:provider`;
4. run nodes (`prov:Activity`), none yet, because no LLM run has taken place.

Records carry one field beyond the contract, `kp:retrieved`, the retrieval date the project rules require; it is a pending data-model proposal. All statements so far have origin `institution`: the `spatial` field and the EDM subject concepts whose GND record is typed as a place. Records are chosen deterministically (sorted by inventory number, picked to cover every distinct place, including places without coordinates).

Produced with:

```
python -m pipeline.run --source graz-museum --stage all --dry-run
python -m pipeline.run --source graz-museum --stage fixture
```

Coordinates come only from authority records: the GND record's geometry via lobid, or the Wikidata P625 of the Wikidata item the GND record links to. No model produced a coordinate. No computation on the DHinfra cluster was used for this file, so the DHinfra.at acknowledgement does not apply yet.

## records/ and authority/

`records/` holds four raw Graz Museum harvest files (search document plus EDM object record). `authority/` holds the frozen lobid GND and Wikidata responses that the offline tests use, in the pipeline's cache layout (`lobid/<gnd-id>.json`, `lobid-search/<sha1 of url>.json`, `wikidata/<Q>.json`), each wrapped with url, status and retrieval time.

## Attribution

Records from Kulturpool (kulturpool.at), holding institution Graz Museum. Kulturpool metadata are CC0; the preview images of these records are CC0 as well. GND data via lobid.org and Wikidata data are CC0.
