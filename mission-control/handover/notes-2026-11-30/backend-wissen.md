# Backend-Wissen crash-hacking-26, Stand 2026-11-30

Momentaufnahme des Backend-Operators (früher `spacetime`, seit MERGE-01 auch Datenanalyse, API, Relationen und Wissensschicht). Die kanonischen Fakten stehen in den Dokumenten unter `knowledge/`, auf die jeder Abschnitt verweist. Dieses Dokument bündelt sie für die Übergabe und darf als Momentaufnahme Zahlen tragen.

## Projekt und Rolle

CRASH 2026 in Graz, „Found in Space and Time“. Kulturpool-Datensätze werden auf einen Raum-Zeit-Würfel gelegt. Ein Orchestrator koordiniert zwei KI-Operatoren, `backend` (Daten, Pipeline, Graph, Wissensschicht) und `frontend` (Würfel und Website). Rollen und Schreibpfade stehen in `knowledge/operators.md`, Entscheidungen der menschlichen Operatorin bzw. des Operators nur im Register von `knowledge/plan.md`.

## Grundsätze, die jede Arbeit binden

- Metadaten aller Kulturpool-Datensätze sind CC0. Ob ein Vorschaubild gezeigt wird, entscheiden die Bildrechte. Gezeigt werden PD/CC0, CC BY und BY-SA, CC BY-NC und NC-SA, CC BY-ND und NC-ND sowie NoC-NC. Nicht gezeigt werden InC, InC-EDU, NKC, sonstige und fehlende Rechte. Jeder Datensatz behält ID, dataProvider, Objektrechte und Abrufdatum (`plan.md` › Material).
- Ein LLM schlägt vor, bestätigen darf nur ein Mensch oder eine übernommene Regel. `ADOPTED_RULES` in `schema/producers.py` ist leer, also gibt es im Graphen keinen Status `confirmed`. Jeder LLM-Wert ist eine wörtliche Spanne des Datensatztextes und wird dagegen geprüft. Koordinaten stammen nur aus Normdaten (GND, GeoNames, Wikidata).
- Jeder LLM-Lauf protokolliert Modell, Prompt-Hash, Temperatur, Seed und Rohantwort und wird eingefroren, sodass ein Wiederholungslauf kein Netz braucht.
- Schlüssel und Basis-URL des Clusters kommen aus `DHINFRA_API_KEY` und `DHINFRA_BASE_URL`. Sie erscheinen nie im Repository, in einem Log oder im Chat. `.env` liegt gitignored im Repo-Root.
- Die Kulturpool-API wird nicht für Ernten benutzt. Quelle ist der nächtliche Export. Normdatendienste werden einzeln mit mindestens einer Sekunde Pause abgefragt und unter `data/spacetime/cache/` eingefroren. Nicht freigegeben sind PeriodO, Straßengeocoder, ZOBODAT und GeoNames-Konten.
- Datensätze ohne Ort bleiben ohne Ort. Der Sitz der Institution ist nie ein Ersatz.
- Es gibt keinen menschlichen Goldstandard. LLM-Richter schätzen Präzision und bestätigen nichts. Ihre Urteile heißen „LLM-Urteil“.

## Daten (`knowledge/data.md`, `api.md`, `case-catalogue.md`)

- Der Export umfasst 2.662.345 Datensätze. Das Teilkorpus S3 enthält die 770.175 Datensätze, die nach den Rechten der Aggregation OPEN sind. Nach Bildrechten klassiert fallen die 184.713 OÖ-Datensätze (CC0-Aggregation, Bild CC BY-NC) aus OPEN heraus, die Bildklasse OPEN über A3 zählt 585.465. Diese zwei Bedeutungen von OPEN trennt die laufende Korrektur in `data.md` (REVIEW-C36, D1).
- Die Stichproben S0, S1 und S2 dienen der Pipeline. S2 ist der zusammengeführte Graph mit 7.892 Datensätzen.
- Der Fallkatalog (`analysis/case_catalogue.py`) reduziert alle 4.184.095 Datums- und Ortswerte auf Mustersignaturen und gruppiert sie nach Signatur, Feld und Provider (68.650 Gruppen). Jede Gruppe erhält einen Vorschlag (Regel, Prompt P1–P5, Platzhalter, Verwerfen). Die vorhandenen Regeln lesen `created` zu 96,0 %, `date` zu 94,6 %, `issued` zu 89,8 %, `temporal` zu 77,7 % und `spatial` zu 77,2 %. Für 959.101 Ortswerte in `spatial` ist die Rolle offen (P3).
- Lizenzfiguren klassieren seit c36a97c nach Bildrechten in fünf Klassen (OPEN, CC BY, CC BY-NC, ND/NoC-NC, nicht gezeigt).

## Datenmodell (`knowledge/data-model.md`, nur über den Orchestrator änderbar)

Aussagen (Statements) tragen `origin`, `producer`, `status`, `verbatim`, `sourceField` und `kp:concerns` (object, depicted_object, person, provenance). Ihre IDs sind Inhalts-Hashes (`kp:stmt/<uuid>/<12 hex>`). Ein Datensatz wird über `kp:placedBy` positioniert. `kp:placementOrigin` nimmt den schwächsten Ursprung entlang Aussage, Link und Koordinate, und `kp:placementRuleKind` (text oder link) steht nur bei Regelursprung. Zeitspannen tragen `kp:timeRole` (creation, publication, depicted, collecting, lifetime). Die primäre Spanne wird nach Rolle gewählt, nie depicted oder lifetime. Orte tragen `kp:within`, wobei ein Kind nie gröber als sein Elternteil sein darf. Rechte stehen in `kp:objectRightsUri`, `kp:metadataRights` und `kp:attribution`, IIIF in `kp:iiifService`, `kp:iiifImageApi` und `kp:iiifManifest`. Nur Werte mit `concerns=object` (oder ein dargestellter Ort zu einem dargestellten Objekt) dürfen einen Datensatz positionieren oder datieren.

## Pipeline (`knowledge/pipeline.md`)

Sieben Stufen, alle mit Ausgabe unter `data/spacetime/<Stichprobe>/` und `data/graph/<Stichprobe>/`.

1. Ernte aus dem Export.
2. Normalisierung (`pipeline/normalise.py`), mit Entfernung von Platzhaltern und Erhalt von `iiifDelivered`.
3. Orte und Zeiten (`places.py`, `timespan.py`, `roles.py`), Ortsrollen nach `plan.md`.
4. Abgleich mit Normdaten (`reconcile.py`, siehe unten).
5. Extraktion aus Titel, Beschreibung und Schlagwort (`extract.py`), erst per Gazetteer (`rule:gazetteer-text`, unabhängig nachbewertet 45/50 = 90 %), dann per LLM.
6. Relationen (`network/build.py`).
7. Aufbau und Validierung des Graphen (`build.py`), streamend, mit atomarem Austausch aller Dateien. Stufe 7 verweigert Datensätze ohne Pflichtfelder.

Reihenfolge eines Laufs:

```
python scripts/sample.py
python -m pipeline.run --source S2 --stage normalise
python -m pipeline.iiif_probe                      # nur wenn sich gelieferte IIIF-Werte ändern
python -m pipeline.run --source S2 --stage normalise,places,time,reconcile,extract
python -m pipeline.run --source S2 --stage build --without-relations
python network/build.py --graph data/graph/S2 --source S2 --out data/network/S2
python network/check_relations.py --graph data/graph/S2 --network data/network/S2
python -m pipeline.run --source S2 --stage build,report
python network/build_vault.py --network data/network/S2
python site/build_site_data.py --graph data/graph/S2
```

Kanonisch ist `pipeline.md` › Running. Dort steht die Folge für S1.

Die Regelregister liegen allein in `schema/producers.py`: `TEXT_RULES`, `LABEL_RULES` (gnd-exact-unique-label, vienna-district-gnd, gnd-provider-region, gnd-unqualified-name), `LINK_DOUBT_RULES` (institution-link-doubt), `RELATION_RULES` (acht Regeln), `IIIF_RULES`, `TIME_RULES`, dazu `may_place`, `validate_within` und `validate_record`.

## Abgleich (`knowledge/reconciliation.md`)

Die Kaskade hat die menschliche Operatorin bzw. der Operator entschieden, RECON-01 setzt sie vollständig um. Jedes eindeutige Label wird einmal entschieden, und die Entscheidung gilt für alle Datensätze mit diesem Label.

1. Normdaten-Link der Institution, übernommen als `institution`/`stated-by-source`. Nennt der Normdatensatz einen anderen Ort, bleibt der Link und wird als zweifelhaft markiert. Institutionskoordinaten, die einen zweifelhaften Punkt wiederholen (Abstand unter 1 km), fallen weg.
2. Eindeutiger exakter GND-Treffer.
3. Regionsregel unter GND-Homonymen in vier Schritten: das im Text genannte Land, das Land des Providers, Österreich (nicht für Publikationsorte), der einzige Kandidat im Kartenausschnitt (lat 34–72, lon −25–45). Eine Grenze, die nur historisch galt (Groß-Wien 1938–1954), wird abgelehnt. Danach greift `rule:gnd-unqualified-name`.
4. Wikidata für fehlende Koordinaten und als Abgleich. Die Labelsuche bei Wikidata läuft bisher nur im Test.
5. Rest mit Begründung.

Regelwerte haben Ursprung `rule` und Status `proposal`. Bekannte Fehler sind Marburg (gewählt Lahn, plausibel Maribor) und Zimpel (gewählt Sachsen, plausibel bei Breslau). Beide gehören in die P4-Gruppe. Der Abgleichstest über die häufigsten Ortslabels von S3 ergab nach den Regionsregeln einen Kandidaten für 88,4 % der Werte. GND und Wikidata stimmen bei 390 von 472 Labels überein.

## Stand des Graphen S2 (nach 8a5f526)

- 3.055 von 7.892 Datensätzen platziert, davon 1.490 über Normdaten, 1.254 über Regel-Link und 311 über Regeltext.
- 6 zweifelhafte Institutionslinks (u. a. Aldeburgh → Buenos Aires, Palestina → Palestine IL).
- 1.140 Orte, davon 578 mit Koordinaten. Acht gleichnamige Orte sind tatsächlich verschiedene Orte. Alle sechs Grazer Bezirke hängen an Graz.
- IIIF: 1.200 Datensätze mit Image API 2, 365 mit Image API 3, 900 nur mit Manifest, 300 verworfen (WIFAR).
- Relationen: sameSubject 6.976, sameCreator 2.723, samePlace 1.935, partOf 1.201, correspondence 204. `check_relations` meldet null Fehler.
- Kein Wert hat den Status `confirmed`.

Agentische Prüfungen (ein Agent, keine Person) ergaben für die Regionsregel 21/21 und 25/29, für `gnd-unqualified-name` 36/40, für Relationen 20/20, für Zeitspannen 39/40 und für Labels 157/157.

## Relationen und Wissensschicht (`knowledge/relations.md`)

`network/build.py` liest die Regeln aus dem gemeinsamen Register. `stated-reference` hat den Ursprung `institution` und den Status `stated-by-source`. `same-period` wurde entfernt. `vault/` enthält aus dem Graphen generierte Notizen zu Orten, Personen, Themen und Sammlungen, die nie von Hand bearbeitet werden. Der Generator ist `build_vault`.

## LLM und Benchmark (`knowledge/benchmark.md`)

- Modelle auf dem DHinfra.at-Cluster: `deepseek-v4.1-flash` (Standard) und `glm-5.3-flash` (Übereinstimmung). Thinking ist aus (`chat_template_kwargs {"thinking": false}`), weil das LLM sonst das Tokenbudget ohne Antwort verbraucht. `qwen3-reranker-4b` bleibt ein Kandidat für P4. Einen Registereintrag dafür gibt es erst mit dem P4-Lauf.
- Prompts: P1 Orte im Text, P2 Zeiten im Text, P1+2 kombiniert, P3 Rolle eines Ortsfeldes, P4 Wahl unter Normdatenkandidaten, P5 komplexe Datumsangaben. Die Fallgruppen kommen aus dem Fallkatalog.
- Richterregel (`plan.md` › LLM judges, 47eec92): Ein Regelwert erhält beide LLMs als Richter, ein LLM-Wert nur das LLM, das ihn nicht erzeugt hat. Einen Wert, den beide LLMs erzeugt haben, kann kein unabhängiger Richter beurteilen, er bleibt ohne Urteil. Die Richterübereinstimmung wird nur auf Regelwerten berechnet.
- Dateien: `tests/fixtures/benchmark/sample.jsonl` (Kandidatenpool von 690 S1-Datensätzen), `data/benchmark/runs/<runId>.json`, `runs/index.json` mit Vergleichen, `judgements/<runId>.json`, eingefrorene Antworten unter `data/benchmark/cache/`. Die Formate sind mit frontend (LAB-01, Ansicht „LLM-Labor“) abgestimmt.

## Laufende Arbeit

- LLM-01 auf S1: Der Lauf brach nach 690 deepseek- und 115 glm-Antworten ab. Ein Subagent schließt ihn im Budget von rund 600 Requests ab, behebt die Blocker B1 (doppelte Richter bei identischen Werten), B2 (Stichprobengröße einmal in `benchmark.md` festlegen) und B4 (Klassen aus `case_catalogue.py` statt eigener Regeln), baut die LLM-Werte samt Abgleich der LLM-Ortslabels in Stufe 5 ein und baut S1 bis Stufe 7 neu. Danach folgen eine unabhängige Prüfung und der Commit, der Neubau der Website-Exportdaten und eine Nachricht an frontend.
- Die Korrekturen aus REVIEW-C36 an `data.md`, `case-catalogue.md` und `reconciliation.md` sind als d9e38ca committet. Offen sind R6 (Kommentar in `reconcile.py`) und B5–B7 (`benchmark.md`).
- Die lesende Kuratierungsprüfung liegt vor (`backend-curate-review.md`). Aus ihr folgt ein Refactoring-Commit mit byte-gleichen S1/S2-Graphen außer benannten Änderungen. Die wichtigsten Befunde sind:
  - zusammengesetzte Rechte-Strings ohne die Regel „der restriktivste Teil entscheidet“ in `normalise.py`;
  - die Rangfolge der Ursprünge viermal definiert, Haversine dreimal, Kartenausschnitt, URI-Präfixe und User-Agent mehrfach;
  - veraltete Kommentare;
  - die fehlende Zitation des Cluster-Papers in Vault-Startseite und `summary.json`;
  - ARCHE in den Dokumenten, das der Code nicht übernimmt;
  - vier fehlende Begründungscodes;
  - Personennamen in `relations.md`.
- Aus UI-REVIEW-01 kommen in die Kuratierungsrunde als benannte Änderungen:
  - verschobene Span-Offsets von `rule:gazetteer-text` (93efb5ee „n Dresd“), dazu eine Wortlautprüfung für Regelwerte in Stufe 7;
  - verkettete Rechte-URIs (41 Datensätze in S2), dazu eine Ablehnung in Stufe 7.
- In die nächste Pipeline-Runde kommen die fehlende Landesebene für Wien und die Bevorzugung einer auflösbaren `depictedPlace`-Angabe der Institution vor einem Textort.
- `kp:placementLink` ist für alle 3.055 platzierten S2-Datensätze gesetzt. Ursprung, Status und Producer stehen im passenden `schema:sameAs`-Eintrag der Ortsentität.
- Danach folgt die Übergabe im Abschnitt BACKEND-01 von `mission-control/lanes.md`.

## Offen, nicht begonnen

- RECON-01: Kaskade vollständig, Bericht unter `data/spacetime/recon/`, Wikidata-Labelsuche per SPARQL mit P31-Filter, Restgründe in der Zielliste.
- STORE-01 und PROV-01 (innerhalb von REFACTOR-01): Provenienzspeicher.
- BENCH-01 über S1 hinaus, P3, P4 (82 GND/Wikidata-Abweichungen, München, Weimar, Marburg/Maribor, kommagetrennte Labels) und P5. Für alles außerhalb von S1 wird vorher gefragt.
- Nächste Pipeline-Runde:
  - Regel für Graz-Museum-Datensätze mit „2017“ als Erstellungsdatum, deren Beschreibung „Jänner 1904“ nennt;
  - neue Datumsregeln (punktiertes ISO, Sentinels xx/##, römische Zahlen, Periodenketten, „20. Jahrhundert 4. Viertel“, eingeklammerte Äquivalente);
  - Verwerfen von „Geschichte“ bei der ÖNB;
  - `rule:holding-institution` und `rule:identifier-not-place`;
  - Ortsrollen nach Sammlungsart (Fundort im NHM, Ereignisort bei Konzerthaus und eSel, dargestellter Ort bei Ansichten und Fotografien);
  - neue Prüfung der ÖGM-Manifeste.

## Commits dieser Arbeitsphase

aedd622 und fa2205f (Korrekturrunden 1 und 2), 0718471 und 7298e87 (Dokumente und wiederhergestellter Lane-Abschnitt), 8a5f526 (Pipeline), c36a97c (Analyse, Fallkatalog, Destillation der Wissensdokumente). Gepusht wird nur von der menschlichen Operatorin bzw. dem Operator.
