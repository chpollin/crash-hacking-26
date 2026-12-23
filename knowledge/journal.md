---
title: Journal
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-23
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
- Counts of the processing: the place column of the offline build of 9 December needs the stage 4 authority cache (`data/spacetime/cache/`), whose current contents have not been matched to the historical build. Rebuilding it means authority lookups outside Kulturpool and needs the human operator's yes. [Count of 9 December](#2026-12-09-count-the-provenance-view-over-the-open-holding).
- Institutions: the human operator reviews the [view](../site/DESIGN.md#institutions), its name and the proposed stories [US-10 and US-11](specification.md#epic-6-how-institutions-describe). The researcher reviews which of the 178 houses count as museums ([unresolved points](field-use-analysis.md#unresolved)). No person has read the view yet.
- Coordinates: map and cube now draw the December records whose places the published S2 site had already placed ([entry](#2026-12-22-fill-map-and-cube-without-a-lookup)). Frequent names such as Weimar, "Frankfurt, Main" and Döbling are still missing. A lookup at GND and GeoNames would add them and waits for the human operator's yes.
- Browser tests: `workspace-browser.cjs` now runs to its end on the December build. Three checks wait for authority records that are absent here. The part on S2 and `geography-browser.cjs` ran on 23 December on an S2 export built offline. Both stopped at places without coordinates, so neither counts as passed ([S2 rebuild](pipeline.md#rebuild-the-expanded-s2-site)). The pair of Franziskanerkloster and Wienbibliothek needs the authority record that links six letters to Graz, and the test names it as skipped. All three depend on the lookup named under Coordinates.
- Fresh readers have not seen Home, Map and Cube with the new data. For Institutions two readers were asked on 23 December ([entry](#2026-12-23-provenance-removed-and-institutions-with-less-text)). They understood the squares and not the tabs Form, Link and Processing. A third reader saw new names on the same day ([entry](#2026-12-23-institutions-with-the-same-example-and-plainer-names)).
- German throughout the interface: with `lang=de` only Institutions and the navigation are German. About 400 texts in some 60 modules would need a translation, and the browser tests address many of them by their English wording. This is an estimate from a search of the code.
- Wording of roles: [CLAUDE.md](../CLAUDE.md) gives the approval of a new harvest to the orchestrator, [operators.md](operators.md#roles) gives it to the human operator. Proposal: name the human operator in both, for authority lookups as well. This changes a rule and waits for their yes.
- Density: the values on a phone are no longer a goal ([feedback](../site/DESIGN.md#operator-feedback-1)). At the wide size Collections has 12 headings instead of 4 and 29 boxes instead of 8. These are the cards, whose form the human operator accepted on 23 December 2026. Home, Explore, Map, Cube and Institutions were within the limits at the last measurement.
- Regional cube and retrospective: `development/` holds local editions of the cube, one of them chosen as the reference for the local main edition. How it relates to the cube of the workspace is undecided, and its introduction awaits review. [Entry](#2026-12-21-regional-cube-based-on-the-early-english-edition).
- Dates in the graph name one origin for the whole span. Whether the source of the event becomes a field of its own is undecided, as is the basis of a span, stated or widened by a rule. MAK writes places into the labels of its makers, and no pipeline stage reads them.
- Backend tasks that were never begun, among them shifted text offsets and joined rights addresses, are listed only in the [backend handover](../mission-control/handover/backend.md#open-not-begun). They have not been checked against the current code.
- Date readings in the pipeline: `pipeline/timespan.py` misreads five wordings that [`analysis/house_when.py`](../analysis/house_when.py) reads correctly ("1809-11" as a month, "-1978" as before Christ, "1922, 227" as a range, "11/1918" as the years 11 to 1918, "Geschichte 18657" as a day in 1951). The graph still has the old readings. Decide whether to correct the pipeline, because this changes published counts.
- Source curation and the full-holding graph storage and provenance migration remain open. [Source curation](plan.md#source-curation), [research proposals](plan.md#research-proposals-for-later-milestones), [provenance contract](data-model.md#provenance-in-prov-o-and-web-annotation).

## Entries

The full wording of condensed entries stands in the [archive](journal-archive.md).

### 2026-12-23 A reduced phone view and two tests that had not run

- Trigger: the human operator puts the desktop first and wants a reduced but useful view on a phone. The coordinating session asked for clearer names in Institutions and for browser tests that really run. [Feedback](../site/DESIGN.md#operator-feedback-1).
- Changed: on a phone one button opens the views and one button Filters opens the filters of Explore. In Institutions the tab Erklärt is Wofür, for persons Rolle, the last line of the card says whether the cube shows the object, and a sentence says when the record leaves the meaning of a value open.
- Found: the answer for the cube agrees with the selection of the workspace for every example with place and time that the open build holds. Place and time alone do not suffice, because some examples lack coordinates. The counts of the houses did not change.
- Corrected: `workspace-browser.cjs` and `workspace-explorer-browser.cjs` had been adapted without a run and failed. Most failures were older wording and numbers of an earlier build, which the test now counts in the data. Two were faults of the site. A few dots in the cube had lost the colour of their role to the translucent drawing, and Stift Klosterneuburg had no link to its website.
- Rejected: dropping the line on values added by a rule or an LLM on a phone, because the result rows do not mark such values. Forwarding the old address `/houses/`, because no published version and no document ever led there.
- Open: a fresh reader understood Wofür together with its question, the sentence at the example and the line on the cube. They found it contradictory that Kulturpool has no field for the meaning although two houses state it, and they asked why a photograph titled 1899 is dated 2017 in Explore. The 2017 is the date in the record.
- Evidence: the browser tests for search, proposal filters, itinerary, Institutions and the workspace, the Node tests and the Python suite. The Institutions test had failed now and then because the name of the house glides to its square when the font loads late. It now waits for that.


### 2026-12-23 One round on Cube, Map and Collections

- Trigger: the human operator accepts the form of Cube and Collections and allows one round of improvement. The words and the single points came by way of the coordinating session. [Feedback](../site/DESIGN.md#operator-feedback-1).
- Decided: Cube and Collections keep their form after this round. The draft on space and time does not replace Map and Cube.
- Changed: plain words and an info button in the legend, one row for the header, an ordered bar of controls, translucent dots, and a scale of years at a named place. Collections says what a tick does, finds a card by name and keeps the selection in sight. [Current behaviour](../site/DESIGN.md#current-behaviour).
- Found: a fresh reader read the dense middle of the Cube as 1750 to 1800 at the axis on the edge. At the scale beside the chosen place they read the years correctly. The scale therefore stands at the place with the most objects from the start. No reader has seen this last state.
- Corrected: on a phone the years at the edge stood lower than the axis they belong to. `tests/site/itinerary-browser.cjs` still looked for links that Home no longer has. It now opens the addresses directly.
- Rejected: the arrows on a phone, because they covered the small drawing.
- Open: the reader did not understand "institution evidence", which has since become "stated by the institution", the difference between World and All places, or why the Albertina has only one record to show by place and time. The Albertina fills [no place field](data.md#albertina-place-evidence-in-s3) in any open record. The one record has a place that an LLM read from its title, an unreviewed proposal kept in `site/workspace/rome-evidence.json`. They took the type labels on the cards for buttons that can be ticked one by one, which they are.
- Evidence: `tests/site/search-browser.cjs`, `tests/site/proposal-filter-browser.cjs`, `tests/site/houses-browser.cjs`, `tests/site/itinerary-browser.cjs`. The houses test failed once at the name beside a square while another browser test ran, and passed three times alone. The current build draws 2,090 of the 2,656 records on the Revolution of 1848, all at Wien, so the test skips the counts of shared records that belong to an earlier build.

### 2026-12-23 Institutions with the same example and plainer names

- Trigger: points of the coordinating session on Institutions, Explore, Map and Collections. [Feedback](../site/DESIGN.md#operator-feedback-1).
- Changed: Institutions opens with the Volkskundemuseum Wien, as Map and Cube do. Its tabs have new names, Basket is Saved, and Evidence (JSON) is Data file (JSON). On a phone the year stands close below its title. The example map starts with Central Europe. A card whose only type is Unclassified shows no types.
- Found: the 178 institutions of one view and the 36 of the others come from one export, dated 8 December and retrieved on 9 December 2026. Institutions counts all objects, the other views those marked CC0 or public domain. Both views now say so.
- Rejected: Fit selection as the first map, because a few places outside Europe make its window too wide.
- Open: a fresh reader understood what is counted, which objects the other views show, and the tabs Angegeben, Genau and Normdatei. They were unsure of Erklärt and of Genutzt. Genutzt was then replaced for place and time by Karte and Zeitachse, which no reader has seen. They also asked what Wien means beside a picture of the Matterhorn, and what Für den Cube stands for.
- Evidence: `tests/site/houses-browser.cjs`, `tests/site/search-browser.cjs`, `tests/site/proposal-filter-browser.cjs`.

### 2026-12-23 Home, Explore, Map, Cube and Collections refined

- Trigger: the human operator likes Home and Explore and wants both only slightly improved, and agreed to an example in Map and Cube and to shorter collection cards. All of it came by way of the coordinating session, which proposed the single points. [Feedback](../site/DESIGN.md#operator-feedback-1).
- Changed: Home offers three example searches in place of links that repeat the navigation. The object card shows equal values once and puts the reading of the tool below the metadata. Map and Cube open with the Volkskundemuseum Wien as a named example. A collection card counts the records that can be shown by place and time.
- Found: of 12,572 sampled details, 1,383 repeat the same date in several fields and 1,028 name a creator with and without years. The original links often lead to portals such as noemuseen.at, so the link names its host.
- Rejected: the Wienbibliothek as example, because it takes about three times as long to load ([measurement](testing.md#example-collection)). The catalogue's own type word in the result rows, because the search index lacks it and loading it per row costs several megabytes. It can enter with the next data build.
- Corrected: in the cube an arrow for places outside the map covered the title of the time axis, and on a phone the wrapped controls shrank the drawing. The note on places of unknown role stood only in Options.
- Open: a fresh reader understood Home and Explore. In the cube they could not explain Proposed evidence, the arrows with numbers, Place and date groups, or the size of the points.
- Evidence: `tests/site/search-browser.cjs`. The updated `tests/site/workspace-browser.cjs` could not run, because its sample export is absent.

### 2026-12-23 Provenance removed and Institutions with less text

- Trigger: the human operator wants the view Provenance gone and Institutions with less text below the squares. Both came by way of the coordinating session, with its own proposals for the solution. [Feedback](../site/DESIGN.md#feedback-on-this-view).
- Removed: the view Provenance with its menu item, code, styles and tests, and its places in the local retrospective. The last commit that contains it is `65e9596`. Its addresses open Institutions.
- Kept: the counts behind it, because Processing in Institutions reads the same file. `site/workspace_ledger.py`, the recount and their tests are unchanged, and so are the figures in [data.md](data.md#provenance-shares-in-the-workspace). This settles the open question of Processing beside Provenance, Processing stays.
- Changed in Institutions: below the squares stand the number of houses and one short line. The chosen house is named at its square, all other names and object counts appear on pointing, with the keyboard and on tap. The lines are called Kind, Person, Place and Time. A missing value reads "Kulturpool names none", in grey and without a frame. The line for the cube appears only where place and time are given.
- Corrected: the column for a field of its own is gone for the place, because the rule sets it to zero for every house. One sentence says that Kulturpool has no such field. Forms that lead in no house have no column either.
- Decided by the agent, open to review: the question reads "How often is a place given?", because the first reader asked half of what was meant, and a share without a value is drawn hollow, because a full green bar for a missing place looked like success.
- Checked: two agents without knowledge of the project read screenshots as museum employees. Both gave the expected answer for the place, and the second also for its meaning. For both it stays open whether the institution or the portal is the reason for a missing place, which the data do not show. Both could not say what the tabs Form, Link and Processing hold without a click. No person has read the version.
- Evidence: `tests/site/houses-browser.cjs`, `tests/site/search-browser.cjs`, `tests/site/proposal-filter-browser.cjs`, the unit tests and the Python tests pass. The density check passes at 1280 and 360 pixels.

### 2026-12-22 Fill map and cube without a lookup

- Trigger: in the December build the cube could draw a single object. The human operator is to see it filled with what lies on this machine before anyone asks an authority service.
- Found: the published S2 site carries the coordinates and the rule behind each of its places. Its names cover most of the frequent places of the December export.
- Changed: `development/full.py` builds the graph from the authority cache and from this site. The build `33da7d99374a9805d9390283` places 155,819 of 770,282 records, 148,009 of them with a date. The cube draws 143,398 objects from 20 collections. The older build stays beside it.
- Limits: the coverage follows the names in the published sample, so it says nothing about institutions or regions and does not belong in the paper. Every link made by a rule stays a proposal.
- Checked: the Wienbibliothek has 87,612 objects in the cube with proposals switched off, after 90,211 in the November build with proposals switched on. An agent looked at 70 names, the 45 most frequent and 25 at random, and found no wrong place. No person has checked them.
- Changed in Map and Cube: the reason why the other objects are missing stands beside the count instead of a percentage.
- Explained: MAK stays empty because it writes places into the labels of its makers, which no stage reads. Reading them changes the pipeline and all counts, so it stays open.
- Mistake: the agent of this session had started an authority lookup on the word of another agent session, without the human operator's yes. It was stopped after 59 requests, 55 to lobid.org and 4 to GeoNames, which contained identifiers only. The answers are set aside in `data/spacetime/cache-set-aside-2026-12-22` and no build uses them.
- Tests: `tests/site/houses-browser.cjs`, the unit tests and the Python tests pass. Two browser tests now read the counts of the cube from the served build. What did not run stands under [Open](#open).
- Evidence: `site/verify_full_open.py` passed on the new build, `node scripts/count-cube.mjs` gives the counts per collection.

### 2026-12-22 Condense the older entries of the journal

- Trigger: the human operator commissioned a tidying round of the repository. The starting state is commit `db065b5`.
- Changed: 39 entries of 30 November, 1 December and 12 December 2026 are folded into four milestone entries. Their unchanged wording was appended to the archive first, and a check confirmed every one there. The section Open, the entries of 9, 21 and 22 December and every entry cited from another document kept their wording and headings.
- Evidence: every commit hash of the condensed entries still stands in the milestones, and all links to headings of this journal resolve.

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

### 2026-12-12 Evidence pilot, place selection and December comparisons

- December counts: the [profile](data.md#reproducing-the-figures) reproduced both reference SVGs from the full archive. A one-record change in each feature separately failed the comparison. [Date selection](data.md#date-selection-in-the-december-export) and [date roles](data.md#date-roles-in-the-december-graph) answer different questions, on the export and on the graph. The original graph was retained for comparison, and no model or catalogue lookup ran.
- Corrected: the [December comparison](../analysis/decades-2026-12-12.md#what-the-comparison-can-establish) replaces the assumption that both counts always change. The collecting exclusion leaves the numerator unchanged. The previous Wien Museum field rule is now qualified in the field table.
- Composition: removing the collecting provider changes the denominator of the [decade curves](../analysis/decades-2026-12-12.md) sharply. Keep the original and restricted denominators together in future comparisons. In the [coverage replay](../analysis/place-coverage-2026-12-12.md) two providers account for most losses, and the regional labels depend heavily on one provider.
- Place selection: the [replay](../analysis/place-replay-2026-12-12.md) tests the offline selector against the export and reverses the order on a copy. The [value-level variant](../analysis/value-selection-2026-12-12.md) checks disputed identifiers against original positions. Reversing the list changes the shared proposal. No graph, production selector or rule was changed.
- Graz and Basel: the [Graz checks](reconciliation.md#withheld-links-in-graz) distinguish local identification from the absence of an identifier, both coded `no_id` in the frozen analysis. Explore missed the exported identity warning of the Basel pair. The regular card now distinguishes a disputed graph match from the place label and the date rule from the catalogue date ([checks](testing.md#source-attribution)).
- Interface experiment: the researcher marked repeated source links, rights and dating notes in the Kulm detail as excessive text and agreed to test switchable layers. The [experiment](plan.md#interface-experiment) separates the question of what readers can infer from the effort of implementing alternatives. The researcher also found the repeated evidence notes of the [local study](../analysis/evidence-study-2026-12-12.md) too verbose, and the field version now groups the role and link with each value.
- Reader kit: [testing](testing.md#local-evidence-pilot) distinguishes the experimental layouts from Explore. Two builds of the German kit at 3024565 matched byte for byte. The [Basel pair](../analysis/evidence-study-2026-12-12.md#basel-pair) has two scores, and everyone receives it after the navigation task, so a missed connection does not remove a reader from the source check. The [blank-kit check](../analysis/check_reader_kit.py) rejects altered click regions, swapped score names and a substituted key. No reader data were collected.
- Evidence: the reports linked above, all dated 12 December 2026.

### 2026-12-09 Redraw the Provenance view as a mosaic

- Trigger: the human operator on the first build, "Das ist irgendwie interessant vom Stil her, ist mir aber auch zu textlastig, aber das hat was Interessantes. Das können wir irgendwie weiterdenken.", and on the sister project's table view, "das ist keine echte Info-Vis, viel zu viel Text. Ich will so was Cooles wie den Cube." ([operator feedback](../site/DESIGN.md#operator-feedback)).
- Decided (human operator, through the coordinating session): the view becomes a picture first, each collection an area sized by its objects and filled with the textures of its states, four mosaics side by side for date, place, person and object type with identical positions, almost no text, the legend as filter, figures in one detail, the table as fallback. This supersedes decision 4 of the coordinating session (the rest row).
- Decided (building session, open to his review): a squarified treemap computed once and shared by the four panels; a minimum area of 36 square pixels for the smallest collections; bands from top to bottom in every area; names only in the first panel; the explanatory sentence in an info panel; the mosaic as one listbox with a single tab stop and spatial arrow keys; a column word opens all collections; the table lists every collection and lost its share chips; `ledgerForm=table` as new parameter, `ledgerRows=all` opens the table. No field became the empty frame and Stated none a ruled grey, so the seven states stay apart at small size and in greyscale. The seven styles are tokens and shared fills used by legend, mosaic, table and detail.
- Rejected: d3-hierarchy for the treemap layout, because the squarified layout is about forty lines in `ledger-model.js` with its own test and needs no vendored dependency. PixiJS and deck.gl, because the holding gives about 400 shapes and SVG with shared patterns redraws in about 10 ms, keeps pattern fills, text and focus native and prints sharply for the paper. Three.js for cube point styles, because the cube is a 2D canvas renderer with its own projection and has no 3D library to extend. No library was downloaded.
- Not built: the state styles as cube points. A cube mark groups records whose place and date can come from different states, and the client index carries no per-record state; the proposal and its preconditions stand in the site design (DESIGN.md in `65e9596`).
- Found: two fresh readers given only screenshots read the picture as intended. Their confusions and what changed are recorded in the version of testing.md in `65e9596`.
- Changed: `site/workspace/ledger.js` (shell), `ledger-mosaic.js`, `ledger-table.js`, `ledger-detail.js`, `ledger-model.js`, `ledger.css`, `routes.js`; `site/shared/state-marks.js`, `states.css`, `tokens.css`; `tests/site/workspace-ledger.test.mjs`, `test_palette.py`; `site/DESIGN.md#provenance-view`.
- Evidence: node tests 99 passed; pytest 572 passed, 10 skipped, including the fixture recount; density and layout checks within limits for mosaic, detail and table at both widths; browser checks of keyboard, legend, table, reflow at 320 px and 200 % zoom, error and empty state without console errors (testing.md in `65e9596`).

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
- Evidence: pytest 571 passed, 10 skipped; node tests 97 passed; recount 355 integers, 0 disagreements; density and layout checks within limits at both widths (testing.md in `65e9596`).

### 2026-12-09 Curate the knowledge base to the decided project state

- Trigger: the human operator's decisions of 9 December 2026 on the name and purpose of the tool, and a curation of the knowledge folder against documents, code and Git history.
- Decided (human operator): "Space Time (Kulturpool) Cube" names the whole tool, a web application with a knowledge graph and several views, of which the space-time cube is the main view. The tool serves the exploration of the Kulturpool records. A paper and a blog article that use the findings are developed in a separate repository.
- Found: the workspace export carries `kp:dateGap`, but no view reads it. The record card names no source field for the primary dating. No automated test compares the rendered interface with the graph. Stage 4 keeps the reasons for unresolved places in its working files only. `site/DESIGN.md` still lists the country centroid for the earlier interface, and the workspace groups by place ID without granularity. No stage can set `confirmed`. The git history shows the trailer `Co-Authored-By: Claude Opus 5.5` on every commit of 30 November up to `80c54a7`, none from `f089f8b` through 1 December, and Claude Fable 5.2 on `0a19135`.
- Corrected: data-model.md called the time roles acquisition, birth and death decided while pipeline.md said the contract lacks them; the validator admits five roles, which both documents now state. pipeline.md called the LLM time values uncommitted although `f089f8b` committed them. specification.md still offered correspondence as a cube grouping and the relational cube as proposed after the Cube grouping decision. plan.md › Open cited a workspace size superseded by the delivery preflight. Four links pointed into the unversioned `data/` folder. testing.md used `geprüft` for `verified`, and several documents wrote Explorer for the view Explore.
- Changed: project.md (name, purpose, cube port, downstream use), operators.md (new section Agents and LLMs as the one place for builders, reviewers and pipeline LLMs), plan.md (Display and provenance under Open, sample sizes moved to data.md, completed S2 milestone table condensed to its evidence), specification.md, testing.md, data.md, data-model.md, pipeline.md, architecture.md, benchmark.md, relations.md, collections-search-plan.md, INDEX.md.
- Evidence: `site/build_workspace.py`, `site/verify_workspace.py`, `site/workspace/record-detail.js`, `site/workspace/geography-model.js`, `pipeline/reconcile.py` (`_unresolved`), `schema/producers.py` (`TIME_ROLES`, `ADOPTED_RULES`, `person:operator`); `git log` trailers; a link and anchor check over `knowledge/`; the `gh-pages` tree holds no file from `knowledge/`.

### 2026-12-01 Reconcile the knowledge base after the workspace refactor

Codex checked the geographic filters and time axis against the refactored workspace, linked the shared controls and documented the proposal index in the regular export. The [presentation regression](testing.md#presentation-link-regression) records the verified links and the comparison of the new index with three existing collection indexes. The [Vienna publication-place case](data.md#vienna-publication-places-18401855) gives the count and scope of the 1848 cluster.

### 2026-12-01 Object search, local acceptance and the presentation workspace

- Changed: Collections opens a union of holdings independently of the connection comparison, and Search retrieves catalogue text across the release ([acceptance record](testing.md#collections-and-search-desktop-acceptance-1-december-2026), [milestone plan](collections-search-plan.md)).
- Decided (operator): local desktop acceptance comes before the choice of a public data host. The Wienbibliothek geographic cube is the sole Home example, and earlier presentation candidates remain documented as reference cases.
- Found: the geographic cube already has three camera perspectives. The proposed categorial and relational cubes each change what the floor represents, and the [specification](specification.md#us-07-see-the-unplaced-majority) gives an acceptance case for each. The Albertina reference record reproduces a spurious 2–1912 interval. The [correspondence probe](relations.md#dated-wienbibliothek-correspondence-in-the-full-open-export) does not establish the role of an addressee.
- Corrected: rebuilding the S2 vault from the frozen network corrected 13 stale notes. The figure generator labels the A3 provider figures as covering all rights classes. The 69% gazetteer estimate comes from a provider-weighted review of 100 matches ([data profile](data.md#places-named-in-title-or-subject)).
- Evidence: the six [reference records](../analysis/s3-redesign-cases.md) passed on full OPEN build `22fa4ac4305126b9c6c6ec56`. An independent desktop run checked the frontend at revision `56c63d3` against the same build ([operator board](../mission-control/board.md#integrated-local-workspace-1-december-2026)).

### 2026-12-01 Reopen Research Mission Control

Collections and object discovery have a separate frontend owner from Map and Cube. The data operator retains ownership of source interpretation and enrichment. The first curation round checks claims against the local S3 export and interface. [Responsibilities](operators.md#current-sessions).

### 2026-11-30 Collection workspace, linked histograms and local full OPEN build

- Changed: the workspace, begun from `8c9a4fa`, gives Collections, Map, Space-time cube and Explorer a common set of Kulturpool IDs ([design and export](../site/DESIGN.md#collection-workspace), [local build](pipeline.md#build-the-collection-workspace)). The full OPEN graph and its website were built locally ([build](pipeline.md#build-a-local-full-open-site), [measurements](testing.md#full-open-build-and-desktop-measurements)). The active view loads on demand and geographic details come in validated packs ([loading architecture](architecture.md#scale)). Runs against the `fd7b939` baseline returned the same 713 Austria records in the same order.
- Found: comparing the date and place columns exposed eight S2 providers whose only placed objects have no date ([counts](data.md#provider-and-collection)). Explicit depicted-place claims in S3 occur in one collection, so the constructed case exercises that workflow with known claims ([acceptance cases](testing.md#collection-workspace)).
- Corrected: the same source role code can describe a place or a date, so Explorer distinguishes “Depicted place” from “Depicted period”. A page turn left the first new result above the viewport, and an incomplete collection index could survive a retry in the browser cache. Both have tests.
- The committed S2 release at `fd7b939` includes the qualified place matches and both archived DeepSeek runs from `efaf5a5`. The local archive `data/site/release/fd7b9393e82f2d1ce68f85545b5a5017fadd61d2/site.zip` matches SHA-256 `fb70936115086f27227d088d57664f849f406e3c335169400ebe5c2085226ab5`.
- Evidence: `219a0e3`, `8c9a4fa`, `72062ce`, the workspace browser harness and the local S2 and S3 readback reports.

### 2026-11-30 Publish the verified S2 milestone

The [public S2 demo](https://chpollin.github.io/crash-hacking-26/) serves the release made from `219a0e3`. All 886 release files matched the published Git tree at `0d313e7`. The [Pages deployment](https://github.com/chpollin/crash-hacking-26/actions/runs/46496235257) and independent browser checks verified the public Map, Space-time cube and Explore routes.

### 2026-11-30 Verify the shared object type facet in S2

A recount by Kulturpool ID matched the institutional type values in the graph, the shared facet index and the geographic and Explore details for all 7,892 records. Relative to the preceding graph, only the two type fields changed on record nodes. The [record contract](data-model.md#record) and [source profile](data.md#search-document-fields) describe how literal variants, identifiers and missing values are carried.

An independent Astra 6.2 Chromium review selected the exact source term “Handzeichnung” by keyboard and saw 171 matching records in Map, Space-time cube and Explore in the tested scope. The filter and count survived reloads at 1280 and 360 pixels. The reviewer also inspected a multilingual type in the Cube drawer, a typed postcard on the Map and an undated, unplaced TEXT object without a usable source type in Explore. See the [acceptance criterion](specification.md#functional-requirements) and [tests](testing.md).


### 2026-11-30 Verify the readable map for milestone 3

An independent Astra 6.2 review exercised the S2 site in Chromium at 1440 × 960 and 390 × 844. Burghausen had one focusable group and opened five distinct records. Escape returned focus to the map. The reviewer found that the tooltip obscured the selected place on a narrow screen. After the fix, the reviewer checked the mark, label, overview and controls again on both widths. External preview requests were disabled during these checks.

Source revision `76dffbb1aa` and the corrected graph can reproduce this state. The local archive `data/baselines/76dffbb1aa/S2.zip` has SHA-256 `cb41e45961de4d759731ba9bf6834191243e4a4792b0961f4833d742730e219d`. Restoring it into a fresh copy of the committed source and rebuilding reproduced all 658 detail files byte for byte. Only the index generation timestamp changed. All 517 Python tests passed on the restored copy. The eight Node tests passed, and the offline Chromium test in `tests/site/selection-browser.cjs` passed on the restored site at both widths.

### 2026-11-30 Verify selection and placement provenance for milestone 2

An independent recount compared all 7,892 S2 record IDs and their selected place statements, entities and dates with the baseline. Those selections stayed identical. Preserving each statement's reconciliation path moved 686 placements from authority to rule-based link and 50 in the other direction. Two Paris records retain their institutional GeoNames links and identify the municipality-to-city rule that leads to the GND coordinates. The S2 relation check reported no failures.

In Chromium the Melk cell for 1900–1909 opened the same 292 record IDs before and after reloading the shared link. The independent recount and the rendered Wienbibliothek matrix agreed on zero mapped records under the tested filters, 199 with publication places included, and 71 in the date-only view. When one Burghausen detail file failed to load, one available card stayed visible and Retry restored all five IDs. The browser check distinguished a complete loading failure from a successful query with zero matches.

### 2026-11-30 Reproduce the S2 demo from its release baseline

The baseline source is `3eaf1dbdde733d8c023f99985c586532f995818a`. The local archive `data/baselines/3eaf1dbdde/S2.zip` contains the five input graph files with their repository-relative paths. Its SHA-256 is `6c5b16982779741beb10d320c69c43815ac6a93ab2abe004ca4f27d4ff0d252b`. The adjacent manifest records each file hash.

In an isolated clone with Python 3.13, 505 tests passed and nine S2 checks skipped before the data were restored. After extracting the archive at the repository root and running `python site/build_site_data.py --graph data/graph/S2`, all 514 passed. An independent recount found 7,892 records and 658 detail files. Each detail file matched the previous export byte for byte. The index timestamp and the newly English attribution accounted for the two index differences.

### 2026-11-30 Data, contract, operators and curation of the first day

The decisions, blocking findings and corrections of ten entries of this day, newest first and in their wording.

- Curate review of the coordinator documents (`3cf5562`).
  - Corrected: README (rewritten in English for the current state), one-pager, data-model.md, plan.md, specification.md (FR-03, FR-07 object type), INDEX.md, CLAUDE.md (vault write path through a vault session, tools not pinned), board row of BACKEND-01 closed.
  - Left for the human operator: the decisions the review listed (plan.md › Open and the report in the orchestrator's session); the judge rule's owner sentence in benchmark.md and the colour of quantities on the site stay open.
- Curate and distill after the evening decisions.
  - Corrected in the orchestrator's files: the gold standard as Trust check 3 (testing.md, architecture.md), Central Europe and the composition bar (project.md, specification.md), `cube` as owner of the export contract (data-model.md), "registered rule" as confirming (data-model.md: only an adopted rule, and none is adopted), "two judges, each other than the producer" although only two text models exist (data-model.md: two judges for a rule value, one for an LLM value, the limit reported), time roles the code does not emit yet (marked in data-model.md), the backend write paths for case-catalogue.md, reconciliation.md and benchmark.md (operators.md), stale waits on the board; restatements of the key rule, the LLM rules and the scale figures replaced by links; CLAUDE.md states that the code reads the cluster key from the process environment and loads no `.env` file.
- Evening decisions: judges, demo, Europe, IIIF, reconciliation.
  - Decided: no human gold standard, samples judged by two LLMs on the cluster, each other than the producing model, as estimates that confirm nothing (plan.md › LLM judges); no demo cube of a single collection on the start page (No demo); the whole of Europe as map and cube floor of the main view (Europe map); one compressed time scale for band and cube, one total count with part counts at their place (Time scale, Counts); every place label reconciled once through a fixed cascade with a report per run (Reconciliation of all places); the templates stay in the public repository; PROV-O with Web Annotation and SHACL, sharded storage (earlier the same day).
- Third curate review (`8e0edf5`).
  - Corrected: those documents (this commit); the register now names the depicted-place exception; Trust check 3 is the gold standard; backend got `schema/shapes.ttl` and the benchmark and case-catalogue fixtures as write paths. Routed to backend: pipeline.md role default, data.md and relations.md decided points, the figures docstring and licence classes, network figures, a regenerated vault/HOME.md. Routed to frontend: DESIGN.md decided points and one order of steps.
  - Cleanup candidates, waiting for the human operator: delete `site/prototype/`, `scripts/explore_density.py`, `scripts/explore_candidates.py`, the S0–S2 PNGs in `network/figures/`, the `--licensed` mode of `scripts/sample.py` with `data/samples_licensed/`; rewrite or retire `pitch/one-pager.md`; move closed lane reports to `lanes-history.md`. Keep: the harvest scripts and `data/open/` (only source of dateMin), `knowledge/figures/collections/`, `reference/cube/`, all fixtures.
- Operators merged into backend and frontend (`eee23ed`, `66bfe0b`).
  - Decided: `backend` (data, spacetime, network; the spacetime session continues) and `frontend` (cube); the orchestrator keeps coordination, concept, contract and the curation of the operator's vault. `regesta` closed, its knowledge in `cube-reference.md` and the vault atom "Grafikrendering großer Datenmengen im Browser".
- Widened material, API load rule, second curate review (`414e0fb`).
  - Decided: material = OPEN plus CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA (orchestrator's reading of "CC BY-NC", defined once in [plan.md](plan.md#material)); the S-stages stay OPEN until the human operator decides; API calls only for checks, sequential, at least one second apart, cached.
  - Corrected: material definition and its restatements (INDEX, project, README, specification), testing.md (repeatability test, merge check, stale counts), architecture.md, operators.md, `scripts/sample.py --licensed` no longer writes into `data/samples/`, `schema/context.jsonld` coerces link properties to IRIs; cube's REVIEW-02 fixes (`1a67b8e`) and network's grounding (`8efecc0`) landed.
- Curate review of the whole knowledge base.
  - Found, blocking: the site exporter placed records at their holding museum through `kp:currentPlace` (30 MAK records in S1; all 82,077 on S3); rule-made authority links were stored as institution statements and confirmed by the matching rule itself; the site shows gazetteer placements although the human operator has not decided on them.
  - Decided: a rule-made authority link is origin `rule`, status proposal, never self-confirmed; a placement's origin is the weakest along statement, link and coordinate ([data-model.md](data-model.md)).
- Curation and distillation of the whole knowledge base.
  - Decided: specification rewritten after the Promptotyping template with requirements, Trust check, personas, epics and user stories (all agent proposals) and the range of functions; `testing.md` added after the testing template; this journal brought into the Open and Entries form; `pytest.ini` limits collection to `tests/`.
- Pipeline, contract and views.
  - Decided: one JSON-LD graph as the single source for cube, network and vault ([pipeline.md](pipeline.md)); origin `rule` for gazetteer text matches after three wrong placements surfaced; `kp:within` for semantic zooming; `kp:sourceValues` as interim evidence for relations on non-place fields; one canonical place for every kind of result (CLAUDE.md).
  - Corrected: relations pointed at ids outside the graph and were rebuilt on spacetime's statement ids; stage descriptions, decisions and the site export contract each moved to a single document.
- Data and scope.
  - Decided: the whole OPEN holding as material, the nightly export as source, stepwise samples S0 to S3, a space-time cube on a map of Central Europe; the work runs as a Research Mission Control with the operators data, spacetime, network, cube and regesta.
  - Corrected: a rights filter excluded the Akademie der bildenden Künste (malformed CC0 URIs).

### 2026-11-30 Design review and close of the operator collaboration

- Trigger: the human operator asked for a critical analysis of interface and design by subagents, then ended the collaboration with the AI operators and asked to secure the knowledge.
- Found: three independent fresh-context reviews (visual design, usability and accessibility, trust communication; agentic review, not a human judgement). The drawer's provenance chain named another link than the placing one, with the reason "same name", for most placed S2 records, because the exporter took one link per place instead of the record's `kp:placementLink`. The status tag "Vorschlag, ungeprüft" stood on every record. Counts were estimates that changed when a drawer opened. The band used two scales and capped the undated block. Gap reasons of the graph were not shown. A country unit was drawn at its centroid. Records of one place were scattered as a cloud. A review of the backend documents recounted most figures exactly and found the judge rule letting a model judge its own value. Data defects: shifted gazetteer spans, chained rights URIs, Wien without a Land level and as two nodes.
- Decided: the judge rule with two models (plan.md › LLM judges, Later row); `kp:edmType` and `kp:dcType` on the record (data-model.md) for the facet Objektart; the planner's recommendations for Phase 1 built as recommended and open for the human operator's review (site/DESIGN.md › Open points); exact counts from exported cells; the export sized for all records and well under the host's limit.
- Changed: plan.md, data-model.md, INDEX.md, specification.md; the review findings routed to frontend (Phase 0 and 1) and backend (curation round, next pipeline round); CLOSE-01 sent to both operators; the shared notes copied into `mission-control/handover/notes-2026-11-30/`.
- Evidence: commits 47eec92, 5913344, ac08615, 3cf5562, 9cdc080 and the operators' CLOSE-01 commits; the review reports in the orchestrator's session.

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

