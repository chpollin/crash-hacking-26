# Board

This board is a record of 30 November and 1 December 2026. Open work stands in the [journal](../knowledge/journal.md#open).

## Workspace usability review, 1 December 2026

### Current local acceptance

The working preview uses full OPEN build `22fa4ac4305126b9c6c6ec56` with 770,175 records across 35 collections. The walkthrough at frontend revision `60f45cf` identified ten interaction problems. The following entries refer to the current working tree.

| Area | Result |
|---|---|
| Home | The operator's request “alles was gelb ist find ich zu viel” led to a smaller introduction. Selecting one of the 38 works opens its details. The work picker includes the six undated works. The example links follow the introduction. Collections opens directly at the collection selector. |
| Explore suggestions | In Albertina, entering `Gra` and immediately pressing ArrowDown twice and Enter submits the available full-text action. When counts arrive, Graben (212) and graf (346) become selectable. Each new option appears after the existing choices. [Search regression](../tests/site/search-browser.cjs) |
| Explore filters | Collection and type filters offer values with matching records. A saved selection with zero hits stays visible and can be cleared. [Search regression](../tests/site/search-browser.cjs) |
| Return from Explore | The workspace regression checks that Back restores focus on the same geographic group's View object or View objects action, including a return through Basket. [Group navigation regression](../tests/site/workspace-browser.cjs) |
| Correspondence | The operator retired the correspondence floor. The recipient-focus issue belongs to that earlier prototype. The [source readings](../knowledge/relations.md#dated-wienbibliothek-correspondence-in-the-full-open-export) remain available for research. |
| Collection coverage | “Catalogue type supplied” measures whether a catalogue supplied its type field. The classification of the same records remains visible in the type list. [Collection cards](../site/workspace/collections.js) |
| Historical events | The itinerary opens in the workspace Map and Cube. Selecting a station by pointer or keyboard takes focus to its detail. The mobile plot retains enough height for direct selection. [Station regression](../tests/site/itinerary-browser.cjs) |
| Dense print dates | The exact catalogue year appears before overlapping intervals in the period picker. For 1632 the regression compares the open group against the 31 exact print IDs in the export, within 686 prints whose dates intersect that year. [Type cube regression](../tests/site/workspace-browser.cjs) |
| Method and rights | The method and rights footer is on Home, immediately after the examples. The separate Collections view opens at the selection. [Home](../site/workspace/about.js) |
| Basket export | “Download basket (3) as CSV” gives the total that will be exported. A test filters three saved IDs to one visible row, downloads the CSV and checks the contents including all three IDs. [Basket regression](../tests/site/workspace-explorer-browser.cjs) |
| Empty workspace | Map and Cube direct the reader to choose collections. The empty Basket names Explore, Map and the space-time cube as places to save objects and offers Open Explore. [Workspace regression](../tests/site/workspace-browser.cjs), [Basket regression](../tests/site/workspace-explorer-browser.cjs) |

The 1848 publication-place example contains 2,656 search results. In build `22fa4ac4305126b9c6c6ec56` the publication layer plots 2,530 of those records at 39 places. Wien and Prag share eight catalogue records. [Map and itinerary regression](../tests/site/itinerary-browser.cjs)

## Plan for the integrated local release

Use the [working Collections preview on port 8849](http://127.0.0.1:8849/?view=collections) for current feedback. The independent acceptance checks cover frontend revision `60f45cf` with full OPEN build `22fa4ac4305126b9c6c6ec56`. The [evidence-rich Wienbibliothek leaflet](http://127.0.0.1:8849/?view=explore&scope=search&q=Revolution&record=846381dc-e3f1-4f76-8780-357a958142e5) is a direct entry to the second milestone.

| Milestone | Owner | Acceptance in the local workspace |
|---|---|---|
| 1. Find a useful result | Explore | In a selected collection set, type `Gra`. Check each suggested search against its actual result IDs under the same filters and search mode. For Revolution in 1848, show the selected institution and the 2,656 total once, fit the filters on one wide-screen row and retain keyboard sorting on mobile. |
| 2. Understand one object | Object detail and Cube | Open the Wienbibliothek leaflet `846381dc-e3f1-4f76-8780-357a958142e5`. Show the original type, the mapped type and the source of the place and date inline. In the type cube a single record opens with its own title, catalogue metadata and eligible image. Check a record without a usable image and rapid selection changes. |
| 3. Follow the selection across views | Research Coordinator | Start at Collections, open an image in Explore, select a cube group, open the exact IDs in Explore, save to Basket and return. Check keyboard, desktop and narrow viewport. Verify that the type, period and detail panel describe the same selection. Compare the packaged frontend against the same full OPEN dataset. |

Sources and Enrichment continues the [data model and pipeline migration](../knowledge/data-model.md) in parallel. Carry the original wording, producing run and review status through the graph and exports. The [full OPEN comparison](../knowledge/testing.md#collection-workspace) provides the reference for object IDs and changes to dates and places. Public hosting of the full dataset follows local review and a hosting decision.

The start page houses the 38-work image cube and a list of examples. Collections has its own workspace view. The following table records an earlier integrated baseline.

## Integrated local workspace, 1 December 2026

The acceptance dataset is full OPEN build `22fa4ac4305126b9c6c6ec56`. It covers 770,175 distinct Kulturpool IDs across 35 collections. The project keeps the public S2 pilot and the preceding local acceptance baseline available for comparison. The human operator requested local desktop acceptance before choosing a public data host.

| Operator | Result and evidence | Remaining work |
|---|---|---|
| Sources and Enrichment | The full graph comparison found 47 spurious primary dates in Albertina and preserved their source wording. All 373,204 statements outside the time fields matched the reference. Source and processing-run references were checked for 33,777 place proposals. [Data contract](../knowledge/data-model.md), [reference cases](../analysis/s3-redesign-cases.md). | The enrichment pilot has twelve type and place-role cases for human review. Carry the proposed status of correspondence roles through any future integration. |
| Collections and Explore | Explore carries a collection selection or release-wide search to the original object. Searching for “Karl der Große” returned 51 records. Saving the Wiener Andachtsbild and returning restored order, scroll position and keyboard focus. The same bookmark adds exact object IDs across views. Basket exports the saved records as CSV. [Workspace design](../site/DESIGN.md#collection-workspace), [desktop checks](../knowledge/testing.md#collection-workspace). | Review About’s use of original images. A text match alone does not establish that an image depicts Karl. |
| Map and Cube | The geographic cube shows dated place evidence, the object-type prototype admits dated objects without coordinates and the correspondence prototype shows three source readings. The Nagasaki selection passed 14 IDs to Explore. With the optional unresolved-place layer, the corrected Albertina object appears on the map and drops out of the time cube. [Cube requirements](../knowledge/specification.md#us-07-see-the-unplaced-majority), [correspondence readings](../knowledge/relations.md#dated-wienbibliothek-correspondence-in-the-full-open-export). | Assess how to display source-backed role proposals in a future integration. The workspace graph of this build contains no correspondence relations. |
| Research Coordination and checks | The five reference objects and one ambiguous date passed the HTTP readback. A separate Chromium run covered the positive publication-place case and the Basket download. For “Wien”, all 70,730 ordered IDs and facets agreed as requests fell from 1,006 to 19. [Reference check](../tests/site/full-open-reference-cases.mjs), [performance evidence](../knowledge/testing.md). | Human desktop review. Public hosting, transfer measurements and deployment follow that review. |

The counts answer different questions. Explore can find an object with an unknown place role. Geographic placement requires an eligible role or the explicitly enabled proposal layer. The type cube needs a date for vertical placement. Correspondence needs evidence for the writer, addressee and relevant date. Of the 166,012 OPEN Wienbibliothek objects, 109,478 meet the dated candidate-pair rule. A single catalogue object can represent a bundle of letters. [Full correspondence measurement](../knowledge/relations.md#dated-wienbibliothek-correspondence-in-the-full-open-export).

The About image cube draws on the 51 results for “Karl der Große”. Its local catalogue contains 38 works from five institutions. Thirty-two have dating intervals. The catalogue associates 37 through a title and one through a subject. A researcher can inspect the original record and image rights before interpreting the work as a depiction. The vertical position follows the catalogue dating. Rotation and the positions on the floor help separate images. They supply no evidence of a journey. [Image catalogue](../site/workspace/charlemagne-works.json).

The optional correspondence export in `86460ba` also admits undated objects. It produced 140,029 writer and 121,801 addressee proposals across 140,899 Wienbibliothek catalogue records. All 261,830 source references passed automated readback. The 139,382 creator-based writer proposals retain that derivation. The [decision register](../knowledge/plan.md#decisions) records the scope of scholarly confirmation. The local workspace still uses the separate full OPEN build named above. [Rule and evidence format](../knowledge/relations.md#dated-wienbibliothek-correspondence-in-the-full-open-export).

Of those 140,899 records, 119,372 have proposals for both roles and 107,690 of those have an eligible catalogue date. The date describes creation in 107,688 cases and publication in two. A dispatch date requires separate evidence. Across the export, 1,368 records have multiple proposed recipients. A catalogue UUID can represent a bundle. The local readback `data/analysis/correspondence-export-readback.json` is not versioned.

The full search for “Karl der Große” spans seven institutions and includes 42 dated catalogue objects. For instance, 1884 dates the MAK photograph of a representation of the coronation. A historical itinerary would need a separate source for each event, its date and its location. The object can then be linked as a later representation. The human operator chose the existing Map and Space-time cube views for the historical itinerary. The case and selected station travel together in the workspace URL. This integration follows the frozen revision below.

The [frozen comparison on port 8850](http://127.0.0.1:8850/) records the earlier desktop acceptance at frontend revision `56c63d3`. All 38 image previews loaded on desktop and mobile, including the six undated works. Port 8848 retains the preceding baseline. [Operator ownership](../knowledge/operators.md#current-sessions), [project decisions](../knowledge/plan.md#decisions).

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
