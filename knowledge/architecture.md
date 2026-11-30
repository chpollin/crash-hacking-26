# Architecture

The stages that turn Kulturpool records into the JSON-LD graph, their order, files and owners are defined in [pipeline.md](pipeline.md). This document holds the components, the LLM infrastructure, the scale of the interface and the rules carried over from earlier projects.

## Components

- `scripts/` acquisition and sampling of the Kulturpool export (orchestrator).
- `analysis/` the field, EDM and API analysis behind [data.md](data.md) and [api.md](api.md) (backend).
- `pipeline/` Python, one module per stage, run from `pipeline/run.py`; it normalises records, cleans and reconciles places, normalises time, extracts places from text and merges everything into `data/graph/<sample>/` (`spacetime`). LLM calls go to the cluster through an OpenAI-compatible client whose base URL and key come from environment variables that the human operator sets; neither is ever written to the repository.
- `schema/` the JSON-LD context and the producer register shared by all stages.
- `network/` the relations between records and the build of the knowledge layer in `vault/` (backend).
- `site/` the static web application with the space-time cube and its export builder (frontend).
- `reference/cube/` the benchmark of the regesta cube (orchestrator; the regesta lane closed).
- `tests/` checks per stage, each with a fixture from the real data.

## LLM on the DHinfra cluster

The public pages of DHinfra.at (<https://dhinfra.at/gpu-cluster>, <https://dhinfra.at/policy/technical>, read 2026-11-30) describe an OpenAI-compatible chat and embedding API reached with a project key, behind a gateway that checks key validity, group budget, model access and per-model concurrency; rate limits are set per key. The cluster paper (Atzenhofer-Baumgartner et al., 2026, arXiv:2609.10552, §5.4–5.5) adds that the models are served by vLLM and that each group has daily and weekly token budgets. The named hosted models are Qwen 3.5 (397B, multimodal) and DeepSeek V4.1 Flash; smaller models are mentioned without names. Batch jobs run through Slurm on H200, RTX PRO 6000 and L40S GPUs, and the GPU cluster is reserved for CRASH from 30 November 08:00 to 1 December 18:00, with the model APIs staying available. Endpoint URL, model IDs, numeric limits, token budget and support for JSON schema output are shown only in the console. The console of the CRASH project listed on 2026-11-30 (screenshot of the human operator): `deepseek-v4.1-flash` (text, vision, tools, reasoning, 1,048,576 tokens context), `glm-5.3-flash` (text, vision, tools, reasoning, 524,288), the embedding models `qwen3-embedding-8b`, `qwen3-vl-embedding-8b`, `nemotron-3-embed-1b`, `nemotron-3-embed-8b` and `embeddinggemma-2`, and the reranker `qwen3-reranker-4b`. Default model of the project for extraction: `deepseek-v4.1-flash`; `glm-5.3-flash` serves as a second model for agreement checks. Candidates for reconciliation can be ranked with `qwen3-reranker-4b` against the record's context, always ending in a proposal.

The key and base URL are read from the environment or from a `.env` file in the repository root (`DHINFRA_API_KEY`, `DHINFRA_BASE_URL`, `DHINFRA_MODEL`), which `.gitignore` excludes; no value is ever printed, logged or committed.

Consequences for the pipeline: the LLM returns compact field JSON for several records per request, and code builds the JSON-LD. A run on about a thousand records measures tokens per record and error rate before the full set is processed. The token budget decides how much of the holding gets LLM extraction; the institution statements cover every record without an LLM.

## Scale

Measured in [cube-reference.md](cube-reference.md): the regesta cube's SVG rendering stays fluid only up to 1,000 to 2,000 points; canvas drops to about 5 frames per second at 223,000 points; WebGL draws 770,000 synthetic points individually at about 120 frames per second on mains power and within the 30 fps cap on battery (one laptop, not re-measured elsewhere). Individual points at full scale therefore need WebGL with a grid or id-buffer for picking; build-time aggregates remain useful for the zoomed-out density view. Decided under the principles (journal, 2026-11-30): canvas aggregates stay, WebGL comes in only for single points at full scale. The full material of 2.66 million records has not been measured.

## Rules carried over from earlier projects

- An LLM proposes. Only a person or a rule the human operator has validated and adopted confirms ([data-model.md](data-model.md#statement)). The producer register in `schema/` is closed, and an unregistered producer fails the build (from Klawiter-Rescue, `pipeline/lib/producers.py`).
- Every LLM value is a verbatim span of the record text and is checked against it before it is kept (from Klawiter-Rescue, `occurs_in_source`).
- Every LLM run records model, prompt hash, temperature, seed and raw answer, and a frozen cache makes reruns network-free (from Klawiter-Rescue and Charlemagne).
- Places keep their role, and a provider's use of a place field is recorded per provider (from Charlemagne, extended by the role table in [data.md](data.md)).
