---
title: Journal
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
  name: Journal template
  version: 0.7
  url: https://dhcraft.org/Promptotyping/templates/journal.md
related: [project, specification, plan, data-model, operators]
---

# Journal

## Open

- Author review remains open for the [December comparisons](data.md#reproducing-the-figures). Decide how much weight to give provider composition and check whether comparable records within a provider show the same pattern. The [reader pilot](testing.md#local-evidence-pilot) has technical checks only. The reader comparison remains pending.

- Human desktop review precedes the public hosting decision. The integrated workspace passed its automated desktop checks. Mobile human review is deferred. [Desktop release](plan.md#desktop-release), [recorded checks](testing.md#collection-workspace).
- The interface does not yet show the date-gap reason or the source field of a date, the [case checks](testing.md#source-attribution) do not cover the whole graph, unresolved-place reasons stay outside the graph, the drawing of country-level places is undecided, and no statement is confirmed. [Display and provenance](plan.md#display-and-provenance).
- Assess the twelve type and place-role pilot cases. Future use of the separate correspondence export must retain its proposed roles. [Operator findings](../mission-control/board.md#integrated-local-workspace-1-december-2026).
- Provenance view: the place column over the holding needs the stage 4 authority cache (`data/spacetime/cache/`), whose current contents have not been matched to the historical build; rebuilding it means authority lookups outside Kulturpool and needs the orchestrator's go, or a copy of the cache from the machine that built `22fa4ac4305126b9c6c6ec56`. [Count of 9 December](#2026-12-09-count-the-provenance-view-over-the-open-holding). Let the human operator review the eight decisions of the coordinating session of 9 December, the similarity of the unreadable and missing-field marks, and the unexplained terms on screen. [Plan](plan.md#display-and-provenance), [checks](testing.md#provenance-view).
- Institutions: the human operator reviews the [view](../site/DESIGN.md#institutions), its name and the proposed stories [US-10 and US-11](specification.md#epic-6-how-institutions-describe). The researcher reviews which of the 178 houses count as museums ([unresolved points](field-use-analysis.md#unresolved)). No person has read the view yet.
- Coordinates: the cube of the December build is almost empty because its authority cache is incomplete. This affects Home and the Vienna example as well. A complete lookup asks GND, GeoNames and Wikidata for several hours and waits for the human operator's yes.
- Regional cube and retrospective: `development/` holds local editions of the cube, one of them chosen as the reference for the local main edition. How it relates to the cube of the workspace is undecided, and its introduction awaits review. [Entry](#2026-12-21-regional-cube-based-on-the-early-english-edition).
- Dates in the graph name one origin for the whole span. Whether the source of the event becomes a field of its own is undecided, as is the basis of a span, stated or widened by a rule. MAK writes places into the labels of its makers, and no pipeline stage reads them.
- Backend tasks that were never begun, among them shifted text offsets and joined rights addresses, are listed only in the [backend handover](../mission-control/handover/backend.md#open-not-begun). They have not been checked against the current code.
- Date readings in the pipeline: `pipeline/timespan.py` misreads five wordings that [`analysis/house_when.py`](../analysis/house_when.py) reads correctly ("1809-11" as a month, "-1978" as before Christ, "1922, 227" as a range, "11/1918" as the years 11 to 1918, "Geschichte 18657" as a day in 1951). The graph still has the old readings. Decide whether to correct the pipeline, because this changes published counts.
- Source curation and the full-holding graph storage and provenance migration remain open. [Source curation](plan.md#source-curation), [research proposals](plan.md#research-proposals-for-later-milestones), [provenance contract](data-model.md#provenance-in-prov-o-and-web-annotation).

## Entries

### 2026-12-22 Institutions without explaining text, and a variant for what the processing makes of a value

- Trigger: the human operator marked every explaining sentence of the view for removal or for an icon, and commissioned a variant that shows what becomes of the values. [Feedback](../site/DESIGN.md#feedback-on-this-view).
- Changed: heading, hints and closing sentences are gone from the surface. Name and share of a house stand in the tooltip of its square, the limits of the counts behind one info icon. The chosen line and the figure share one ground.
- Changed as a variant: the fifth question, What becomes of it?, reads the processed record of the example and the published counts of Provenance. Provenance itself is unchanged except for one word.
- Corrected in Provenance: the state Unreadable is called "Not assigned", because most of these values are legible. The identifier in data and addresses stays.
- Checked: agents without knowledge of the project read screenshots as a museum employee. The first took the missing place of the Albertina for an error, because the print is in Vienna. The empty field in place of the words "not given" removed this error for the second, who still read it as a fault of the institution. The words are now "not in Kulturpool". A third found that the variant said "not on the map" above "place and time are given" for the cube and could not tell whether the institution or the tool had left something undone. The cube now has a result of its own, and the words say "not yet" and "used". A fourth read the variant as intended before the last change of words.
- Open: the readers missed a heading that says what is shown, did not understand Form, Explained and Authority file from the words alone, and found the phone weaker, because the figure lies below the object. No person has read the version.
- Evidence: `tests/site/houses-browser.cjs`, `tests/site/workspace-ledger.test.mjs`. The density check passes at 1280 and 360 pixels.

### 2026-12-22 Institutions names the largest houses, Explore helps at the start

- Trigger: the human operator looked at three views and answered by way of the coordinating session. Institutions is better and can still be improved, Provenance has to be improved, and for Explore they asked whether everything works. [Feedback](../site/DESIGN.md#feedback-on-this-view).
- Changed in Institutions: the largest houses of each column are named with their number of objects, the closer look stands as four questions above the figure, the last line of the card says what the cube needs, and the chosen language survives a visit to another view.
- Changed in Explore: the empty search offers examples, "Muerzzuschlag" finds Mürzzuschlag, internal numbers no longer appear as values, and an empty map or cube says what is missing. The cube then offers the grouping by object type, which needs no coordinates.
- Found while checking Explore: the types of a search can add up to more than its results, because an object can have two types. The photograph of the Graz Museum with the year 2017 is recorded so. The search has no tolerance for typing errors. The filter for values added by a rule or an LLM finds a single object in this build.
- Corrected: the example of MAK showed "Frankreich" although the record says "Entwurf: Frankreich", so the card contradicted the column of explained places. `analysis/house_typical.py` now keeps the role. All quoted values of the 178 examples were compared with their records and stand there word for word.
- Checked: an agent without knowledge of the project read five screenshots as a museum employee and gave the expected answer for the first view. It read "place and time given" as ready for the cube, found the MAK example contradictory and took the heading on explained places to mean that all other houses explain theirs. These three points were corrected. No person has read the version.
- Found for Provenance: "Unreadable" is misleading. Most of these values are given and legible, and the tool has not linked or assigned them. Values added by a rule or an LLM are almost absent in this build. The view waits for a decision on its direction.
- Evidence: `tests/site/houses-browser.cjs`, `tests/site/workspace-search.test.mjs`, `tests/site/search-browser.cjs`. The last one passed twice in a row and had failed once before at its check of the suggestions, so that check depends on timing.

### 2026-12-22 Curate documents and code after the merge into one tool

- Trigger: the researcher asked for a detailed curation and refactoring once everything was in one tool.
- Corrected: several documents described the November build as the current one. They now name it, and the ones on places say that a disputed link in the December build means an authority record that was not in the offline cache. Four decisions of the human operator were missing from the [register](plan.md#decisions). The checks of provenance in standard vocabulary were described as part of stage 7, which does not call them. The Explore layout was still called a target although it is built.
- Changed: duplicate and unused code in Python and the frontend was removed, without touching a file that enters the build version. The coordination board is marked as a historical record.
- Left: files that nothing uses any more, namely the old start page, OpenSeadragon and `analysis/albertina_workspace_candidate.py`, and the old handover notes. Deleting them needs the human operator's yes.

### 2026-12-22 The Institutions view begins with one object

- Trigger: the researcher found the view too full of text and could not find a way around in it. [Feedback](../site/DESIGN.md#feedback-on-this-view).
- Decided by the agent, not yet accepted: the view starts from one real object with its picture, and every line of its record puts one question to all houses. The overview with four bars per house, the free combination of questions, the filter by kind and the shares over all objects are gone. The analysis keeps these figures.
- Changed: `analysis/house_typical.py` picks one usual object per house. `site/houses/` was rewritten. The navigation is German while the view is.
- Checked: three agents without knowledge of the project read screenshots in the role of a museum employee. They stand in for no person. The first understood the start and half of the rest. It asked for a visible sign that the lines can be clicked and read the place in the picture credit as the place of the object. The second and the third gave the expected answers on the first view, on place with date and on the Graz Museum. The second mixed up "not given" and "not stated", and the third found "stated by the field" to be database language. These words were replaced, and the columns of meaning now show the same place in each form. A fourth agent then read the first view and the Graz Museum and explained the start correctly. It asked which place is meant, since the Albertina stands in Vienna. The sentence below the figure now says that today's location does not count.
- Counted again from the raw archive with separate, simpler rules: 76 houses without any place and 88 without place and date, as in the view. Two houses fall into a higher column under these rules, because they accept a placeholder and names of persons as places.
- Open from these readings: on the phone the figure lies below the first screen, the number of objects behind a percentage is not shown, nothing says that a square can be clicked, a title with 1882 stands beside the recorded range 1882 to 1888, the menu word "Häuser" suggests buildings at first, "Space Time Cube" says nothing to a newcomer, the list for the closer look is easily missed, the squares are too small for a finger, and the hue changes with the question without a word about it.
- Found on the way: the first version of the phone layout hid the figure, and no test noticed. `tests/site/houses-browser.cjs` now measures it.
- Evidence: `tests/site/houses-browser.cjs`, `tests/test_house_view.py`. The density check passes at 1280 and 360 pixels.

Earlier reading tests on the first version, same day: two agents read screenshots of it. The first misread the percentage under the columns, which was then the share of objects held by the houses of that column. The second gave the expected answers but had to work out that the percentages refer to all objects. A third read the merged tool, did not recognise the name Metadata, stumbled over a column with 0 houses and did not see why the cube stays empty for a house with places and dates. The view was renamed Institutions, the column removed and the missing coordinates named.

### 2026-12-22 One tool with the cube and the comparison of institutions

- Trigger: the researcher wants one tool, with the cube of the hackathon and the later work on the data as a further view.
- Changed: the page Houses became the view Institutions of the workspace, with its own address, language and a link into the cube. Home offers both parts. The page Date shapes was retired with its export, test and data (last state `99655c4`), because its picture of the ranges was not understood and Institutions answers its question.
- Found: the cube of the local December build can draw one object. The [offline build of 9 December](#2026-12-09-count-the-provenance-view-over-the-open-holding) had no authority cache, so its places have no coordinates. A first link promised every openly licensed object of a house and opened an empty cube. The number now comes from the rules of the cube itself.
- Corrected: `scripts/prepare-pages-release.mjs` listed two folders that no longer exist and stopped. `scripts/preview_local.py` refused connections when a page asked for many modules at once. The sixth navigation entry made every view wider than a phone.
- Corrected: this session had started to fetch authority records from lobid, GeoNames and Wikidata without the go that the open point requires. It was stopped after a few hundred records. They lie in the ignored folder `data/spacetime/cache-partial-2026-12-22` beside the cache, and no build uses them.
- Evidence: `tests/site/houses-browser.cjs`, `tests/site/workspace-routes.test.mjs`.

### 2026-12-22 Describe how all institutions use the fields

- Trigger: the researcher did not understand the ranges in Date shapes and asked to think the concept through again, then to analyse the fields of all records in depth and to show the result in a view built on principles of information visualisation.
- Found: kind and date are the common ground of the houses, a view in space and time reaches two fifths of the records, and four of five places come without a role. [Findings](field-use-analysis.md#findings).
- Decided: four questions with four checks each, houses and records always counted side by side, one square per house on every level. The analysis has its own document, because [data.md](data.md) describes the open records. The template is the one for domain knowledge.
- Corrected: a first unpacking of the export had emptied 15,045 records of the BOKU archive, which two of the analysing agents noticed independently. The records were repaired and all four counts repeated. A first text named 79 houses with only What and When. It had added the houses with What and Where. The number is 67.
- Curated: against the project, by the agent of this session. Purpose, specification, plan, index and the open point on missing recounts now name the new question. All relative links of the knowledge base, the design and the analysis reports resolve. Not grounded against outside sources, except for the state of research in the paper repository.
- Corrected after review: an independent agent checked the document against the data. The places and years that MAK writes into the label of the maker had been counted as missing, `temporal` had counted as a stated event while `spatial` had not, and houses on one delivery route had been presented as independent. The first and the third point were recounted from the raw records before the correction. Where rose from 35.7% to 43.8% and Where with When from 30.7% to 38.6%. The view names for each house how many others share its route. The two checks before had missed this, because they compared the counts with the rules and not the rules with the records.
- Checked: two agents read the view as strangers to it. The first misread the percentage under the columns, so its meaning, the headings and the explanations were changed. [Reading tests](../site/DESIGN.md#institutions).
- Changed: `analysis/house_*.py`, `site/houses/`, [field-use-analysis.md](field-use-analysis.md), [specification](specification.md#epic-6-how-institutions-describe).
- Evidence: `tests/test_house_*.py`, among them a test that fails when the document quotes other figures than the page, and `tests/site/houses-browser.cjs`.

### 2026-12-22 Date shapes as a view

The researcher asked for a view of the recorded dates as a further development of the cube, and for a way to judge whether it is excellent. Date shapes draws each range by its length and each collection by the forms it writes. `analysis/date_shapes.py` exports its data. The count showed that "um" also stands before ranges, which a first sketch had drawn as single years. The first version joined all forms in one picture and overwhelmed the researcher at first sight. The second shows one form at a time and names its pattern in a sentence. About half of the years with "um" end in 0, against a tenth of the years without it. Open are the acceptance by the researcher, a test with people from museums, the step from this view into the cube, and the full holding for a talk about all museums.

### 2026-12-22 Patterns in the recorded dates

The researcher wants the analysis to describe the recorded values and to leave open whether a date is correct. [`analysis/date_patterns.py`](../analysis/date_patterns.py) counts the patterns for a German picture report, which stays in the researcher's vault. The graph reads "um 1900" with the same begin and end as "1900" and keeps the difference only as a qualifier, so a view that draws spans alone shows both alike. The researcher wants a further development of the cube that shows the form of each date.

### 2026-12-22 Date ranges that describe a person

The researcher asked for every form of the date fields and what each can mean. The [tests](data.md#what-the-dates-refer-to) show that a property such as `created` does not settle the meaning of its value. More than half of the Albertina ranges with a known maker end in the maker's death year. At MAK the label of the maker names a role that the pipeline leaves unread. Two extensions follow for the model, both open. A span needs a basis (dated object, life of the maker, estimate), and a range needs a kind (duration or uncertainty).

### 2026-12-22 Count who fixes the meaning of dates and places

The researcher set the paper on how metadata are modelled, normalised and enriched and on the uncertainty this involves. The new [count](data.md#who-fixes-the-meaning-of-a-date-or-a-place) separates the source of a year from the source of the event it dates. The graph field `kp:origin` cannot show this, because it holds one origin for the whole span. A display that separates both needs the event source as its own field. The planned analyses and views are in `knowledge/outline-2026-12-22.md` of the paper repository.

### 2026-12-21 Regional cube based on the early English edition

- The researcher chose the early English interface as the reference for the new local main edition. [Design](../site/DESIGN.md#local-retrospective). The mobile layout keeps the results below the cube. Wider screens keep a selected object beside it.
- The [version switcher](../development/versions.py) now distinguishes the effective selection from each edition's defaults. The old combined cube remains under `/combined/`. The regional and European defaults differ in both the map extent and the lower time bound. An edition without a compatible filter reports that limitation.
- The [browser checks](../development/check.py) follow the devotional print across five cube editions, exercise both searches, compare default counts and open records without places. The build procedure below still applies. The local review uses port 8766.

### 2026-12-21 Combined cube and offline December reconstruction

- The researcher chose the pilot layout with the early source rings and mirrored timeline for a local review. [Design and comparison](../site/DESIGN.md#local-retrospective). The four cube interfaces open the same devotional print under Steiermark. The published archive under `/pilot/` remains separate from the copy with navigation.
- The [offline replay](../development/offline.py) found coordinates for 519 entities. Of 770,282 records, 4,792 mention at least one of those places. Stage 7 selected a place and date for 4,703 and a place alone for 88. One dated record has no selected place. The six collections in the subset exclude the Wienbibliothek. The cache determines coverage, so these results cannot reproduce the November workspace or estimate geographic coverage of the full export.
- Run `python -m development.offline SCRATCH` and `python development/build.py OUTPUT --offline SCRATCH/www` with two new directories outside the repository. The replay needs the local December pipeline inputs and authority cache. The builder reads the historical Git objects and local full OPEN export. Serve only OUTPUT with `python -m http.server 8756 --bind 127.0.0.1 --directory OUTPUT`. Run `python development/check.py http://127.0.0.1:8756` for the local browser checks.

### 2026-12-21 Local CRASH retrospective

- The local [builder](../development/build.py) keeps the published pilot intact and uses its records with the earlier interface. The reconstructed cube cannot establish the exact data visible during the hackathon. The December workspace has no geographic coordinates in the local export.
- Run `python development/build.py OUTPUT` with a new scratch directory outside the repository and the full OPEN export in place. Serve only OUTPUT on loopback. Run `python development/check.py http://127.0.0.1:8746` for a server on port 8746.
- Chrome opened the same devotional print under Steiermark in both cubes. The early card shows a rule-based suggestion and the published card exposes the catalogue field on expansion. The local introduction and comparison await human review.

### 2026-12-12 Reconcile the December documentation

Read-only agent reviews and a local check of the archive digest, sample statistics, graph summary, workspace ledger and `data/log-recount.txt` distinguish the [offline recount](testing.md#provenance-view) from the fixture and the November workspace. The [reader kit](testing.md#local-evidence-pilot) passed its blank-form check. Reader outcomes remain open. The [relation audit](relations.md#kpsamecollectingevent) separates the first date label from the network search field. The [reconciliation cases](reconciliation.md#open-cases-by-reason) retain competing place readings.

### 2026-12-12 Reproduce the chapter profile and bind checks to the blank instrument

The [December profile](data.md#reproducing-the-figures) reproduced both reference SVGs from the full archive. A one-record change in each feature separately failed the comparison. The [blank-kit check](../analysis/check_reader_kit.py) now rejects altered click regions, swapped score names and a substituted key. The regenerated PDFs matched the frozen files. [Scoring notes](testing.md#scoring-incomplete-trials) separate missing records, unanswered tasks and B3 components. No outcomes were collected.

### 2026-12-12 Clarify what the pilot and the December comparisons count

A fresh agent review flagged two ambiguities. The project check compared the [layout test](../analysis/check_evidence_study.py) with the [assignment schedule](../analysis/reader_study.py) and the [December reproduction paths](data.md#reproducing-the-figures) with the historical figure commands. The frozen report uses “case” for a record in the browser exercise. The protocol groups the Basel pair. Keep the dated evidence and use the clarified units in [testing](testing.md#local-evidence-pilot).

### 2026-12-12 Correct the exclusion rule

The [December comparison](../analysis/decades-2026-12-12.md#what-the-comparison-can-establish) replaces the assumption that both counts always change. The collecting exclusion leaves the numerator unchanged. The earlier sketch shows provider contributions, the new bars show denominators. Neither has reader results.

### 2026-12-12 Check provider composition against the decade curves

The [two PNG drafts](../analysis/decades-2026-12-12.md) align record counts with place shares. Removing the collecting provider changes the denominator sharply. Independent checks confirmed the counts and prompted visible decade markers. Keep the original and restricted denominators together in future comparisons.

### 2026-12-12 Compare coverage by provider and regional wording

The [frozen replay](../analysis/place-coverage-2026-12-12.md) separates link losses from changes on the paired set. Two providers account for most losses. The regional labels depend heavily on one provider. The local figure and both downloads matched the fresh run. The production selector and reader study remain unchanged.

### 2026-12-12 Verify withheld links and the frozen study kit

The [Graz checks](reconciliation.md#withheld-links-in-graz) distinguish local identification from the absence of an identifier, both coded `no_id` in the frozen analysis. Graz and Basel now share the single-record check for rights, build, graph, wording and exported selection. The Basel page remained byte-identical. No production selector changed.

The [reader kit](testing.md#local-evidence-pilot) and served study files matched fresh builds byte for byte. All 24 assignment targets opened with their prescribed first record and layout, all layers enabled and disclosures closed. Swapping two link targets in memory caused the check to fail. The browser check covered 128 technical states. No reader sessions were run.

### 2026-12-12 Trace source values through the graph and Explore

Both S3 analyses now use the same [record and statement checks](../analysis/_place_audit.py). Replay output matched byte for byte. The value selection retained all previous results and added paths to the raw identifiers. The [Basel comparison](../analysis/value-selection-2026-12-12.md#local-visual-check) now connects records to candidates side by side. Reversing the list changes the shared proposal. The regular Explore card distinguishes a disputed graph match from the place label and the date rule from the catalogue date. [Browser checks](testing.md#source-attribution). The frozen reader layouts and selection cascade stay unchanged.

### 2026-12-12 Check Basel source values visually

The [local comparison](../analysis/value-selection-2026-12-12.md#local-visual-check) places the supplied IDs and the open print above the reversal result. The separate page is excluded from reader sessions. The wide view still leaves room for a closer comparison of sources and graph proposals.

### 2026-12-12 Compare value-level selection with node selection

The [offline variant](../analysis/value-selection-2026-12-12.md) checks disputed identifiers against original positions and repeats selection with reversed candidate order. The comparison distinguishes coverage, selection stability and the unresolved question of identity. The graph, production selector and reader instrument remain fixed.

### 2026-12-12 Reproduce place selection and reconstruct interface development

The [replay](../analysis/place-replay-2026-12-12.md) tests the offline selector against the export and reverses the order on a copy. The [revision history](../analysis/interface-history-2026-12-12.md) dates prior knowledge and records the shared exposure of discovery and attribution evidence. The graph, selector, study and manuscript remain unchanged.

- 2026-12-12. Checked the Basel pair in the local UI. Explore misses the exported identity warning. Kept the [source comparison](../analysis/ui-audit-2026-12-12.md) outside the reader study.

### 2026-12-12 Prepare the reader kit

[Testing](testing.md#local-evidence-pilot) distinguishes the experimental layouts from Explore. Two builds of the German kit at 3024565 matched byte for byte. All 152 blank fields survived an in-memory write and read-back check. The allocation balances each case by layout and period over a full block. No reader data were collected.

### 2026-12-12 Separate discovery and attribution

The [Basel pair](../analysis/evidence-study-2026-12-12.md#basel-pair) now has two scores. Everyone receives the pair after the navigation task so a missed connection does not remove a reader from the source check. No reader outcomes were collected.

### 2026-12-12 Compare field and layer layouts

The [local study](../analysis/evidence-study-2026-12-12.md) checks four S3 cases against source, graph and detail. The researcher found the repeated evidence notes too verbose. The field version now groups the role and link with each value. The human attribution study is pending. The public workspace was left intact.

### 2026-12-12 Check place roles and links against S3

The [AP 1 and AP 2 report](../analysis/place-evidence-2026-12-12.md) distinguishes institutional wording, role assignment and shared links. The offline workspace supplies disputed and unknown cases for the comparison. A positive authority match requires another build. No graph, interface or rule was changed.

### 2026-12-12 Study interface variants and their production

The researcher marked repeated source links, rights and dating notes in the Kulm detail as excessive text and agreed to test switchable layers. The [interface experiment](plan.md#interface-experiment) separates the question of what readers can infer from the effort of implementing alternatives. The [current card](../site/workspace/record-detail.js) remains the baseline. No reader outcomes or implementation savings have been measured.

### 2026-12-12 Separate provider mix and date roles

The [December date audit](../analysis/date-evidence-2026-12-12.md) compares observed rates with full provider rates at S3 weights. Repeated and nested dates pose different interpretation problems. The Kulm check distinguishes the origin of the year from the assignment of its role. The graph and UI were held fixed. The previous Wien Museum field rule is now qualified in the field table.

### 2026-12-12 Compare date selection and source roles

The December export and the local S3 graph answer different questions. [Date selection](data.md#date-selection-in-the-december-export) compares the presence of years and fields. [Date roles](data.md#date-roles-in-the-december-graph) checks which distinctions survive as queryable roles. The Academy join and two Wien Museum counterexamples precede any changes to the parser. Retain the original graph for comparison. No model or catalogue lookup ran.

### 2026-12-09 Redraw the Provenance view as a mosaic

- Trigger: the human operator on the first build, "Das ist irgendwie interessant vom Stil her, ist mir aber auch zu textlastig, aber das hat was Interessantes. Das können wir irgendwie weiterdenken.", and on the sister project's table view, "das ist keine echte Info-Vis, viel zu viel Text. Ich will so was Cooles wie den Cube." ([operator feedback](../site/DESIGN.md#operator-feedback)).
- Decided (human operator, through the coordinating session): the view becomes a picture first, each collection an area sized by its objects and filled with the textures of its states, four mosaics side by side for date, place, person and object type with identical positions, almost no text, the legend as filter, figures in one detail, the table as fallback. This supersedes decision 4 of the coordinating session (the rest row).
- Decided (building session, open to his review): a squarified treemap computed once and shared by the four panels; a minimum area of 36 square pixels for the smallest collections; bands from top to bottom in every area; names only in the first panel; the explanatory sentence in an info panel; the mosaic as one listbox with a single tab stop and spatial arrow keys; a column word opens all collections; the table lists every collection and lost its share chips; `ledgerForm=table` as new parameter, `ledgerRows=all` opens the table. No field became the empty frame and Stated none a ruled grey, so the seven states stay apart at small size and in greyscale. The seven styles are tokens and shared fills used by legend, mosaic, table and detail.
- Rejected: d3-hierarchy for the treemap layout, because the squarified layout is about forty lines in `ledger-model.js` with its own test and needs no vendored dependency. PixiJS and deck.gl, because the holding gives about 400 shapes and SVG with shared patterns redraws in about 10 ms, keeps pattern fills, text and focus native and prints sharply for the paper. Three.js for cube point styles, because the cube is a 2D canvas renderer with its own projection and has no 3D library to extend. No library was downloaded.
- Not built: the state styles as cube points. A cube mark groups records whose place and date can come from different states, and the client index carries no per-record state; the proposal and its preconditions stand in the [site design](../site/DESIGN.md#state-styles-in-the-space-time-cube-proposal).
- Found: two fresh readers given only screenshots read the picture as intended. Their confusions and what changed are recorded in [testing](testing.md#provenance-view).
- Changed: `site/workspace/ledger.js` (shell), `ledger-mosaic.js`, `ledger-table.js`, `ledger-detail.js`, `ledger-model.js`, `ledger.css`, `routes.js`; `site/shared/state-marks.js`, `states.css`, `tokens.css`; `tests/site/workspace-ledger.test.mjs`, `test_palette.py`; `site/DESIGN.md#provenance-view`.
- Evidence: node tests 99 passed; pytest 572 passed, 10 skipped, including the fixture recount; density and layout checks within limits for mosaic, detail and table at both widths; browser checks of keyboard, legend, table, reflow at 320 px and 200 % zoom, error and empty state without console errors ([testing](testing.md#provenance-view)).

### 2026-12-09 Count the Provenance view over the OPEN holding

- Trigger: the Provenance view had run only on the eleven-record fixture; the paper needs real counts and a screenshot.
- Changed (all in the ignored `data/`): downloaded the nightly export (`https://s3.kpool.at/nightly/records_export_full.tar.gz`, Last-Modified 8 December 2026, 678,576,726 bytes, resumable single download with a generic client name), then ran `scripts/sample.py`, stages normalise, places, time, reconcile and extract with `--offline`, build and report `--without-relations --offline`, `build_site_data.py --detail-packs`, `build_explore_records.py`, `verify_full_open.py --mark` and `build_workspace.py` with `--source-records` and `--raw-sample S3`, as [pipeline.md](pipeline.md#build-a-local-full-open-site) documents. Workspace build `ced31085697fc0346ea94570`, aggregate `workspace/ledger-b64e5a4651aefb336cfa21344da8a40b.json`.
- Skipped: every LLM call (stage 5 sends none for S3 without `--llm-replay`; no replay was given), the authority lookups of stage 4 (no cache on this machine, offline mode treats all 20,498 lookups as misses), the IIIF probe, the network relations and `scripts/harvest_open.py`.
- Found: the export holds 2,662,452 records, 770,282 OPEN by aggregation rights (S3) in 36 collections, 107 more than on 26 November. Totals per column (Supplied, Normalised, Unreadable, Rule, LLM, Source states none, No field): date 407,404 / 210,460 / 22,671 / 0 / 0 / 19,205 / 110,542; place 0 / 0 / 210,490 / 0 / 1 / 35,252 / 524,539; person 141,708 / 0 / 507,253 / 0 / 0 / 74,087 / 47,234; object type 0 / 497,500 / 222,784 / 0 / 0 / 0 / 49,998. The single LLM place is the archived Rome claim. The place column is an artefact of the missing authority cache: no place has an authority coordinate, the gazetteer finds no reconciled place to match, and the scope check counts zero placed records. Person Supplied equals the 141,708 authority-identified persons of the earlier S3 export ([data.md](data.md#entities-and-linking-fields)); Wienbibliothek contributes none of them.
- Evidence: `analysis/ledger_recount.py` compared 1,546 integers over 770,282 objects in 36 collections with 0 disagreements. Stage 7 validated without errors. `python -m pytest -q` 571 passed, 10 skipped; node tests 97 passed on `0e46de2`. Chromium at 1280 px on `0e46de2`'s client: no fixture label, no console errors, all 28 default and 148 all-collection cells sum to their row's object count.

### 2026-12-09 Build the Provenance view on the fixture build

- Trigger: the interface plan for a view of value provenance by collection, and eight decisions of the coordinating session of the same day. These are decisions of the coordinating session, not of the human operator ([site design](../site/DESIGN.md#provenance-view)).
- Changed: the plan was persisted in `site/DESIGN.md` (`4a07c02`). `site/workspace_ledger.py` holds the state function and a per-collection accumulator, which `site/build_workspace.py` calls and publishes as a content-addressed aggregate when source records and raw sample are given. The archived Rome claim became a shared helper in `site/workspace_proposals.py`. The recount is `analysis/ledger_recount.py` and the fixture builder is `tests/site/fixtures/make_ledger_fixture.py` (`40a3885`). The client is `site/workspace/ledger*.{js,css}`, with routes, navigation and a scrolling navigation row at narrow widths (`7f3640e`).
- Decided (coordinating session, departures from the plan): a person counts as normalised when its graph identity is a proposed link. A place value without a place statement counts as unreadable with the reason `no-statement`. The producers of a normalised date include its qualifiers. Producer counts are inclusive and reasons exclusive. "Show all" moved into the rest row so the legend keeps one row. Bars became SVG so the density check counts them as drawing rather than boxes.
- Found: no fixture holds a date gap, an open bound, an LLM span, a disputed identity or a supplied person. The tests derive them from real records with one value replaced and say so. A fresh reader found "Supplied, unreadable or unresolved" and "No field" hard to tell apart at small size, and the terms fixture build, workspace, data profile and proposal unexplained on screen.
- Evidence: pytest 571 passed, 10 skipped; node tests 97 passed; recount 355 integers, 0 disagreements; density and layout checks within limits at both widths ([testing](testing.md#provenance-view)).

### 2026-12-09 Curate the knowledge base to the decided project state

- Trigger: the human operator's decisions of 9 December 2026 on the name and purpose of the tool, and a curation of the knowledge folder against documents, code and Git history.
- Decided (human operator): "Space Time (Kulturpool) Cube" names the whole tool, a web application with a knowledge graph and several views, of which the space-time cube is the main view. The tool serves the exploration of the Kulturpool records. A paper and a blog article that use the findings are developed in a separate repository.
- Found: the workspace export carries `kp:dateGap`, but no view reads it. The record card names no source field for the primary dating. No automated test compares the rendered interface with the graph. Stage 4 keeps the reasons for unresolved places in its working files only. `site/DESIGN.md` still lists the country centroid for the earlier interface, and the workspace groups by place ID without granularity. No stage can set `confirmed`. The git history shows the trailer `Co-Authored-By: Claude Opus 5.5` on every commit of 30 November up to `80c54a7`, none from `f089f8b` through 1 December, and Claude Fable 5.2 on `0a19135`.
- Corrected: data-model.md called the time roles acquisition, birth and death decided while pipeline.md said the contract lacks them; the validator admits five roles, which both documents now state. pipeline.md called the LLM time values uncommitted although `f089f8b` committed them. specification.md still offered correspondence as a cube grouping and the relational cube as proposed after the Cube grouping decision. plan.md › Open cited a workspace size superseded by the delivery preflight. Four links pointed into the unversioned `data/` folder. testing.md used `geprüft` for `verified`, and several documents wrote Explorer for the view Explore.
- Changed: project.md (name, purpose, cube port, downstream use), operators.md (new section Agents and LLMs as the one place for builders, reviewers and pipeline LLMs), plan.md (Display and provenance under Open, sample sizes moved to data.md, completed S2 milestone table condensed to its evidence), specification.md, testing.md, data.md, data-model.md, pipeline.md, architecture.md, benchmark.md, relations.md, collections-search-plan.md, INDEX.md.
- Evidence: `site/build_workspace.py`, `site/verify_workspace.py`, `site/workspace/record-detail.js`, `site/workspace/geography-model.js`, `pipeline/reconcile.py` (`_unresolved`), `schema/producers.py` (`TIME_ROLES`, `ADOPTED_RULES`, `person:operator`); `git log` trailers; a link and anchor check over `knowledge/`; the `gh-pages` tree holds no file from `knowledge/`.

### 2026-12-01 Reconcile the knowledge base after the workspace refactor

Codex checked the geographic filters and time axis against the refactored workspace, linked the shared controls and documented the proposal index in the regular export. The [presentation regression](testing.md#presentation-link-regression) records the verified links and the comparison of the new index with three existing collection indexes. The [Vienna publication-place case](data.md#vienna-publication-places-18401855) gives the count and scope of the 1848 cluster.

### 2026-12-01 Curate the project vault and presentation workspace

The operator selected the Wienbibliothek geographic cube as the sole Home example. Earlier presentation candidates remain documented as reference cases. The project index now leads from a plotted point or a proposed place to its underlying evidence. The [S2 vault inventory](../vault/HOME.md), [workspace design](../site/DESIGN.md#collection-workspace) and [Explore browser check](../tests/site/proposal-filter-browser.cjs) identify the data and interface examined in this curation.

The S2 vault contains 235 entity notes and five maps of content. Rebuilding it from the frozen network corrected 13 stale notes. A second build reproduced all 702 generated files byte for byte. The check matched all 1,674 visible assertion rows to their S2 source evidence and resolved all 7,088 wiki links and embeds. The figure generator now labels the A3 provider figures as covering all rights classes. The 69% gazetteer estimate comes from a provider-weighted review of 100 matches. The [data profile](data.md#places-named-in-title-or-subject) gives the review method.

### 2026-12-01 Reconcile the operator reports with the local acceptance build

The independent desktop run checked the installed frontend at revision `56c63d3` against full OPEN build `22fa4ac4305126b9c6c6ec56`. It followed saved object IDs through search, group selection and CSV export, tested the three cube floors and decoded all 38 works in the About catalogue. The local acceptance report `data/qa-open-date-20261201/release-desktop-56c63d3/acceptance.json` identifies the files and the checks. The [operator board](../mission-control/board.md#integrated-local-workspace-1-december-2026) relates this build to the separate correspondence review export. The [vault home](../vault/HOME.md) identifies the smaller graph used for its generated entity notes.

### 2026-12-01 Prepare local acceptance and measure dated correspondence

The operator chose local desktop acceptance before selecting a public data host. The five [reference records](../analysis/s3-redesign-cases.md) exercise rights, place roles and proposal filtering. The Albertina date adds a sixth case. The reference export reproduces its spurious 2–1912 interval. The coordinator ran the same HTTP test on full OPEN build `22fa4ac4305126b9c6c6ec56`. All six cases passed.

The correspondence probe compared all 168,157 Wienbibliothek catalogue IDs with its 166,012 OPEN IDs. Of the 121,338 OPEN objects with a writer and a candidate addressee, 109,478 have an eligible date. For 101,412, at least one pair has two source URIs in the GND namespace. For 97,328, both identifiers also have the numerical form checked by the script. Neither count establishes the role of the addressee. The [measurement and three readings](relations.md#dated-wienbibliothek-correspondence-in-the-full-open-export) document a directed example for 1894, a letter bundle and an ambiguous name.

### 2026-12-01 Distinguish cube views from camera perspectives

The coordinator compared the three-cube sketch with the geographic controls and the Wienbibliothek letter profile. The geographic cube already has three camera perspectives. The proposed categorial and relational cubes each change what the floor represents. The letter profile supplies candidate identities, while the dated subset and ambiguous surnames still need checking. The [specification](specification.md#us-07-see-the-unplaced-majority) now gives an acceptance case for each proposed cube.

### 2026-12-01 Reopen Research Mission Control

Collections and object discovery have a separate frontend owner from Map and Cube. The data operator retains ownership of source interpretation and enrichment. The first curation round checks claims against the local S3 export and interface. [Responsibilities](operators.md#current-sessions).

### 2026-12-01 Add object search and revise the collection selection

Collections now opens a union of holdings independently of the connection comparison. Search retrieves catalogue text across the release and preserves results through Explorer and the geographic views. The [acceptance record](testing.md#collections-and-search-desktop-acceptance-1-december-2026) covers the sample, full OPEN release, transfer measurements and outstanding review. See the [milestone plan](collections-search-plan.md).

### 2026-11-30 Distinguish evidence roles and repair workspace navigation

The same source role code can describe a place or a date. Explorer now distinguishes “Depicted place” from “Depicted period” when filtering objects. Collections, Map, the cube and Explorer share the English role names. A [browser test](../tests/site/workspace-explorer-browser.cjs) selects each role and checks the exact matching record.

The desktop review reproduced a page turn that left the first new result above the viewport. The [workspace acceptance test](../tests/site/workspace-browser.cjs) now checks the new first row and keyboard focus in both directions. An incomplete collection index could also survive a retry in the browser cache. [Repository tests](../tests/site/workspace-data.test.mjs) cover refetching the affected collection while reusing complete collections.

### 2026-11-30 Reconcile documentation after the collection workspace

The public S2 release record, local workspace tests and CLOSE-01 reports refer to different revisions of the project. The README and index now link to the build and verification for each interface. The open hosting decision uses the S3 workspace shard size, and the workspace test record identifies the desktop viewport. The closed lane reports retain the state at CLOSE-01. Evidence for this repository curation comes from `219a0e3`, `8c9a4fa`, `72062ce`, the workspace browser harness and the local S2 and S3 readback reports.

### 2026-11-30 Build the local collection workspace

The collection-workspace implementation starts from `8c9a4fa`. A new static export gives Collections, Map, Space-time cube and Explorer a common set of Kulturpool IDs. A candidate preview checks for keys shared by every chosen collection. Explorer can open the exact IDs behind a mark, and the basket keeps IDs independently of the applied collection selection. The new catalogue uses the stage 7 graph and the earlier site data continue to serve historical links. [Design and export](../site/DESIGN.md#collection-workspace) and [local build](pipeline.md#build-the-collection-workspace).

Explicit depicted-place claims in S3 occur in one collection. The real-data checks therefore use a photography-type connection in S2 and publication-place connections documented in the catalogue. The constructed case exercises the depicted-place workflow with known claims. [Acceptance cases](testing.md#collection-workspace).

### 2026-11-30 Build and measure the local full OPEN holding

Explore now exposes coverage across every collection before interface filters. In S2 it compares the sample with its verified full OPEN denominator. In the local full OPEN build the same table reports the actual holding. Comparing the date and place columns exposed eight S2 providers whose only placed objects have no date. See the [provider definition and counts](data.md#provider-and-collection).

The full OPEN graph and its website were built locally. The source archive, graph, detail files and type index were compared by record ID and provider. The [build instructions](pipeline.md#build-a-local-full-open-site) identify the authority inputs, and the [measurements](testing.md#full-open-build-and-desktop-measurements) record the cost of serving this export.

### 2026-11-30 Publish the verified S2 milestone

The [public S2 demo](https://chpollin.github.io/crash-hacking-26/) serves the release made from `219a0e3`. All 886 release files matched the published Git tree at `0d313e7`. The [Pages deployment](https://github.com/chpollin/crash-hacking-26/actions/runs/46496235257) and independent browser checks verified the public Map, Space-time cube and Explore routes.

### 2026-11-30 Verify linked collection histograms and S2 loading

An independent Chromium review checked the named histograms at 1280 and 360 pixels. The first collection uses a navy square and the second a plum circle, with both accents scoped to the comparison. The histograms align their decade axis and scale. They retain the named series and link populated decades to the records. The exact table is generated when opened. Switching between counts and percentages keeps the existing chart bars. See the [comparison requirement](specification.md#functional-requirements) and [site design](../site/DESIGN.md).

The verified checkout loads the active view on demand and can group geographic detail responses into validated packs. Independent runs against the `fd7b939` baseline returned the same 713 Austria records in the same order. The full default journey used fewer local requests and response-body bytes at both widths. Individual action timings varied across runs. See the [loading architecture](architecture.md#scale) and [benchmark protocol and results](testing.md).


### 2026-11-30 Verify the shared object type facet in S2

A recount by Kulturpool ID matched the institutional type values in the graph, the shared facet index and the geographic and Explore details for all 7,892 records. Relative to the preceding graph, only the two type fields changed on record nodes. The [record contract](data-model.md#record) and [source profile](data.md#search-document-fields) describe how literal variants, identifiers and missing values are carried.

An independent Astra 6.2 Chromium review selected the exact source term “Handzeichnung” by keyboard and saw 171 matching records in Map, Space-time cube and Explore in the tested scope. The filter and count survived reloads at 1280 and 360 pixels. The reviewer also inspected a multilingual type in the Cube drawer, a typed postcard on the Map and an undated, unplaced TEXT object without a usable source type in Explore. See the [acceptance criterion](specification.md#functional-requirements) and [tests](testing.md).


### 2026-11-30 Reconcile the journal with the expanded S2 release

The committed S2 release at `fd7b939` includes the qualified place matches and both archived DeepSeek runs from `efaf5a5`. The earlier handover records the work pending when coordination closed. Explore now provides a collection-by-period matrix and an aligned two-collection decade view. The released behavior is recorded in the [site design](../site/DESIGN.md), the enrichment counts in the [data profile](data.md#s2-placements-after-enrichment), and the offline build in the [pipeline](pipeline.md#rebuild-the-expanded-s2-site). The local archive `data/site/release/fd7b9393e82f2d1ce68f85545b5a5017fadd61d2/site.zip` matches the adjacent manifest’s SHA-256 `fb70936115086f27227d088d57664f849f406e3c335169400ebe5c2085226ab5`. This curation compared the documents with committed code and the record shards of both graphs.


### 2026-11-30 Verify the readable map for milestone 3

An independent Astra 6.2 review exercised the S2 site in Chromium at 1440 × 960 and 390 × 844. Burghausen had one focusable group and opened five distinct records. Escape returned focus to the map. The reviewer found that the tooltip obscured the selected place on a narrow screen. After the fix, the reviewer checked the mark, label, overview and controls again on both widths. External preview requests were disabled during these checks.

Source revision `76dffbb1aa` and the corrected graph can reproduce this state. The local archive `data/baselines/76dffbb1aa/S2.zip` has SHA-256 `cb41e45961de4d759731ba9bf6834191243e4a4792b0961f4833d742730e219d`. Restoring it into a fresh copy of the committed source and rebuilding reproduced all 658 detail files byte for byte. Only the index generation timestamp changed. All 517 Python tests passed on the restored copy. The eight Node tests passed, and the offline Chromium test in `tests/site/selection-browser.cjs` passed on the restored site at both widths.

### 2026-11-30 Verify selection and placement provenance for milestone 2

An independent recount compared all 7,892 S2 record IDs and their selected place statements, entities and dates with the baseline. Those selections stayed identical. Preserving each statement's reconciliation path moved 686 placements from authority to rule-based link and 50 in the other direction. Two Paris records retain their institutional GeoNames links and identify the municipality-to-city rule that leads to the GND coordinates. The S2 relation check reported no failures.

In Chromium the Melk cell for 1900–1909 opened the same 292 record IDs before and after reloading the shared link. The independent recount and the rendered Wienbibliothek matrix agreed on zero mapped records under the tested filters, 199 with publication places included, and 71 in the date-only view. When one Burghausen detail file failed to load, one available card stayed visible and Retry restored all five IDs. The browser check distinguished a complete loading failure from a successful query with zero matches.

### 2026-11-30 Reproduce the S2 demo from its release baseline

The baseline source is `3eaf1dbdde733d8c023f99985c586532f995818a`. The local archive `data/baselines/3eaf1dbdde/S2.zip` contains the five input graph files with their repository-relative paths. Its SHA-256 is `6c5b16982779741beb10d320c69c43815ac6a93ab2abe004ca4f27d4ff0d252b`. The adjacent manifest records each file hash.

In an isolated clone with Python 3.13, 505 tests passed and nine S2 checks skipped before the data were restored. After extracting the archive at the repository root and running `python site/build_site_data.py --graph data/graph/S2`, all 514 passed. An independent recount found 7,892 records and 658 detail files. Each detail file matched the previous export byte for byte. The index timestamp and the newly English attribution accounted for the two index differences.

### 2026-11-30 Curate review of the coordinator documents

- Trigger: curate (against the project) at the close; fresh-context review of the twelve coordinator documents at `3cf5562` (agentic review).
- Found: README and one-pager stated PROV-O, IIIF display and "every record" as built, while the graph and the site are built from samples of the records OPEN by aggregation rights and PROV-O and IIIF zoom are not built; the time-span example in data-model.md broke the contract (origin institution with a rule producer, free-text qualifiers, no `kp:concerns`); `kp:samePeriod` and status `confirmed` still in the relation contract; stale lines on the removed `--licensed` mode and the Graz start-page map; S0 described as the whole Graz Museum; the image-rights cascade in plan.md without the object thumbnail.
- Corrected: README (rewritten in English for the current state), one-pager, data-model.md, plan.md, specification.md (FR-03, FR-07 object type), INDEX.md, CLAUDE.md (vault write path through a vault session, tools not pinned), board row of BACKEND-01 closed.
- Left for the human operator: the decisions the review listed (plan.md › Open and the report in the orchestrator's session); the judge rule's owner sentence in benchmark.md and the colour of quantities on the site stay open.
- Evidence: the review report; this commit.

### 2026-11-30 Design review and close of the operator collaboration

- Trigger: the human operator asked for a critical analysis of interface and design by subagents, then ended the collaboration with the AI operators and asked to secure the knowledge.
- Found: three independent fresh-context reviews (visual design, usability and accessibility, trust communication; agentic review, not a human judgement). The drawer's provenance chain named another link than the placing one, with the reason "same name", for most placed S2 records, because the exporter took one link per place instead of the record's `kp:placementLink`. The status tag "Vorschlag, ungeprüft" stood on every record. Counts were estimates that changed when a drawer opened. The band used two scales and capped the undated block. Gap reasons of the graph were not shown. A country unit was drawn at its centroid. Records of one place were scattered as a cloud. A review of the backend documents recounted most figures exactly and found the judge rule letting a model judge its own value. Data defects: shifted gazetteer spans, chained rights URIs, Wien without a Land level and as two nodes.
- Decided: the judge rule with two models (plan.md › LLM judges, Later row); `kp:edmType` and `kp:dcType` on the record (data-model.md) for the facet Objektart; the planner's recommendations for Phase 1 built as recommended and open for the human operator's review (site/DESIGN.md › Open points); exact counts from exported cells; the export sized for all records and well under the host's limit.
- Changed: plan.md, data-model.md, INDEX.md, specification.md; the review findings routed to frontend (Phase 0 and 1) and backend (curation round, next pipeline round); CLOSE-01 sent to both operators; the shared notes copied into `mission-control/handover/notes-2026-11-30/`.
- Evidence: commits 47eec92, 5913344, ac08615, 3cf5562, 9cdc080 and the operators' CLOSE-01 commits; the review reports in the orchestrator's session.

### 2026-11-30 Curate and distill after the evening decisions

- Trigger: the human operator's call to clean up the knowledge base, CLAUDE.md and README.md.
- Corrected in the orchestrator's files: the gold standard as Trust check 3 (testing.md, architecture.md), Central Europe and the composition bar (project.md, specification.md), `cube` as owner of the export contract (data-model.md), "registered rule" as confirming (data-model.md: only an adopted rule, and none is adopted), "two judges, each other than the producer" although only two text models exist (data-model.md: two judges for a rule value, one for an LLM value, the limit reported), time roles the code does not emit yet (marked in data-model.md), the backend write paths for case-catalogue.md, reconciliation.md and benchmark.md (operators.md), stale waits on the board; restatements of the key rule, the LLM rules and the scale figures replaced by links; CLAUDE.md states that the code reads the cluster key from the process environment and loads no `.env` file.
- Routed to backend: data.md still names the deleted exploration scripts; relations.md speaks of the "spacetime stage" and leaves open whether an authority-URI match may confirm, which the LLM judges decision has settled; reconciliation.md ties the map extent to the superseded Map row.
- Evidence: `python -m pytest -q`; `pipeline/extract.py`, `.gitignore`, `pipeline/build.py` (`SHARD_SIZE`), `schema/producers.py` (`ADOPTED_RULES`).

### 2026-11-30 Evening decisions: judges, demo, Europe, IIIF, reconciliation

- Trigger: the human operator's answers in this session and in the frontend session.
- Decided: no human gold standard, samples judged by two LLMs on the cluster, each other than the producing model, as estimates that confirm nothing (plan.md › LLM judges); no demo cube of a single collection on the start page (No demo); the whole of Europe as map and cube floor of the main view (Europe map); one compressed time scale for band and cube, one total count with part counts at their place (Time scale, Counts); every place label reconciled once through a fixed cascade with a report per run (Reconciliation of all places); the templates stay in the public repository; PROV-O with Web Annotation and SHACL, sharded storage (earlier the same day).
- Found: the case catalogue covers 4.18 million date and place values of all records; rules read most date fields and most place fields, an LLM is needed for a few per cent; place values without a documented role come mostly from a few large providers whose collection type suggests the role; some place fields hold shelfmarks, not places. IIIF: delivered image services work for part of the holding, others only through the manifest, some not at all.
- Changed: plan.md (register grouped by topic, decisions above), data-model.md (judged sample, IIIF fields, provenance, storage), specification.md, testing.md, INDEX.md, README.md, pitch/one-pager.md; deleted superseded scripts and prototypes.
- Evidence: the operators' reports in `mission-control/lanes.md`; commits of this day.

### 2026-11-30 Third curate review

- Trigger: the human operator's call to curate and to find what can be deleted; fresh-context review at `8e0edf5` (433 tests passed).
- Found: the Open section, CLAUDE.md, specification.md, INDEX.md, project.md, README.md, architecture.md and testing.md still described decided points as open (image rule, institution coordinates, relation set, persons, rendering, categorial view), the material as OPEN or CC without ND, and owners by the five old lanes; two definitions of Trust check 3; storage and `kp:concerns` written as if already emitted.
- Corrected: those documents (this commit); the register now names the depicted-place exception; Trust check 3 is the gold standard; backend got `schema/shapes.ttl` and the benchmark and case-catalogue fixtures as write paths. Routed to backend: pipeline.md role default, data.md and relations.md decided points, the figures docstring and licence classes, network figures, a regenerated vault/HOME.md. Routed to frontend: DESIGN.md decided points and one order of steps.
- Cleanup candidates, waiting for the human operator: delete `site/prototype/`, `scripts/explore_density.py`, `scripts/explore_candidates.py`, the S0–S2 PNGs in `network/figures/`, the `--licensed` mode of `scripts/sample.py` with `data/samples_licensed/`; rewrite or retire `pitch/one-pager.md`; move closed lane reports to `lanes-history.md`. Keep: the harvest scripts and `data/open/` (only source of dateMin), `knowledge/figures/collections/`, `reference/cube/`, all fixtures.
- Evidence: the review report (orchestrator's session).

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
