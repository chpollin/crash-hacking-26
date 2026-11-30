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

## Operator feedback

None yet.
