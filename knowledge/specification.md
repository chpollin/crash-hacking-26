---
title: Specification
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-22
generated-with: Claude Code (Opus 5.5), research coordinator; revised with Claude Fable 5.2
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Specification template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/specification.md
related: [project, plan, data, data-model, pipeline, reconciliation, benchmark, architecture, testing]
---

# Specification

What the Space Time (Kulturpool) Cube, the web application with its knowledge graph and views ([project.md](project.md#purpose)), is to do for the people who explore the Kulturpool holding with it. Requirements state what must hold and change rarely; epics and user stories describe the use and are revised with every Promptotype; the range of functions lists the views as they are built. Decisions of the human operator stand in the register of [plan.md](plan.md#decisions), the design and export contract of the site in `site/DESIGN.md`.

## Requirements

### Functional requirements

The [collection workspace decision](plan.md#display-and-design) governs the current local interface. FR-04 (shared compressed scale), FR-06, FR-07, FR-08 and FR-10 describe the public S2 demo. The workspace has a linear time axis fitted to the selection, groups by place ID without district levels, and shows specimens by default.

- **FR-01 Graph.** One JSON-LD graph holds every Kulturpool record of the material ([plan.md](plan.md#material)), also those without place or date, with its normalised time spans and its place statements, each carrying its provenance, as [data-model.md](data-model.md) defines.
- **FR-02 Places.** Every distinct place label is reconciled once through the cascade of [reconciliation.md](reconciliation.md); places carry granularity, authority identifiers, their enclosing places and coordinates from an authority record only ([data-model.md](data-model.md#entities)).
- **FR-03 Relations.** Relations carry type, basis, evidence and the weakest origin of their evidence and of the rule that matched the key; every evidence id resolves in the graph.
- **FR-04 Map and cube.** The whole of Europe as map and cube floor, places outside Europe as edge markers, time on the vertical axis on one compressed scale shared with the time band; a record stands at its finest place with coordinates and at the begin year of its span, the span as a vertical line (plan.md › Europe map, Time scale, Time axis).
- **FR-05 Provenance in the interface.** Placements made by a rule or an LLM are visibly marked as proposals, and selecting a record shows how its place and date were made and links the Kulturpool record.
- **FR-06 Counts and gaps.** Filters shows the number of matching records and the total. Expand the count to inspect exclusions. Explore exposes records without dates or places by collection and retains links to their source records.
- **FR-07 Filters and layers.** Collection, origin, object type (EDM category, exact source type string or absence of a usable source type), place role (publication places as a layer of their own) and time range; specimens of OÖ Landes-Kultur are off by default. The state of selection and filters lives in the URL, so that it survives switching views. Applying one object type criterion must yield the same eligible record IDs in Map, Space-time cube and Explore wherever those views represent the same subset. It must also constrain their counts and record details, including applicable undated and unplaced subsets. See the [record contract](data-model.md#record) and [testing](testing.md).
- **FR-08 Semantic zooming.** Zooming in changes the unit from countries over cities and districts to streets and single records; a record never appears finer than its own place.
- **FR-09 Knowledge layer.** `vault/` provides a generated note for each selected entity. The generator includes every collection in the graph and selects other entities under the [vault selection rules](../vault/CLAUDE.md#what-the-vault-is). Entity notes cite their records and collection notes include their figures.
- **FR-10 Compare collections.** In Explore, two named collections share a decade axis and count or percentage scale. Activating a populated decade opens the matching collection and period. The two series are distinguishable by name and shape as well as by accent. Missing dates and places remain in the breakdown.
- **FR-11 Collection workspace.** Collections opens one applied set of Kulturpool IDs across Map, Space-time cube and Explore. A shared key must occur in every selected collection subset under the active evidence rules. Geographic marks open their exact record IDs in Explore, and basket membership survives a change of working set. [Workspace design](../site/DESIGN.md#collection-workspace), [acceptance cases](testing.md#collection-workspace).

- **FR-12 Compare institutions.** A view starts from one real record and shows for each of its answers in how many institutions of the export it is the same. It tells for every institution whether its records say what, who, where and when, how they write it, whether they state what is meant and whether it is linked. Where and When can be asked together. (Proposal, agent, 2026-12-22.) [Rules](field-use-analysis.md), [design](../site/DESIGN.md#institutions).

### Non-functional requirements

- **NFR-01 Static.** The site runs from static files and serves its vendored libraries locally. The S2 demo runs on GitHub Pages. Hosting for the full OPEN collection workspace remains open. [Hosting decision](plan.md#open).
- **NFR-02 Scale.** The site stays fluid with all records of the material; rendering technology per [architecture.md](architecture.md#scale).
- **NFR-03 Repeatability.** The pipeline gives identical output on the same sample, with frozen lookups, temperature 0 and logged runs.
- **NFR-04 Rights.** Metadata are CC0; a preview image is shown only where the rights of the digital object allow it (table in [plan.md](plan.md#material)). Kulturpool, the institutions and DHinfra.at are named.
- **NFR-05 Accessibility.** Keyboard operation and a text equivalent for every view (skill `web-style`).

## Trust check

The CRASH focus area Trust asks that every result leads to its record and that generated statements are compared with the sources. The executable and judged checks are listed in [testing.md](testing.md); the measures they report are:

1. **Traceability.** Every point resolves to its record and to the statements that place and date it; values taken from metadata stand verbatim in the cited field.
2. **Origin shares.** Placed records by origin of their placement (institution, authority, rule, LLM), per provider and per pipeline stage.
3. **Faithfulness.** A judged sample per case group (LLM judges on the cluster, never the producing model: two for a rule value, one for an LLM value; [benchmark.md](benchmark.md), [data-model.md](data-model.md#judged-sample)) estimates how often rule and LLM values are supported by the record; reported as LLM judgements, never as confirmation.
4. **Repeatability.** As NFR-03.

## Epics and user stories

All personas and stories below are proposals of the agent (orchestrator, 2026-11-30), derived from the CRASH brief, the pitch and the human operator's decisions. None is adopted by researchers yet.

Personas:

- **Collection historian**: studies where and when objects of a kind or theme were made, across institutions.
- **Curator or data steward**: wants to see how the own institution's records appear in the aggregate and where their metadata are thin.
- **Network historian**: follows persons and correspondence over time and place.
- **Trust-minded reader**, such as a CRASH juror: wants to see why a point is where it is.

### Epic 1: Orientation in the holding

#### US-01 What the holding contains

*As a collection historian, I want to see at a glance how many records exist per collection, where and when they lie and how many lack place or date, so that I can judge what the holding can answer.*

Acceptance criterion: the time histogram and Undated action in Filters account for the dated and undated parts of the export. Explore exposes the object records behind those counts.

Status: proposal (agent, 2026-11-30)

Derivation: FR-06, FR-04; figures in [figures/](figures/).

#### US-02 One collection in context

*As a curator, I want to filter to my institution and see its records against all others, so that I can see where its metadata place and date objects and where they do not.*

Acceptance criterion: filtering to one collection updates map, time band and total count consistently, and the URL reproduces the view.

Status: proposal (agent, 2026-11-30)

Derivation: FR-06, FR-07.

### Epic 2: Places and time

#### US-03 Explore a place over time

*As a collection historian, I want to zoom from Europe into a city and its districts and see the records of each over time, so that I can compare places and periods.*

Acceptance criterion: zooming into Vienna splits its column into districts; a record that names only "Wien" stays as a distinct city-level mark.

Status: proposal (agent, 2026-11-30)

Derivation: FR-04, FR-08, `kp:within` in [data-model.md](data-model.md).

#### US-04 Uncertain dates

*As a collection historian, I want to see how precise a date is, so that I do not read a range of decades as a single year.*

Acceptance criterion: a record with a span longer than a decade shows its vertical line; the detail panel shows the original date string and the rule that read it.

Status: proposal (agent, 2026-11-30)

Derivation: FR-01, FR-04, [data.md](data.md) (Time).

### Epic 3: Trust and provenance

#### US-05 Why is this point here

*As a trust-minded reader, I want to open any point and see where its place and date come from and whether they were proposed by a rule or an LLM, so that I can judge how far to trust it.*

Acceptance criterion: for any placed record, the panel names origin, producer, source field and verbatim value of the placing statement and links the Kulturpool record; rule and LLM placements carry the proposal mark.

Status: proposal (agent, 2026-11-30)

Derivation: FR-05, Trust check 1.

#### US-06 Only what agents added

*As a trust-minded reader, I want to switch to a view that shows only rule- and LLM-made placements, so that I can see how much of the picture rests on them.*

Acceptance criterion: an origin filter shows only those placements, and the total count and the band report their share.

Status: proposal (agent, 2026-11-30)

Derivation: FR-05, FR-07, Trust check 2.

#### US-09 How often do proposals hold

*As a trust-minded reader, I want to see for each kind of rule and LLM value how often LLM judges other than the producing model find it supported by the record, so that I know how far an estimate reaches and that nothing in it is confirmed.*

Acceptance criterion: the LLM Lab view shows per case group the judges' verdicts, their agreement where a value had two judges, and the label "LLM judgement (estimate)"; no value changes its status because of a verdict.

Status: proposal (agent, 2026-11-30)

Derivation: plan.md › LLM judges, [benchmark.md](benchmark.md).

### Epic 4: Records without place

#### US-07 See the unplaced majority

*As a collection historian, I want to explore the records without a place by collection, object type or theme over time, so that most of the holding is not invisible.*

The local geographic cube places records by coordinates and catalogue date. Its camera controls are `3D`, `From above` and `Time axis`. The time axis follows the eligible dates in the active selection. Search bounds and the geographic year filter can narrow that range. [Geographic model](../site/workspace/geography-model.js), [filter resolution](../site/workspace/geography-options.js), [camera controls](../site/workspace/geography-controls.js).

The cube selector offers one full-size view at a time. Switching between `Places` and `Object types` retains the collection or search selection and the time window. Correspondence is retired as a grouping ([Cube grouping](plan.md#public-workspace-v1)). Each cube reports how many distinct selected objects it can display. Selecting a mark opens the contributing object IDs in Explore.

The local object-type prototype groups dated records by type and period and provides an `Undated` action. Each type should occupy a labelled area on a treemap floor that stays stable when the time window changes. Count a multi-typed object once in each applicable type and once in the selection total. Keep `Unclassified` available for objects without a mapped type. [Object-type cube](../site/workspace/category-cube.js).

For acceptance, open the same Albertina selection in both cubes. A dated drawing without an eligible place must be reachable through the drawing group. Verify the IDs behind a type and period against Explore, including intervals that cross a window boundary. Verify the undated subset separately.

Status (agent, 2026-12-01). Local prototype available. The acceptance checks above describe the intended coverage of the object-type view.

Derivation: FR-06, FR-07; parallel space-time cubes after Windhager et al.

### Epic 5: Relations

#### US-08 Follow a correspondence

*As a network historian, I want to select a writer of the Wienbibliothek letters and see addressees and letters over time, so that I can follow a correspondence.*

For the first relational prototype, place a selected writer and their correspondents on a network floor. Keep each person's position stable as the year range changes. Each directed edge represents letters from a writer to an addressee. Its height represents the letters' catalogue dating. Selecting an edge opens the contributing letters with the evidence for the two roles.

The local prototype uses three source readings. The separate role export supplies proposals, including records without usable dates. For acceptance of a graph-backed view, choose a person and period, follow one outgoing edge to the contributing catalogue records and check the proposed direction, distinct catalogue count, date role and identity evidence. Check a multi-recipient record and a bundle so that repeat edges preserve the count of distinct catalogue records. Make the creator proxy and other role evidence visible with the proposal. [Role proposals and counting unit](relations.md#participant-claims-and-the-counting-unit).

Status (agent, 2026-12-01, updated 2026-12-09). The correspondence floor was a local prototype and is retired as a cube grouping ([Cube grouping](plan.md#public-workspace-v1)). The role export stays separate from the workspace graph, and its roles keep their proposal status.

Derivation: FR-03, [relations.md](relations.md) (correspondence).

### Epic 6: How institutions describe

#### US-10 See what can be asked across all institutions

*As a researcher of metadata, I want to see for all institutions at once which questions their records answer and who says what an answer means, so that I can tell what a joint view in space and time can show.*

For acceptance, choose Where and When. The view states the number of institutions without any record that has both, and it agrees with [the table](field-use-analysis.md#findings). Then choose Where alone and compare whether its meaning is stated. The institutions without a stated role stand together.

#### US-11 Find the own institution

*As a museum curator, I want to open my institution and read how it writes its answers, with real examples and beside the others, so that I can see where the metadata say less than we know.*

For acceptance, choose an institution from the list. One of its objects appears with its answers, its square is marked in the figure, and every example opens the record in Kulturpool.

Status (agent, 2026-12-22). Both stories are proposals. The view is built and awaits the review of the human operator.

Derivation: FR-12.

## Range of functions

The local full OPEN workspace opens on Home. Collections selects the working set, Explore filters records and opens their evidence, and Map and Space-time cube display eligible objects. The geographic cube groups by place and the categorical cube by object type. Explore can filter proposals by field and method. When both methods are selected, the record must contain a single matching value with both kinds of evidence. The open card marks that value. [Current workspace design](../site/DESIGN.md#collection-workspace), [filter acceptance test](../tests/site/proposal-filter-browser.cjs).

The question Processing of Institutions shows, for every institution with openly licensed objects, for how many of them the tool can use the kind, person, place or time. The counts behind it separate values supplied by the institution, normalised by a rule, not assigned, added by a rule or an LLM as a proposal, stated as none, and missing. The fixture checks individual states. The [December S3 recount](journal.md#2026-12-09-count-the-provenance-view-over-the-open-holding) checks the aggregate under offline conditions ([design](../site/DESIGN.md#provenance-view), [checks](testing.md#provenance-counts)).

The table below records the earlier S2 pilot, its planned extensions and the view Institutions of the workspace.

| View | Purpose | Data basis | State |
|---|---|---|---|
| Start page (`site/index.html`, `site/shared/start.js`) | entry into the views of the whole holding, without a demo cube (plan.md › No demo) | site export | superseded by Home of the workspace, no address opens it |
| Map with time band (`site/geo/`) | places over time, semantic zooming, list of a selection | `data/graph/<sample>/` via the site export | built; Europe map and shared time scale in UI-02 |
| Cube view | the same selection with time as vertical axis | site export | the Space-time cube view (`site/geo/cube.js`); the start-page cube was removed with the demo |
| Explore (`site/explore/`) | collection chronology matrix, collection coverage, aligned decade distributions for two collections, and groups of undated and unplaced objects with source details | aggregate export, bin files and per-collection companions | S2 demo and local full OPEN export |
| Detail panel | provenance, source and licence of a record | record, statements | built; relations not yet shown |
| LLM Lab | benchmark runs, single cases and the judges' verdicts | run and judgement files of [benchmark.md](benchmark.md#run-files) | planned (LAB-01) |
| Categorial cube | all records by category over time | collection, `dcType`, subject | object-type cube in the local workspace (US-07) |
| Institutions (`site/houses/`) | how all institutions answer what, who, where and when | `site/houses/data.json`, all records | built, part of the workspace, awaiting review |
| Relational cube | persons and correspondence over time | relations | retired as a cube grouping (plan.md › Cube grouping); correspondence roles remain a separate export (US-08) |

The [site design](../site/DESIGN.md) describes current view and export behavior. The historical frontend handover is in [mission control](../mission-control/handover/).

## Limits to show

- In the public S2 demo, collection distributions are calculated within the [S2 sample](data.md#search-document-fields). The selection cap and aggregation rights filter limit comparisons across institutions.
- A plausible but wrong place, such as a homonym resolved to the wrong town, that the cube shows with confidence.
- Fields whose meaning differs by provider: a place in `spatial` can be a depicted place, a place of writing, a concert city or an exhibition venue.
- Dates whose precision differs between field and description.
- Records that lack an eligible place, usable date or both remain in Explore. The graph holds a reason for each missing date, which no view shows yet ([plan.md](plan.md#display-and-provenance)). A map or cube subset alone does not represent the scope of its collection.
