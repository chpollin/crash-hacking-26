# Site design: space-time cube

Design document of the cube under `site/`, owned by the frontend operator (lane `FRONTEND-01`; formerly `cube`, lanes `CUBE-01`, `CUBE-02`). It holds the design as built, the colour semantics, the export contract of `site/data/` (only here; `knowledge/data-model.md` points to it), the checks, the open points and the human operator's feedback. The decisions themselves live in the decision register [knowledge/plan.md, Decisions](../knowledge/plan.md#decisions); this document keeps only their consequences for the site.

## Agent briefing

No-build regime: ES modules, plain CSS with cascade layers, prebuilt JSON, vendored fonts (Inter, OFL), no runtime CDN, no API call at runtime. Skill `web-style` and the vault yardstick "UI-Praxis für agentisch erzeugte Frontends" apply. Colour values live only in `site/shared/tokens.css`. Regime trigger: none of the Vite thresholds holds (one page, no npm module graph). Camera, projection and fit are ported from `chpollin/regesta-assertive-edition` (`js/itinerary.js`, `js/map.js`, code MIT).

Run: `python -X utf8 site/build_site_data.py --graph data/graph/<sample>` (or no argument for the stub), then serve the repository root (`python -m http.server 8772 --bind 127.0.0.1`) and open `/site/`. After a rebuild or a code change, reload with the browser cache cleared: the local server lets the browser keep old ES modules, and old modules with new data show wrong counts or no view switch.

## Decisions and their consequences for the site

Source: [knowledge/plan.md, Decisions](../knowledge/plan.md#decisions), and the acceptance of CUBE-02 ("B mit C-Elementen") in `mission-control/lanes.md`.

| Decision | Consequence in the site |
|---|---|
| Map covers Central Europe, outliers compressed | floor window default lon 5–20, lat 45–55.5 with a compressed rim; wheel, pinch, +/− and "Hierher zoomen" narrow it (URL `fenster=`) |
| Records without place get their own view | composition bar (four disjoint parts), the lower half of the time band and the provider × decade matrix; never placed at an institution's seat |
| Design B with C's elements | map with time band and matrix; C's composition bar on top; filled mark = stated or confirmed, hollow ring = unchecked (see Colour semantics) |
| Origin by hue (Colours) | the scheme under Colour semantics, read from `site/shared/tokens.css` |
| Finest place positions a record, also an LLM's | the pipeline names the positioning statement in `kp:placedBy` (stage 7); the exporter only reads it and never chooses; `kp:currentPlace` never places (refused); LLM placements drawn as hollow dashed rings; the drawer shows origin, field, verbatim, span, run and producer, and "Institution nennt" when the institution names a coarser place |
| Begin year, span as vertical line | `y` = begin year; spans drawn in the Würfel view |
| OÖ Landes-Kultur specimens filtered out by default | chip "Naturkunde-Belege" unpressed; URL `naturkunde=1` shows them |
| Publication places as their own layer | role `kp:publicationPlace`, fifth entry of `r` (`meta.roleOrder`); chip "Erscheinungsort" unpressed by default |
| Relation set ([relations.md › Recommendation](../knowledge/relations.md)) | relations are not shown in the site yet: no relation control and no relations in the drawer (FR-03 and US-08 open for the site) |
| Origin `rule`, split by `kp:placementRuleKind` (PRINCIPLES-01) | two slots and chips: "Link durch Regel" (a rule linked the institution's place label to the authority; solid aqua ring; on by default) and "Ort aus Text" (a rule found the place in free text; dotted aqua ring; off by default); the placement line names the rule |
| Placement origin: the coordinate counts in the chain | no placement is `institution`; no chip Institution (its slot stays in `o`, always 0); the drawer names what the institution delivered as `statementOrigin` and `linkOrigin` |
| LLM proposals off by default (PRINCIPLES-01) | chip "LLM-Vorschlag" unpressed |
| Every point licensed and linked to its source (Material) | drawer line: Kulturpool (id in link and title), Institution, provider, "Metadaten CC0", "Rechte: <name>" linked to the rights URI; attribution under every CC image; images shown whole, a no-derivatives image never cropped or overlaid; the exporter refuses a record without source or rights |

## Structure (A2, commit 516496c; UI-01)

- `site/shared/`: design tokens and base CSS, time scale, URL state (view, time range, opened mark and record, origin, role and specimen filters, providers, composition part, map window), selection and counting over the export, the shell (`app.js`), the start page (`start.js`), the "Auswahl" sidebar with chips and place search (`filterbar.js`), composition bar, time band, matrix, drawer, DOM helpers with inline SVG icons and one tooltip mechanism (`data-tip`, opened by hover, keyboard focus and tap), and the view registry `views.js`. A view registers itself with `registerView({id, label, mount(container, ctx), unmount(), update(state, v), resolveOpen?, zoomToPlace?, focusTarget?})`; `ctx` gives the model, the state store (`state`, `set`, `subscribe`), `open(...)` for the drawer, `show(id)` to switch views and `refresh()`. The API is documented at the top of `views.js`.
- `site/geo/`: projection, the canvas figure shared by Karte and Würfel, the Liste table, the inset, semantic zoom (`zoom.js`, `units.js`), map controls and the empty-map note.
- `site/shared/showcube.js`: a self-contained interactive space-time cube of one provider (`data/showcase.json`, written by the exporter for `graz-museum`) with legend and counts, the trust switch "mit Vorschlägen", the story card from point to source, a time scrubber, thumbnails when zoomed close and a floor-map code path. Not on the start page since FEEDBACK-06; kept for the Würfel view (story card and trust switch), only `fitCanvas` is used today.
- `site/ohne-ort/`: the view "Ohne Ort" (provider × decade matrix of the records without place and the "Nur Ort" place list), registered through `views.js` like any further view.
- `site/main.js` imports the views and starts the shell; further views (`site/categorial/`, `site/relational/`, the LLM-Labor) register the same way without touching `site/geo/`.

## Design as built (CUBE-01 and UI-01)

- Start page (the bare address `/site/`): title "Found in Space / and Time" with "(by a team of AI agents)", one line, and the entries Karte / Würfel / Liste as tiles with small sketches drawn from `bins.json`. No demo cube of a single collection (decision No demo, plan.md). Below the first screen: Kulturpool (metadata CC0), all holding institutions, the DHinfra.at acknowledgement, the paper citation and a link to `knowledge/`. Any address with `ansicht=` opens the main view directly.
- Main view in three layers: header; map with one line above it (active chips left, "N von M Datensätzen" right); time band below. The right side is only the record drawer, shown when a mark is open.
- Header: title "Found in Space and Time" (links to the start page; also the `<title>` of every view), the stub tag while `meta.stub` is true, the view switch Karte | Würfel | Liste | Ohne Ort as icon and short label (Liste is the text equivalent: a table of the shown marks), place search (a field on wide screens, behind a magnifier on a phone), and the info button with the credits dialog (Kulturpool, institutions, DHinfra.at). No subtitle, no footer.
- Sidebar "Auswahl" on the left, collapsible to an icon rail (state in localStorage), a drawer on a phone: Herkunft des Orts (open; mark icon, word, live count, the definition as tooltip; Normdatei and Link durch Regel on, LLM-Vorschlag and Ort aus Text off; no Institution option), Bestand (searchable checkbox list with counts), Zeit (von–bis inputs synced both ways with the band), Ortsrolle and Naturkunde (collapsed). Options with no hits are grey and named as such for screen readers. Active filters stand as removable chips above the map, with "zurücksetzen" from two chips on.
- No composition bar (FEEDBACK-03): the band's halves separate records on the map from records without place, and its "o. J." block holds the undated ones, named "mit Ort" and "ohne Ort" with their counts and clickable into the Ohne Ort view (`teil=ort`, `teil=weder`); the band's lower half and its label "Ohne Ort" open it with `teil=datum`.
- Map: one floor surface, Central Europe inset when zoomed in; +, − and home as icon buttons in the top right corner (home only on a phone); the zoom level as a breadcrumb ("Land › Stadt …"). An empty map with hits says "N Treffer ohne Ort · nach Bestand und Zeit zeigen" and switches to Ohne Ort.
- Place names: the five places with most shown records are named beside their cluster, right, left, above or below, whichever is free of larger marks.
- Time band: mirrored histogram on one piecewise scale (before 1400 one slot, 1400–1800 compressed, 1800 on linear), records on the map above, without place below, each half with its own maximum; brushing with two handles whose years show as tooltips; "o. J." a slim bar with its count.
- Drawer for an opened mark: per record title and years / placement line / source and licence (Kulturpool, Institution, provider, Metadaten CC0, Rechte), preview with attribution where the rights allow, and the note when several records share the image.
- Ohne Ort view: the provider × decade matrix of the chosen part (single-hue log scale, undated column apart; read-only, filtering is the sidebar's) and, for "Nur Ort", the places of the placed but undated records, largest first.

## Colour semantics (cube, figures, slides)

Decided by the human operator ([plan.md › Decisions, Colours](../knowledge/plan.md#decisions), 2026-11-30); supersedes the grey scheme of FIGURES-02. One system for the cube, the knowledge figures (`analysis/figures.py`) and slides; every consumer reads the colours from `site/shared/tokens.css` by token name and adds none of its own. A renamed token is announced to backend, whose figures read it.

| Meaning | Token (light) | Token (dark ground) | Area (bars, figures) | Point mark (cube) |
|---|---|---|---|---|
| Institution | `--inst` = `--ink` #1d232b | `--dark-inst` #e6e9ed | fill | filled disc |
| Normdatei (authority) | `--auth` #2a78d6 | `--dark-auth` #4d8fe0 | fill | filled disc with ring |
| Regel (rule) | `--rule` #1baf7a | `--dark-rule` #3fd39b | 45° hatching | solid ring (Link durch Regel), dotted ring (Ort aus Text) |
| LLM | `--llm` #eb6834 | `--dark-llm` #f2804f | fill; proposal as dashed outline | hollow dashed ring, filled once confirmed |
| ohne Ort | `--noplace-fill` with `--noplace-line` outline | `--dark-noplace-line` | fill with outline | outlined block |

- Legend order and terms: Institution · Normdatei · Regel · LLM · ohne Ort; in English knowledge figures Institution · Authority · Rule · LLM · No place.
- A mark holding several origins is a disc of sectors clockwise from the top (institution, authority, confirmed LLM), with the authority ring and the unchecked rings around it; the band stacks institution below authority.
- Licence classes are steps of one green: `--lic-open` #1e6b3c (OPEN), `--lic-by` #3e9a5f (CC BY with BY-SA), `--lic-nc` #8fca9f (CC BY-NC with BY-NC-SA, below 3:1, so always outlined).
- Quantities and ordered classes (counts, granularity, date precision) use the ink ramp `--heat-min` to `--heat-max`: darker means more, finer or more precise. Time and collections carry no hue.
- `--accent` marks the selection only and never encodes data. Text is `--ink` or `--muted`, never below 11 px at slide size.
- The site stays light; the `--dark-*` tokens serve slides and figures on the dark ground `--dark-ground` #15191e.
- Meaning never rests on colour alone: the point marks differ in shape, `--rule` (2.8:1 on white) never stands without its dotted or hatched form or a label, and `--noplace-fill` always carries its outline.
- Check: `tests/site/test_palette.py` reads `tokens.css` and computes WCAG contrast and the smallest pairwise CIEDE2000 after Machado 2009 simulation at severity 1 over institution, authority, rule, LLM and no-place line; it fails below ΔE 13. Values at b322859:

  | Set | Contrast on its ground | min ΔE normal | protan | deutan | tritan |
  |---|---|---|---|---|---|
  | light, white | ink 15.8, auth 4.4, rule 2.8, llm 3.2, no-place line 3.7 | 15.9 | 14.7 | 16.7 | 13.8 |
  | dark, #15191e | inst 14.5, auth 5.3, rule 9.3, llm 6.7, no-place line 5.9 | 14.9 | 16.3 | 15.6 | 15.0 |
  | licence greens, white | 6.5, 3.5, 1.9 | 16.5 | 15.5 | 16.6 | 16.5 |

## Semantic zoom (ZOOM-01, approved by the human operator 2026-11-30)

As the floor window narrows, the unit of a mark changes. A record hangs at its finest place and is counted into every coarser unit through the chain `places[*].within` (from `kp:within`, nearest first). Thresholds are the window width in degrees of longitude; the Würfel view uses the same unit as the Karte.

| Level | Window width | Unit | Mark |
|---|---|---|---|
| Land und Region | > 6° | country or region of the chain | density: a translucent filled disc per unit, area = count, origin share as in every mark |
| Stadt | 1.2° – 6° | settlement | Karte: one disc per city; Würfel: a column of decade discs over the city |
| Stadtteil | 0.12° – 1.2° | district (Vienna districts, Graz districts) | one mark per district |
| Straße und Gebäude | < 0.12° | street, building, address | one mark per street or building |
| Datensatz | any level once the window shows at most 300 records | single record | one small mark per record, with a preview thumbnail where the rights allow |

Rules:

- Display unit of a record at a level: walk its place and then `within` from fine to coarse, and take the first place that is as coarse as the level or coarser. Where the record's own place is already coarser than the level (only "Wien" at the Stadtteil level), the record stays at its own place as a hollow ring meaning "somewhere in Wien", never moved to a district or street. Where the chain ends finer than the level (a street without `within`), the coarsest known place of the chain is used.
- Origin and proposal encoding stay the same at every level; the ring for "somewhere in" is solid and grey, distinct from the dashed LLM ring and the dotted rule ring.
- Transitions: when a unit splits on zooming in, its children move out from the parent's position to their own (about 300 ms), and merge back on zooming out; no animation under reduced motion.
- The level in use is named in the zoom control ("Stadt", "Stadtteil", …), so the reader knows what one mark counts.
- Scope: country, region, city, district and the streets that have coordinates. The Graz stub gets `kp:within` from Wikidata P131 (frozen); the pipeline graphs get it from backend.

Export change: every place carries `within` (list of enclosing place keys with coordinates, nearest first); places that only enclose others are exported too. No new bin files: the site maps each bin's place to its display unit per level.

## Export contract (`site/data/`)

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
           "providers": {"<slug>": {"name": "Graz Museum", "records": <n>, "placed": <n>}},
           "acknowledgement": "<DHinfra.at sentence>", "attribution": "<Kulturpool line>"},
  "places": {"<placeKey>": {"name", "granularity", "lat", "lon", "sameAs", "sameAsStatus", "geoFrom", "within": ["<enclosing placeKey>", "…"]}},
  "bins": [{"id": "<placeKey>-1880", "place": "<placeKey>", "y0": 1880, "y1": 1889, "n": 12,
            "o": [<one count per originOrder entry>], "r": [<one count per roleOrder entry>], "prov": {"<slug>": 12}}],
  "proposals": [{"place": "<placeKey>", "y0": 1880, "n": 3}]
}
```

- `composition` parts are disjoint and sum to `records`. In `unplacedBy`, `n` = dated without place (`years`) + placed but undated (`placeOnly`) + neither. `placeOnlyPlaces` lists the placed but undated records by place, largest first, in cells of provider, origin slot and role, so the page filters them like the records on the map.
- `proposals` holds LLM statements finer than the placing statement, drawn as hollow rings at their place.
- `bins/<id>.json`: `{"bin", "records": [{"id", "title", "provider", "providerName", "url", "kp", "preview", "rights", "rightsUri", "metadataRights", "noDerivatives", "sharedImage", "attribution", "retrieved", "begin", "end", "timeOrigin", "timeField", "timeOriginal", "y", "placement": {"place", "predicate", "origin", "originKey", "statementOrigin", "linkOrigin", "status", "sourceField", "verbatim", "span", "run", "producer", "humanVerified"}, "proposal": {…} | null, "also": [{"place", "name", "origin", "status", "sourceField", "verbatim"}]}]}`. `kp` is `https://kulturpool.at/objekte/<uuid>`; `preview` is the graph's `kp:preview` unchanged: the image rule ([plan.md › Material](../knowledge/plan.md#material)) has one gate, `pipeline/normalise.py`, and the exporter adds none. `rightsUri` and `metadataRights` are the graph's `kp:objectRightsUri` and `kp:metadataRights`; `noDerivatives` is true for a Creative Commons licence with ND; `sharedImage` is the number of records in the graph with the same preview URL when more than one, else null. The exporter refuses a record without `schema:url`, `schema:provider`, `kp:objectRightsUri` or `kp:metadataRights`, and a CC-licensed image without `kp:attribution`.
- `showcase.json`: `{"provider", "name", "places": {key: {name, granularity, lat, lon}}, "records": [{id, title, y, begin, end, place, originKey, preview, attribution, rights, rightsUri, url, kp}]}` for the placed dated records of one provider (`SHOWCASE = "graz-museum"` in the exporter), built from the spooled bin records; absent when that provider has none. Read only by `site/shared/showcube.js`.
- Placement: the record is drawn at the place of its `kp:placedBy` statement; a record without it is unplaced; a `kp:placedBy` that is a `kp:currentPlace`, not a place statement, or without coordinates is refused. `placement.origin` is the graph's `kp:placementOrigin`, which stage 7 computes as the weakest along statement, place link and coordinate (data-model.md); the exporter never recomputes it and refuses a placed record without it or with one stronger than its own statement. `statementOrigin` stands beside it, and `linkOrigin` is the origin of the record's `kp:placementLink` among the place's `schema:sameAs` (GeoNames URIs compared without trailing slash). `originKey` is the record's `o` slot: its origin, or for origin `rule` the graph's `kp:placementRuleKind` as `rule-link` or `rule-text`; the exporter reads the kind and refuses a rule placement without it, dated or not. `timeOriginal` is the date string as the source writes it.

Test inputs: `tests/site/fixtures/graph-stub.jsonl` (Graz Museum, coordinates via GND → Wikidata, frozen in `wikidata-coords.json`; its LLM statements are a string-match stand-in, run `kp:run/stub-string-match`); `data/site/stub-graph/` = that stub plus all other OPEN search documents without place statements (`tests/site/fixtures/make_open_stub.py`). Real input: `data/graph/<sample>` from backend. The exporter refuses a graph that does not meet the record contract (`kp:placementRuleKind`, `kp:objectRightsUri`, `kp:metadataRights`); backend's graphs carry them since fix round 2 (fa2205f), and `site/data` is built from the real S2. `tests/site` runs the exporter on `tests/fixtures/pipeline/graph-sample.jsonl`; the test skips itself only when that sample does not meet the record contract.

## Checks

- First slice (2026-11-30, independent walk-through): all 315 stub records match the harvest in link, title, rights, preview and retrieval date; all 68 LLM verbatims stand at their spans; coordinates equal the frozen Wikidata answer. Fixed from it: a finer LLM proposal hid the institution's place ("Institution nennt" since 778d26f); a label-rule link to Wikidata looked like an authority link (`sameAsStatus`).
- Design B (2026-11-30): density check within the work profile at 1280 and 360 px for the entry view and an opened mark; on S1 a double count of placed-but-undated records was found and fixed (2ba00ac). Screenshots `data/site/design/app-b-*.png` (stub) and `app-b-s1-*.png` (S1).
- CUBE-02 variants (A cube with time wall, B map and time band, C confirmed or proposed): prototypes removed after the decision, kept in git at commit 46db0a6 (`site/prototype/`), screenshots `data/site/design/{a,b,c}-*.png`, contrast table `data/site/design/contrast.md`, independent web-style review recommended B with C's composition bar and proposal ring.
- Licence and origin round (2026-11-30, independent check on the S2 test harness): export recount exact per origin slot and composition part, default chips, "Auf der Karte" = placed − publication places − places from text, drawer source and licence links, "Nur Ort" list. Fixed from it in 0b3e7f4: "Nur Ort" ignored the origin and role filters; undated placements were not validated. Density check within the work profile at 1280 and 360 px for the entry view, `teil=ort` and an opened mark.

## Open points

None waits on the human operator in this document; the decisions it follows are in the register.

- Relations are not built (FR-03, US-08): no relation control, none in the drawer.
- No-derivatives and shared images are covered by unit tests only; S2 has neither.
- The list view exceeds the text-element and control limits of the density check (a table as text equivalent).
- The start page exceeds the text-element limit of the page profile at 360 px (17 > 14, the five steps of the example walk); it passes the work profile.
- Records without place cannot be listed one by one: the export carries them only as counts, so "Nur Datum" and the empty-map note lead to the Ohne Ort matrix, not to a record list (independent UI-01 review, M1). Record files for every record come with TILES-01.
- From the UI-01 review (LOW): band bars and the o. J. bar have no value tooltip; on a phone + and − are hidden and the band leaves a blank strip below; the hidden OÖ Landes-Kultur stays in the Bestand list as a grey option; about 35 Bestand checkboxes come before the map in the tab order (the skip link "Zur Karte" helps); the first PageUp from "Anfang" jumps to the first record year; terms a first-time reader did not understand: "Raum-Zeit-Würfel" for a flat map, "Link durch Regel", "Normdatei", "Feld Ort", "o. J.", the faint grey dots (bins outside the filters) and the meaning of ring size.
- Europe map (decision in plan.md, FEEDBACK-05): map and cube floor show the whole of Europe, places outside get edge markers on the plate's rim, country-level units become "irgendwo in …" rings, ring size is capped. The vendored Natural Earth extract covers only lon −12 to 47, lat 28 to 64 and has no borders; the wider extract needs the human operator's consent to download (three Natural Earth 1:50m files, 1.2 MB).
- Reuse of showcube.js in the Würfel view, from the independent check of the start-page cube (2026-11-30): the scrubber's domain must follow the axis core, not the first and last year; year labels need the wall nearest the camera or a hover readout, since depth shifts the reading by 5–10 years; spans crossing the axis top need their overflow named; the authority step should name the record's own authority (GND) before derived links; the legend must not overlay the canvas; the tab order should follow the visual order.
- Data: three Graz Museum records carry 2017 from `created` (digitisation, not the photograph); backend replaces it by the shot year from the description in its next round.
- From earlier checks: a stale `rec=` can stay in the URL; the drawer's years follow `created`, which can contradict a year in the title; keyboard paths of band handles and matrix cells are untested.
- Order of the next steps: the order stands once, in the FRONTEND-01 report of `mission-control/lanes.md`. Later in content order: WebGL for single points at S3 scale, the categorial and relational views on the plug-in API.

## Operator feedback

Feedback of the human operator on this interface; the decisions it led to are in the register (see above). Rule numbers refer to "Messbare Gestaltungsregeln" of the vault yardstick "UI-Praxis für agentisch erzeugte Frontends".

- 2026-11-30, paraphrase via coordinator: "ich will zuerst ein sehr gutes Design und UI haben. Ohne Text. Nur die Strukturen und Farben und Fonts." Rule: none. Status: fixed in 46db0a6 (three text-free variants).
- 2026-11-30, paraphrase via coordinator: "B mit C-Elementen". Rules 39 (representations as a switch of one object) and 42 (each dimension as a linked overview). Status: fixed in 85ef88a.
- 2026-11-30, paraphrase via coordinator: remove the subtitle "Offen lizenzierte Objekte nach Ort und Zeit." and the footer line from the main view; the credits move into an info panel opened from an info icon in the header. Rule: none. Status: fixed in 0b3e7f4 (info button and native dialog).
- 2026-11-30, coordinator's check on S2, approved as the first MVP on real data: the largest mark carried no name; "Vienna" is English; the Würfel tab seemed not to render; "Auf der Karte 1.190" did not match the export. Rule: 7 (labels). Status: names fixed in 0b3e7f4; Würfel and count were stale cached modules (reproduced only without a reload, both correct after it); German names come from backend's fix round 2.
- 2026-11-30, paraphrase via coordinator, UI-01 ("Ja, umsetzen"): three layers (header, map with overlaid bar and origin legend, time band) and a start page. Rules: 29 (icons only in tool rows), 38 (composition as disjoint parts). Status: fixed in 59039db.
- 2026-11-30, paraphrase via coordinator, change to UI-01: one collapsible left sidebar "Auswahl" with all filters as facets and live counts instead of the funnel menu; active filters as chips above the map; "Ohne Ort nach Bestand und Zeit" as its own view; the right side only the record drawer; an empty map with hits offers the list. Rule: none. Status: fixed in 59039db; the origin legend lives only in the sidebar (no second legend on the map).
- 2026-11-30, paraphrase via coordinator, FEEDBACK-01 on the start page: "Startseite komplett anders. Die ganze Seite nutzen. Weniger Text. Und dann einen fancy Space-Time-Cube darstellen, der eine sinnvolle Teilsammlung sichtbar macht, rechts und groß und interaktiv. Und eben deutlich besser machen." Addendum: "deutlich innovativer" (hero cube of the Graz Museum, trust switch, story card, time scrubber, holding ribbon). Title of the project: "Found in Space and Time" "(by a team of AI agents)". Rule: none. Status: built, then superseded by FEEDBACK-06 (no demo); the cube code stays in `site/shared/showcube.js`.
- 2026-11-30, paraphrase via coordinator, UI-02 ("lass uns das jetzt umsetzen"): one dimension in one place (time only in the band, no composition bar, one filter line, breadcrumb in the map corner, sidebar of categories with Objektart, nur mit Bild, Datierungsgenauigkeit, full-text title search, one band scale, map and cube fill the space). Rule: none. Status: open, with REFACTOR-01 and TILES-01; A2/A3 (no composition bar, total in the chip line, undated in the band) done early as FEEDBACK-03.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-02 on the start page: "Das ist gut." Remove the holding line and bar; entries directly under the text; cube to the bottom; scrubber aligned to the cube; switch on the title line; full time axis; label collision. Rule: 7 (labels). Status: built, then superseded by FEEDBACK-06.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-03 on the main view: "das auch entfernen" (count line and composition bar). Rule: 38 (composition as disjoint parts, now shown by the band). Status: fixed in the start-page commit; the undated parts are named "mit Ort" / "ohne Ort" in the band after the independent check.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-04 on the start cube: "hier eine Karte einbauen. Was heißt blau und was grün?" Legend with counts, axis fitted to the data, colour mode prepared behind `?farbe=`. Rule: none. Status: built in showcube.js, then superseded by FEEDBACK-06; the Graz floor map is no longer needed.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-05 on the Würfel view: "hier ist die Karte noch nicht passend. Es soll ganz Europa sein." Rule: none. Status: open, decided in plan.md (Europe map); needs the Natural Earth download (see Open points).
- 2026-11-30, paraphrase via coordinator, FEEDBACK-06: "Demo komplett entfernen." Rule: none. Status: fixed in the start-page commit (minimal start page; the cube code kept for the Würfel view).
- 2026-11-30, the human operator in this session, on the time axis, the count line and the base map: "ja arbeite das alles ab". Band and cube on one compressed time scale, the cube's height the band's chosen range (default the dense core, the rest named); one total in the chip line with a tooltip of what the filters hide, part counts only at their place, chips as "−" / "+". Rule: none. Status: open, in UI-02 with REFACTOR-01; the start cube's axis core built in showcube.js.
