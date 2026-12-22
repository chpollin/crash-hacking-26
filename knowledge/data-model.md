---
title: Data model
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-09
generated-with: Claude Code (Opus 5.5), research coordinator; revised with Claude Fable 5.2
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Specification template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/specification.md
related: [specification, pipeline, data, relations, reconciliation, benchmark, testing, plan]
---

# Data model

The contract between pipeline, knowledge layer and site. Each side codes against this document, so a change here is made by the orchestrator and announced to all three.

## Record

One JSON-LD node per Kulturpool record, written as one line in a shard of `data/graph/`.

```json
{
  "@id": "kp:record/<uuid>",
  "@type": "schema:CreativeWork",
  "schema:identifier": "<uuid>",
  "schema:name": "<title>",
  "schema:provider": "kp:collection/<provider-slug>",
  "schema:url": "<isShownAt>",
  "kp:edmType": "IMAGE",
  "kp:dcType": ["<source type label>", "<source concept identifier>"],
  "kp:preview": "<previewImage or null>",
  "kp:iiifService": "<IIIF Image API service URL or null>",
  "kp:iiifManifest": "<IIIF Presentation manifest URL or null>",
  "kp:iiifImageApi": "2 | 3 (only with kp:iiifService)",
  "kp:objectRights": "<edmRightsName>",
  "kp:objectRightsUri": "<rights URI of the image: isShownBy, else the object thumbnail, else the aggregation>",
  "kp:metadataRights": "http://creativecommons.org/publicdomain/zero/1.0/",
  "kp:contentHash": "<hash of the normalised text fields>",
  "kp:retrieved": "<ISO date of the export or API retrieval>",
  "kp:attribution": "<attribution line (title, creator, institution, licence) for every CC-licensed image, else null>",
  "kp:timeSpan": {"kp:begin": 1889, "kp:end": 1913, "kp:edtf": "1889/1913", "kp:original": "1889 - 1913", "kp:producer": "rule:date-range", "kp:qualifiers": ["rule:date-approximate"], "kp:concerns": "object", "kp:timeRole": "creation | publication | depicted | collecting | lifetime | acquisition | birth | death (the last three decided, not yet emitted)", "kp:origin": "rule", "kp:sourceField": "created"},
  "kp:timeSpans": ["<every span of the record, same shape as kp:timeSpan, each with its kp:timeRole>"],
  "kp:dateGap": "undated-by-institution | unreadable | depicted-only | no-date-given (only when kp:timeSpan is null)",
  "kp:placedBy": "kp:stmt/<uuid>/<hash> (the statement that positions the record in the cube)",
  "kp:placementLink": "<the placing statement’s reconciliation URI when available, otherwise the place’s coordinate-source link>",
  "kp:placementOrigin": "institution | authority | rule | llm-agent (weakest along statement, link and coordinate)",
  "kp:placementRuleKind": "text | link (only when kp:placementOrigin is rule: a rule found the place in free text, or a rule linked the institution's place label to an authority record)",
  "kp:statements": ["<Statement>", "..."]
}
```

Statement ids end in a 12-digit hex content hash of predicate, object, source field, producer and verbatim value, so that an id stays the same across rebuilds as long as the statement does. Every time span carries `kp:producer`; spans parsed from a date field by a rule have origin `rule`, like any value a rule derives. The role `lifetime` holds a creator's life span (source field `creator`) and is never the primary span. The roles `acquisition`, `birth` and `death` are decided, but the validator does not admit them yet (`TIME_ROLES` in `schema/producers.py`), so stage 5 leaves values of these roles out. `kp:timeSpan` is the single primary span for the time axis, chosen creation before publication before collecting and never a depicted time; `kp:timeSpans` lists all spans with their roles from the list above. `kp:iiifService` is kept only when a probe confirmed its `info.json` and a served derivative (`data/spacetime/iiif/services.json`), and `kp:iiifImageApi` names its Image API version. Where a delivered service is unusable but the manifest's own service works (rule `rule:iiif-manifest-service`), the record keeps only `kp:iiifManifest` and the viewer loads the image through the manifest. A record whose image the rights hide carries no IIIF field. `kp:preview` is filled only when the rights of the image allow showing it, by the table in [plan.md](plan.md#material). Metadata are CC0 for every record. `schema:url`, `schema:provider`, `kp:objectRightsUri` and `kp:metadataRights` are required on every record, and `kp:attribution` on every record with a CC-licensed image; stage 7 refuses a record without them.


Stage 7 joins the original `aggregatedCHO` by Kulturpool ID and carries the institutional object type values on the record. `kp:edmType` is the uppercased category `IMAGE`, `TEXT`, `SOUND`, `VIDEO` or `3D`. Missing, unsupported or conflicting categories yield `null`. `kp:dcType` is an ordered array of nonblank strings. Plain and language-tagged literals keep their wording, case, Unicode and whitespace. A concept contributes all its delivered `prefLabel` strings in source order, followed by its own identifier if present. A string appears once per record, at its first occurrence. The array retains the literal text of each language and carries no separate language tag. A record without a usable source type value has an empty array. See the [S2 source profile](data.md#search-document-fields) for counts and an example.

## Statement

```json
{
  "@id": "kp:stmt/<uuid>/<hash>",
  "@type": "kp:Statement",
  "kp:predicate": "kp:depictedPlace | kp:creationPlace | kp:publicationPlace | kp:currentPlace | kp:place | kp:person | kp:period | kp:theme",
  "kp:object": "kp:place/<id> | kp:person/<id> | kp:period/<id> | kp:theme/<id>",
  "kp:origin": "institution | authority | rule | llm-agent",
  "kp:status": "stated-by-source | proposal | doubted | confirmed",
  "kp:sourceField": "spatial | currentLocation | coverage | title | description | subject | creator",
  "kp:verbatim": "<exact string in the source field>",
  "kp:span": [112, 116],
  "kp:run": "kp:run/<id>",
  "kp:producer": "<entry of the producer register: institution, authority service, model run, rule id, or person>",
  "kp:concerns": "object | depicted_object | person | provenance",
  "kp:reconciliationLink": {"@id": "<authority URI>", "kp:origin": "institution | rule", "kp:status": "stated-by-source | proposal", "kp:producer": "<producer id>", "kp:coordinateBridge": "<optional rule id>"},
  "kp:humanVerified": false
}
```

- `kp:concerns` (decided 2026-11-30, emitted from backend's follow-up round on) says what the value is about: the object itself (the photograph, the print), an object it depicts or describes (the plate in the photograph), a person (birth, death, residence) or the object's provenance (gift, purchase, inventory). Only a statement with `object`, or a `kp:depictedPlace` with `depicted_object`, may become `kp:placedBy`; the others are kept and shown in the detail view. Time spans carry the same field, and the primary `kp:timeSpan` always concerns the object. A statement whose verbatim value comes from a field of the institution's record defaults to `object` unless its producer sets `kp:concerns` itself. LLM prompts always set it. The gazetteer rule keeps the default because its matches are filtered for person, provenance and imprint contexts; the benchmark measures how often that holds. The [workspace layer decision](plan.md#public-workspace-v1) governs display of these proposals.
- `kp:origin` says who made the statement. `institution` for values the record carries, including its EDM entity URIs. `authority` for values taken from GND, GeoNames or Wikidata when the record's own value is resolved against them. `rule` for values a deterministic rule found in free text, such as a gazetteer match in title or description; the authority may supply its coordinates, but the claim that the record concerns this place is the rule's. `llm-agent` for anything a model extracted or linked. A link from a place label to an authority record (`schema:sameAs`) made by a matching rule carries origin `rule`, the rule as producer and status `proposal`; a rule never confirms its own match. It becomes `confirmed` only through a person or a rule the human operator has validated and adopted for this kind of decision. The origin of a placement, as the cube and the Trust check count it, is the weakest origin along the chain from the record's statement over the place link to the coordinate.
- `kp:status` starts as `stated-by-source` for statements with origin `institution` and as `proposal` for those with origin `authority`, `rule` or `llm-agent`; `doubted` marks an institution link whose authority record names another place or cannot be read. A build without network access and without the cached record therefore doubts every such link. Only a person, or a rule the human operator has adopted (`ADOPTED_RULES` in `schema/producers.py`, so far empty), sets `confirmed`; LLM judgements never do (Judged sample).
- An optional `kp:reconciliationLink` preserves the authority URI and link provenance for the record’s own placing statement. The same URI must occur among the place entity’s `schema:sameAs` entries. Records that name the same place can reach it through different links and producers. `kp:coordinateBridge` records the rule when a GeoNames administrative unit is merged with its same-name settlement. Its origin enters the weakest-link calculation for `kp:placementOrigin`. The coordinate itself retains its authority source.
- `kp:humanVerified` is true only after a person's decision, recorded as a separate decision node.
- `kp:span` and `kp:run` are required when the origin is `llm-agent`.

## Entities

```json
{
  "@id": "kp:place/<id>",
  "@type": "schema:Place",
  "schema:name": "Graz",
  "kp:granularity": "country | region | settlement | district | street | building | address",
  "kp:within": [{"@id": "kp:place/<id of the enclosing place>", "kp:origin": "institution | authority", "prov:wasDerivedFrom": "<authority URI>"}],
  "schema:sameAs": [{"@id": "<authority URI>", "kp:origin": "institution | authority | rule | llm-agent", "kp:status": "...", "kp:producer": "<institution, authority service or rule id>"}],
  "schema:geo": {"schema:latitude": 0.0, "schema:longitude": 0.0, "kp:origin": "authority", "prov:wasDerivedFrom": "<authority URI>"},
  "kp:institutionGeo": {"schema:latitude": 0.0, "schema:longitude": 0.0, "kp:origin": "institution", "kp:producer": "<institution>"},
  "kp:humanVerified": false
}
```

`kp:institutionGeo` holds coordinates an institution delivers without an authority link; they are kept, marked as such, and never become `schema:geo`. `kp:within` links a place to the places that enclose it (street within district, district within settlement, settlement within region and country), taken from the authority file or stated by the institution. It lets the cube aggregate a record at every coarser level when zooming out, and show a coarse record honestly at its own level when zooming in.

The entity schema allows separate types for persons, periods, themes and collections. The S2 network supplement derives themes and periods for the vault. Their inclusion in the primary graph remains an [open decision](plan.md#open). Coordinates come from an authority record.

## Relation

A relation between two records, or between a record and a group of records that share a key.

```json
{
  "@id": "kp:rel/<type>/<hash>",
  "@type": "kp:Relation",
  "kp:relationType": "kp:samePlace | kp:sameCreator | kp:sameSubject | kp:partOf | kp:references | kp:correspondence | kp:sameCollectingEvent | kp:sameDigitalObject",
  "kp:source": "kp:record/<uuid> | kp:person/<id>",
  "kp:target": "kp:record/<uuid> | kp:group/<id> | kp:person/<id>",
  "kp:basis": "kp:place/<id> | kp:person/<id> | kp:theme/<id> | <field value> | [kp:record/<uuid>, …] (letters, on kp:correspondence)",
  "kp:placeRole": "<place predicate, on kp:samePlace only>",
  "kp:sourceField": "<field, on relations built from a field value such as isPartOf or isShownBy>",
  "kp:origin": "institution | authority | rule | llm-agent",
  "kp:rule": "<rule id from the network rule register>",
  "kp:evidence": ["kp:stmt/<uuid>/<hash>", "..."],
  "kp:sourceValues": [{"kp:record": "kp:record/<uuid>", "kp:sourceField": "creator | subject | isPartOf | …", "kp:verbatim": "<value>"}],
  "kp:status": "stated-by-source | proposal | doubted (no relation is confirmed until a person decides one)",
  "kp:humanVerified": false
}
```

`kp:evidence` names statements of the graph. As long as the graph carries statements only for places, a relation built on another field (persons, themes, periods, `isPartOf`) cites the raw values it rests on in `kp:sourceValues` instead; this interim field falls away once persons, themes and periods are statements of the graph.

A relation inherits the weakest origin of the statements it rests on and of the rule that matched the key: two records linked through an LLM-proposed place give a relation with origin `llm-agent`, and a relation that a rule derives from a shared key carries origin `rule` and status `proposal`. Only `kp:references`, a link the institution itself states, keeps origin `institution`. Relation rules are registered as `rule:<id>` in the producer register of `schema/producers.py`, which validates `kp:rule`. The relation set is decided ([relations.md](relations.md#relation-set), plan.md › Relations and persons). `kp:correspondence` links a writer to an addressee (`kp:person` to `kp:person`) and carries `kp:letters`, the number of letters; the letter records stand in `kp:basis`, since `kp:evidence` names statements only.

A key shared by more records than a pair list can carry becomes a group node, and the records point to it with `kp:target`:

```json
{"@id": "kp:group/<id>", "@type": "kp:RecordGroup", "kp:relationType": "<type>", "kp:basis": "<shared key>", "kp:size": 42, "kp:rule": "<rule id>"}
```

## Judged sample

There is no human gold standard (plan.md › LLM judges). The benchmark draws a sample per case group into `tests/fixtures/benchmark/sample.jsonl`; each item is judged on the cluster with the record text as evidence, never by the model that produced it. With two text models (`deepseek-v4.1-flash`, `glm-5.3-flash`), a rule value gets two judges (both models) and an LLM value one judge (the other model); judge agreement exists only for rule values, and every report states this limit. A verdict is `supported`, `unsupported` or `contradicted` with the quoted evidence span, recorded as a `prov:Activity` with the judge model as `prov:SoftwareAgent` and the judge prompt as `prov:Plan`. Verdicts are estimates labelled as LLM judgements and never set `confirmed`; scores per case group (verbatim hit rate, precision against the judges, agreement between the judges, tokens per record) stand in [benchmark.md](benchmark.md). The file shape is backend's, documented there.

## Run

```json
{"@id": "kp:run/<id>", "@type": "prov:Activity", "kp:model": "<model id>", "kp:promptSha256": "<hash>",
 "kp:temperature": 0, "kp:seed": 0, "prov:startedAtTime": "<ISO or null>", "kp:cache": "data/spacetime/cache/<lookup or model>",
 "kp:configSha256": "<hash of the stage configuration>", "kp:dryRun": true, "kp:plannedRequests": 0}
```

Run ids are deterministic (derived from the configuration), and `prov:startedAtTime` is null for them, so that a rerun gives a byte-identical graph. Collections are nodes `kp:collection/<slug>` with the provider name. Stage summaries (`summary.json`) are build output and not part of the contract.

## Provenance in PROV-O and Web Annotation

Decided on 2026-11-30 after the pattern of Klawiter-Rescue (`pipeline/print_volumes/schema/print-context.jsonld` there). The fields above stay the working names; the graph expresses them in standard vocabulary so that any RDF tool can read and check the provenance. Migration happens in backend's refactoring; until then the `kp:` fields are valid.

| Concept | Standard form | Replaces or explains |
|---|---|---|
| Where a value stands in the record | An `oa:SpecificResource` links to the frozen field value with `oa:hasSource`. Its `oa:TextPositionSelector` stores `oa:start` and `oa:end`, and its `oa:TextQuoteSelector` stores `oa:exact`. | `kp:span`, `kp:verbatim` |
| A rule or a prompt version | node of type `prov:Plan` with `kp:algorithmVersion` and `kp:sourceSha256` (rule) or `kp:promptSha256` (prompt) | the rule or prompt id in `kp:producer` |
| A run of a rule set or an LLM | `prov:Activity` with `prov:qualifiedAssociation` (`prov:agent` as `prov:SoftwareAgent`, `prov:hadPlan`) and `prov:used` for every input file with its SHA-256 | `kp:run` |
| A value | `prov:wasGeneratedBy` the activity; type `kp:VerbatimValue` when it quotes the record, `kp:DerivedValue` when a rule or an authority derived it (EDTF date, coordinate, normalised name) with `prov:wasDerivedFrom` its basis | `kp:origin` stays as the summary the cube counts |
| A person's decision | `prov:Activity` with the person as `prov:Agent` (`prov:Person`), `prov:endedAtTime`, the decision (confirm, correct, reject, missing value) and the value it is about; a correction is a new value with `prov:wasRevisionOf` the proposal, which stays in the graph | `kp:humanVerified` becomes true only through such a node; LLM judgements are separate activities with a `prov:SoftwareAgent` and never set it |

Checks planned for stage 7, per shard. So far `pipeline.validate_provenance` runs the shapes on candidate examples only. Every term is defined in `schema/context.jsonld`; a JSON-LD to RDF round trip keeps every node; SHACL shapes in `schema/shapes.ttl` (every value has a generating activity, every activity a plan and an agent, every LLM value status `proposal` unless a person's decision confirms it, every coordinate a `prov:wasDerivedFrom` an authority); a SPARQL constraint that every `oa:exact` equals the text of its source field at `oa:start`–`oa:end`. Deliberately broken copies must fail. RDF libraries (`rdflib`, `pyshacl`) are admitted for validation only, not for the build.

### Evidence claims for Gazetteer and archived DeepSeek proposals

The candidate projection emits `kp:EvidenceClaim` as an additional type on a `kp:Statement` and `prov:Entity`. Its `kp:subject`, `kp:predicate` and `kp:object` express the proposed content. The subject and predicate are IRIs. The object can be a candidate place IRI or literal text when the extracted name has no authority resolution in the case. The statement has status `proposal`. Domain relations such as `schema:sameAs` are asserted only in an explicitly admitted projection.

`prov:wasDerivedFrom` identifies the selected source passage. The field value records the original text, its locator and the identified source snapshot. Position offsets start at zero, count Unicode code points and exclude the end. Legacy offsets over newline-joined fields are translated to the delivered item. `prov:wasGeneratedBy` identifies a `prov:Activity`, and `prov:used` identifies the frozen input. The candidate records historical script paths and the available fingerprints. For the archived LLM run, the existing fingerprint covers the rendered system prompt and response schema. Script revisions and other execution details require recorded evidence.

The candidate profile has an executable SHACL gate in `pipeline.validate_provenance`. It validates the sample claims and rejects a missing source node, a missing activity node and an incorrect quote. It targets the candidate type `kp:EvidenceClaim`. The stage 7 gate for all claim types, per-shard RDF round trips and the full migration of runs and decisions remain follow-up work. [Candidate exporter](../analysis/provenance_preview.py) and [migration plan](../analysis/provenance-migration-plan.md).

## Storage

Stage 7 writes uncompressed `records-NNNN.jsonld` shards of up to 10,000 records. The storage design selected on 2026-11-30 for STORE-01 calls for one shard per holding institution and further shards of up to 50,000 records for a large institution. The planned gzip-compressed JSON Lines paths are `data/graph/<sample>/records/<collection-slug>-<n>.jsonl.gz`. Entities, relations and runs stay in their own files. A `manifest.json` lists every shard with record count and SHA-256, and an `index.jsonl.gz` maps every record id to its shard. Build, validation and relations run shard by shard, never over all records in memory. A shard is rebuilt only when its input (the institution's export file) or the pipeline configuration changed.

## Site export

The S2 demo reads the export of `site/build_site_data.py`, the workspace that of `site/build_workspace.py`. Both are derived from this graph. Explore record details and frozen model evidence are companion exports. See the [site export contract](../site/DESIGN.md) and [build order](pipeline.md#rebuild-the-expanded-s2-site). It keeps the placing statement, its origin and producer, and the authority link used for that placement. Where a record-local reconciliation link exists, the export carries its provenance and optional coordinate bridge for that record. The drawer shows the link provenance and the authority that supplied the coordinates.
