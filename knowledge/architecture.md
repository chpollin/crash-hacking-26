# Architecture

## Flow

```
acquire ──► normalise ──► extract (LLM) ──► reconcile ──► build JSON-LD ──► build layer ──► build site
Kulturpool   one record     places, persons,   places to       statement      vault entity     cube data:
export or    per line,      periods, themes    GeoNames/GND/   graph as       notes from       bins and
search API   institution    from text, as      Wikidata,       JSONL shards   the graph        per-bin records
             statements     proposals          coordinates                                     for the web app
             from EDM URIs                     from authority
```

Every stage reads the previous stage's files and writes its own, so each can be rerun alone and checked on its own output.

## Stages

| Stage | Input | Output | Operator |
|---|---|---|---|
| acquire | Kulturpool nightly export (`https://s3.kpool.at/nightly/records_export_full.tar.gz`, JSON Lines per institution, full EDM) or the search API (`scripts/harvest_open.py`) | `data/raw/` with retrieval date and local checksum | spacetime |
| normalise | raw records | `data/records/*.jsonl`: one canonical record per line with `id`, `contentHash`, text fields, rights, time span, and the institution's own entity URIs (GND, GeoNames, AAT, Iconclass) as statements with origin `institution` | spacetime |
| extract | records whose place, person or period is missing or only in text | `data/extract/*.jsonl` plus a frozen cache keyed by record id, `contentHash` and prompt hash | spacetime |
| reconcile | place and person strings | `data/entities/*.jsonl`: entities with authority id and coordinates; coordinates come only from the authority | spacetime |
| build JSON-LD | records, extractions, entities | `data/graph/*.jsonld` shards with `schema/context.jsonld` | spacetime |
| build layer | graph | `vault/`: entity notes for places, persons, periods, themes, collections, with origin per statement | network |
| build site | graph | `site/data/`: space-time bins and per-bin record lists | cube |

## Components

- `pipeline/` Python, one module per stage, run from `pipeline/run.py`. LLM calls go to the cluster through an OpenAI-compatible client whose base URL and key come from environment variables that the operator sets; neither is ever written to the repository.
- `schema/` the JSON-LD context, the producer register and the validation rules shared by pipeline, layer and site.
- `vault/` and `network/` the knowledge layer and the relations between records, built by `network`.
- `analysis/` the field and API analysis of `data`.
- `site/` the static web application with the space-time cube, ported from `chpollin/regesta-assertive-edition`.
- `tests/` checks per stage, each with a fixture from the real data.

## LLM on the DHinfra cluster

Public pages of DHinfra.at (read 2026-11-30) describe an OpenAI-compatible chat, completion and embedding API reached with a project key, served by vLLM behind a gateway that checks group budget, model access and per-model concurrency. Rate limits are set per key, and each group has daily and weekly token budgets. The named hosted models are Qwen 3.5 (397B, multimodal) and DeepSeek V4.1 Flash; smaller models are mentioned without names. Batch jobs run through Slurm on H200, RTX PRO 6000 and L40S GPUs, and the GPU cluster is reserved for CRASH from 30 November 08:00 to 1 December 18:00, with the model APIs staying available. Endpoint URL, model IDs, numeric limits, token budget and support for JSON schema output are shown only in the console.

Consequences for the pipeline: the LLM returns compact field JSON for several records per request, and code builds the JSON-LD. A run on about a thousand records measures tokens per record and error rate before the full set is processed. The token budget decides how much of the holding gets LLM extraction; the institution statements cover every record without an LLM.

## Scale

The holding is far larger than what the regesta cube draws. That cube renders one SVG circle per point; measured in `knowledge/cube-reference.md`, it stays within the 60 Hz budget only up to one or two thousand points and fails above about 125,000. The site therefore draws build-time aggregates: one mark per place and time bin, sized by record count, and loads the records of a bin when the user opens it. Rendering individual points at full scale needs WebGL instancing and is a later step.

## Rules carried over from earlier projects

- An LLM proposes. Only a person or an exact rule confirms. The producer register in `schema/` is closed, and an unregistered producer fails the build (from Klawiter-Rescue, `pipeline/lib/producers.py`).
- Every LLM value is a verbatim span of the record text and is checked against it before it is kept (from Klawiter-Rescue, `occurs_in_source`).
- Every LLM run records model, prompt hash, temperature, seed and raw answer, and a frozen cache makes reruns network-free (from Klawiter-Rescue and Charlemagne).
- Places keep their role: depicted, creation, current, or unassigned when the record does not say (from Charlemagne).
