# Site design: space-time cube

Design document of the cube under `site/`, owned by the operator `cube` (lane `CUBE-01`). It holds the interface plan, the export contract the site reads, and the operator's feedback. Nothing here is accepted until the human operator says so under `## Operator feedback`.

## Agent briefing

No-build regime: ES modules, plain CSS with cascade layers, prebuilt JSON, vendored fonts, no runtime CDN, no API call at runtime. Skill `web-style` and the vault yardstick "UI-Praxis für agentisch erzeugte Frontends" apply. The design system is taken over from `chpollin/regesta-assertive-edition` (`css/tokens.css`, `knowledge/design.md`, code MIT): white ground, warm grey ink, one accent `#0097a7` for selection, Instrument Sans for the interface. Colour values live only in `site/css/tokens.css`.

Regime trigger: none of the Vite thresholds holds (one page, no npm module graph, no typechecking requested).

## Interface plan

```text
Interface plan: space-time cube of the OPEN Kulturpool records

Readers and tasks
  jury and public: see where and when the objects are, open one place-and-time group to its records,
                   follow a record to Kulturpool, see whether its place came from the institution,
                   an authority file or an LLM
  operator:        check the LLM-placed records alone, judge one against its record text

Parts, in order
  1. filter bar (left, 19rem)  purpose: narrow by origin, provider, time and place; count what is shown
                               main element: form (origin chips as the key of the mark colours, count line)
  2. cube (centre)             purpose: places on the ground, time rising; one mark per place and time bin
                               main element: figure (canvas), tool row above it: Würfel | Karte | Zeit, zoom
  3. records (right, on demand) purpose: the records of an opened mark, each with its placement and links
                               main element: list
  Subpages: none.  Kept fixed: nothing exists yet.  Removed from the regesta cube: persons, routes,
  flagged jumps, decades, the regest card.

First worked-out slice
  Graz Museum stub (315 real records): open a mark, read a record, follow it to Kulturpool, switch to LLM only.

Main figure
  Shows: places (ground plan, equirectangular around the median, far places compressed beyond the 95 % core,
         as in the regesta cube), time (vertical, begin year of the record's time span), one disc per
         place × time bin, area by record count, a pie of the placement origins.
  Terms: Institution, Normdatei, LLM-Vorschlag, Ort, Zeitraum, Datensatz, ohne Ort.
  Counting: records; mode composition: every placed record lies in exactly one bin with exactly one placement
            origin, so Institution + Normdatei + LLM = shown on the map; plus "ohne Ort" for records without
            coordinates. Total at one place: the count line.
  Legend: in the control that selects the encoding (the three origin chips carry colour swatch and count).
  Small selections (at most 2,000 records shown): the bins' record files are loaded and each record is drawn
  at its own begin year; marks coinciding in place and year are one disc sized by count.

Budget
  Text: no prose in the view except one line under the title; tooltips one line of numbers.
  Levels per record entry: title row with years / placement line (origin, field, verbatim) / links + provider.
  Levels above the first entry: title / count line / filter groups.
  Links inside an entry: text links only.

Shown to the person            Evidence only
  title, provider, years,        Kulturpool UUID, run id, prompt hash, content hash, authority URIs
  placement origin and verbatim  (behind the place name as link title), retrieval date (in the record file)

To take away
  nothing in the first slice

States
  Empty: "Keine Datensätze für diese Auswahl." with a reset button.
  Error: data file missing → the count line says "Daten nicht geladen" and the list stays empty.
  Long or dense: record list scrolls inside the panel; labels on the floor only for the five largest places.

Wireframe, entry view at 1280 px
  +-------------------------------------------------------------------------------+
  | Kulturpool im Raum-Zeit-Würfel                                   STUB-DATEN   |
  +-----------------+-------------------------------------------+-----------------+
  | 315 von 315 ... | [Würfel|Karte|Zeit]  [+][-]               | (on open)       |
  | [■ Institution] |                                           | Graz-Innere St. |
  | [■ Normdatei  ] |          cube                             | 1880–1889, 41   |
  | [■ LLM-Vorschl] |                                           | ▸ record list   |
  | Zeitraum von bis|                                           |                 |
  | Ort  [search  ] |                                           |                 |
  | Bestand list    |                                           |                 |
  | Orte list (text equivalent of the marks, by count)          |                 |
  +-----------------+-------------------------------------------+-----------------+
  | Kulturpool · institutions · DHinfra.at acknowledgement                        |
  +-------------------------------------------------------------------------------+
  Below 56rem: cube, records, filters stacked.

Open direction questions for the operator
  1. Time axis on the begin year of the span (recommended) or on its middle.
  2. Network relations of a record appear only once `network` delivers; no control until then.
```

## Human operator decisions, relayed by the coordinator (SYNC-01, 2026-11-30, paraphrase)

They override the plan above where they conflict.

- Map extent: Central Europe, extendable to Europe; places outside are compressed towards the edge. Implemented as a fixed floor window (default lon 5 to 20, lat 45 to 55.5) that zooms onto a region (wheel, +/−, "Hierher zoomen"; URL `fenster=`), so the Graz stub separates districts and streets when zoomed in.
- Records without a place are part of the result and get their own view next to the map: count per collection and spread over time. Never placed on an institution's seat. Export key `meta.unplacedBy`.
- Place role (depicted, creation, current) and time semantics are not fixed yet: the role is a filter (chips with counts, bin key `r`), and a time span is drawn as a vertical extent in point mode.

## Export contract (`site/data/`)

Built by `site/build_site_data.py` from graph JSONL (the stub `tests/site/fixtures/graph-stub.jsonl` until `spacetime` delivers). It follows the "Site export" section of `knowledge/data-model.md`.

`bins.json`

```json
{
  "meta": {"generated": "<ISO>", "source": "<input path>", "stub": true, "binYears": 10,
           "records": 315, "placed": 300, "unplaced": 15, "years": [1880, 1930],
           "origins": {"institution": 0, "authority": 0, "agent": 0},
           "roles": [<depicted>, <creation>, <current>, <unassigned>],
           "unplacedBy": {"<slug>": {"n": 15, "years": {"1889": 3}}},
           "providers": {"<slug>": {"name": "Graz Museum", "records": 315, "placed": 300}}},
  "places": {"<placeKey>": {"name": "Graz-Innere Stadt", "granularity": "district", "lat": 47.07, "lon": 15.44,
             "sameAs": "<authority URI>", "geoFrom": "<authority URI>"}},
  "bins": [{"id": "<placeKey>-1880", "place": "<placeKey>", "y0": 1880, "y1": 1889, "n": 12,
            "o": [<institution>, <authority>, <agent>], "r": [<depicted>, <creation>, <current>, <unassigned>],
            "prov": {"<slug>": 12}}]
}
```

`bins/<id>.json`: `{"bin": "<id>", "records": [{"id", "title", "provider", "providerName", "url", "kp", "preview", "rights", "retrieved", "begin", "end", "timeOrigin", "timeField", "y", "placement": {"place", "predicate", "origin", "status", "sourceField", "verbatim", "span", "run", "humanVerified"}}]}`. `kp` is `https://kulturpool.at/objekte/<id>`; `preview` is null unless the object rights allow showing the image; `y` is the year the record is drawn at.

Placement rule: of a record's place statements whose place has authority coordinates, the finest granularity wins; ties go institution, authority, agent. The placement origin is that statement's `kp:origin` (`llm-agent` is counted as `agent`).

## Findings from the checks of the first slice, 2026-11-30

Independent walk-through (fresh-context subagent, read-only): all 315 records match the harvest in link, title, rights, preview and retrieval date; all 68 agent verbatims stand at their spans; coordinates equal the frozen Wikidata answer. Defects and their state:

- A finer LLM proposal displaced the institution's own place without showing it. Fixed: the bin record carries `also` (the record's other place statements) and the entry adds "Institution nennt: …" to agent placements.
- The Graz link to Wikidata is an exact-label proposal, shown like an authority link. Fixed: places carry `sameAsStatus`; the place name's title says "Normdatei-Zuordnung über gleichen Namen, ungeprüft".
- The stub's simulated LLM step reads boundary mentions ("zwischen … Herrengasse und …") as depicted places. Stated in the stub tag; real extraction belongs to `spacetime`.
- Open: no attribution line for CC BY / CC BY-SA previews (not triggered by the CC0 stub; needs an attribution field in the data model); a stale `rec=` stays in the URL; panel years follow `created`, which can contradict a year in the title.

Fresh reader (screenshots only) understood place, time, the origin colours and the way to the source. Open from its list: mark size and the vertical span lines have no reading instruction; "Normdatei" does not say which authority; the floor labels of coinciding places overlap; at phone width the origin key lies below the figure. These go into the design round CUBE-02.

## Open questions for the human operator

1. Where does a mark sit when a record has several places: at the finest place (now, so an LLM refinement such as a street moves the record off the institution's "Graz") or at the most trusted place (institution first, so in the Graz Museum stub no record is placed by an LLM at all, and LLM proposals only refine in the panel)? Recommendation: most trusted place for the position, finest place as a second mark only in the LLM view, because a Trust interface should not let an unchecked proposal move a record.
2. Time axis on the begin year of the span (now) or its middle.

## Design round CUBE-02: three text-free variants, 2026-11-30

Commission of the human operator (via coordinator): "ich will zuerst ein sehr gutes Design und UI haben. Ohne Text. Nur die Strukturen und Farben und Fonts." Prototypes under `site/prototype/` (`index.html` links them; serve the repository root, e.g. `python -m http.server 8772`, and open `/site/prototype/`). Screenshots at 1280×800 and 360×740 in `data/site/design/` (not versioned), contrast table `data/site/design/contrast.md`.

Shared for all three: white ground; every text replaced by bars whose height is the cap height of its type size and whose length follows the real string; only a font specimen in the footer. Real data: the map shows the Graz stub (315 records, 77 place × year groups); the time views show all 770,175 OPEN records from `data/site/prototype/open-agg.json` (built by `site/prototype/aggregate_open.py` from `data/open/`: with `dateMin` and a place label 193,060; with `dateMin` only 342,000; place label only 11,437; neither 223,678). One piecewise time scale in all views: an "earlier" slot before 1400, 1400–1800 compressed to 15 % of the height, 1800–2030 linear, a break mark at 1800; the undated block keeps the same area per record as the decade bars.

| | A Würfel mit Zeitwand | B Karte und Zeitband | C Belegt oder vorgeschlagen |
|---|---|---|---|
| Main figure | oblique cube; records without place as bars on the cube's back wall, undated as a shelf below the floor | top-down map with Central Europe inset; full-width mirrored time band (with place above, without below, undated set apart); provider × decade matrix right | composition bar of all records on top (four disjoint parts, primary filter); cube left, a time column on the cube's own time axis right |
| Origin encoding | pie discs: institution ink, authority blue, LLM ochre + outer ring | institution slate, authority blue + white dot, LLM amber + hatch | monochrome: institution solid, authority solid + ring, LLM hollow dashed ochre ring |
| Fonts | Instrument Sans | Inter | Instrument Sans, Junicode for record titles |
| Detail | right panel | right drawer | sheet over the right edge, proposals first |
| Weakness (builder's own) | wall dominates and suggests a relation between two populations | map mostly empty floor; drawer covers the matrix | cube smaller under composition bar and undated foot |

All origin colours reach 3:1 as marks against white; against each other they stay below 3:1 in A and B, so each variant adds a form cue (ring, hatch, hollow). Authority marks do not occur in the stub (authority = 0), so that cue is not seen in the images.

Independent review against the web-style rules (fresh-context subagent, screenshots only, 2026-11-30): B serves the tasks best (all four dimensions as linked overviews, the majority without place visible in the band, flat and readable); carry over C's composition bar as the band's selector, C's hollow dashed ring for proposals, and the cube as a switch in B's view control instead of the start view; from A the collection list with share bars. Failures it names: A colours institution and authority alone (1.50:1) and has four levels in the sidebar; B nests three frames around the map and puts the filters 1,150 px down on the phone; C has no collection overview (rule 42), leaves the left of the cube empty at 1280 px, and uses one grey ramp for two meanings. Its double-count concern on origin split bars does not arise in the data: each record has exactly one placement, so origin parts are disjoint by construction (export contract, placement rule).

Open questions for the human operator:

1. Which variant leads (the review recommends B with C's composition bar and proposal ring), and which elements of the others go into it?
2. Origin by colour (A, B) or by fill and outline with colour only for the LLM (C)? Recommendation: C's encoding, because "hollow = proposal" reads as unconfirmed without a key.
3. The records without place (the majority): on the cube's own time axis (A, C) or in a separate horizontal band (B)?
4. Compressed time scale before 1800: acceptable, or a linear axis with the early centuries folded into one slot?

## Decision CUBE-02, 2026-11-30 (relayed by the coordinator, paraphrase)

The human operator chose "B mit C-Elementen": variant B (map with time band and provider × decade matrix) leads, with C's composition bar on top and C's proposal encoding (filled = stated or confirmed, hollow dashed ring = proposal, colour only for the LLM). Records without place stay in B's separate band.

Decisions of the human operator in the question round DECISIONS-02 (knowledge/plan.md, relayed by the coordinator, paraphrase), replacing the provisional defaults of the same day:

- Placement: the finest place with authority coordinates positions a record, also when an LLM proposed it (builder default `finest`; `--placement trusted` stays for comparison and yields `proposals` rings). LLM-made placements are marked visibly by the hollow dashed ring, and the drawer shows how the place was made: origin, producer, run, verbatim and span.
- Time: the point at the begin year, the span as a vertical line.
- OÖ Landes-Kultur natural history specimens stay in the data and are filtered out of the cube by default, switchable.
- Wienbibliothek publication places get the role `kp:publicationPlace` (appended as the fifth entry of `r`, see `meta.roleOrder`) and appear as their own switchable layer.
- Relation types and the full set of place roles are deferred; relations stay generic in the interface.

Test input until `spacetime` delivers `data/graph/<sample>/`: `data/site/stub-graph/` = the Graz stub plus all other OPEN search documents as records with time span and without place statements (`tests/site/fixtures/make_open_stub.py`), so the composition bar, band and matrix show the real holding: 315 records on the map, 534,745 with date only, 235,115 with neither (by `dateMin`; place labels without authority coordinates count as no place).

## Operator feedback

- 2026-11-30, paraphrase via coordinator: "B mit C-Elementen" (see Decision CUBE-02). Rule: 39, 42. Status: open, being built.
- 2026-11-30, paraphrase via coordinator: finest place positions a record, LLM placements marked; specimens hidden by default; publication places as a layer (DECISIONS-02). Rule: 7, 38. Status: open, being built.
