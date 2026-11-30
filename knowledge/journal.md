# Journal

Open decisions of the human operator stand in [plan.md](plan.md), section Open; the state of each lane stands in `mission-control/board.md`.

## Open for the human operator

See [plan.md](plan.md), section Open; content acceptance of [data.md](data.md) and [api.md](api.md) is pending on the board.

## 2026-11-30

- Repository set up with the Second Brain Vault and Grounded Vault templates under `templates/`.
- Focus area Trust chosen. A first exploration through the search API led to the Graz Museum as first slice; the scope then widened to the whole OPEN holding and the question how agentic knowledge is represented so that it organises a space-time cube.
- Three research subagents reported on the regesta cube, the JSON-LD pipelines of Klawiter-Rescue and Charlemagne, and the DHinfra cluster; a fourth on Kulturpool's own field definitions; a fifth on exploratory analysis of heritage metadata. Their findings went into [architecture.md](architecture.md), [data-model.md](data-model.md) and the operators' assignments.
- Kulturpool's API page states that metadata are CC0; object rights govern only images.
- The work runs as a Research Mission Control with the operators data, spacetime, network, cube and regesta ([operators.md](operators.md)).
- Nightly export downloaded (SHA-256 in `data/raw/`); samples S0 to S3 built. A rights bug excluded the Akademie der bildenden Künste (malformed CC0 URIs) and was fixed; afterwards the API harvest and the export agreed independently on 770,175 OPEN records from 35 institutions.
- Pipeline towards one JSON-LD graph defined in [pipeline.md](pipeline.md). First graphs for S0 and S1.
- Decisions of the human operator recorded in [plan.md](plan.md), section Decisions.
- Curation round of the knowledge base: stage descriptions only in pipeline.md, decisions only in plan.md, specification brought up to date, completed lane reports moved to `mission-control/lanes-history.md`.
