# Pipeline fixtures

## graph-sample.jsonl

Fifty real Graz Museum records (sample S0) as built by the Place-and-Time pipeline, in the shape of `knowledge/data-model.md`. One JSON-LD node per line, in this order:

1. record nodes (`schema:CreativeWork`) with their time span and place statements;
2. the place entities those statements reference (`schema:Place`), with granularity, sameAs links and, where an authority gives them, coordinates;
3. the collection node (`schema:Collection`) named by `schema:provider`;
4. run nodes (`prov:Activity`) of the deterministic reconcile and gazetteer runs and of the dry LLM plan; no LLM was called.

Every statement carries `@type: kp:Statement` and `kp:producer` (the role rule that made it). Records carry `kp:retrieved` (the export's Last-Modified date) and `kp:attribution` from the contract, and the pending proposals `kp:subjectTimeSpan`, `kp:placedBy`, `kp:iiifService` and `kp:iiifManifest`; time spans add `kp:edtf`, `kp:original`, `kp:producer`, `kp:qualifiers` and `kp:timeRole`. Records are chosen deterministically (sorted by inventory number, picked to cover every distinct place, including places without coordinates).

Produced with:

```
python -m pipeline.run --source S0 --stage all --dry-run
python -m pipeline.run --source S0 --stage fixture
```

Coordinates come only from authority records: the GND record's geometry via lobid, the GeoNames record, or Wikidata P625. No model produced a coordinate. No computation on the DHinfra cluster was used for this file, so the DHinfra.at acknowledgement does not apply yet.

## samples/

Real lines of the nightly export in sample form (`{kp_id, src_id, content, institution_id, pipeline_id, _export_file}`): `S1-mini.jsonl` holds eleven lines from ten providers (Graz Museum, Wienbibliothek twice, Wien Museum, Akademie, MAK, Mahler, Volkskundemuseum, Freud Museum, OÖ Landes-Kultur, Jüdisches Museum), chosen for their value shapes; `S0-fixture.jsonl` the export lines of four records of `graph-sample.jsonl`, so its verbatims can be checked against the source.

## authority/

Frozen lobid GND, GeoNames and Wikidata responses that the offline tests use, in the pipeline's cache layout (`lobid/<gnd-id>.json`, `lobid-search/<sha1 of url>.json`, `geonames/<id>.json`, `wikidata/<Q>.json`, `wikidata-p1566/<geonames-id>.json`), each wrapped with url, status and retrieval time.

## Attribution

Records from Kulturpool (kulturpool.at) and the holding institutions named in each record. Kulturpool metadata are CC0. GND data via lobid.org and Wikidata data are CC0; GeoNames data are CC BY 4.0 (geonames.org).
