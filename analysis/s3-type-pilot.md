# DeepSeek pilot for object types in the S3 workspace

## Research question and comparison

Can a DeepSeek Large Language Model propose an existing workspace type for an otherwise undetermined object from a passage that describes the catalogued object itself? The population is the OPEN subset of the frozen Kulturpool archive. Use the build, mapping version and archive digest in the accompanying audit. Credit Kulturpool and each holding institution in the review material.

First score the frozen workspace mapping. Then score the proposed exact rules against the same human annotations. Apply DeepSeek only to cases still unresolved by the proposed rules. Compare the three policies on the same held-out IDs, including rule errors in the combined policy. A separate diagnostic arm can mask raw hasType on the same prompts to measure the value of restoring that field. Count the paired prompts against the cap below.

## Sampling and annotation

Use at most 120 distinct objects and 150 single-object model calls. Allocate 24 development objects, 72 held-out residuals and 24 challenge controls. In both development and held-out sets stratify by (1) a proposed rule matches, (2) a remaining record has usable hasType, (3) remaining dc:type is specific, (4) remaining dc:type is generic, (5) remaining dc:type is missing. Apply those strata in order. Apportion as evenly as availability permits, rotating across institutions within each stratum. Sort eligible IDs within institution by SHA-256 of UTF-8 `s3-type-pilot-v1|<uuid>`. Reserve whole provider/series or near-duplicate title families for one split, freeze the selected UUIDs and record exclusions and shortfalls. Publish sampling denominators for each stratum and institution. The deliberately balanced sample supports diagnosis. A population estimate requires inclusion probabilities or a separate probability sample.

Reserve the 24 controls in equal groups for known single types, known multiple types, and ambiguous or out-of-vocabulary objects. Include album pages, archive units, bilingual duplicates and descriptions of depicted works. Exclude these controls from residual coverage estimates. Use up to 30 additional calls for the paired masking comparison on held-out records with hasType. Freeze the prompt after development. No retries outside the call budget.

Two cataloguers independently annotate every held-out record and control before seeing predictions. For each object each records a set of type IDs or an empty set, exact field, value index and verbatim passage for each type, and an abstention reason. Distinguish insufficient evidence, depicted or contained item, conflicting evidence and a type outside the vocabulary. Compare exact agreement and per-label disagreement before adjudication. Retain both annotations and the adjudicator's reason. Cases the reviewers leave open contribute to the ambiguity count and receive no assumed gold label.

## Evidence presented to the model

Present the source's dcType, edmType and hasType (including concept IDs, language tags and preferred labels), title, medium and description. Give the holding institution for interpreting vocabulary. Present the frozen permitted type IDs with definitions and the unit of description, the object represented by the ProvidedCHO. Instruct the model to emit all and only supported types or an empty set with a reason. Each type needs a source field, array path and an exact quotation. An engraver's name, IMAGE, an institution name or a depicted map alone supplies insufficient evidence. Two translations of one term support one type. A photo postcard can support both types if evidence describes both aspects of the object.

The validator checks the UUID, allowed IDs, distinctness, evidence paths and verbatim spans against the exact payload. It rejects a response that mixes abstention with labels. Reject malformed or unsupported output, retain the original answer and count it as a failure. A passing span check establishes textual presence. Human reviewers judge whether the words describe this object.

## Outcomes and decision

For each policy report the number attempted, responses rejected, objects assigned, fully correct assigned sets, unsupported assigned labels, warranted abstentions and missed types. Report exact-set accuracy, coverage (assigned / eligible), selective precision (fully correct / assigned), micro label precision and recall, multi-type exact agreement and abstention recall on adjudicated empty sets. Give denominators including unresolved human cases, and list errors by institution and reason. With small cells report counts, and give Wilson intervals for the main independent-object proportions, noting family clustering. Report paired gains and losses against the exact-rule policy on the same records.

Advance a candidate only to a larger human review if held-out results include at least 20 additional assigned records, at least 90% fully correct among those assignments, no invented source spans and no systematic confusion between a work and its depiction or container. These thresholds are proposed operating choices. Sparse evidence, uncertain agreement or an unmet threshold calls for a revised vocabulary, prompt or larger reviewed sample. Every accepted machine output remains a proposal.

## Provenance and replay

The [source evidence pilot](enrichment_review_pilot.py) prepares 12 targeted review cases, six for type and six for place role. Run `python -m analysis.enrichment_review_pilot` to recreate the local file `data/analysis/enrichment-review-pilot.json` from the frozen OPEN records. Six cases carry a candidate assertion and six record abstention. Each includes the raw field path, verbatim quote, offsets, source record fingerprint and a question for the reviewer. All human decisions are open. This set tests the review workflow and supports preparation of the stratified evaluation. The counts from these cases give no corpus-wide precision or recall estimate.

Archive the manifest of UUIDs, strata, split, source digests and raw JSON paths, baseline and candidate mapping versions, prompt text and hash, endpoint model identifier and revision if supplied, run ID, decoding settings including temperature and seed support, raw replies, parse errors and validation outcomes. Cache by payload, model and prompt hash. Keep each label's producer, origin, run, field, verbatim quote, evidence path and proposal status. Record reviewer and adjudication events separately. A human decision is required to confirm a proposal. Replay and score offline from the frozen files.
