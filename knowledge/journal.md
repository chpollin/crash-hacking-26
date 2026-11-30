# Journal

## Open

- Harvest all OPEN search documents, partitioned by provider.
- Instantiate the knowledge layer from the two templates and record how they are combined.
- Define the entity note types and the origin field, then test them on the Graz Museum slice.
- Choose authority files and model for place extraction and resolution.
- Build the export and a first space-time cube.

## 2026-11-30

- Repository set up with the Second Brain Vault and Grounded Vault templates under `templates/`, both copied uninstantiated from their `main` branches.
- Focus area Trust chosen. Only OPEN records (Public Domain, CC0) are used; CC BY and CC BY-SA are left out because every note would need attribution.
- First exploration of the OPEN holding through the search API facets and a density sample per provider, recorded in [data.md](data.md).
- Eight candidate providers profiled with spread samples; Graz Museum is complete, rich and small enough to harvest whole. Its OPEN records were harvested with search document and EDM object record by `scripts/harvest.py`.
- Scope changed by the operator: the material is the whole OPEN holding, and the question is how agentic knowledge is represented in a knowledge layer that organises a space-time cube. The Graz Museum becomes the first slice for testing the layer. Place and time coverage measured across the 25 largest providers.
