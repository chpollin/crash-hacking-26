# FRONTEND-01: Wissensstand des Operators `frontend` (2026-11-30)

Schnappschuss für Kompaktierung und Übergabe. Kanonisch bleiben `site/DESIGN.md` (Design und Exportvertrag), `knowledge/plan.md` (Entscheidungen), `mission-control/lanes.md` (Lane-Stand). Befunde und Phasenplan: `frontend-walk-01.md`, Phasenpläne `frontend-phase{1,2,3}-plan.md` in diesem Ordner.

## 1. Rolle und Regeln

- Operator `frontend` (früher `cube`, Lane FRONTEND-01). Schreibpfade: `site/`, `tests/site/`, `data/site/`, eigener Lane-Bericht und Board-Zeile.
- Aufträge kommen vom Koordinator `local_b501fb04-…` (gibt Entscheidungen des Menschen weiter) und direkt vom Menschen.
- Commits: auf `main`, englisch, imperativ, immer mit Pathspec; vor geteilten Dateien (`lanes.md`, `plan.md`, `journal.md`) `git diff` lesen und nur eigene Hunks committen. Nie pushen.
- Downloads nur nach ausdrücklichem Ja mit Datei, Quelle, Größe. Subagents auf Opus mit expliziter Modellangabe.
- LLM schlägt vor, nur Mensch oder adoptierte Regel bestätigt (keine adoptiert). Koordinaten nur aus Normdaten. DHinfra.at-Danksagung und Kulturpool/Institutionen überall nennen.
- Lehre aus 8f9d0ef: `lanes.md` aus veralteter Kopie überschrieben, BACKEND-01 ging verloren (von backend in 7298e87 wiederhergestellt). Seitdem: geteilte Dateien direkt vor dem Commit bearbeiten, Diff prüfen.

## 2. Technik der Site

- No-build ES modules, CSS mit `@layer`, Canvas 2D. Farben nur aus `site/shared/tokens.css`. Bibliotheken vendored, kein CDN. UI deutsch, Code englisch. Skill `web-style`, Maßstab „UI-Praxis für agentisch erzeugte Frontends".
- Lokaler Server: `python -m http.server 8772 --bind 127.0.0.1` im Repo-Root, Seite `/site/`. Browser cached ES-Module: nach Änderungen mit geleertem Cache neu laden (`fetch(url,{cache:'reload'})`). Veraltete Module verursachten frühere Fehlbeobachtungen (Würfel, Zählung).
- Dichteprüfung: `node C:/Users/chris/Documents/GitHub/active-work-ui/tools/check_ui_density.cjs --profile work|page <url>` mit `NODE_PATH=C:/Users/chris/Documents/GitHub/fancy-research-tools/node_modules`; Playwright mit chromium channel `chrome`.
- Daten bauen: `python -X utf8 site/build_site_data.py data/graph/S2 --out site/data`. Achtung: `data/spacetime/S2` ist die Stufenausgabe, nicht der Graph (ergibt einen leeren Export); `data/spacetime/graph/open.jsonl` ist ein altes kleines Muster.
- Tests: `python -X utf8 -m pytest -q tests/site` (28 grün auf S2). Golden-Harness `tests/site/golden.mjs` mit `tests/site/test_golden.py` (13 Zustände, Summe der Teile = Gesamt, unabhängige Python-Nachzählung, Facettensummen, Graz enthält Bezirke).

## 3. Module

- `site/shared/`: `tokens.css`, `app.css`, `state.js` (URL-Zustand, `ORIGIN_INFO`, `countOf`, `filterDefaults`), `model.js` (die eine Auswahl, siehe 4), `app.js` (Shell, `store.set` als einziger Schreibweg, Zeichnen einmal pro Frame, Info-Dialog, Zählzeile mit Tooltip), `filterbar.js` (Seitenleiste „Auswahl", Chips „−"/„+", Ortssuche mit Pfeiltasten), `panel.js` (Drawer), `band.js` (Zeitband), `matrix.js`, `timescale.js` (`axisLabels`), `dom.js` (`h`, Icons, Tooltips mit 450 ms Verzögerung, `token`, `fitCanvas`, `nRecords`), `start.js` (Startseite mit Skizzen aus `bins.json`), `views.js` (Registry).
- `site/geo/`: `cube.js` (Zeichnen von Karte und Würfel, Marken, Ringe, Labels, Tastaturschritte), `index.js` (Kartensteuerung, Breadcrumb, `centerOn`), `units.js` (semantischer Zoom), `listview.js`, `projection.js`, `zoom.js`.
- `site/ohne-ort/index.js`: Ansicht „Ohne Ort".
- `site/make_basemap.py` → `site/assets/basemap.json` (Natural Earth 1:50m: coastline 4.1.0, rivers 5.0.0, admin 0 land boundaries 5.1.0, gemeinfrei; Fenster lon −25..60, lat 34..72; 212 KB). Zips im Scratchpad `ne-download`.
- `site/vendor/openseadragon/`: 6.1.1, BSD-3, sha256 14d587cd…cf9ad.
- Gelöscht: `site/shared/showcube.js` und Showcase-Export (in git bis f6d29d0), `site/prototype/` (bis 46db0a6), `composition.js`.

## 4. Auswahlmodell und Zählregeln (Phase 0)

- `model.js` liefert jede Zahl in jeder Ansicht. Öffentliche API: `compute`, `filterOf`, `ensure`, `ready`, `records`, `findRecord`, `binSpan`, `placeTotals`, `placeDecades`. Keine Bins außerhalb von `model.js`.
- Ortsfilter folgt der `within`-Kette (Graz enthält Innere Stadt, Jakomini, Lend).
- Ein Filter, der eine nur verortete Dimension einengt (Ort gewählt; standardmäßig aktive Herkunft oder Rolle ausgeschaltet), beschränkt das Gesamt auf verortete Datensätze. Zeit behält datierte ohne Ort. Abweichung vom Brief: Einschalten einer standardmäßig aus geschalteten Option (z. B. „Ort aus Text") behält die Datensätze ohne Ort, sonst würde „mehr zeigen" das Gesamt um ~4.900 senken.
- Gesamt „N von M" in der Chipzeile mit Tooltip, was die Standards verbergen. Teilzahlen nur an ihrem Ort. Chips relativ zum Standard; Entfernen stellt den Standard her.
- Wechsel nach Karte, Würfel, Liste löscht `teil`.
- Golden vorher → nachher: Graz 4.730 → 308; Graz 1880–1910 524 → 294; Rabensburg 4.824 → 187; nur Link durch Regel 5.738 → 1.101; Standard 7.096 unverändert (alte Daten).

## 5. Herkunft, Farben, Marken

- Platzierungsherkunft = schwächste aus Aussage, Link und Koordinate. Keine Platzierung ist `institution`. Status (Vorschlag) ist eine eigene Achse; im Graphen ist nichts bestätigt.
- Slots `o`: institution (kein Chip, immer 0), authority „Normdatei" (an), llm-agent „LLM-Vorschlag" (aus), rule-link „Link durch Regel" (an), rule-text „Ort aus Text" (aus).
- Farben: inst #1d232b, auth #2a78d6, rule #1baf7a, llm #eb6834; Lizenzgrün --lic-open #1e6b3c, --lic-by #3e9a5f, --lic-nc #8fca9f; Dunkel-Tokens --dark-*. CVD-Test `tests/site/test_palette.py` (MIN_DE 13).
- Marken: authority blaue Scheibe mit Ring; rule-link durchgezogener Aqua-Ring; rule-text gepunkteter Aqua-Ring; LLM gestrichelter oranger Ring; mehrere Herkünfte als Sektoren.

## 6. Exportvertrag (Kurzform, Details in DESIGN.md)

- Liest `kp:placedBy`, `kp:placementOrigin`, `kp:placementRuleKind` (text|link), `kp:placementLink`, `kp:objectRightsUri`, `kp:metadataRights`, `kp:attribution`, `kp:within`, `kp:timeSpan` mit `kp:original`, `kp:dateGap`.
- Verweigert: `kp:currentPlace` als Platzierung, verortete Datensätze ohne oder mit zu starker Herkunft, Regelplatzierung ohne Art, Datensatz ohne `schema:url`, `schema:provider`, Rechte-URI, Metadatenlizenz, CC-Bild ohne Attribution. Validierung auch für undatierte Platzierungen.
- Pro Datensatz u. a. `rightsUri`, `metadataRights`, `noDerivatives`, `sharedImage`, `placement.originKey`. Kein eigenes Bild-Gate; `preview` kommt aus `pipeline/normalise.py`.
- `bins.json` mit `meta`, `places`, `bins`, `proposals`; `placeOnlyPlaces` mit Zellen `[slug, o, r, n]`; `bins/<id>.json` mit Datensätzen.
- Aktueller Export aus `data/graph/S2` (backend 8a5f526): 7.892 Datensätze, 3.055 verortet (2.299 datiert + 756 nur Ort), 2.715 nur datiert, 2.122 weder noch; 658 Bins an 528 Orten; Herkunft authority 1.253, rule-link 802, rule-text 244.

## 7. Design wie gebaut (Kurzform)

- Titel „Found in Space and Time" mit „(by a team of AI agents)" in jeder Ansicht. Minimale Startseite ohne Demo (Entscheidung No demo).
- Hauptansicht: Kopf; Karte mit einer Zeile darüber (Chips links, Gesamt rechts); Zeitband unten; rechts nur der Drawer.
- Ansichten Karte | Würfel | Liste | Ohne Ort. Seitenleiste „Auswahl" links, einklappbar.
- Zeitband gespiegelt (oben mit Ort, unten ohne), „o. J."-Block „mit Ort N" / „ohne Ort N".
- Drawer (Phase 0, nach Feedback des Menschen): Kopf mit Ortsname (Link zur Normdatei), Granularität, Icon-Buttons; Zeile „N Datensätze · Jahre · aus <Ort> (n) · Institution"; Karten mit Thumbnail links, Titel (3 Zeilen), Jahre, Ort und Herkunftswort, Tag „Vorschlag, ungeprüft", Disclosure „Wie kam der Ort zustande?" (Feld und Wert → Normdatenlink mit Status → Koordinate und Quelle, „Institution nennt", LLM-Vorschlag), Linkzeile Kulturpool, Institution, Lizenz-Pill. Screenshots `data/site/design/drawer-before-*`, `drawer-after-*`.
- Tastatur: PageDown/PageUp durch Marken nach Größe, Live-Region, Enter öffnet, Escape schließt mit Fokusrückgabe.

## 8. Entscheidungen des Menschen (Register in plan.md)

- Europakarte (ganz Europa, Randmarker außerhalb, grobe Einheiten als Ringe „irgendwo in …", Ringgröße gedeckelt).
- Keine Demo auf der Startseite (FEEDBACK-06).
- Zeitachse: Band und Würfel auf einer komprimierten Skala; Würfelhöhe = gewählter Bandbereich, Standard der dichte Kern, Rest als „› N später/früher".
- Zählung: ein Gesamt mit Tooltip, „−"/„+"-Chips.
- showcube.js löschen, Natural Earth und OpenSeadragon laden: ja.
- FRONTEND-PLAN-01: „alles, was wir jetzt im Frontend verbessern können, sollen wir auch tun"; Phasen 0–3 durchziehen.
- ROUND-END: Phasen 0–3 fertig, nichts aus Phase 4; dann Kuratier- und Refactor-Runde mit Subagents; dann Übergabe in lanes.md, Commit, „ready for compact".
- Koordinator-Auftrag (zuletzt): Phase 0 jetzt committen, dann Phase 1 parallel (Agent A Kopfsuche, Agent B Ansicht „Bestand", danach geteilte Dateien), nach jedem Commit Bericht mit Hashes und Vorher/Nachher-Screenshots, lanes.md nach jeder Phase aktuell halten.

## 9. Phasenplan FRONTEND-PLAN-01

- Phase 0 Korrektheit: gebaut, 28 Tests grün, Daten neu gebaut, DESIGN.md und Info-Dialog (Natural Earth) aktualisiert. Offen vor dem Commit: Rückmeldung von Diff-Review und WALK-Wiederholung, dann lanes.md-Übergabe und Commit.
- Phase 1 Struktur: eine Kopfsuche mit gruppierter Autovervollständigung (Bestände, Orte, Objekte; ARIA-Combobox); Seitenleiste nur kurze Facetten (Herkunft, Objektart, nur mit Bild, Datierungsgenauigkeit, Ortsrolle, Naturkunde); Zeit nur im Band; eine Filterzeile; Breadcrumb in der Kartenecke; Liste und Ohne Ort zur Ansicht „Bestand" (Matrix Bestand × Jahrzehnt über Datensatztabelle). Plan: Planer läuft.
- Phase 2 Europa und Skalierung: Basiskarte zeichnen, Randmarker, Ringe, Deckel; Kacheln (Start < 2 MB, Zoom-Kacheln, Datensatz-Buckets, Suchindex), Web Worker; Exporter liest gzip-Shards und Manifest (STORE-01). Plan: Planer läuft.
- Phase 3 Bilder: Plan liegt vor (`frontend-phase3-plan.md`): IIIF `full/!s,s/0/default.jpg` mit Größen-Buckets, Preview-Fallback, Loader (6 gleichzeitig, 3 pro Host), Manifest-only (ÖNB, Belvedere, Phaidra, je 300) erst beim Zoom im Browser auflösen, OpenSeadragon als klassisches Script nur bei Klick, `drawer: "canvas"`, nur ein Rechte-Gate (`preview`). Sechs Arbeitspakete mit disjunkten Dateien.
- Querschnitt: Auswahl in der URL, Datenversion sichtbar, CSV/JSON-LD-Download, Legende und Glossar-Tooltips, Lade-/Leer-/Fehlerzustände, Barrierefreiheit, Mobil.
- Später (nicht jetzt): Phase 4 (Datensatz-Seite, Trust-Bericht, Würfel-Böden mit Story-Karte und Trust-Schalter, Gesamtbestand), LAB-01 (LLM-Richter, kein Goldstandard), ABGLEICH-01.

## 10. Offene Punkte

- Für die Feedback-Sitzung: Ortssuche filtern oder öffnen; Darstellung vorgeschlagener Normdatenlinks (505 von 547 Orten mit `sameAsStatus` proposal); „dargestellt" standardmäßig an für Fotos; Begriffe erklären (Normdatei, Link durch Regel, Ort aus Text, o. J., „irgendwo in …").
- Bekannt, ungelöst: „zurücksetzen" setzt den Zoom nicht zurück; Count-Tooltip verdeckt bei 360 px die zweite Chipzeile; Basiskarte wird pro Zeichnung neu projiziert; Liste überschreitet die Dichtegrenzen (wird durch „Bestand" ersetzt); Wien doppelt (GND Wien vs. GeoNames „Vienna", Frage an backend); Zeitachse beginnt bei −1399 für einen WIFAR-Datensatz; Bin-Endjahre in der Zukunft.
- Daten: drei Graz-Museum-Datensätze mit 2017 aus `created` (Digitalisierung); backend korrigiert.
- In der Arbeitskopie fremd: `pipeline/dhinfra.py`, `pipeline/llm_bench.py`, `tests/pipeline/*`, `tests/fixtures/benchmark/` (nicht meine; `test_llm_bench.py` hat einen Fehler).

## 11. Commits dieser Lane (Auswahl)

85ef88a, 516496c, 1a67b8e, db6898c, b322859, 0b3e7f4, 59039db, 38863f6 (Prototypen entfernt), Startseiten-Commit, fd827d2 (Europa-Basiskarte), 3cb8cf2 (OpenSeadragon 6.1.1). Phase 0 noch nicht committet.
