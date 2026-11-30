# Pipeline fixtures

## graph-sample.jsonl

Fifty real Graz Museum records (sample S0) as built by the Place-and-Time pipeline, in the shape of `knowledge/data-model.md`. One JSON-LD node per line, in this order:

1. record nodes (`schema:CreativeWork`) with their time span and place statements;
2. the place entities those statements reference (`schema:Place`), with granularity, sameAs links and, where an authority gives them, coordinates;
3. the collection node (`schema:Collection`) named by `schema:provider`;
4. run nodes (`prov:Activity`) of the deterministic reconcile and gazetteer runs and of the dry LLM plan; no LLM was called.

Every statement carries `@type: kp:Statement`, a content-stable id `kp:stmt/<uuid>/<hash>` `kp:producer` (the role rule that made it) and `kp:concerns` (what the value is about; `object` for every value of an institution field). Records carry from the contract `schema:url`, `schema:provider`, `kp:objectRights` with `kp:objectRightsUri` (the image's rights), `kp:metadataRights` (CC0), `kp:retrieved` (the export's Last-Modified date), `kp:attribution`, `kp:timeSpan` and `kp:timeSpans`, `kp:placedBy`, `kp:placementOrigin`, `kp:placementLink` and, on a rule placement, `kp:placementRuleKind`; and the pending proposals `kp:dateGap`, `kp:iiifService` and `kp:iiifManifest`. Time spans carry `kp:producer` (origin rule: the pipeline parses the date strings itself) and `kp:concerns` (`object`, `depicted_object` for a depicted time, `person` for a creator's life span), and add `kp:edtf`, `kp:original`, `kp:qualifiers` and `kp:timeRole`. Records are chosen deterministically (sorted by inventory number, picked to cover every distinct place, including places without coordinates).

Produced with:

```
python -m pipeline.run --source S0 --stage normalise,places,time,reconcile,extract --dry-run
python -m pipeline.run --source S0 --stage build,report --without-relations
python -m pipeline.run --source S0 --stage fixture
```

Coordinates come only from authority records: the GND record's geometry via lobid, the GeoNames record, or Wikidata P625. No model produced a coordinate. No computation on the DHinfra cluster was used for this file, so the DHinfra.at acknowledgement does not apply yet.

## samples/

Real lines of the nightly export in sample form (`{kp_id, src_id, content, institution_id, pipeline_id, _export_file}`): `S1-mini.jsonl` holds eleven lines from ten providers (Graz Museum, Wienbibliothek twice, Wien Museum, Akademie, MAK, Mahler, Volkskundemuseum, Freud Museum, OÖ Landes-Kultur, Jüdisches Museum), chosen for their value shapes; `S0-fixture.jsonl` the export lines of four records of `graph-sample.jsonl`, so its verbatims can be checked against the source.

## authority/

Frozen lobid GND, GeoNames and Wikidata responses that the offline tests use, in the pipeline's cache layout (`lobid/<gnd-id>.json`, `lobid-search/<sha1 of url>.json`, `lobid-label/<sha1 of url>.json`, `geonames/<id>.json`, `wikidata/<Q>.json`, `wikidata-p1566/<geonames-id>.json`), each wrapped with url, status and retrieval time.

## Attribution

Records from Kulturpool (kulturpool.at) and the holding institutions named in each record. Kulturpool metadata are CC0. GND data via lobid.org and Wikidata data are CC0; GeoNames data are CC BY 4.0 (geonames.org).

## iiif/

Real answers frozen by `pipeline/iiif_probe.py` on 2026-11-30, unchanged, in its cache wrapper (`url`, `retrieved`, `status`, `finalUrl`, selected `headers`, `bytes`, JSON `body`; images keep no body): Wienbibliothek (Image API 2 info.json, derivative, Presentation 2 manifest), loris.acdh (Image API 3 info.json), and ÖNB (record service answering 406 and 404, Presentation 3 manifest, and the manifest's own Image API 3 service with its derivative). `tests/pipeline/test_iiif_probe.py` copies them into a cache keyed by URL hash and runs the probe offline.
