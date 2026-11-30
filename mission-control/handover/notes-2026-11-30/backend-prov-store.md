# PROV-01 and STORE-01 (decided, plan.md, d5a4c3f; contract in data-model.md › "Provenance in PROV-O and Web Annotation" and › "Storage")

Order in content: fix round 2 commit → relations on new ids → case catalogue (running now as a subagent) → STORE-01 → PROV-01 inside REFACTOR-01 → LLM-01/BENCH-01.

STORE-01: shards per institution, large ones split at 50,000 records. JSON Lines gzip under data/graph/<S>/records/, with manifest.json (counts, SHA-256) and index.jsonl.gz mapping id → shard. Build, stage 7 and relations work shard by shard and never hold all records in memory; a rebuild redoes only the changed shards. Check: S2 sharded equals S2 unsharded record for record; report peak memory on the largest shard. Tell frontend: the exporter reads the new layout.

PROV-01:
- every quotation gets a Web Annotation selector (oa:exact);
- rules and prompts become prov:Plan nodes with version and hash;
- runs become prov:Activity nodes with qualifiedAssociation and the inputs they used;
- values are typed VerbatimValue or DerivedValue, with wasDerivedFrom;
- human decisions become prov:Activity nodes with a prov:Person, and gold-standard lines become these.

Pattern to follow: C:\Users\chris\Documents\GitHub\klawiter-rescue: pipeline/print_volumes/schema/print-context.jsonld, print-shapes.ttl, p12_jsonld.py, p10_validate.py.

Stage 7, per shard:
- every context term is defined;
- the graph survives a JSON-LD → RDF round trip;
- SHACL shapes in schema/shapes.ttl pass;
- a SPARQL check confirms every oa:exact equals its source text;
- deliberately broken copies fail.

rdflib and pyshacl are admitted for validation only. The context extensions in schema/context.jsonld are the orchestrator's file: send the list or a patch.
