# Journal

## Open

- Decisions of the human operator listed in [plan.md](plan.md#open): relation types, place roles, rendering technology, time semantics (three DATA-03 questions), persons and themes as graph entities, image rule and institution coordinates, a categorial and a relational cube, external sources and a GeoNames account.
- Content acceptance of [data.md](data.md) and [api.md](api.md) by the human operator.
- All personas and user stories in [specification.md](specification.md) are agent proposals and wait for adoption.
- Scholarly validation of a sample of rule and LLM placements is not yet planned with a person ([testing.md](testing.md)).
- Three pipeline tests fail during spacetime's fix round (A1); the offline rerun test is the check behind Trust 4.
- Running lanes: A1 spacetime (fix round, then graphs S2 and S3), A2/A3 cube (shared core, semantic zooming, S2/S3), A4 data (figures done; per-collection figures with network), A5 network (vault from S2/S3), A6 regesta (benchmark on mains power, needs the human operator), A7/A8 research subagents (space-time cube and zooming; WebGL, EDTF, metadata quality, reconciliation).
- After A1: an independent check of the S2 graph against the raw records (A9).
- After A7/A8: knowledge atoms in the operator's Obsidian vault, a project overview and a Repo-Verzeichnis entry there, and `knowledge/technology-baseline.md` (A10).
- Cluster access and the push to GitHub stay with the human operator.

## Entries

### 2026-11-30 Operators merged into backend and frontend

- Trigger: the human operator's call to merge the operators once each had finished and curated its knowledge.
- Decided: `backend` (data, spacetime, network; the spacetime session continues) and `frontend` (cube); the orchestrator keeps coordination, concept, contract and the curation of the operator's vault. `regesta` closed, its knowledge in `cube-reference.md` and the vault atom "Grafikrendering großer Datenmengen im Browser".
- Changed: [operators.md](operators.md); the data and network sessions handed over (`eee23ed`, `66bfe0b`) and were archived; the regesta session was deleted on the human operator's request.
- Evidence: the handover blocks in `mission-control/lanes.md`, read by the orchestrator against the commits.

### 2026-11-30 Details derived from the principles

- Trigger: the human operator adopted the six principles ([plan.md](plan.md#principles)) and all-records material.
- Decided by the orchestrator, each revisable by the human operator:
  - Time (principle 3): the pipeline parses the date fields itself instead of relying on Kulturpool's dateMin, origin `rule`; creator life spans become wide spans with origin `rule`, off by default; undated records split into "undated by the institution" and "no date given"; inventory years are no date; finer dates from descriptions as a later step.
  - Places (principles 3, 4): a place without a documented role is `kp:place`; the origin `rule` splits into "link by rule" (on by default) and "place from text" (off by default); gazetteer places from titles appear as rule proposals, off by default; institution coordinates without an authority link stay, marked as such; event places as a later step.
  - Images (principle 5): by the rights of the image, table in plan.md › Material.
  - Network (principle 6): persons joined through the GND URIs institutions deliver; Graz concepts classified by GND entity type instead of the label rule; the decade link only on the cube's time axis.
  - Site (principles 3, 4): one mark per place in the map view with the years in the band; default window Central Europe; a list of "place only" labels; the compressed time scale before 1800 stays; canvas aggregates stay, WebGL only for single points at S3 scale; records sharing one image count singly and are marked; categorial and relational cubes as later steps; transfer to another team's dataset left out.
  - Sources: PeriodO, street geocoders and ZOBODAT as later steps; a GeoNames account only if the human operator creates one.
- Evidence: the operators' decision lists in `mission-control/lanes.md` (DATA-03, DATA-04, SPACETIME, NETWORK, CUBE) and `site/DESIGN.md` › Open questions.

### 2026-11-30 Widened material, API load rule, second curate review

- Trigger: the human operator admitted CC BY-NC material and asked for careful use of the Kulturpool API; then a `curate review` by a fresh-context agent before the operators' contexts are compacted.
- Decided: material = OPEN plus CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA (orchestrator's reading of "CC BY-NC", defined once in [plan.md](plan.md#material)); the S-stages stay OPEN until the human operator decides; API calls only for checks, sequential, at least one second apart, cached.
- Found (review): the S2 graph and the site export predate the new contract, so all 511 `rule:gazetteer-text` statements carry origin `authority` and rule links confirm themselves (fixed in spacetime's uncommitted round); under the weakest-origin rule no placement can be `institution`; origin `rule` mixes links made by a rule with places found in text, while the default hiding was meant only for the latter; LLM proposals are never reconciled, so they cannot place a record; the site exporter recomputes the origin instead of reading it; older harvest scripts pause less than one second and do not cache.
- Corrected: material definition and its restatements (INDEX, project, README, specification), testing.md (repeatability test, merge check, stale counts), architecture.md, operators.md, `scripts/sample.py --licensed` no longer writes into `data/samples/`, `schema/context.jsonld` coerces link properties to IRIs; cube's REVIEW-02 fixes (`1a67b8e`) and network's grounding (`8efecc0`) landed.
- Evidence: the review report; `data/samples_licensed/stats.json` (1,538,719 records from 108 providers); `python -m pytest -q` at `414e0fb` plus spacetime's working tree, 285 passed and 2 failed on the stale pipeline fixture.

### 2026-11-30 Curate review of the whole knowledge base

- Trigger: `curate review` by a fresh-context agent (orchestrator's call).
- Found, blocking: the site exporter placed records at their holding museum through `kp:currentPlace` (30 MAK records in S1; all 82,077 on S3); rule-made authority links were stored as institution statements and confirmed by the matching rule itself; the site shows gazetteer placements although the human operator has not decided on them.
- Found, to correct: relation evidence not enforced in stage 7; detail panel lacks relations and original date strings; site still on S1; OPEN count 770,192 (API facet) against 770,175; agent checks called hand checks; contradictions in relations.md.
- Decided: a rule-made authority link is origin `rule`, status proposal, never self-confirmed; a placement's origin is the weakest along statement, link and coordinate ([data-model.md](data-model.md)).
- Changed: data-model.md, pipeline.md, testing.md, README.md; fixes routed to cube, spacetime, network and data.
- Evidence: the review report; `site/build_site_data.py` l.52 lists `kp:currentPlace` as a placing role (checked by the orchestrator).

### 2026-11-30 Curation and distillation of the whole knowledge base

- Trigger: the human operator's call `curate and distill` for the entire knowledge.
- Decided: specification rewritten after the Promptotyping template with requirements, Trust check, personas, epics and user stories (all agent proposals) and the range of functions; `testing.md` added after the testing template; this journal brought into the Open and Entries form; `pytest.ini` limits collection to `tests/`.
- Found: running pytest from the root collected the templates' own suites and aborted; with the fix, 260 pass and 3 fail in the pipeline.
- Evidence: `python -m pytest -q`; a fresh-context review and a grounding of external facts ran as subagents (results recorded in the next entry).

### 2026-11-30 Pipeline, contract and views

- Trigger: profiles of the data (DATA-01, DATA-03), relation measures (NETWORK-01/02) and two fresh-context reviews.
- Decided: one JSON-LD graph as the single source for cube, network and vault ([pipeline.md](pipeline.md)); origin `rule` for gazetteer text matches after three wrong placements surfaced; `kp:within` for semantic zooming; `kp:sourceValues` as interim evidence for relations on non-place fields; one canonical place for every kind of result (CLAUDE.md).
- Corrected: relations pointed at ids outside the graph and were rebuilt on spacetime's statement ids; stage descriptions, decisions and the site export contract each moved to a single document.
- Evidence: stage 7 validation and the relation resolution test on S2; agentic review of 100 time spans and 100 placements by a fresh-context agent.

### 2026-11-30 Data and scope

- Trigger: the CRASH 2026 hackathon, focus area Trust.
- Found: Kulturpool publishes all metadata under CC0; 770,175 records have an OPEN digital object, from 35 institutions; about a quarter have place and date, none has coordinates in the search index.
- Decided: the whole OPEN holding as material, the nightly export as source, stepwise samples S0 to S3, a space-time cube on a map of Central Europe; the work runs as a Research Mission Control with the operators data, spacetime, network, cube and regesta.
- Corrected: a rights filter excluded the Akademie der bildenden Künste (malformed CC0 URIs).
- Evidence: the API harvest and the filtered export agree on 770,175 records (`data/samples/stats.json`, `data/open/manifest.json`).
