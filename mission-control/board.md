# Board

## Current round, 1 December 2026

| Lane | Operator | Commission | State |
|---|---|---|---|
| DATA-02 | Sources and Enrichment | S3 source fields, 8,815 proposed objects and explicit-role eligibility. | done, data profile at `20a5cdf` checked against [source sample](../analysis/albertina-place-sample.md) |
| EXPLORE-01 | Collections and Explore | Unified Explore navigation, scoped search, inline records and Basket. | implemented locally, 51 S3 Charlemagne results and legacy links checked on desktop; publication pending |
| GEO-01 | Map and Cube | Place-key filtering documented at `936a68f`. Shared place-role predicate tested. | done, coordinator reran 65 frontend unit tests |
| UI-02 | Collections and Explore | Remove the duplicate Collections scrollbar and verify that the last card remains reachable. | Operator verified scrolling and last-card access at three viewport sizes. |
| GEO-02 | Map and Cube | Verify the selected Albertina set in both views; count objects eligible for a separately identified proposal view. | assigned |
| DATA-03-S3 | Sources and Enrichment | Continue the direct enrichment audit; report source coverage, proposals and what the workspace actually displays. | running |
| UI-03 | Collections and Explore | Refine inline object cards across Explore and Basket. Test image rights, missing previews and keyboard return on desktop. | running; operator reports a single scroll surface and last-card access at three viewport sizes |
| GEO-03 | Map and Cube | Test the flat map, Wien 1938 detail, cube axis, time windows and exact IDs in Explore. | Operator reports 959 photographs after hiding MAK with the camera and scale preserved, and 14 IDs passed from Nagasaki to Explore. Repeat against the candidate build. |
| DATA-04 | Sources and Enrichment | Verify S3 reference records for picture rights, missing previews, source types and geographic eligibility. Supply IDs and expected results to support both UI reviews. | dispatched to operator chat |
| DATA-05 | Sources and Enrichment | Agree the evidence and processing-run contract on real records, then migrate and verify the pipeline and exports. Use DATA-04 cases as fixtures. | Full graph comparison covers 770,175 records. Exactly 47 primary date intervals changed, all in Albertina. Workspace and cross-view acceptance follow. |
| RELEASE-01 | Research Coordinator | Integrate the operator deliveries and verify cross-view identity and return paths on one versioned full OPEN export. | Local desktop acceptance first, as requested on 1 December. Public hosting is deferred. |

[Current contracts](lanes.md#current-contracts) and [ownership](../knowledge/operators.md#current-sessions). The Research Coordinator integrates the evidence and updates these rows.

## Public V1 milestones

| Milestone | Owner | Acceptance evidence |
|---|---|---|
| M1. Data model | Sources and Enrichment | Five reference records and one complete export example identify the source passage, processing run, method version, review and dataset version. |
| M2. Pipeline and exports | Sources and Enrichment | Replay the pipeline on the agreed contract. Verify stable object IDs and report changes in types, place roles, dating and eligibility against the preceding export. |
| M3. Collections, Explore and Basket | Collections and Explore | Complete the desktop search, detail, save and return path on real records, including a missing preview, keyboard focus and restored sorting. |
| M4. Map, cube and geographic selection | Map and Cube | Compare the 163-place baseline, inspect Wien 1938, explain the year 2 from the source, and verify the exact IDs passed to Explore. |
| M5. Integration and public delivery | Research Coordinator | Build from a recorded revision, verify cross-view counts on the new export, measure remote cold loads and check public deep links and image rights across all 35 collections. |

M1, M3 and M4 can proceed in parallel. M2 follows the M1 contract. Hosting evaluation can begin immediately; the final public check uses the integrated M2–M4 builds.

For the local acceptance round, Sources and Enrichment delivers the candidate catalogue, counts and five reference cases. Collections and Explore tests the Andachtsbild search, image, Basket and return path on that build. Map and Cube tests the MAK comparison, Nagasaki and selection IDs, then prototypes the categorial cube under [US-07](../knowledge/specification.md#us-07-see-the-unplaced-majority). Sources and Enrichment checks dated correspondence pairs before the relational prototype. Research Coordination provides a separate local preview and checks cross-view counts and cold search performance.

Local acceptance uses [port 8848](http://127.0.0.1:8848/) with the current frontend and data build `22fa4ac4305126b9c6c6ec56`. The coordinator ran [the reference check](../tests/site/full-open-reference-cases.mjs) against both servers. Port 8847 reproduced the former Albertina interval. Port 8848 passed all six cases, including image rights and exact object IDs for the geographic groups.

On 1 December, the data operator reported matching all 770,175 object IDs in the source sample and graph. The parallel export at `76b77c6` traces 33,777 place proposals to individual source-field values and processing runs. Commit `56fa043` adds the evidence contract and SHACL checks for the Vienna and Hamburg examples. In single-record Workspace build `aa02f2d8c308850cd689cd31`, Albertina record `d44d0c81-fb29-4d6b-81b9-dca1d916dfd1` retains `1912, 2` with `time: null` and `dateGap: unreadable`. The data operator owns the full rebuild, Stage 7 validation and count comparison. Desktop acceptance follows on that build.

## Historical close

Research Mission Control record through CLOSE-01 on 30 November 2026. The lane states and verification below describe the operator collaboration at close. Later S2 release and local collection workspace work is recorded in the [project journal](../knowledge/journal.md). The lane contracts are in [lanes.md](lanes.md), and ownership and write paths are in the [operator guide](../knowledge/operators.md).

## Lanes

| Lane ID | Operator | Assignment | State | Waiting on | Delivers to | Verification |
|---|---|---|---|---|---|---|
| `BACKEND-01` | `backend` | Data, modelling, pipeline, relations, knowledge layer and benchmark; closed by CLOSE-01, handover in [handover/backend.md](handover/backend.md) (LLM-01 code uncommitted and unverified there) | done | – | `frontend` | verified: agentic reviews of fix round 2 (`fa2205f`), of the pipeline unit and of the backend documents (`d9e38ca`), 2026-11-30 |
| `FRONTEND-01` | `frontend` | Export, start page, views, design; closed by CLOSE-01, handover in [handover/frontend.md](handover/frontend.md) | done | – | Human User (UI feedback session) | verified: phase 0 (bc81448) by independent diff review, three-persona walk and browser check on S2, 2026-11-30 |

Closed lanes, merged into the two above on 2026-11-30; contracts and final reports in [lanes-history.md](lanes-history.md):

| Lane ID | Operator | Assignment | State | Waiting on | Delivers to | Verification |
|---|---|---|---|---|---|---|
| `DATA-01` | `data` | Analyse the harvested records and document data structure and API in `knowledge/` | done | – (content acceptance of data.md and api.md in plan.md › Open) | `backend` | verified: fresh-context subagents (re-run of profile_fields.py and eda.py, independent recount), 2026-11-30 |
| `DATA-03` | `data` | Profile date-field conflicts, date roles, dates in text, place-label cleaning and places in titles and subjects for the normalisation decisions | done | – | `backend` | verified: fresh-context subagent (re-run, recount, classification samples), 2026-11-30 |
| `SPACETIME-01` | `spacetime` | Normalise time, extract and reconcile places, emit place and time statements with origin | done | – | `backend` | verified: fresh-context subagent, 2026-11-30 |
| `SPACETIME-02` | `spacetime` | Move the pipeline onto the samples and build stages 2 to 5 and 7 of knowledge/pipeline.md, measuring each enrichment step's share | done | – | `backend` | verified: agentic review of fix round 2, 2026-11-30, no blocking finding |
| `NETWORK-01` | `network` | Determine the relations the data support, build network and knowledge layer | done | – | `backend` | verified: fresh-context subagent on relations, statements, graph measures and vault, 2026-11-30 |
| `NETWORK-02` | `network` | Measure candidate relations as record graphs and emit relations in the data-model shape for the merge | done | – | `backend` | verified: fresh-context subagents on measures, REL-IDS, CURATE-02 and PRINCIPLES-01 output, 2026-11-30; vault from merged output reported |
| `CUBE-01` | `cube` | Port the space-time cube and show places, time, network and origin | done | – | `frontend` | verified: independent check of the licence/origin round on S2 test harness, 2026-11-30 (follow-up fixes reported) |
| `CUBE-02` | `cube` | Design first: a text-free prototype with test data showing only structure, colour and type, for the human operator's design decision | accepted | – | `frontend` | accepted: Human User, 2026-11-30 (variant B; refined since, plan.md › Display and design) |
| `REGESTA-01` | `regesta` | Analyse technology and architecture of the regesta-assertive-edition space-time cube and propose how to adapt, optimise and improve it | done | – | `frontend`, `orchestrator` | verified: 30 code claims by a fresh-context subagent, 2026-11-30; measurements reported |

State: `assigned`, `running`, `blocked`, `done`, `accepted`. Verification: `unrecorded`, `reported`, `verified: <source>, <date>`, `accepted: <person>, <date>`. The operator updates State, Waiting on and Verification of its own row; the orchestrator adds rows, moves closed ones and writes `accepted`.

## Start prompt for every operator

```
You are the AI operator <working address> of crash-hacking-26. Read CLAUDE.md, knowledge/INDEX.md and the
documents it lists, knowledge/operators.md, mission-control/board.md and your contract in mission-control/lanes.md.
Write only inside your paths. Set your row in the board to running when you start. Work, verify, write back,
commit your own paths by explicit path on main, never push. Report with the compact lane report below, in your lane section
of mission-control/lanes.md and as your final message.
```

## Compact lane report

```
Lane ID: <working address, role title>
State: RUN | BLOCKED | DONE | IDLE
Result: <actual result or observable state>
Evidence: <files, tests, data, commands, commits>
Verification: <check performed and by whom, or pending>
Deviation: <difference from the contract, or none>
Next action: <one executable step, or none>
Attention: running | discuss | direction, <one sentence of reason>
Blocker: <actual blocker, or none>
Proposal: <data model change requested, or none>
```

## Rules

- One session per operator. Building and checking run as subagents inside that session; the operator integrates their results and stays responsible for them.
- `verified` requires a check by an agent that took no part in building. The operator's own test run is `reported` until such a check ran.
- Results the human operator uses himself, such as the knowledge documents of `backend` and the views of `frontend`, need his content acceptance. Code and data generation are released by the orchestrator after an independent check.
- Two operators never write the same file. A needed change outside the own paths goes as a request to the owner through the orchestrator.
- Times of day come from the system clock or a commit, never from estimates.
