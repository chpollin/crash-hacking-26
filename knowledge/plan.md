---
title: Plan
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
  name: Plan template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/plan.md
related: [project, specification, journal, INDEX, pipeline, data-model, reconciliation, benchmark, relations]
---

# Plan

## Principles

Adopted by the human operator on 2026-11-30. Each principle answers a class of detail questions; a detail that follows from one is decided by the orchestrator and recorded in the journal, and the human operator can overrule it. The first four correspond to the jury criteria of the Trust focus area (Check, Clarity, Limits).

1. **Traceable.** Every point leads to its record, its holding institution, its source and its licence. Every place and time value names who made it, how, and from which wording, and a rerun produces the same graph. Only then can someone outside the project check any point.
2. **A proposal is not a confirmation.** Rules and LLMs propose. A statement is confirmed only by a person with knowledge of the material or by a rule the human operator has validated and adopted. A placement is as strong as the weakest link of statement, authority link and coordinate. Otherwise a machine passes off its own assumption as a fact.
3. **Keep the meaning.** The time axis shows the creation of the object; other times of the same object stand in the detail view. A place gets a specific role only where the provider's data show it. A coarse value stays coarse, as a span or as "somewhere in". A display more precise than its source claims more than the source says.
4. **Show gaps and uncertainty.** Explore includes records without a place or date. Every placement identifies its origin. Source and authority placements and rule-based name matches are visible by default. Readers can enable text-rule and model suggestions.
5. **Use what is allowed, and use it gently.** All metadata are used, images are shown by their own rights (Material, below). The nightly export is the source; the API serves checks only. Open data stay open when they are credited correctly and the infrastructure is not burdened.
6. **Measure before building.** Relations, rules and new sources enter only after they have been measured on the data. The work grows stepwise from a small checked sample to a large one. A small checked state convinces more than a large unchecked one.

In practice, principle 6 means: understand the data before fixing place roles, time semantics and relation types. Every processing step is first developed on a small sample and extended stepwise, in the stage order of [pipeline.md](pipeline.md), over the sample stages below.

## Material

Every Kulturpool record is material. Kulturpool publishes the metadata of every record under CC0, so place, time, title and relations of all records may be used, analysed and published. The rights of the digital object decide only whether its image is shown.

| Rights of the image (`isShownBy`, else the `object` thumbnail, else the aggregation) | Image in the site | Condition |
|---|---|---|
| Public Domain Mark, CC0 | shown | none |
| CC BY, CC BY-SA | shown | attribution line |
| CC BY-NC, CC BY-NC-SA | shown | attribution line; the project is non-commercial |
| CC BY-ND, CC BY-NC-ND | shown unchanged as delivered (thumbnail) | attribution line; no cropping, overlay or other adaptation |
| rightsstatements NoC-NC | shown | the project is non-commercial |
| rightsstatements InC, InC-EDU, NKC, other or missing | not shown | link to the institution's page only |

Every data point carries its source and licence: the Kulturpool identifier, the holding institution, the link to the object at the institution (`isShownAt`), the metadata licence (CC0), the rights of the image with their URI, and for CC licences the attribution line. A record without a source link or without a rights statement fails stage 7. This reading of "everything that is allowed" is the orchestrator's (2026-11-30); the human operator can narrow it.

The sample stages below are built from the records OPEN by aggregation rights so far (`data/samples/`), which the pipeline reads; `scripts/sample.py --all` builds the same stage names over every record (`data/samples_all/`, analysis name A3). The pipeline grows to all records stage by stage (principle 6).

## Sample stages

S1 is contained in S2 and S2 in S3, so results stay comparable across steps; S0, the Graz Museum records OPEN by aggregation rights, stands apart as the dense reference slice (S1 holds only 30 of its records).

| Stage | Content | Purpose |
|---|---|---|
| S0 | Graz Museum, all OPEN records | end-to-end test on a dense, well-described collection |
| S1 | up to 30 OPEN records per provider | inventory of place, time and relation patterns |
| S2 | up to 300 OPEN records per provider | fill rates, error rates, tuning, LLM tokens per record |
| S3 | all OPEN records | full run |

Selection is deterministic: within each provider, records are ordered by the SHA-256 of their Kulturpool id, and a stage takes the first n. `scripts/sample.py` builds the stages from the nightly export into `data/samples/`. The sizes of the stages in the export of 26 November 2026 are in [data.md](data.md#sample-stage-sizes).

## Decisions

The register of decisions of the human operator. Each entry is dated; the journal records how they came about. Rows are grouped by topic. A row that a later row supersedes or refines stays in the register, and its last column names that row.

### CRASH paper

| Date | Subject | Decision | Later row |
|---|---|---|---|
| 2026-12-12 | Study design | Study the Kulturpool holding and field meanings first, starting with dates. Compare agent-assisted workflows, graph modelling and reconciliation on fixed inputs. Check what changes for exploration and which enrichments readers can inspect. Evaluate coverage and scholarly justification separately. Use Findbuch as a bounded comparison and curate the evidence alongside the blog and paper. | |
| 2026-12-12 | Interface study | Use the graph to compare exploratory interfaces with switchable catalogue, interpretation and enrichment layers. Keep the origin of each claim inspectable. Document how agentic coding affects the practical work of building and checking alternatives. See the [experiment](#interface-experiment). | |
| 2026-12-22 | Subject of the paper | The metadata themselves: how they are modelled, normalised and enriched, and with which uncertainty. The analysis describes patterns in the recorded values and leaves open whether a statement is correct. | |
| 2026-12-22 | Whole export | Analyse the fields of all records and all institutions, and show the result in a view for exploration built on principles of information visualisation. [Analysis](field-use-analysis.md). | |

### Public workspace V1

| Date | Subject | Decision | Later row |
|---|---|---|---|
| 2026-12-01 | Public release scope | Publish all 35 collections in the full OPEN export (770,175 objects in the verified build). The interface can stay on GitHub Pages and load the versioned export from a separate data host. | |
| 2026-12-01 | Local acceptance | Use a separate local preview of the full OPEN candidate for desktop review. Defer the public data upload and host selection until after this review. | |
| 2026-12-01 | Correspondence role proposals | Keep technically verified writer and addressee proposals labelled as proposals. The data operator records that no scholarly confirmation round is planned for this export. | |
| 2026-12-01 | Historical itinerary | Give the source-based Charlemagne itinerary its own page. Distinguish the date of the historical event from the catalogue date of a later depiction. | Itineraries in workspace views |
| 2026-12-01 | Itineraries in workspace views | Load the historical example within Map and Space-time cube. Keep the selected station when changing view and offer a return to the collection data. | |
| 2026-12-01 | Geographic entry state | Start the map with evidenced place roles. Offer an explicit action to include place suggestions with an unresolved role and show the affected object count for the active selection. | Visible place layers |
| 2026-12-01 | Visible place layers | Show all available place roles for new geographic selections in Map and Cube. Identify proposals and places with unresolved roles in the legend. Readers can switch layers independently. Preserve explicit filters in existing links. | |
| 2026-12-01 | Cube grouping | Offer places and object types. Retire correspondence as a grouping. Existing links retain the collection selection. | |
| 2026-12-01 | Presentation entry | Keep “Vienna through time in the Wienbibliothek” as the sole example on Home. The cube logo links to Home and the project title appears in the introduction. | |
| 2026-12-01 | Explore proposal filter | Filter places and datings by rule, model or both methods on the same value. Show the matching value in its record card. | |

### Material and rights

| Date | Subject | Decision | Later row |
|---|---|---|---|
| 2026-11-30 | Material | Only records with an openly licensed digital object (OPEN: Public Domain, CC0). Superseded by the widening below. | superseded by Material, widened |
| 2026-11-30 | Material, widened | Records under CC BY-NC may be used as well. Read by the orchestrator as admitting the Creative Commons licences without a no-derivatives clause (CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA) next to OPEN; the mode `--licensed` that built it was removed later. Superseded by Material, all. | superseded by Material, all |
| 2026-11-30 | Material, all | Everything that is allowed: every record (metadata CC0), images by the rights of the image per the table under Material; every data point linked to its source and licensed. Supersedes the widening to CC licences without ND. | |
| 2026-11-30 | Source | The Kulturpool nightly export is the source; the search API serves checks. | |
| 2026-11-30 | API load | The Kulturpool API is used sparingly: the export and local data first, API calls only for checks, sequential with pauses, never in parallel bursts. | |

### Data and modelling

| Date | Subject | Decision | Later row |
|---|---|---|---|
| 2026-11-30 | Specimens | OÖ Landes-Kultur specimens stay in the graph and are filtered out of the cube by default. | |
| 2026-11-30 | What a value concerns | Every place and time value records what it concerns: the object itself, a depicted or described object, a person, or provenance. Only values that concern the object place it in the cube, and the depicted place of what the object shows (the street in a photograph); the others stand in the detail view. | |
| 2026-11-30 | Relations and persons | The relation set follows the relation set of [relations.md](relations.md#relation-set); persons become graph entities, joined through the GND URIs institutions deliver. | |
| 2026-11-30 | Provenance standard | PROV-O and W3C Web Annotation after the pattern of Klawiter-Rescue, with SHACL shapes and a SPARQL check of every quotation ([data-model.md](data-model.md#provenance-in-prov-o-and-web-annotation)). | |
| 2026-11-30 | Storage | The graph in shards per institution with a manifest and an id index; build and checks shard by shard ([data-model.md](data-model.md#storage)); the site export in tiles loaded on demand. | |

### Places and time

| Date | Subject | Decision | Later row |
|---|---|---|---|
| 2026-11-30 | Placement | The finest place with authority coordinates positions a record, also when an LLM proposed it. Every statement records how it was made (origin, producer, run, verbatim span, status), and the cube marks LLM-made placements visibly. | refined by Placement origin and What a value concerns; LLM placements retain proposal status. For workspace display see Visible place layers. |
| 2026-11-30 | Placement origin | The coordinate counts in the weakest-origin chain (statement, link, coordinate). Since every coordinate comes from an authority record, no placement has origin `institution`; the strongest placement origin is `authority`. Whether the institution delivered the place statement or the authority link stays visible as statement and link origin. | |
| 2026-11-30 | Time axis | A record stands at the begin year of its span; the span is drawn as a vertical line. | |
| 2026-11-30 | Reproductions | The print or reproduction date places the object; the depicted or original state stands in the detail view. | |
| 2026-11-30 | Publication places | Places a provider uses as publication places (Wienbibliothek) get the role `kp:publicationPlace` and their own switchable layer. Refined by Place roles below (also Franziskanerkloster Graz). | refined by Place roles |
| 2026-11-30 | Place roles | Publication place for Wienbibliothek and Franziskanerkloster Graz; every other place without a documented role is `kp:place` until the benchmark shows that a role can be recognised reliably. | |
| 2026-11-30 | Reconciliation of all places | Every distinct place label of every record is reconciled once, through one fixed cascade (institution authority link, unique GND name, region rule, Wikidata, rest), each label logged with its tier or the reason it stays open; a report per run gives the resolved share by labels and by records, per tier and provider, GND–Wikidata agreement and precision per tier; an LLM only for the rest, measured in the benchmark ([reconciliation.md](reconciliation.md)). | |

### LLM and benchmark

| Date | Subject | Decision | Later row |
|---|---|---|---|
| 2026-11-30 | Cluster | Set up after place cleaning, reconciliation and the gazetteer step run on S1 and S2; until then the LLM step runs dry. | |
| 2026-11-30 | LLM benchmark | LLM work is measured against a gold standard the human operator annotates (about 20 records per case group), which is also Trust check 3. One prompt per task (places in text, times in text, the two combined, role of a place field, choice among authority candidates, complex date strings), each compared with its deterministic alternative; models deepseek-v4.1-flash and glm-5.3-flash, thinking off unless the benchmark shows a gain. A view "LLM-Labor" shows the runs and serves the annotation. | gold-standard part superseded by LLM judges (no annotation); the prompt list, the comparison with the deterministic alternative and the models still hold ([benchmark.md](benchmark.md)) |
| 2026-11-30 | LLM judges | There is no human gold standard. Samples of rule and LLM values are judged by LLMs on the DHinfra cluster (LLM as a judge): a judge model other than the model that produced the value, the record text as evidence, verdicts supported, unsupported or contradicted, agreement between two judges reported. The verdicts are estimates labelled as LLM judgements; they confirm nothing, so every rule and LLM value stays a proposal and no rule is adopted as confirming (principle 2). | applied with the two cluster models: a rule value gets both as judges; an LLM value only the model that did not produce it; a value both models produced has no independent judge and is reported without a verdict; judge agreement is therefore computed on rule values only. Sample size and its unit are defined once in [benchmark.md](benchmark.md) (orchestrator, 2026-11-30, from the fresh-context review of the backend documents) |

### Display and design

| Date | Subject | Decision | Later row |
|---|---|---|---|
| 2026-11-30 | Map | Central Europe, extendable to Europe; places outside are compressed towards the edge. | superseded by Europe map |
| 2026-11-30 | Records without place | Part of the result, with their own view next to the map and their time distribution. | superseded by Explore |
| 2026-11-30 | Explore | Map, Space-time cube and Explore are the three entry points. Explore brings the former List and Without place views together. Collection comparisons belong in Explore. Active filters and the time histogram belong in Filters. The cube opens on Europe from 1400 onward and can include earlier years. | Retained for the earlier site and historical routes. Collection workspace below governs the new views. |
| 2026-11-30 | Geographic marks and collection distributions | Draw each geographic group once with a neutral count-scaled mark. Readers can inspect placement sources in the filters and record details. Explore shows the distribution of collection records over time and exposes undated objects alongside them. | |
| 2026-11-30 | Design | Variant B (map with time band) with C's composition bar and dashed proposal ring. | superseded by Counts and No demo |
| 2026-11-30 | Colours | Origin is encoded by hue in cube, figures and slides: institution dark ink, authority blue `#2a78d6`, rule aqua `#1baf7a` with hatching, LLM orange `#eb6834`, without place light-grey outline, open for LLM orange dashed outline. Licence classes as steps of one green; quantities and ordered classes (completeness, precision, granularity, counts) as steps of one violet, placeholders and missing values in light grey; time and collections without hue (amended the same day: every figure in colour). Light mode validated for colour-vision deficiency (all pairs); dark mode still to validate. Supersedes the grey scheme of FIGURES-02. | dark mode validated by frontend (b322859, palette test) |
| 2026-11-30 | Time scale | Band and cube share one compressed scale; the cube's height is the range chosen in the band, by default the dense core of the data, older records as "› N früher" stacks. | |
| 2026-11-30 | Counts | One total "N von M" in the chip line with a tooltip listing what the filters hide; part counts only where their part is (band halves, undated block, facets); chips read "− …" / "+ …" for removed or added origins. | |
| 2026-11-30 | Base map | The window is limited to the data extent; places outside get edge markers. A world map can follow later; this part is frontend's choice where the human operator did not choose. | superseded by Europe map |
| 2026-11-30 | Europe map | The map and the floor of the cube in the main view show the whole of Europe; places outside Europe get edge markers. | start-page part superseded by No demo |
| 2026-11-30 | No demo | The start page carries no demo cube of a single collection; the views of the whole holding are the entry. | Presentation entry |
| 2026-11-30 | Language | Use English for the interface, project-authored documentation and generated displays. Keep source wording, proper names and attributed quotations as supplied. New links use English URL parameters, and existing German links remain readable. | |
| 2026-11-30 | Interface copy | Do not use the middle dot in project-authored interface text. Use sentence structure, separate fields or line breaks according to what the reader needs to distinguish. | |
| 2026-11-30 | Collection workspace | Collections is the default entry, alongside Map, Space-time cube and Explorer. All three result views use one applied set of Kulturpool IDs. A multi-collection connection requires a key shared by every selected subset. Record-level assertion and identity status govern eligibility. The basket persists across working sets. Keep historical links readable. | [Site design](../site/DESIGN.md#collection-workspace) and [acceptance cases](testing.md#collection-workspace). Default entry superseded by Home ([Local acceptance](#public-workspace-v1)). |
| 2026-12-09 | Name and purpose | “Space Time (Kulturpool) Cube” names the whole tool, a web application with a knowledge graph and several views, of which the space-time cube is the main view. The tool serves the exploration of the Kulturpool records. Paper and blog article are developed in a separate repository. | One tool |
| 2026-12-09 | Provenance as a picture | The Provenance view was to be less heavy in text. It became a mosaic in answer to this. [Feedback](../site/DESIGN.md#operator-feedback). | Superseded on 23 December 2026, the view is removed. |
| 2026-12-21 | Regional cube | The early English interface is the reference for the new local main edition under `development/`. [Journal](journal.md#2026-12-21-regional-cube-based-on-the-early-english-edition). | |
| 2026-12-22 | One tool | The cube of the hackathon and the later work on the metadata belong in one tool, the latter as a further view. Institutions is this view, and the page Date shapes was retired. [Journal](journal.md#2026-12-22-one-tool-with-the-cube-and-the-comparison-of-institutions). | |
| 2026-12-23 | Provenance removed | The view Provenance goes, because it was not understood and did not look good. Its counts stay and appear under Processing in Institutions. Relayed by the coordinating session. [Journal](journal.md#2026-12-23-provenance-removed-and-institutions-with-less-text). | |

### Organisation

| Date | Subject | Decision | Later row |
|---|---|---|---|
| 2026-11-30 | Repository | Public at `chpollin/crash-hacking-26`; pushing stays with the human operator. | |
| 2026-11-30 | Principles | The six principles under Principles are adopted; details that follow from them are decided by the orchestrator. | |
| 2026-11-30 | Templates | The Second Brain and Grounded Vault templates stay in `templates/` in the public repository, untouched, with their own licence files. | |

## Interface experiment

Which connections can readers discover when they can switch knowledge layers, and can they still distinguish supplied values from assigned roles and proposed links? How much work does agentic coding require to produce each tested alternative?

### Comparison

Freeze the graph, workspace export, record IDs, query, filters and viewport. Preserve the [current card](../site/DESIGN.md) as a reference. Compare two experimental layouts with identical controls and evidence. One separates the layers into sections. The other places each interpretation or link next to the catalogue value. Compare layouts at equal layer settings, then vary the layers within each layout. Keep the result set fixed and the selected record open. Record any dependency between layers.

- Catalogue shows supplied fields and wording. Interpretation adds project mappings such as a date role. Enrichment adds external matches or additional claims. Classify each claim by what it adds. Record the producer, including an AI agent where applicable, and review status separately.
- Start with Catalogue visible. The [assigned study links](testing.md#local-evidence-pilot) open all layers. Readers can switch layers independently and reset to Catalogue alone. If the source layer is hidden, keep provenance accessible beside every derived claim. Pair colour with a labelled symbol. Support touch and keyboard access to the field, original text, rule or authority, run and status where available. Mark missing evidence explicitly.
- Keep the original record and Kulturpool directly accessible. Attach rights to the material they cover. Offer the JSON evidence for download. Omit empty rule results from the reading view.

### Tasks and evidence

Use the [Kulm case](../analysis/date-evidence-2026-12-12.md). Ask which year the catalogue supplies, who assigns the creation role and whether the record establishes that the object was created in 1822. Catalogue alone should show date 1822 and temporal 1822–1828. Interpretation should identify the mapping behind Created. Neither field independently confirms the event.

Use the [Basel pair](testing.md#local-evidence-pilot) for the shared identifier and the qualified depiction of Alexandria in the print. Ask which records share a place identifier and whether the institution supplied the link. Check that hiding enrichment removes the added link and that an unresolved label never appears confirmed. If the export lacks a case, record the gap and defer that comparison.

Check displayed values and roles against the source and graph first. For reader sessions alternate layout order and use comparable cases to limit learning effects. Record correct answers, mistaken attributions, missed links and steps to reach evidence by task and condition. Keep walkthroughs and automated checks separate from observations of readers.

### Agentic coding

Start each layout from the same revision and shared controls. Keep the brief, agent and model version, prompts, diffs, failed attempts, human corrections and checks. Record elapsed build time, active human time and review time separately through the same acceptance checks, including abandoned variants. Report which changes reused existing components. These observations document feasibility in this project. A claim of time saved requires a comparable implementation without agent assistance.

## Collections and Search

Collections opens the institution grid directly. Explore searches the chosen collections or the full release. The later Presentation entry decision gives Home its own introduction and cube example. The [implementation plan](collections-search-plan.md) defines the acceptance tasks. The [workspace design](../site/DESIGN.md#collection-workspace) describes how the views share a selection.

## Milestones for the stable S2 demo

Four milestones stabilised the S2 demo on 30 November 2026, a reproducible baseline, trust and selection, a readable map and the release candidate. Each was completed, and its acceptance evidence stands in the journal: [baseline](journal.md#2026-11-30-reproduce-the-s2-demo-from-its-release-baseline), [selection and provenance](journal.md#2026-11-30-verify-selection-and-placement-provenance-for-milestone-2), [readable map](journal.md#2026-11-30-verify-the-readable-map-for-milestone-3) and the [release record](journal.md#2026-11-30-publish-the-verified-s2-milestone). The milestone table with its acceptance criteria stands in this document at commit `0a19135`. Use the [workspace acceptance cases](testing.md#collection-workspace) for the later local interface.

## Open

### Desktop release

- Select the data host for the public full OPEN export and test delivery from the GitHub Pages interface. Verify cross-origin access, compression and cold-load performance for a broad search and a single object. [Export sizes](testing.md#local-workspace-export-size) and the [delivery preflight](testing.md#public-v1-delivery-preflight-1-december-2026) give the measured files.
- Review the desktop collection workspace with the human operator. Existing checks cover the selection and provenance cases. Mobile review is deferred. Earlier interface questions remain in the [site design](../site/DESIGN.md#open-points). [Workspace acceptance cases](testing.md#collection-workspace).
- Measure network transfer and redraw costs for large working sets on the chosen host. The local browser run provides the Map and Space-time cube baseline. [S3 desktop measurements](testing.md#s3-desktop-workspace-measurements).

### Display and provenance

Each point below was checked against the documents and the code on 9 December 2026.

- Show the date-gap reason. Every record without a primary time span carries one of four reasons in the graph (`kp:dateGap`, [data-model.md](data-model.md#record)), and the workspace export passes it on (`site/build_workspace.py`). No view reads it, so Explore lists undated records without saying why they are undated. The design review of 30 November recorded the same gap for the earlier interface ([journal](journal.md#2026-11-30-design-review-and-close-of-the-operator-collaboration)).
- Show the source field of a date. For the primary dating the record card shows the year, its role, origin and status and the catalogue wording, but not the field the span was read from (`datingSummary` in `site/workspace/record-detail.js`). The same field means different dates at different providers ([data.md](data.md#conflicts-between-date-fields)), and [US-04](specification.md#us-04-uncertain-dates) asks for the original string and the rule that read it.
- Compare the screen with the graph. The [local pilot](testing.md#local-evidence-pilot) checks selected statements in separate layouts. The [regular Explore checks](testing.md#source-attribution) cover two records. A direct, systematic comparison with the graph remains open ([testing.md](testing.md#what-is-deliberately-not-checked)). The display and provenance errors recorded on 30 November were found by fresh-context reviews and independent recounts ([design review](journal.md#2026-11-30-design-review-and-close-of-the-operator-collaboration), [milestone 2](journal.md#2026-11-30-verify-selection-and-placement-provenance-for-milestone-2)).
- Carry the reason for an unresolved place into the graph. Stage 4 writes why a place label stays unresolved only to its working files `unresolved.jsonl` and `resolution.json` ([reconciliation.md](reconciliation.md#cascade)). The place entity in the graph carries no reason (`_unresolved` in `pipeline/reconcile.py`). A statement for it needs a change of the [data contract](data-model.md#entities).
- Decide how a country-level place is drawn. `site/DESIGN.md` still lists, for the earlier interface, that a country unit is drawn as a disc at its centroid ([design gaps](../site/DESIGN.md#design-gaps)). The workspace groups records by place ID without reading granularity (`site/workspace/geography-model.js`), which as a reading of the code means that a record whose finest place is a country stands at that country's authority coordinate like a town. Principle 3 asks that a coarse value stays coarse ([Principles](#principles)).
- Obtain the first confirmations. No stage can set the status `confirmed`. The producer register knows the person producer `person:operator`, but no stage emits it, and no rule is adopted as confirming (`ADOPTED_RULES` in `schema/producers.py`). Every rule and LLM value therefore stays a proposal. The twelve type and place-role pilot cases are prepared for a person's review ([board](../mission-control/board.md#integrated-local-workspace-1-december-2026)), and no confirmation round is planned for the correspondence role export ([decision](#public-workspace-v1)).

- The [offline S3 recount](testing.md#provenance-counts) agreed with the December aggregate. A comparison with the matching authority cache remains open. Kulturpool's `dateMin` as a date producer, per-cell drilldowns and the reason for an unresolved place are open extensions ([site design](../site/DESIGN.md#provenance-view)).

### Source curation

- Review entity typing in the source records by provider. Workspace person connections require a source authority URI and explicit person typing or biographical evidence. Review how much this evidence covers before considering any additional source rule. [Entity evidence](data.md#entities-and-linking-fields), [person projection](../site/workspace_people.py).
- Content acceptance of [data.md](data.md) and [api.md](api.md).
- Review the [unmapped object types](data.md#object-types-in-the-open-workspace) in Albertina, Wien Museum and MAK. These three providers account for three quarters of records with undetermined type in the OPEN workspace.
- Review the existing [personas and user stories](specification.md#epics-and-user-stories) with collection researchers.
- Decide the scope of further live cluster runs after the two frozen S2 runs. [S2 replay](pipeline.md#rebuild-the-expanded-s2-site).
- A refinement of the place roles by collection type, which backend will propose after a sample check; until then the decided default (Place roles) stays.

### Research proposals for later milestones

- Try other cube floors, such as collection tiles or object type by origin, once a research question and source fields support that comparison.
- Assess the proposed holding-wide overview, point cloud and columns over Europe against questions that the existing workspace leaves unanswered.
- Decide whether themes and periods should become graph entities and whether the full nightly holding needs a different storage and provenance model. [Graph storage](data-model.md#storage).
