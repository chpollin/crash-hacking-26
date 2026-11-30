# Board

Research Mission Control of crash-hacking-26. The lane contracts are in [lanes.md](lanes.md), ownership and write paths in `knowledge/operators.md`.

## Lanes

| Kennung | Operator | Auftrag | Zustand | Wartet auf | Liefert an | Prüfung |
|---|---|---|---|---|---|---|
| `DATA-01` | `data` | Analyse the harvested records and document data structure and API in `knowledge/` | erledigt | Human User (content acceptance of data.md and api.md) | `spacetime`, `network`, `cube` | geprüft: fresh-context subagents (re-run of profile_fields.py and eda.py, independent recount), 2026-11-30 |
| `SPACETIME-01` | `spacetime` | Normalise time, extract and reconcile places, emit place and time statements with origin | erledigt | – | `network`, `cube` | geprüft: fresh-context subagent, 2026-11-30 |
| `NETWORK-01` | `network` | Determine the relations the data support, build network and knowledge layer | erledigt | Human User (content acceptance of knowledge/relations.md), orchestrator (data model proposals) | `cube` | geprüft: fresh-context subagent on relations, statements, graph measures and vault, 2026-11-30 |
| `DATA-03` | `data` | Profile date-field conflicts, date roles, dates in text, place-label cleaning and places in titles and subjects for the normalisation decisions | erledigt | Human User (reproductions, place role table) | `spacetime`, Human User | geprüft: fresh-context subagent (re-run, recount, classification samples), 2026-11-30 |
| `SPACETIME-02` | `spacetime` | Move the pipeline onto the samples and build stages 2 to 5 and 7 of knowledge/pipeline.md, measuring each enrichment step's share | läuft | – | `network`, `cube` | geprüft: agentic review of fix round 2, 2026-11-30, no blocking finding |
| `NETWORK-02` | `network` | Measure candidate relations as record graphs and emit relations in the data-model shape for the merge | erledigt | backend (rerun after spacetime fix round 2, S3, rule register), Human User (relation set; person, theme, period entities) | `spacetime`, `cube` | geprüft: fresh-context subagents on measures, REL-IDS, CURATE-02 and PRINCIPLES-01 output, 2026-11-30; vault from merged output behauptet |
| `CUBE-02` | `cube` | Design first: a text-free prototype with test data showing only structure, colour and type, for the human operator's design decision | abgenommen | – | Human User | abgenommen: Human User, 2026-11-30 (variant B with C's composition bar and proposal ring) |
| `REGESTA-01` | `regesta` | Analyse technology and architecture of the regesta-assertive-edition space-time cube and propose how to adapt, optimise and improve it | erledigt | Human User (content acceptance) | `cube`, `orchestrator` | geprüft: 30 code claims by a fresh-context subagent, 2026-11-30; measurements behauptet |
| `CUBE-01` | `cube` | Port the space-time cube and show places, time, network and origin | läuft | backend fix round 2 (S2 rebuild) | `orchestrator` | geprüft: independent check of the licence/origin round on S2 test harness, 2026-11-30 (follow-up fixes behauptet) |
| `BACKEND-01` | `backend` (spacetime session) | Data, modelling, pipeline, relations and knowledge layer after the merge: fix round 2, LLM-01 live on S1, relation rerun, REFACTOR-01 (Python) | läuft | – | `frontend` | geprüft: agentic review of fix round 2 (S2 rebuild), 2026-11-30 |
| `FRONTEND-01` | `frontend` (cube session) | Export, start page, views, design: UI-01 done, now REFACTOR-01 with TILES-01, then UI feedback session, then LAB-01 | läuft | `backend` (rebuilt S2, STORE-01 shards) | Human User | geprüft: fresh-context walk-through of UI-01 on the S2 harness, 2026-11-30 (two MEDIUM fixes since: behauptet) |

Zustand: `vergeben`, `läuft`, `blockiert`, `erledigt`, `abgenommen`. Prüfung: `nicht erfasst`, `behauptet`, `geprüft: <source>, <date>`, `abgenommen: <person>, <date>`. The operator updates Zustand, Wartet auf and Prüfung of its own row; the orchestrator adds rows and writes `abgenommen`.

## Start prompt for every operator

```
You are the AI operator <working address> of crash-hacking-26. Read CLAUDE.md, knowledge/INDEX.md and the
documents it lists, knowledge/operators.md, mission-control/board.md and your contract in mission-control/lanes.md.
Write only inside your paths. Set your row in the board to läuft when you start. Work, verify, write back,
commit your own paths by explicit path on main. Report with the compact lane report below, in your lane section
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
Attention: läuft | reden | Richtung, <one sentence of reason>
Blocker: <actual blocker, or none>
Proposal: <data model change requested, or none>
```

## Rules

- One session per operator. Building and checking run as subagents inside that session; the operator integrates their results and stays responsible for them.
- `geprüft` requires a check by an agent that took no part in building. The operator's own test run is `behauptet` until such a check ran.
- Results the human operator uses himself, such as the knowledge documents of `data` and the views of `cube`, need his content acceptance. Code and data generation are released by the orchestrator after an independent check.
- Two operators never write the same file. A needed change outside the own paths goes as a request to the owner through the orchestrator.
- Times of day come from the system clock or a commit, never from estimates.
