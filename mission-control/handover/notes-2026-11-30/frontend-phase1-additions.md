# Phase 1 additions (frontend, 2026-11-30)

Findings to fold into the Phase 1 build briefs on top of frontend-phase1-plan.md. Sources: UI-REVIEW-01 parts 1 and 2 (coordinator), the Phase 0 walk (walk2).

## Coordinator decisions on the plan (2026-11-30)

- Build the planner's seven recommendations.
- Contract 3cf5562 adds kp:edmType and kp:dcType; backend will report when S2 is rebuilt with them. Until then Objektart stays hidden.
- Record recommendations 1 (place search sets the chip and zooms) and 3 ("Ort ohne Jahr" as a fourth place status) in DESIGN.md › Open points as "built as recommended, open for the human operator's review".

## HIGH

- Country units as "irgendwo in …" rings, never a filled disc at a centroid (Österreich holds ~700 Vienna records drawn ~230 km west of Vienna). Coordinator moved this from Phase 2 to Phase 1.
- Record level: the records of one place are scattered as a cloud of rings that reads as many sites (Graz 58, Innere Stadt 20). One mark per place with a count, or a stack/ring labelled "irgendwo in X"; never scatter outside a visible place ring. geo/units.js, cube.js.
- Band labels 514 and 279 are axis maxima but read as sums; the sums "auf der Karte" and "datiert ohne Ort" appear nowhere (FR-06, US-01). Sums in the half labels, maximum small as "max.".
- Band: one scale for both halves (band.js:84-103, 275-276 use separate maxima); o. J. blocks uncapped (band.js:163-183 cap at half height, 631 and 2,010 look equal; horizontal bar or break mark); rule share hatched as DESIGN.md says, not a 1.2 px outline (band.js:134-149).
- Gap reasons as a breakdown in the Ohne Ort / Bestand head and at the o. J. block: dateGap undated by institution 239, unreadable 118, depicted time only 310; no place: label unresolved 469, holding place only 800, link doubted 6.
- Cube time axis on the shared compressed timescale.js (cube.js:147-149 is linear 1000–2000).
- Map legend in the map corner (origin symbols plus a size reference), also at 360 px. Reverses the earlier "no second legend": record in DESIGN.md operator feedback / decisions.

## MEDIUM

- A place filter drops records without place silently: visible line at the count "394 ohne Ort nicht enthalten · zeigen"; give this reason in the empty state (Jüdisches Museum + Wien gives 0 while 256 have no place).
- Deep link ?ort=… without fenster does not zoom to the place; the Graz cloud is labelled "Steiermark".
- Breadcrumb as a clickable place path (Österreich › Steiermark › Graz › Innere Stadt), not a list of levels.
- Start page: one line of core numbers (Datensätze · auf der Karte · ohne Ort), one sentence on the origin promise, an entry tile "Ohne Ort" (or Bestand); it uses ~20 % of the width.
- Liste shows marks of the zoom level, its LLM column is always 0: folds into Bestand; hide origin columns that are off.
- Drawer takes ~54 % of 1280 px: collapse the sidebar while the drawer is open.
- Rule and LLM rings below 3:1 on --floor #f3f5f7 (2.58, 2.93): adjust tokens, recheck test_palette.
- Place role in the drawer ("dargestellt", "Aufbewahrt: …").
- Image hidden by rights needs text: "Bild nicht gezeigt: Die Rechte (In Copyright) erlauben es nicht. Bild bei der Institution ansehen." (also Phase 3).
- Ohne Ort matrix axis not aligned with the band; its ramp is ink/grey instead of the decided violet.
- Defaults' hidden counts visible in the count line, not only in the tooltip.

## LOW

- Canvas tooltip cut by the drawer.
- Bestand list order does not match the shown numbers.
- Band touch targets 16–26 px: at least 32 px.
- Tooltips covering controls (Ort aus Text tip over Bestand search; chip tip over the map).
- At Datensätze level Graz marks pile into one ~100 px cluster (goes with the record-level HIGH).
