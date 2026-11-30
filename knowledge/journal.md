# Journal

## Open

### Coordinator
- Integrate the four lanes once each delivers its first verified output.
- Decide data model proposals from the operators.

Operator state is kept in `mission-control/board.md` and `mission-control/lanes.md`.

### Human operator
- Set up cluster access later: `DHINFRA_API_KEY` and `DHINFRA_BASE_URL`, model IDs, rate limit, token budget and JSON schema support from the DHinfra console.
- Push to `https://github.com/chpollin/crash-hacking-26` (public, created 2026-11-30, remote `origin` set).

## 2026-11-30

- Repository set up with the Second Brain Vault and Grounded Vault templates under `templates/`, both copied uninstantiated from their `main` branches.
- Focus area Trust chosen. First exploration of the holding through the search API facets and a density sample per provider, recorded in [data.md](data.md). Eight candidate providers profiled; the Graz Museum was harvested completely with search document and EDM object record by `scripts/harvest.py`.
- Scope changed by the operator: the whole holding, and the question how agentic knowledge is represented in a knowledge layer that organises a space-time cube. The Graz Museum is the first slice for testing the layer.
- Three research subagents reported on the regesta space-time cube, the JSON-LD pipelines of Klawiter-Rescue and Charlemagne, and the DHinfra cluster; their findings, checked against the sources, went into [architecture.md](architecture.md) and [data-model.md](data-model.md).
- The Kulturpool API page states that metadata are CC0; object rights govern only images. The metadata of every record may therefore be used; images are shown only where the object rights allow it.
- Work split into operator packages, recorded in [operators.md](operators.md); revised the same day to four operators (data, spacetime, network, cube) run as a Research Mission Control with board and lanes in `mission-control/`.
- Plan set by the operator for the pitch: all records with a free object licence (OPEN), analysis of data and API in `knowledge/`, place reconciliation, normalised time and place for every record, a map with time on the vertical axis, and a network of records whose relation types are still to be determined. One-pager in `pitch/one-pager.md`.
- Decisions by the operator, recorded in [plan.md](plan.md): stepwise samples S0 to S3; the nightly export is downloaded into the repository's `data/raw/`; records without a place get their own view; place roles, time semantics and relation types wait for the profile of the data; the map covers Central Europe and Europe; cluster access follows later. The question to the organisers about publishing cluster-derived data is dropped, because the operator settles it on site.
- Nightly export downloaded (SHA-256 in `data/raw/`), samples S0 to S3 built by `scripts/sample.py`, five overview plots by `scripts/overview.py` in `data/overview/`. A rights bug excluded the Akademie der bildenden Künste (malformed CC0 URIs) and was fixed. A web research on heritage metadata analysis led to two approved assignments: an exploratory data analysis list for `data` (completeness per vocabulary, field combinations, EDM field semantics per provider, date patterns towards EDTF, place granularity) and Metadata Record Graph measures for `network` (Phillips et al. 2019).
- Two independent routes agree: the API harvest (`scripts/harvest_open.py`) returned 770,175 unique OPEN records with no incomplete provider, and the export filtered by `scripts/sample.py` after the rights fix holds 770,175 OPEN records from 35 institutions. Samples: S0 315, S1 924, S2 7,892, S3 770,175.
- Pipeline towards one JSON-LD graph defined in [pipeline.md](pipeline.md), with a Relation node added to [data-model.md](data-model.md); lanes SPACETIME-02 and NETWORK-02 opened.
- Design decision of the human operator on CUBE-02: variant B (map with time band) leads, with C's composition bar and the dashed proposal ring; CUBE-02 accepted. Data model extended with `kp:retrieved`, `kp:attribution`, `kp:producer` and `kp:evidence` from the operators' proposals; the scale sentence in [architecture.md](architecture.md) corrected after the measurement in `knowledge/cube-reference.md`.
- Decisions of the human operator in the question round, recorded in [plan.md](plan.md): finest place positions a record with full provenance of how it was made; begin year plus vertical span line; OÖ specimens filtered by default; `kp:publicationPlace` as its own role and layer; relation types and place roles deferred; cluster access after the rule-based stages. Public repository `chpollin/crash-hacking-26` created, pushing stays with the operator.
