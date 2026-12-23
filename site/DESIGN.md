# Site design

Space Time ([Kulturpool](https://kulturpool.at/)) Cube lets a researcher choose museum objects, examine their catalogue records and trace them across space and time. Collections, Explore, Map, Space-time cube and Provenance follow a chosen set of openly licensed objects. Institutions compares all institutions of the export by the way they describe their objects. The local full OPEN workspace and the published historical pilot have different data and interfaces. [Project decisions](../knowledge/plan.md#decisions) and [release evidence](../knowledge/testing.md#collection-workspace).

## Local retrospective

The [local builder](../development/build.py) produces the retrospective outside the public site. The German and English prototypes use the published pilot records. The version menu preserves a selected record where both editions understand its placement. The combined cube and the published pilot share the full query. The December collections, the Basel example and the offline geographic subset have separate selections.

The regional edition opens on Central Europe with the full time range. Europe widens the extent and Home restores the regional window. The previous combined edition opens on Europe and limits the cube to dates from 1400. Use Defaults to restore the initial settings of the selected cube.

The regional edition restores the early camera proportions, collection list, visible desktop search and place evidence on closed cards. The mark area scale stays fixed across filter changes. The maximum radius is smaller on narrow screens. The legend uses the same function as the map and cube. A blue centre and outline represent a catalogue authority link. Green rings show rule-based matches, with a dotted outline for a name found in text. A dashed orange ring marks a model proposal. A mark may combine several origins.

The histogram uses one scale for dated records with and without a place. Its buttons give undated counts separately. Selecting a decade with the keyboard exposes both counts before the time filter. The lower half opens dated records without places. The Without place navigation entry includes undated records where the selection permits them.

#
- 2026-12-22, on the first version of this view, via coordinator, verbatim: "das ist zu viel text oder? udn ich kenen mich ehrlich egsagt ncith wirjklich aus". The researcher had marked the heading "92 von 178 Häusern beantworten meist zwei der vier Fragen", the sentence on the squares, the number of objects and the row of percentages. Rules: 7 (one number per screen), 42 (overviews the tasks need). Status: rebuilt around one object, awaiting review.

## Operator feedback

- 2026-12-21, “nimm die zweite fassung als grundlage und integriere die verbesserungen. ich will dann wieder alle versionen vergleichen können.” Preserve access to earlier comparisons and keep the evidence visible while browsing. Implemented for local review.

- 2026-12-21, “auch die kombinierte hauptfassung. ich will dann alle versionen selber ausprobieren können.” The local comparison implements the requested combination. Review the same object across versions and check whether the source of the place is legible in the cube. Human review remains open.

## Collection workspace

### Decisions from interface reviews

| Area | Behaviour to preserve during changes |
|---|---|
| Navigation | The logo opens Home. Collections opens the institution grid immediately. Explore, Map and Cube follow the chosen collections and object types. Starting a new selection clears the previous example’s search and dates. Browser Back restores the previous context. |
| Home and examples | Keep the image cube. Map and Cube open with a named example while nothing is selected, and every selection takes its place. The map starts with Central Europe for the example, because its few distant places would make a window around all points wider than Europe. Preserve the distinction between historical events and the dates of museum objects depicting them. |
| Visual hierarchy | The header uses the cube logo as the Home link. The project title and Kulturpool link appear in the Home introduction. Burgundy identifies interactive elements. Omit middle-dot separators, decorative rules and borders around examples. Allow short controls to share a row on desktop and wrap at phone widths. The desktop has priority. On a phone the header takes one row, and a menu button that names the open view unfolds the other views. |
| Collections and Explore | State which records are selected, the denominator for each count, and the active search scope. A collection whose records are all unclassified offers no choice of types. Use plain language for data coverage. Keep the sort controls reachable and align autocomplete counts with the resulting object set. |
| Objects and Saved | Use the same bookmark action on records and groups. Show an eligible image, attribution, source and key metadata on selection. Give icons accessible names, keyboard focus and tooltips. Preserve access to the original record and detailed evidence. |
| Map and Cube | Keep the geographic frame visible when no objects qualify. Show the selected scope, active roles and plotted object count. Distinguish an inferred place from a confirmed role. Mark catalogue ranges and distinguish undated objects. Connect points only when the data support the relationship. |

### Current behaviour

Explore can filter the active collection selection or search results by proposed places and datings. The control “Values added by a rule or a language model (LLM)” explains the abbreviation where it first appears and distinguishes rule-based matches, model proposals and values for which both methods contributed a proposal. A place statement and its proposed authority match can contribute to the same value. When a record opens, its card identifies each matching value.

The map includes geocoded catalogue places whose role is unspecified. The unknown-role layer distinguishes recorded and proposed evidence. Options reports distinct objects for each kind of evidence. A catalogue-year filter includes intervals that overlap the requested years. Without a year filter the map also includes undated objects. Neither the place reference nor the object's catalogue date alone establishes a biographical event.

The cube groups catalogue objects by places or object types. Older correspondence links reopen the selected collections in the standard cube.

Home opens with the Charlemagne image cube and a search field with three example searches, a place, a word from titles and a person. Method, rights and credits follow. The navigation leads to the other views. Institutions was added after the hackathon and counts how all institutions describe their objects, including those without an open licence.

Without a selection, Map and Cube show the Volkskundemuseum Wien, named as an example, with a button that opens Collections. The address and the selection stay empty, so Explore and Collections do not inherit the example. The Volkskundemuseum fills both views and loads in about a third of the time of the Wienbibliothek ([load times](../knowledge/testing.md#example-collection)). A build without coordinates for it takes the collection with the most objects to draw. Test data and builds without any drawable object keep the empty state. [Example](workspace/presentation-examples.js).

A collection card names the institution, the number of its records, how many of them have both a place with coordinates and a year, and its object types. How completely an institution fills each field is shown in Institutions. The Collections navigation link opens the institution grid directly. The header logo returns home.

The cube draws on 38 selected records from five institutions. The catalogue connects 37 works to Charlemagne through their titles and one through its subject field. For the devotional print of St Utto, that subject entry is the evidence for inclusion. Height represents the catalogue dating of the object, using the midpoint for a range. Horizontal spacing keeps the images selectable as the cube turns. Six undated works remain accessible through the work picker. Each selection links back to its source and image rights. [Image catalogue](workspace/charlemagne-works.json).

A collection checkbox selects all its objects. Individual type controls select the union of those types. A mixed checkbox identifies a partial collection. Objects can have several types.

A line above the cards says what a tick does, and a search finds a card by name. Once something is ticked, the bar with the selection and its actions stays at the top while the cards scroll, because a tick far down the list otherwise shows no effect.

Opening the selection applies it. Direct navigation from Collections to Explore, Map or Space-time cube also carries the current draft. An optional comparison selects keys shared by all participating subsets. Geographic keys require an identified place and an explicit shared role. Person keys use authority identifiers. Period comparisons use an inclusive window and dating role. Both a claim and its identity link must qualify. [Selection rules](workspace/selection.js).

### Shared catalogue records

The selected-place detail lists other plotted places with at least one of the selected catalogue records. Each count is the intersection of distinct object IDs in the active filters, using the selected group or collection segment. Opening the list draws dashed lines from that place to its visible neighbours, on the floor in the Cube. Each row opens just those shared records in Explore.

The Revolution search in the local full OPEN build `22fa4ac4305126b9c6c6ec56` returns 2,656 Wienbibliothek objects, of which 2,530 plot at 39 places under the publication-place filter. The current build with the export of 8 December 2026, `33da7d99374a9805d9390283`, plots 2,090 of the 2,656, all at Wien, because it has no coordinates for the other places. The following counts belong to the earlier build. There are 289 distinct records at two or more of these places, yielding 69 unordered place pairs. Wien and Österreich share 167 records, Wien and Ungarn share 22, and Wien and Prag share eight. The Prague broadside `3f95aaa5-791f-4a39-948d-b862babd5712` includes `[Wien]`, `Prag` and `Wien` in the original spatial field. The title names the shelling of Prague. The lines show catalogue co-occurrence. The publication-place filter uses the pipeline's role assignment, which derives the role for this record from the provider's spatial field.

### Object search

The bookmark saves an object by Kulturpool ID. On a group it saves the remaining members. A filled bookmark identifies a fully saved object or group and offers removal. The bookmark in the navigation opens Saved, in German Gemerkt, and shows its unique object count. Saved objects persist in the same browser. Researchers can inspect and filter the list or download all saved objects as CSV with titles, collections, types, dates, identifiers and object links.

Explore supports release-wide retrieval and searching within a working set. The query searches identifiers, titles, names, subjects and descriptions. Name variants can resolve to the same query. Ranked hits show the matched excerpt when the title does not explain the result. Result facets and geographic actions use the same search scope. An object opens inline and can be saved by its Kulturpool ID. Browser history and older Search and Explorer links preserve the relevant context. [Routes](workspace/routes.js) and [desktop acceptance](../tests/site/search-browser.cjs).

Map circles group objects by canonical place. Circle area follows the unique object count, with a minimum visible radius. Sectors distinguish place roles. Map and Cube share the same legend, eligibility options and evidence display. "Place mentioned, reason not given" names an unknown place role in the legend, the tooltip and the panel. A dashed outline means "Added by this tool, unchecked". The info button of the legend explains the marks. An arrow at the edge counts the places outside the picture and lists them, and on a phone one button stands for all arrows.

In the Cube a scale of years stands beside one column and carries the name of its place. It is the place under the pointer, else the chosen one, else the one with the most objects. The axis at the edge alone misleads, because the tilted drawing puts a dot at the height of an earlier year. A cloud of dots is translucent, while a few dots keep the full colour of their role, and those of other places step back while a place is chosen. Opening a geographic group supplies its underlying IDs to Explore. A saved object survives a change of search or collection. A record without eligible geography remains available in Explore. [Geographic options](workspace/geography-options.js), [legend](workspace/geography-controls.js), [evidence display](workspace/geography-evidence.js).

The geographic cube fits its time axis to the catalogue dates of the visible selection. Explore’s search years and any additional Cube year limits determine which parts of an interval are visible. The object details retain the original catalogue interval. A selection dated to a single year shares one labelled time plane. The [Vienna 1848 presentation case](../knowledge/data.md#vienna-publication-places-18401855) uses a wider year range to show the concentration at Wien. The [Revolution search](../knowledge/testing.md#integrated-local-full-open-checks) uses a text query and a single year. Some titles mention individual days. A day plotted as an event requires separate evidence.

## Charlemagne’s journey to Rome

The itinerary deep link loads five historical events into the workspace Map. The Space-time cube presents the same selected event on its time axis. Direct links identify the dataset and selected station. Mainz, Ravenna, Ancona and Rome trace the journey to the imperial coronation in 800. The source distinguishes the order of the stations from their possible dates.

Select an event on the figure or in the ordered station list to read the source summary. The coronation links a later MAK photograph through its exact Kulturpool ID. Its catalogue date and image rights belong to the photograph. The historical dates, date bounds and Regesta Imperii references are in [the itinerary data](itinerary/charlemagne.js). Ravenna's plotting window follows the order of the surrounding entries. It represents the available dating window for the reported stay.

A separate reference search in the full OPEN workspace maps Wienbibliothek records matching “Revolution” whose catalogue interval intersects 1848. The publication-place filter uses the collection’s mapped spatial field. A record can mention a second place in that field. Inspect the original record before interpreting a point as the place of printing or the site of an event. [Reproducible comparison](../analysis/named_correspondence_places.mjs).

## Proposed project-wide redesign

### Follow the same objects

Make the scope of each action visible at the point of use. For example, searching the release for Karl der Große, choosing Albertina and refining to Print gives three different sets. Opening the map should answer how many objects from the last set have eligible geographic evidence. Opening a mark should reveal the exact records behind that count. Going back should recover the query, filters and position. A researcher can then follow an aggregate all the way to its catalogue evidence.

| Surface | Principal decision | Proposed presentation |
|---|---|---|
| Collections | Which holdings should I use? | Keep comparable, equal-height cards per row with name, number of records, records that can be shown by place and time, and object types. With one collection selected, show its name, count and a single action to view objects. Offer comparison once two collections are selected. |
| Explore | Which object answers my question? | Keep the search scope beside the query. Offer collection and type counts and a dated range. Give the title and the matching passage first priority. Open the image, original metadata and source links inline. The grouped layout below is a target for evaluation. |
| Map | Which places are evidenced for this set? | Give the map the available canvas. Put the role and number of plotted objects together. A selected mark opens its contributing objects. Offer one route to the unplotted remainder. |
| Space-time cube | How are the dated objects distributed in space and time? | Preserve the selected set and place role from Map. Use the extra dimension for dating intervals. Show how many mapped objects the date requirement excludes. |
| Saved | Which objects do I want to keep? | Reuse the object row and card. Saving from a geographic group should name the number of objects affected. Preserve saved IDs across changes of scope. |

### Selection and visual hierarchy

Use the existing locally served Inter family. Give object and institution names the strongest weight. Use tabular numerals for comparable counts. Let long original titles wrap, including volume numbers. Use a single scrolling content region on desktop, with column headings visible in long tables. A white reading surface holds the image and metadata, with the caption and its accessible source and rights links directly beneath the image.

| Visual cue | Meaning across the workspace |
|---|---|
| Burgundy emphasis plus a check, disclosure arrow or visible focus outline | An interaction state. Object titles use ink at rest. The shape distinguishes selecting a set, opening a record and moving keyboard focus. |
| Type pictogram with a name in an indigo shade | An object category. Reuse the same glyph in cards, filters and results. The neutral minus in a circle means Unclassified. A dash in a metadata cell means that field is unavailable. |
| Place-role colour within a geographic mark and its legend | The relationship between an object and a place. A separate unknown-role layer identifies places for which that relationship is unresolved. |
| Source wording, a named role and a review status | Evidence for an interpretation. A source attribution under an image identifies the image provider. A proposed place or type belongs beside the affected value and links to the passage that supports it. |

Use spacing for groups and a subtle divider where readers need to track a table row. Icons for actions have English accessible names, keyboard focus and a tooltip. Keep original titles, names and source quotations in their supplied language. [Design tokens](shared/tokens.css).

### First desktop acceptance walk

1. Compare Albertina with a small holding. Compare how many objects each can show by place and time and select a type without opening a dialog.
2. Run the S3 Karl der Große search. Check 51 release-wide matches, 20 in Albertina and seven after choosing Print. Expand a record, save it and return to the same result position. Test the grouped proposal against the ranked list, especially when leading titles are nearly identical.
3. Switch a new Albertina selection to Map and Cube. Full build 22fa4ac4305126b9c6c6ec56 has 8,815 mappable objects with a proposed place of unknown role. Of those, 7,148 also have an eligible catalogue date. Turn the unknown-role layer off and on and compare the counts after reloading. The legacy link restricted to depicted places with proposals disabled opens with zero eligible objects.
4. Measure time to the first usable result and bytes transferred on a cold search and a broad working-set query. A layout that looks complete while delaying every row still needs work. Record build, viewport, query and observed behaviour with the evidence.

[Albertina source sample](../analysis/albertina-place-sample.md) and [workspace checks](../knowledge/testing.md#collection-workspace).

### Explore

Researchers use Explore to find objects, see which collections hold them, inspect source metadata and save objects. The following grouping and layout are the design the view was built to. Collections supplies an applied working set, and Map and Space-time cube can supply a focused object set. The search field identifies the active scope. For a working set it reads `Search these objects`. An explicit `Search all collections` action switches to the release-wide scope.

```text
Desktop, 1280 px
Collections    Explore    Map    Space-time cube                                Saved
[ Karl der Große                    ] Find   Collection ▾   Object type ▾   Dating ▾   51 results

Volkskundemuseum Wien                                                           [count]
▸  Andachtsbild: Hl. Karl I. „der Große“                       ?      1751–1800     Save

Showing 30 of 51                                                     Show more results

Phone, 360 px
[ Karl der Große                  ] Find
Collection ▾  Object type ▾  Dating ▾
51 results
Volkskundemuseum Wien             [count]
▸  Andachtsbild: Hl. Karl I.
   „der Große“       ?  1751–1800  Save
```

The search form sits above a single grouped results list. On desktop, the search field takes the flexible space on the left. Collection, Object type and Dating sit to its right, with the total at the far edge. Dating offers `Any`, `Dated`, `Undated` and an optional year range. An applied filter shows its value in the control. The Collection filter lists every collection with matches and its count, including collections whose object rows are still beyond the current batch.

Typing opens a short autocomplete list under the field. Arrow keys move through it, Enter chooses the highlighted item, and Escape closes it. `Find` and Enter without a highlighted entry run the typed full-text query across indexable catalogue fields. A magnifying glass identifies that action. A text icon identifies a documented name-variant suggestion such as `Karl der Große`, which searches its attested variants together. Show an exact count of unique matching objects beside each suggestion when available. Derive counts from the same scope, filters and retrieval rules used when opening the results. An object suggestion can use its existing type pictogram and collection name when the index identifies a specific record. It opens that object within the matching set. In exports with a prefix index, a trailing `*` after at least three letters or digits expands a word, as in `radier*`.

Each visible collection starts with its name and a right-aligned count. A collection heading, alignment and vertical spacing mark each group boundary. Groups are always open and ordered by match count, with ties sorted by name. Within each group, search results follow relevance. A plain working set uses title order. Collection totals partition the unique objects in the current results. Show the first 30 object rows, then append 30 at a time through `Show more results`. Put `Showing 30 of 51` and the action in separate positions. Continue the same group when the next batch includes it, and move keyboard focus to the first newly shown object.

An object row contains its expandable title, the existing type pictograms, its dating and `Save`. The grey circle with a minus represents `Unclassified`. A group in which no visible record has a mapped type omits the type column. On a phone the year and the types stand close below the title and the bookmark beside it, because a wider gap made the year read as the heading of the next object. The catalogue's own word for the type is not in the search index and appears on the open card. Type names are available in the filter, through accessible labels and in tooltips. A phone shows the search field, the number of results and the results. Collection, Object type, Dating and the values added by a rule or an LLM open with one button Filters, which shows how many are set. The last of these stays there because a row does not mark such a value, only the open card does. A matching excerpt earns a second line when it explains a hit that the title leaves unclear. Long titles can wrap. `Save` adds the object by its Kulturpool ID and changes to `Remove`. The count of saved objects updates and the open card stays in place. Use spacing, alignment or line breaks between fields.

The open object card uses the full width under its row. A rights-eligible image appears on the left with attribution, image source and rights. On the right, show the supplied types, dating, people and places under their source roles, along with institutional and Kulturpool links. The section How this tool reads the record follows below the metadata and identifies mapped object types, place roles and linked people with their catalogue wording and any proposed matches. A date recorded in several fields appears once and names the other fields. A name recorded with and without years appears once, with the years. The links to the Kulturpool record and to the original record stand together, and the latter names its host, because it often leads to a portal other than the institution's own site. Data file (JSON) downloads the exported detail record with its source fields, mappings and provenance. With no preview, the metadata use the card width. If image loading fails, show `Image could not be loaded` and keep the sources and the bookmark usable. `Close` and Escape return focus to the object title. Use spacing and alignment for all authored separators and omit the middle dot.

Before a search, four example queries lead into the collections. A query that finds nothing is tried once with umlauts, so “Muerzzuschlag” finds Mürzzuschlag. With zero matches, keep the query and filters visible. Offer `Clear filters` when refinements are active and keep the working set when clearing them. When retrieval fails, show `Search is unavailable.` with `Retry` for the same query. The current workspace router identifies Explore by `view=explore` with `scope=collections`, `scope=search` or `scope=work-search`. Existing `view=search` and `view=explorer` links retain their result scope, refinements and open `record`. A bare historical `view=explore` link still opens the earlier interface. Browser Back and reload restore the query, visible results and the return position for an opened result.

The first slice uses the unfiltered S3 search for `Karl der Große` and the Volkskundemuseum Wien Andachtsbild. Check the 51 unique matches, collection counts across both batches, suggestion count against the opened results, source types and the Public Domain Mark image, plus Save and Remove. Check keyboard navigation, the return after opening a later result, both existing URL entry points, a Collections working set, the zero-result state, and an image or index load failure. Inspect the desktop layout at 1280 × 800 with the work density profile. The 51 is a reference for the tested S3 export. Counts in the interface come from the active release.

#### Implementation and acceptance sequence

1. Group the compact search results once by collection ID and derive the group counts before rendering the first 30 rows. Keep result IDs for geographic links independent of the visible row count. Resolve an expanded object by its ID after grouping. Fetch the object index entry and detail on expansion.
2. Verify the grouped list with the S3 reference. The seven collection counts in descending order are 20, 9, 6, 6, 5, 4 and 1. The first 30 rows end at the first MAK result. The next batch appends the remaining five MAK rows under the same heading and focuses the first appended object. The Wiener Andachtsbild is result 40 in the proposed order. Its existing Kulturpool ID provides the direct-link and return test. Run the same task within Albertina and check the 20 matching objects before switching to the full 51. Check Map and Space-time cube with the whole filtered result set, including rows beyond the first batch.
3. Use the same grouped list for a working set without a query and reuse the object card in both search and working-set results. Verify the saved objects across both entry points and after reload.
4. Measure the first suggestion-count implementation on the full export. Evaluate counts after typing pauses, limit concurrent retrieval and discard stale counts when the query, filter or scope changes. A suggestion can appear while its count is pending. Test that a delayed count cannot attach to a newer suggestion and that the displayed count matches the executed search.

## Workspace export

`site/build_workspace.py` projects the graph into `data/workspace.json` and immutable versioned shards. The [build recipe](../knowledge/pipeline.md#build-the-collection-workspace) provides the source joins. The collection workspace is an export of the existing graph contract.

| Export | Contents |
|---|---|
| Catalogue `workspace.json` | Schema and build version, data date, sample and coverage, test-data marker, field and type registry, pictogram unit, collection names and colours, profile summaries and shard paths. |
| Candidate shards | Profile summaries by combinations of exact type memberships and connection counts with representative evidence. Collections uses these summaries before opening an object index. |
| Object index shards | Every record ID, title and sort key, collection, memberships, presence and resolution flags, primary time, compact place and person claims, and a detail pointer. |
| Detail shards | Source and Kulturpool links, original fields, type mapping evidence, contextual time spans, raw claims, assertion and identity provenance, image rights and attribution. |
| ID directory | ID-to-index references grouped by prefix for basket lookups across collections. |

`site/workspace_types.json` records the mapping version and each rule's provider scope, source field and exact source value. Generic media labels such as `IMAGE` remain available in the original fields. An unmapped record remains in the collection and receives the undetermined type. Profile examples quote original values. The optional source joins retain unreadable dates and provide typed person evidence with source-supplied authority links. Ordinary names and place labels carry no cross-collection identity on their own. An institution's date assertion and the rule that normalizes its wording retain their own origins.

The build writes the catalogue after the shards. The browser checks the build version of each fetched shard and defers details until the reader opens a record. Incomplete loads produce retryable errors. The scope of the real-data acceptance cases and the observed checks are recorded in [Testing](../knowledge/testing.md#collection-workspace).

## Provenance view

The human operator had the view Provenance removed on 23 December 2026, relayed by the coordinating session: "das kann mal ganjz weg. das verstehe ich gar nicht udn schaut nicht gut aus". It showed the counts below as four mosaics with textures for the states and a table as fallback. `65e9596` is the last commit that contains it, with its full design in this section. An address with `view=ledger` opens Institutions.

The counts stay. The last tab of [Institutions](#institutions) reads them, and [data.md](../knowledge/data.md#provenance-shares-in-the-workspace) explains how they differ from the data profile. This section holds what they count. The heading keeps its name because `site/workspace_ledger.py` cites it, and a change to that file would change the build version.

Three observations from its readers stay useful. Seven textures at once were not understood without the legend. "Unreadable" misled, because most of these values are legible and only their link or class is missing, so the words on screen became "not assigned". A missing field and a field in which the source states "unknown" were confused.

### Counting unit and states

The unit is the catalogue object (Kulturpool ID). Each object receives exactly one state per column. Several values of one object are resolved by a fixed precedence: Supplied, Normalised, Rule, LLM, Unreadable, Absent, None. An object therefore counts at the strongest value through which it enters the shared view, the states are disjoint, and every cell sums to the collection's object count (composition mode, rule 38).

| Column | Supplied | Normalised | Unreadable or unresolved | Rule | LLM | Absent (source states none) | None (no field) |
|---|---|---|---|---|---|---|---|
| Date (primary span, `kp:dateGap`) | span read by `rule:date-year`, `rule:date-range`, `rule:date-iso-day` or `rule:date-iso-month` without qualifiers | any other `rule:date-*` span | `kp:dateGap` `unreadable` or `depicted-only`, or a span the workspace drops for an open or invalid bound | span with origin `rule` from a non-date rule | span with LLM origin or producer | `undated-by-institution` | `no-date-given` |
| Place (claims without role `current`) | institution statement, asserted identity, authority coordinate | institution or authority statement whose identity link is proposed, with coordinate | institution or authority statement without coordinate or with unknown or disputed identity; a non-placeholder place value without statement | statement with origin `rule` (text gazetteer) | statement with LLM origin, including the archived Rome claim | every `spatial` and `coverage` value a placeholder | no place field |
| Person | claim with asserted authority identity | claim whose identity link is proposed | name without authority identity | statement with origin `rule` | statement with LLM origin | every `creator` and `contributor` value a placeholder | no person field |
| Object type | none, see decision 7 | mapped by a rule of `site/workspace_types.json` | `dc:type` value no rule maps | the `hasType` pilot, not integrated | none produced | every `dc:type` value a placeholder | only the EDM category or nothing |

Absent for place and person needs the source records and the raw sample, because placeholders never become statements. A workspace build without `--source-records` and `--raw-sample` therefore publishes no aggregate, and Processing is left out.

### Decisions of the coordinating session, 9 December 2026

The coordinating session took these decisions on the human operator's instruction to decide what it can decide itself. They are not decisions of the human operator and stand outside the [decision register](../knowledge/plan.md#decisions); the human operator can overrule each of them. Two further ones concerned the removed view alone.

1. A plain year or ISO date read by a rule without interpretation counts as Supplied; every other rule-read span as "Supplied, normalised by a rule". This is a setting.
2. The current location is not a place of the object and stays out of the Place column.
3. Every object counts once per column at its strongest value, in the fixed precedence above.
4. Kulturpool's own derived date (`dateMin`) is not counted as a producer, because the pipeline does not carry it.
5. Object type has no Supplied state; the workspace's type mapping counts as normalised by a rule.
6. `depicted-only` and open-bounded dates count as unreadable or unresolved, with the reason in the aggregate.

### Data contract

`workspace/ledger-<hash>.json`, content-addressed like every shard and named in the catalogue under `ledger`: `{buildVersion, schemaVersion, unit: "object", columns, states, precedence, rows: [{collectionId, count, cells, producers, reasons}], total}`. The state function and the accumulator live in `site/workspace_ledger.py`, `site/workspace/ledger-model.js` checks the file when the view loads it. The index tuple stays `tuple-v1`. The status `confirmed` is not counted, because no stage sets it.

Open extensions are a state per object in the index, Kulturpool's derived date as a producer of its own, and the reason for an unresolved place, once stage 4 writes it into the graph ([plan](../knowledge/plan.md#display-and-provenance)).

## Institutions

The view Institutions (`?view=institutions`, code in [`site/houses/`](houses/index.js)) shows how all institutions of the export say what, who, where and when. It is the last entry of the workspace navigation and the second button on Home, because it was added after the hackathon and counts all institutions and not a chosen set. The language follows the address, then the last choice, then the browser, and holds for this view alone. The human operator commissioned it on 22 December 2026, after asking to think the concept through again, and has not yet accepted it. Code and knowledge documents call an institution a house. The rules behind the counts are in the [field use analysis](../knowledge/field-use-analysis.md).

- Question: what does a catalogue say of one object, and in how many houses is it the same?
- Entry: one real object with its picture, its title and four lines, namely Kind, Person, Place and Time. A line shows the wording of the catalogue in quotation marks, or "Kulturpool names none" in grey. This wording names the portal, so it accuses no institution, and it does not say that the object lies outside Kulturpool. A fifth line, In the cube, appears when the object has a place and a time and says whether the space-time cube shows it, "yes, it is shown" or "no" with the reason. A place without coordinates, a year this tool cannot read and an object that is not marked CC0 or public domain are such reasons, so the answer comes from the processed record. The line stays while its question is open. For any other object it would only repeat the missing place or time. A click on a line puts that question to all houses. The first object is a photograph from the Volkskundemuseum Wien, the collection with which Map and Cube open. It answers all four questions, so every line is filled at the start.
- Example of a house: `analysis/house_typical.py` picks for each house an object with its most frequent combination of answers. Among these it prefers one with a picture that may be shown, a short title and short values. The object stands for the usual record and is no judgement of the collection.
- Pictures: only a digital object of type image with one free rights statement, or with CC BY and a named credit. The museum serves the picture itself, and the name of the house and the licence stand below it. CC BY shows the credit in its own wording. Hosts that refuse the embedding of their pictures are respected, so Wien Museum and Belvedere show none.
- Figure: a square is a house. The column tells for how many of its objects the house answers. The four steps are never, under half, half or more, and nearly always, which begins at 95%. Below a column stand only the number of houses and one short line. The larger house stands first and lowest. The chosen house has a ring, and a line leads from it to its name below the squares, where the name covers no other house. The name and the number of objects of every other house appear on pointing, with the arrow keys and on tap. Hollow squares have no answer, and the shade darkens with the step. The same holds for meaning and linking. The forms are kinds and have one shade, and a form that is the most frequent of no house has no column. One hue belongs to one question.
- Text: the surface names things and explains nothing. The human operator marked every explaining sentence for removal on 22 December 2026. The heading and a description of the chosen house remain for screen readers. The name and share of a house stand in the tooltip of its square. What a reader needs to judge the counts, namely what a square is, where nearly always begins, which place is meant, that today's location does not count and that the data do not say whether a missing value is due to the institution or to the portal, stands behind the one info icon beside the name of the question. Both open on hover, keyboard focus and tap.
- Line and figure: the ground of the chosen line runs across the gap into the ground of the figure, so the figure reads as the answer to the line. On the phone the same colour has to do this alone.
- Closer look: the heading above the figure is the question the figure answers, such as "How often is a place given?". Never, under half and nearly always answer it, so the columns need no further words. The tabs below it change that question. In German they are Angegeben, Genau, Wofür, Normdatei and, for place and time, Karte and Zeitachse, in English Given, Precise, Meaning, Authority file, Map and Time axis. For the person the second tab is Wortlaut or Wording, because the form of a name is no matter of precision, and the third is Rolle or Role, because its question is whether the record says what the person did, and for kind and person the last is Genutzt or Used. They fit one row at 360 pixels. The earlier names Form, Link and Processing were not understood without a click. The tabs ask whether something is given, how exact or in which form it is given, whether its meaning is stated and whether it is linked. What has no check of meaning, because no rule decides it. In the cube has no closer look. The details of the chosen house follow only for these checks.
- What the example leaves open: under Wofür and Rolle the card says so in one sentence, such as „Die Daten sagen nicht, wofür dieser Ort steht.“ It appears only where the record of this object is silent by the same rules that count the houses, and it never says what may be meant. `analysis/house_typical.py` writes the open questions of each example.
- Shared routes: houses can reach Kulturpool through one delivery route and share a system or a mapping. The details say how many others are delivered together with the chosen house, so that a shared habit is not blamed on one house. The figure itself does not show it.
- Meaning: the columns answer the question above them with an example, 'no, such as “Wien”' and 'yes, such as “Entwurf: Wien”'. The words "in the wording" alone were not understood by a reader and stay in the details of the chosen house. For the place there is no column for a field of its own. By Kulturpool's guide the place field holds the place an object shows or treats, and no field exists for the place of making ([data](../knowledge/data.md#fields-read-against-their-edm-meaning)). `analysis/house_where.py` therefore never counts such a field, and the column was empty by definition and said nothing about the houses. One sentence above the squares says this instead.
- Use by this tool: the fifth tab shows what the processing made of the values. After an arrow each line of the example names the result, on a tinted ground where this tool can use it and plain grey where not, for example „Graz“ and "not yet on the map". The figure then holds only the houses with objects marked CC0 or public domain, which a line above it says with their number, and counts for how many of these objects the value is used, with the counts of the [Provenance view](#provenance-view). For the place the tab appears once one house has at least half of its objects in the cube. In a build with hardly any coordinates every house would stay empty, which would describe the build and not the houses. The code is `site/houses/becomes.js`. It stood beside the view Provenance until that was removed. The rule that gives a year its role is visible in the example ("1882–1888, creation") and not in the counts, which call such a date supplied.
- Movement: each house keeps its element and moves to its new column, so a chosen house can be followed. Reduced motion switches this off.
- Way into the cube: it stands only under In the cube. It names the number the cube really draws, which `scripts/count-cube.mjs` writes into the catalogue with the rules of the workspace. A house without a drawable object gets a sentence with the reason and no link.
- Language: the workspace navigation is German while this view is read in German. The choice survives a visit to another view.
- Address: `ask`, `check`, `house` and `lang`, so that Back and a copied link restore the picture. Addresses of the first version with several questions lead to the nearest question.
- Data: `data.json` and `houses.csv` are versioned snapshots of the export of 8 December 2026. The line below the figure says that all objects are counted here and that the other views show only those marked CC0 or public domain, which fewer institutions have. Home names the day the same export was retrieved. The view stops when the counts of a house do not add up.
- Phone: the object comes first, then the figure below it. The squares are small, so the list of houses opens a house as well.

Removed from the first version: the overview with four bars in each square, the free combination of questions, the share of all objects, the filter by kind of house and the panel of one house with all counts. The kinds of houses were an assignment by the agent that the researcher had not reviewed.

Alternatives considered: a matrix of houses and questions (precise, but 178 rows and no picture), a treemap by objects (three houses fill the area), one chart per question (no view of an object as a whole).

The reading tests are in the [journal](../knowledge/journal.md#2026-12-22-the-institutions-view-begins-with-one-object).

### Feedback on this view

The first two items concern Date shapes, a page of 22 December 2026 that drew each date range as a circle above its middle. This view replaced it, and the page is only in the Git history (`99655c4`).

- 2026-12-22, on its first version: "Das ist schon mal cool. Ich glaube, das geht auf jeden Fall in die richtige Richtung. Im ersten Moment fühle ich mich ein bisschen erschlagen." Status: superseded. The view shows one question at a time after the first picture.
- 2026-12-22, on its second version: "Das mit den Dreiecken verstehe ich noch nicht ganz, mit den großen Kugeln." Rule: none (a figure that needs a model to be read). Status: superseded. Ranges are strokes on a time axis.
- 2026-12-22, commission of the merged tool: "dann wollen wir alels zu einem tool zusammen fhren. was sieh tman in dem tool alels also den alten sapce tiem cube weil das habe ich ja beim hackerthn gemacht udn dann quasi wo ich nach dem hackerthon nochmal stärker in dei daten bin eine weiter ansicht oder ?" Status: implemented, awaiting review.
- 2026-12-22, on the start of the view, relayed by the coordinating session: "das ist zu viel text oder? udn ich kenen mich ehrlich egsagt ncith wirjklich aus". Status: superseded by the version that begins with one object.
- 2026-12-22, on the version that begins with one object, relayed by the coordinating session: "das is tbesser. aber kann dan das noch optimerien?" Status: implemented, awaiting review. The largest houses are named, the closer look stands above the figure, the last line says what the cube needs, the sentence that repeated the heading is gone, and the language stays chosen.
- 2026-12-22, on a screenshot of the view with the explaining texts marked in yellow, relayed by the coordinating session: "alles was gelb markiert ist kann weg oder in icon ode rtool tips! udn inegsamt besser ind das ui integriert werden. wo sit das bei andern auch so? udn warum?" Rule: 25 (sentences below a figure). Status: implemented, awaiting review. Readers without knowledge of the project then missed a heading that says what is shown.
- 2026-12-23, relayed by the coordinating session, on the names and figures below the columns: "so viele text unte den quadraten oder ?" Rule: 25 (sentences below a figure). Status: implemented, awaiting review. Number and one short line remain, everything else answers on pointing.
- 2026-12-23, relayed by the coordinating session, a cropped picture of the line "Wo: nicht in Kulturpool" without words. The coordinating session read it as an objection to the wording and the frame. Status: implemented by its proposal, awaiting review.
- 2026-12-23, relayed by the coordinating session, on the column for a field of its own under Place, Meaning: "warum guitb es heir 0 häußer ?" Rule: none (a column that is empty by definition). Status: implemented, awaiting review. Forms that lead in no house lost their column for the same reason.

## Operator feedback

- 2026-12-23, on Home and Explore on a phone, relayed verbatim by the coordinating session: "das ist nciht so gelugne,. aber mobiel si tnicht so wirhcti! dfaass kann gerne reduziert sein udn wir fokussieren uns auf desktop!" and "ja schon! wobnei wir schon eine sinnvole handy anscith brauchen. aber eben reduziert". The points for Explore and the menu came from the coordinating session. Rule: section "Responsive Darstellung" of the yardstick. Status: built, human review open.
- 2026-12-23, on Provenance, relayed by the coordinating session: "das kann mal ganjz weg. das verstehe ich gar nicht udn schaut nicht gut aus". On 22 December on the same view: "das sit wirklich perfekt? ich fiden nicht! das mus soptimeri twerde." Status: the view is removed.
- 2026-12-23, on Home, relayed by the coordinating session: "das find ich so gut braucht nur leicht optimeirt werden". The single points came from the coordinating session: a shorter account of the making, clickable example searches, no links that repeat the navigation. Status: built, human review open.
- 2026-12-23, on Explore with an open object, relayed by the coordinating session: "das ist auch schon gut. auch nur leicht optimieren". Points from the coordinating session: equal values once, plain words for unmapped types, the reading of the tool below the metadata, links together, a Collection filter that names the selection, tighter rows. Status: built, human review open. The catalogue's own type word in the result rows waits for a new search index.
- 2026-12-23, on the pictures of Collections and Cube, verbatim via the coordinating session: „das passt beides so. kann maximal einmal optimeirt udn verbessert werden nach den kriterien gutem Uis". Both views keep their form, and this was the one round of improvement. The single points came from the coordinating session. Rules: 8, 29, 41, 43. Status: built, human review open.
- 2026-12-23, on Map, Cube and Collections, the human operator agreed with "ja" to proposals of the coordinating session, as relayed by it: an example instead of an empty view, and shorter collection cards. Status: built, human review open.
- 2026-12-23, on Institutions, Explore, Map and Collections, points of the coordinating session without words of the human operator: one example for Map, Cube and Institutions, plainer names for tabs, saved objects and data file, the year close to its title on a phone, no type choice that only says Unclassified, a closer first map. Status: built, human review open.
- 2026-11-30, “auch heir stären die gränen kreise”. Map and cube now draw groups on one count scale and expose provenance through Filters and record details. Checked on desktop and phone in `2856b49`.
- 2026-11-30, “das ist doch keine infovis.” The collection overview now compares periods across institutions. The paired view shows aligned decade distributions, with unknown dates and places counted separately. Each non-empty period opens its records.

- 2026-11-30, "hier ist zu viel text! deutlich weniger udn viel besse rlösen!" The four source filters also serve as the map key. Each row shows its mark, name and count. The only reading instruction explains marker size. A dark label identifies the selected place. The time distribution and result count are in Filters, and records open below the geographic view.

Feedback of the human operator on this interface; the decisions it led to are in the register (see above). Rule numbers refer to "Messbare Gestaltungsregeln" of the vault yardstick "UI-Praxis für agentisch erzeugte Frontends".

- 2026-12-09, Provenance view, verbatim via coordinator: "Das ist irgendwie interessant vom Stil her, ist mir aber auch zu textlastig, aber das hat was Interessantes. Das können wir irgendwie weiterdenken." Rules: 7 (one number per screen, legend in the control), 38 (composition). Status: superseded, the view is removed.
- 2026-12-09, on the sister project's table view, verbatim via coordinator: "das ist keine echte Info-Vis, viel zu viel Text. Ich will so was Cooles wie den Cube." Rule: 42 (overviews the tasks need). Status: superseded, the view is removed.
- 2026-11-30, paraphrase via coordinator: "ich will zuerst ein sehr gutes Design und UI haben. Ohne Text. Nur die Strukturen und Farben und Fonts." Rule: none. Status: fixed in 46db0a6 (three text-free variants).
- 2026-11-30, paraphrase via coordinator: "B mit C-Elementen". Rules 39 (representations as a switch of one object) and 42 (each dimension as a linked overview). Status: fixed in 85ef88a.
- 2026-11-30, paraphrase via coordinator: remove the subtitle "Offen lizenzierte Objekte nach Ort und Zeit." and the footer line from the main view; the credits move into an info panel opened from an info icon in the header. Rule: none. Status: fixed in 0b3e7f4 (info button and native dialog).
- 2026-11-30, coordinator's check on S2, approved as the first MVP on real data: the largest mark carried no name; "Vienna" is English; the former “Würfel” tab seemed not to render; "Auf der Karte 1.190" did not match the export. Rule: 7 (labels). Status: names fixed in 0b3e7f4; the cube tab and count were stale cached modules (reproduced only without a reload, both correct after it). The preference for German display names was part of backend’s fix round 2..
- 2026-11-30, paraphrase via coordinator, UI-01 ("Ja, umsetzen"): three layers (header, map with overlaid bar and origin legend, time band) and a start page. Rules: 29 (icons only in tool rows), 38 (composition as disjoint parts). Status: fixed in 59039db.
- 2026-11-30, paraphrase via coordinator, change to UI-01: one collapsible left sidebar "Auswahl" with all filters as facets and live counts instead of the funnel menu; active filters as chips above the map; "Ohne Ort nach Bestand und Zeit" as its own view; the right side only the record drawer; an empty map with hits offers the list. Rule: none. Status: fixed in 59039db; the origin legend lives only in the sidebar (no second legend on the map).
- 2026-11-30, paraphrase via coordinator, FEEDBACK-01 on the start page: "Startseite komplett anders. Die ganze Seite nutzen. Weniger Text. Und dann einen fancy Space-Time-Cube darstellen, der eine sinnvolle Teilsammlung sichtbar macht, rechts und groß und interaktiv. Und eben deutlich besser machen." Addendum: "deutlich innovativer" (hero cube of the Graz Museum, trust switch, story card, time scrubber, holding ribbon). Title of the project: "Found in Space and Time" "(by a team of AI agents)". Rule: none. Status: built, then superseded by FEEDBACK-06 (no demo); the cube code deleted in bc81448.
- 2026-11-30, paraphrase via coordinator, UI-02 ("lass uns das jetzt umsetzen"): one dimension in one place (time only in the band, no composition bar, one filter line, breadcrumb in the map corner, sidebar of categories with Objektart, nur mit Bild, Datierungsgenauigkeit, full-text title search, one band scale, map and cube fill the space). Rule: none. Status: open, with REFACTOR-01 and TILES-01; A2/A3 (no composition bar, total in the chip line, undated in the band) done early as FEEDBACK-03.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-02 on the start page: "Das ist gut." Remove the holding line and bar; entries directly under the text; cube to the bottom; scrubber aligned to the cube; switch on the title line; full time axis; label collision. Rule: 7 (labels). Status: built, then superseded by FEEDBACK-06.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-03 on the main view: "das auch entfernen" (count line and composition bar). Rule: 38 (composition as disjoint parts, now shown by the band). Status: fixed in the start-page commit; the undated parts are named "mit Ort" / "ohne Ort" in the band after the independent check.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-04 on the start cube: "hier eine Karte einbauen. Was heißt blau und was grün?" Legend with counts, axis fitted to the data, colour mode prepared behind the former `?farbe=` parameter. Rule: none. Status: built in the showcase cube, then superseded by FEEDBACK-06; the Graz floor map is no longer needed.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-05 on the cube view: "hier ist die Karte noch nicht passend. Es soll ganz Europa sein." Rule: none. Status: open, decided in plan.md (Europe map); base map cut in fd827d2, drawing in phase 2.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-06: "Demo komplett entfernen." Rule: none. Status: fixed in the start-page commit (minimal start page); the cube code deleted in bc81448.
- 2026-11-30, the human operator in this session, on the time axis, the count line and the base map: "ja arbeite das alles ab". Band and cube on one compressed time scale, the cube's height the band's chosen range (default the dense core, the rest named); one total in the chip line with a tooltip of what the filters hide, part counts only at their place, chips as "−" / "+". Rule: none. Status: count line and chips fixed in bc81448; the time axis is open in phase 1.
- 2026-11-30, the human operator in this session, on the drawer opened from a mark in the cube: "wie kann man das optimieren? wenn man auf ein icon klickt im würfel. mach das deutlich besser im ui!" Head with unit, granularity and count line, cards with thumbnail, origin and status tag, the placement chain in a disclosure, a quiet link row with a licence pill. Rule: none. Status: fixed in bc81448 (screenshots `data/site/design/drawer-before-*` and `drawer-after-*`).

## Historical pilot reference

The following sections document the earlier pilot, its decisions and outstanding questions at that stage. Current workspace work starts at Collection workspace above.

### Earlier site agent briefing

No-build regime: ES modules, plain CSS with cascade layers, prebuilt JSON, vendored fonts (Inter, OFL), no runtime CDN, no API call at runtime. Skill `web-style` and the vault yardstick "UI-Praxis für agentisch erzeugte Frontends" apply. Colour values live only in `site/shared/tokens.css`. Regime trigger: none of the Vite thresholds holds (one page, no npm module graph). Camera, projection and fit are ported from `chpollin/regesta-assertive-edition` (`js/itinerary.js`, `js/map.js`, code MIT).

Run: `python -X utf8 site/build_site_data.py --graph data/graph/<sample>` (or no argument for the stub), then serve the repository root (`python -m http.server 8772 --bind 127.0.0.1`) and open `/site/`. After a rebuild or a code change, reload with the browser cache cleared: the local server lets the browser keep old ES modules, and old modules with new data show wrong counts or no view switch.

### Decisions and their consequences for the site

Source: [knowledge/plan.md, Decisions](../knowledge/plan.md#decisions), and the acceptance of CUBE-02 ("B mit C-Elementen") in `mission-control/lanes.md`.

| Decision | Consequence in the site |
|---|---|
| European overview | Map and cube open between 25° W and 60° E, 34° N and 72° N. Home restores this extent. Shared URLs can open smaller windows. |
| Collection exploration | Browse all matching records by collection, decade and place. Undated objects and objects without a place have explicit groups and accessible record details. |
| Time and place | One histogram in Filters selects dates for all views. Geographic marks distinguish the sources of a placement. |
| Geographic marks | Map and Space-time cube use a compact ink disc. Its area increases with record count up to the display cap. Filters and record details identify placement sources. |
| Finest place positions a record | The pipeline chooses the placing statement in `kp:placedBy`. The drawer identifies its field, verbatim text, authority, producer and review status. A proposed finer location can have a separate diamond. |
| Begin year, span as vertical line | `y` = begin year; spans drawn in the Space-time cube view |
| OÖ Landes-Kultur specimens filtered out by default | chip "Show natural history specimens" unpressed; URL `specimens=1` shows them |
| Publication places as their own layer | role `kp:publicationPlace`, fifth entry of `r` (`meta.roleOrder`); chip "Publication place" unpressed by default |
| Relation set ([relations.md › Relation set](../knowledge/relations.md#relation-set)) | relations are not shown in the site yet: no relation control and no relations in the drawer (FR-03 and US-08 open for the site) |
| Rule placements | “Matched by name” covers a link from a supplied name. “Found in text” covers extraction from catalogue text and can be enabled separately. The record identifies the applied rule. |
| Placement origin: the coordinate counts in the chain | no placement is `institution`; no chip Institution (its slot stays in `o`, always 0); the drawer names what the institution delivered as `statementOrigin` and `linkOrigin` |
| Model suggestions | The reader can enable the Model suggestion filter to include unverified placements and read the evidence. |
| Every point licensed and linked to its source (Material) | drawer line: Kulturpool (id in link and title), Institution, provider, "Metadata CC0", "Rights: <name>" linked to the rights URI; attribution under every CC image; images shown whole, a no-derivatives image never cropped or overlaid; the exporter refuses a record without source or rights |

### Structure (A2, commit 516496c; UI-01)

- `site/shared/` contains the filter and count model, URL state, sidebar, time histogram, record drawer and view registry. Its model serves the same filtered counts to all three views.
- `site/geo/` contains the geographic projections, canvas renderer, semantic zoom, selection controls and local basemap layers for Map and Space-time cube.
- `site/assets/basemap.json`: Europe base map (window lon −25 to 60, lat 34 to 72), cut by `site/make_basemap.py` from Natural Earth 1:50m coastline (4.1.0), rivers and lake centerlines (5.0.0) and admin 0 land boundaries (5.1.0), public domain, credited in the info dialog. `site/vendor/openseadragon/`: OpenSeadragon 6.1.1 (BSD-3, `LICENSE.txt`, `SOURCE.txt`), planned for IIIF deep zoom and loaded by no module so far.
- `site/explore/` groups records by collection, decade and place. It opens details from geographic bins or a collection-specific file for undated and unplaced objects. Model evidence uses the same catalogue IDs.
- `site/main.js` imports the views and starts the shell; further views (`site/categorial/`, `site/relational/`, the LLM Lab) register the same way without touching `site/geo/`.

### Design as built (CUBE-01 and UI-01)

- The start page links directly to Map, Space-time cube and Explore through previews drawn from the local export. Credits identify Kulturpool, the holding institutions and DHinfra.at.
- Map and Space-time cube fill the figure column. Selecting a mark opens the matching records below it on desktop and phone. Closing the results restores the figure height.
- The header links to the start page, Map, Space-time cube and Explore. Its search button opens a place combobox. Arrow keys move through matches, Enter chooses a place and Escape returns to the search button.
- Filters contains the result count, active filter chips, Place source, Time, Collection, Place role and Natural history. Opening the count reveals excluded records and offscreen directions. On phones the header opens Filters.
- Time shows a single histogram of dated objects. The Undated action opens matching collections in Explore. The cube starts at 1400 with an option to include earlier years. Explicit links to earlier years restore them.
- Enabling Model suggestion exposes the model evidence browser in Explore. Each record links the quoted catalogue passage to its model and review status. Contextual references and dates withheld from the timeline remain available here.
- The map shows a European overview and switches to local basemap sheets where available. When the current filters leave only objects without a place, the empty-map action leads to their collections in Explore.
- The flat Map clips basemap geometry to the current window. It omits geographic marks whose display unit lies outside that window and reports their filtered record counts by compass direction. Each excluded placement contributes to one direction, including diagonal sectors. Proposal rings contribute no records to those counts. The Space-time cube uses a compressed rim to show places outside its floor window.
- The flat Map groups records by display unit. A selected place has a dark label with its name and record count. The label moves to a caption when it cannot fit beside the mark. Keyboard focus remains visible while stepping between marks. The results panel can zoom to the selected place.
- Both range handles and the From and To fields edit the same inclusive year range. The histogram keeps the full distribution visible.
- The results panel lists the year and title of each matching record. Opening a title reveals the place evidence, source links and rights. The record’s link and the authority supplying the coordinates are identified separately. A shared URL can open the same record. Page Down and Page Up step between marks, Enter opens the selection and Escape returns to the figure. Cube selections retain the unit and decade. A failed detail request preserves available records and offers Retry. A fully loaded selection with zero matches has its own empty state.
- Explore opens with a matrix of collections and time periods. Cell intensity shows the number of matching objects on one scale. An Undated column includes objects with no usable date. Selecting a cell opens the underlying decades and records. The two-collection comparison uses aligned decade distributions and a separate breakdown of missing dates and places. Earlier List and Without place links preserve their filters and selection.
- Collection coverage in Explore lists every collection in the export, including collections with zero dated or placed records. Its counts cover the export before filters. The dated and placed counts overlap for records that have both. For sample exports, the table can also show the full OPEN record count by collection from the source snapshot. A verified full OPEN export marks its scope with `meta.coverageScope: "full-open"` and reports its record count once.

### Geographic marks and provenance colours

Place source filters geographic records by how the link was established. The drawer gives the record-local evidence. Neutral geographic marks use a common quantity scale across sources and views. Both geographic views load local sheets around Burghausen, Melk, Wien, Berlin and Hamburg as the window narrows. The sheets show actual waterways, woodland, built-up areas and main roads in quieter basemap colours. The flat Map can label nearby towns at wider zooms, including after a search for Bezirk Melk. These labels describe the map, independently of the authority places that position records. Outside the bundled sheets, the background uses Natural Earth. The local sheets and regional labels derive from OpenFreeMap vector tiles and are distributed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). When those data are shown, the map credits OpenFreeMap, OpenMapTiles and OpenStreetMap contributors. The [build script](assets/make_burghausen.py) records the source snapshot and tile ranges.

The source palette is retained for research figures, slides and provenance details. The map and cube follow the later geographic mark decision in [the decision register](../knowledge/plan.md#display-and-design).

| Meaning | Token (light) | Token (dark ground) | Area (bars, figures) | Source glyph in provenance graphics |
|---|---|---|---|---|
| Institution | `--inst` = `--ink` #1d232b | `--dark-inst` #e6e9ed | fill | filled disc |
| Authority record (authority) | `--auth` #2a78d6 | `--dark-auth` #4d8fe0 | fill | filled disc with ring |
| Rule | `--rule` #1baf7a | `--dark-rule` #3fd39b | 45° hatching | solid ring (Rule-based link), dotted ring (Place from text) |
| LLM | `--llm` #eb6834 | `--dark-llm` #f2804f | fill; proposal as dashed outline | hollow dashed ring, filled once confirmed |
| without place | `--noplace-fill` with `--noplace-line` outline | `--dark-noplace-line` | fill with outline | outlined block |

The source glyphs identify provenance in research figures and evidence displays.
- A geographic group keeps a single disc even when it includes several placement sources. A separate finer-place suggestion uses a small diamond. The selected mark carries a place label.
- Licence classes are steps of one green: `--lic-open` #1e6b3c (OPEN), `--lic-by` #3e9a5f (CC BY with BY-SA), `--lic-nc` #8fca9f (CC BY-NC with BY-NC-SA, below 3:1, so always outlined).
- Quantities and ordered classes use the ink ramp `--heat-min` to `--heat-max`. Darker marks indicate a larger count, finer granularity or higher date precision, depending on the chart. In the two-collection timeline, a blue square and a berry-coloured circle identify the named series on a common scale. The colours follow the two comparison slots. Selecting a different collection changes the name attached to that slot.
- The accent identifies interactive controls and keyboard focus. It was teal in this interface and is burgundy in the workspace. A dark nameplate identifies the selected geographic mark.
- The site stays light; the `--dark-*` tokens serve slides and figures on the dark ground `--dark-ground` #15191e.
- Meaning never rests on colour alone: the point marks differ in shape, `--rule` (2.8:1 on white) never stands without its dotted or hatched form or a label, and `--noplace-fill` always carries its outline.
- Check: `tests/site/test_palette.py` reads `tokens.css` and computes WCAG contrast and the smallest pairwise CIEDE2000 after Machado 2009 simulation at severity 1 over institution, authority, rule, LLM and no-place line; it fails below ΔE 13. Values at b322859:

  | Set | Contrast on its ground | min ΔE normal | protan | deutan | tritan |
  |---|---|---|---|---|---|
  | light, white | ink 15.8, auth 4.4, rule 2.8, llm 3.2, no-place line 3.7 | 15.9 | 14.7 | 16.7 | 13.8 |
  | dark, #15191e | inst 14.5, auth 5.3, rule 9.3, llm 6.7, no-place line 5.9 | 14.9 | 16.3 | 15.6 | 15.0 |
  | licence greens, white | 6.5, 3.5, 1.9 | 16.5 | 15.5 | 16.6 | 16.5 |

### Semantic zoom (ZOOM-01, approved by the human operator 2026-11-30)

As the floor window narrows, the unit of a mark changes. A record hangs at its finest place and is counted into every coarser unit through the chain `places[*].within` (from `kp:within`, nearest first). Thresholds are the window width in degrees of longitude; the Space-time cube view uses the same unit as the Map.

| Level | Window width | Unit | Mark |
|---|---|---|---|
| Country and region | > 6° | country or region of the chain | One count-scaled disc per displayed group. |
| City | 1.2° – 6° | settlement | Map: one disc per city; Space-time cube: a column of decade discs over the city |
| District | 0.12° – 1.2° | district (Vienna districts, Graz districts) | one mark per district |
| Street and building | < 0.12° | street, building, address | one mark per street or building |
| Record | any level once the window shows at most 300 records | Map groups records by display unit. The cube shows loaded records by exact place and start year inside the window. | Records sharing a place and start year use one counted mark. Otherwise a record has its own mark and can show a preview where rights allow. Bins with unavailable files stay aggregated. |

Rules:

- Walk the record's place and its `within` chain from fine to coarse. The first place at or above the current level is the display unit. A record located only in Wien stays at Wien when the user zooms to districts or streets. Where the chain ends finer than the level, use its coarsest known place.
- Origin and proposal marks keep their shapes at every level. The tooltip, keyboard announcement and results header explain when a more precise location is unavailable. A dark nameplate identifies the selection. Keyboard navigation outlines the marker being visited.
- At record zoom, the largest shared year at a named place can show its date and count beside the mark. The mark combines the source encodings of its records. Coincident date spans with the same source are drawn once. Click, tap or press Enter on the focused mark to open the filtered records for its exact place and start year. The selected cube mark gains an outline, and the results header gives the place, date and count. The mark and header give the common interval when records share it and identify the start year when their intervals differ. The URL uses the existing `bin` and `year` parameters. Overview cube cells still use `open` and `decade`.
- Transitions: when a unit splits on zooming in, its children move out from the parent's position to their own (about 300 ms), and merge back on zooming out; no animation under reduced motion.
- The level in use is named in the zoom control ("City", "District", …), so the reader knows what one mark counts.
- Scope: country, region, city, district and the streets that have coordinates. The Graz stub gets `kp:within` from Wikidata P131 (frozen); the pipeline graphs get it from backend.

Export change: every place carries `within` (list of enclosing place keys with coordinates, nearest first); places that only enclose others are exported too. No new bin files: the site maps each bin's place to its display unit per level.

### Export contract (`site/data/`)

Built by `site/build_site_data.py` from graph JSONL/JSON-LD (one file or a folder of shards; `summary.json` is skipped). Refused at the trust boundary: an `llm-agent` place statement without `kp:span` and `kp:run`, a place whose `schema:geo` origin is not `authority`, a drawable place without granularity.

`bins.json`

```json
{
  "meta": {"generated": "<ISO>", "source": "<input path>", "stub": false, "binYears": 10, "placementRule": "kp:placedBy",
           "records": <n>, "placed": <n>, "unplaced": <n>, "undated": <n>, "years": [<first>, <last>],
           "composition": {"placeDate": <n>, "dateOnly": <n>, "placeOnly": <n>, "neither": <n>},
           "origins": {"institution": 0, "authority": <n>, "llm-agent": <n>, "rule-link": <n>, "rule-text": <n>},
           "originOrder": ["institution", "authority", "llm-agent", "rule-link", "rule-text"],
           "placeOnlyPlaces": [{"place": "<placeKey>", "n": <n>, "cells": [["<slug>", <o index>, <r index>, <n>]]}],
           "roles": [<one count per roleOrder entry>], "roleOrder": ["depicted", "creation", "current", "unassigned", "publication"],
           "unplacedBy": {"<slug>": {"n": <n>, "years": {"<year>": <n>}, "placeOnly": <n>}},
           "providers": {"<slug>": {"name": "Graz Museum", "records": <n>, "placed": <n>}}, "providerOrder": ["<slug>", "…"],
           "linkProducers": {"<producer>": <n>},
           "acknowledgement": "<DHinfra.at sentence>", "attribution": "<Kulturpool line>"},
  "places": {"<placeKey>": {"name", "granularity", "lat", "lon", "sameAs", "sameAsStatus", "sameAsOrigin", "sameAsProducer", "geoFrom", "within": ["<enclosing placeKey>", "…"]}},
  "bins": [{"id": "<placeKey>-1880", "place": "<placeKey>", "y0": 1880, "y1": 1889, "n": 12,
            "o": [<one count per originOrder entry>], "r": [<one count per roleOrder entry>], "prov": {"<slug>": 12},
            "cells": [[<o index>, <r index>, <providerOrder index>, <year>, <verified 0|1>, <n>]]}],
  "proposals": [{"place": "<placeKey>", "y0": 1880, "n": 3}]
}
```

- `composition` parts are disjoint and sum to `records`. In `unplacedBy`, `n` = dated without place (`years`) + placed but undated (`placeOnly`) + neither. `placeOnlyPlaces` lists the placed but undated records by place, largest first, in cells of provider, origin slot and role, so the page filters them like the records on the map.
- `cells` are the exact joint counts of a bin by origin slot, role, provider, year and human verification; every count of the page comes from them, so no count is estimated and none changes when record files load. `o`, `r` and `prov` are their marginals. A place's `sameAs` is the link most of its records were placed by, with its origin and producer; `linkProducers` counts the placed records per producer of their own link.
- `proposals` holds proposed locations finer than the primary placement. The geography renderer draws a separate diamond at the proposed place.
- When a graph carries object types, detail records expose `edmType` and `dcTypes`. The Explore exporter publishes the exact per-record memberships in the content-addressed file named by `meta.objectTypes`. All three views use those memberships for typed counts and drill-downs.
- With `--detail-packs`, the base exporter also writes `data/detail-packs/`. The basename in `meta.detailPacks` identifies a content-addressed manifest. Each pack holds complete copies of at most 24 standalone bins and is at most 256 KiB. Large selections use only packs whose members are all requested. Any failed pack is retried through the individual bin files. See the [browser measurements](../knowledge/testing.md#s2-browser-measurements).
- `bins/<id>.json`: `{"bin", "records": [{"id", "title", "provider", "providerName", "url", "kp", "preview", "rights", "rightsUri", "metadataRights", "noDerivatives", "sharedImage", "attribution", "retrieved", "begin", "end", "timeOrigin", "timeField", "timeOriginal", "y", "placement": {"place", "predicate", "origin", "originKey", "statementOrigin", "linkOrigin", "link": {"uri", "origin", "status", "producer"}, "coordinateBridge", "status", "sourceField", "verbatim", "span", "run", "producer", "humanVerified"}, "proposal": {…} | null, "also": [{"place", "name", "origin", "status", "sourceField", "verbatim"}]}]}`. `kp` is `https://kulturpool.at/objekte/<uuid>`; `preview` is the graph's `kp:preview` unchanged: the image rule ([plan.md › Material](../knowledge/plan.md#material)) has one gate, `pipeline/normalise.py`, and the exporter adds none. `rightsUri` and `metadataRights` are the graph's `kp:objectRightsUri` and `kp:metadataRights`; `noDerivatives` is true for a Creative Commons licence with ND; `sharedImage` is the number of records in the graph with the same preview URL when more than one, else null. The exporter refuses a record without `schema:url`, `schema:provider`, `kp:objectRightsUri` or `kp:metadataRights`, and a CC-licensed image without `kp:attribution`.
- Placement: the record is drawn at the place of its `kp:placedBy` statement; a record without it is unplaced; a `kp:placedBy` that is a `kp:currentPlace`, not a place statement, or without coordinates is refused. `placement.origin` is the graph's `kp:placementOrigin`, which stage 7 computes as the weakest along statement, place link and coordinate (data-model.md); the exporter never recomputes it and refuses a placed record without it or with one stronger than its own statement. `statementOrigin` is the origin of the placing statement. The exporter validates that `kp:placementLink` resolves among the place’s `schema:sameAs` entries, comparing GeoNames URIs without a trailing slash. When the statement carries `kp:reconciliationLink`, its URI must match `kp:placementLink` and its origin, status and producer supply `placement.link`. Older records use the matching entity link. `linkOrigin` repeats the resulting link origin. `placement.coordinateBridge` carries the optional rule identifier from the record-local link, or null. The drawer uses the record-local link for the card’s provenance disclosure and shows the coordinate source separately. `originKey` is the record's `o` slot: its origin, or for origin `rule` the graph's `kp:placementRuleKind` as `rule-link` or `rule-text`; the exporter reads the kind and refuses a rule placement without it, dated or not. `timeOriginal` is the date string as the source writes it.

Test inputs: `tests/site/fixtures/graph-stub.jsonl` (Graz Museum, coordinates via GND → Wikidata, frozen in `wikidata-coords.json`; its LLM statements are a string-match stand-in, run `kp:run/stub-string-match`); `data/site/stub-graph/` = that stub plus all other OPEN search documents without place statements (`tests/site/fixtures/make_open_stub.py`). Real input: `data/graph/<sample>` from backend. The exporter refuses a graph that does not meet the record contract (`kp:placementRuleKind`, `kp:objectRightsUri`, `kp:metadataRights`); backend's graphs carry them since fix round 2 (fa2205f), and `site/data` is built from the real S2. `tests/site` runs the exporter on `tests/fixtures/pipeline/graph-sample.jsonl`; the test skips itself only when that sample does not meet the record contract.

### Checks

- First slice (2026-11-30, independent walk-through): all 315 stub records match the harvest in link, title, rights, preview and retrieval date; all 68 LLM verbatims stand at their spans; coordinates equal the frozen Wikidata answer. Fixed from it: a finer LLM proposal hid the institution's place ("Institution names" since 778d26f); a label-rule link to Wikidata looked like an authority link (`sameAsStatus`).
- Design B (2026-11-30): density check within the work profile at 1280 and 360 px for the entry view and an opened mark; on S1 a double count of placed-but-undated records was found and fixed (2ba00ac). Screenshots `data/site/design/app-b-*.png` (stub) and `app-b-s1-*.png` (S1).
- CUBE-02 variants (A cube with time wall, B map and time band, C confirmed or proposed): prototypes removed after the decision, kept in git at commit 46db0a6 (`site/prototype/`), screenshots `data/site/design/{a,b,c}-*.png`, contrast table `data/site/design/contrast.md`, independent web-style review recommended B with C's composition bar and proposal ring.
- Licence and origin round (2026-11-30, independent check on the S2 test harness): export recount exact per origin slot and composition part, default chips, "On the map" = placed − publication places − places from text, drawer source and licence links, "Place only" list. Fixed from it in 0b3e7f4: "Place only" ignored the origin and role filters; undated placements were not validated. Density check within the work profile at 1280 and 360 px for the entry view, `view=without-place&part=place-only` and an opened mark.

### Open points

The current [open decisions](../knowledge/plan.md#open) cover the four-view collection workspace. The questions below refer to the earlier Map, cube and Explore interface. Its [frontend handover](../mission-control/handover/frontend.md) preserves the evidence and commands from that phase.

#### Earlier interface feedback

- Place search: a chosen place becomes the chip "Place: Graz" and the map zooms to it; the drawer opens only from a mark. Recommended in the phase 1 plan (D1) and accepted by the orchestrator, not built; the alternative is to zoom and open the drawer without filtering.
- Place status in four words: "On the map" (placed, dated), "Place without year" (placed, undated), "Name only" (place statement without coordinate or placing statement), "Without place". Recommended (D3) and accepted by the orchestrator, not built; the approved three words would call the placed undated records "On the map", although no view draws them there.
- Widening a filter keeps the records without place: switching on an option that is off by default ("Place from text", an off role) leaves them in the total, while narrowing a default-on option or choosing a place drops them (Phase 0 counting rule, a deviation from the literal "differs from default" rule).
- How to show a proposed authority link: most places reach their authority entry through a rule link with status proposal, also under "Authority file"; the page names status per link in the drawer chain but nowhere else.
- Whether "dargestellt" should be on by default for photographs.
- Terms a first-time reader did not understand, to be explained by glossary tooltips: Authority record, Rule-based link, Place from text, LLM suggestion, unverified, Place source (place versus object), Collection, Place role, Natural history, Undated, "somewhere in …", the breadcrumb, "with place / without place", "Space-time cube" (a cube of what), the "i" icon, the faint grey dots (bins outside the filters) and the meaning of ring size.

#### Design gaps

- Relations are not built (FR-03, US-08): no relation control, none in the drawer.
- Object type uses institution-supplied EDM classes and original type terms. Its optional index loads on opening the facet or following a typed link. Users can choose a class, an exact source term or objects without a usable source term. Existing exports without the index keep their original filters.
- Explore indexes records without a date or place in per-collection files. Exports without this optional index can still show aggregate group counts.
- A country unit is drawn as a disc at its centroid (UI-REVIEW-01).
- The cube’s vertical time scale remains linear and the histogram compresses earlier dates.
- Screen-density measurements from retired List layouts are historical. Check the current Explore overview and comparison separately at desktop and phone widths.
- No-derivatives and shared images are covered by unit tests only; S2 has neither.
- The Natural Earth base map covers Europe. The size of the full export on a static host remains open for phase 2.
- Space-time cube floors (phase 4) reuse the story card and trust switch of the deleted showcase cube (in git up to f6d29d0, `site/shared/showcube.js`). Lessons from its independent check (2026-11-30): the scrubber's domain follows the axis core, not the first and last year; year labels need the wall nearest the camera or a hover readout, since depth shifts the reading by 5–10 years; spans crossing the axis top name their overflow; the authority step names the record's own authority (GND) before derived links; the legend does not overlay the canvas; the tab order follows the visual order.
- Later in content order: phase 4 (Record page, Trust report, Space-time cube floors, Gesamtbestand), LAB-01, ABGLEICH-01, WebGL for single points at full scale, the categorial and relational views on the plug-in API.
