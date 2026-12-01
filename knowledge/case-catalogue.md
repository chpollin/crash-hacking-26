---
title: Case catalogue
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-11-30
generated-with: Claude Code (Opus 5.5), backend operator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Data template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/data.md
knowledge-sources:
  institutions:
    Kulturpool: https://www.kulturpool.at
related: [data, reconciliation, pipeline, data-model, benchmark, plan]
---

# Case catalogue

Every date and place value of the Kulturpool holding, grouped by the shape of its wording, with a proposal per group whether a deterministic rule or an LLM prompt handles it. The benchmark case groups of [benchmark.md](benchmark.md#judged-sample-and-metrics) aggregate these groups per prompt ([plan.md](plan.md#llm-and-benchmark), LLM benchmark). The counts are a snapshot of the run of 2026-11-30 over all 2,662,345 records of `data/samples_all/S3`. The source of truth is `data/analysis/case_catalogue_A3.jsonl` (one group per line with counts, records, examples and proposal) and `case_catalogue_A3.summary.json`, both produced by `analysis/case_catalogue.py`. The figure table [figures/case-catalogue.csv](figures/case-catalogue.csv) lists per field the largest groups up to 95 % of its values (at most 120), the three largest groups of every class and one remainder row per field and class.

## Subject

The values are those the institutions wrote into the date fields (`created`, `date`, `issued`, `temporal`, `coverage`) and place fields (`spatial`, `currentLocation`, place-like `coverage`, Graz Museum subject concepts) of their records. Metadata are CC0, and every group keeps the provider it comes from. The catalogue interprets nothing. It measures how far the existing rules of `pipeline/timespan.py` and `pipeline/places.py` read the values and names the rest.

## Sources

The script reads the export form through the reader and value access of `analysis/eda.py` and the field rules of `pipeline/normalise.py`, and imports the pipeline's parsers read-only. No API, LLM or network is used.

- Dates are the literal strings of the five date fields. 82,947 entity values are skipped, 46,142 in `temporal`, 36,801 in `date` and 4 in `created`. The 5,564 `TimeSpan` entities in `coverage` are not part of this sum. The place pass skips them and counts them separately. An empty literal counts as a placeholder ([data.md](data.md#known-artefacts-and-placeholders)) whether it is written `""` or `{"@value": ""}`. 10,196 of them are bare `""` items, 6,294 of these in `issued`.
- A `coverage` literal is a date exactly when `timespan.parse_value` returns a span, inverted spans included, as `pipeline/places.py` decides. All other `coverage` values are read as places.
- The Akademie writes each place twice, with a German and an English role prefix. The English duplicate is dropped when the German one is present (3,158 values), as `pipeline/places.py` does.
- Subject concepts enter for the Graz Museum only. The 2,741 values are mostly topics and persons ("Architektur", "Geschäft", "Girardi, Alexander"), and only a minority names streets, districts or buildings ("Herrengasse (Graz)", "Graz-Innere Stadt"). The 1,058,560 GND-linked subject concepts of the other providers are no LLM case, because stage 4 keeps such a concept only when its GND record types it as a place.

## Model

### Signature

A value's signature writes digits as 9, Roman numerals as R and other letter runs as A, keeps every other character, and collapses whitespace. Several plain words in a row become "A+". Signal words stay verbatim: approximation, open sides and ranges ("um", "ca.", "nach", "vor", "zwischen"), centuries and their parts ("Jh.", "Jahrhundert", "Hälfte", "Viertel"), eras ("v. Chr.", "n. Chr.", and in their case only "BC", "BCE", "AD", because "ad" is Latin in the localities), the role terms of the date strings ("Entwurf", "Aufnahme", "Skizzenbuch", "Vorlage"), placeholders ("o. J.", "o.O.", "s.l.") and place qualifiers and role prefixes ("bei", "Umgebung", "Herstellungsort"). The full list stands in the script. Examples:

| Value | Signature |
|---|---|
| Entwurf: 1817 - 1818 | `Entwurf: 9999 - 9999` |
| 100 v. Chr. - 200 n. Chr. | `999 v. Chr. - 999 n. Chr.` |
| [1770-1801] | `[9999-9999]` |
| MDCCLXXXXIV | `R` |
| 1. Bezirk: Innere Stadt, Wien | `9. Bezirk: A+, A` |
| Gemeinde Loka, Untersteiermark (Spodnja Štajerska), Slowenien | `Gemeinde A, A (A+), A` |

A case group is signature × field × provider (slug of `dataProvider`). Place groups are split further by authority URI present and by class, so that the word collapse never mixes classes.

### Classes

Each value gets one class, and a group takes the rule when every non-placeholder value is ruled, `rule-partial` when some are, else its most frequent class.

| Class | Dates | Places |
|---|---|---|
| `rule:<id>` | a form rule of `timespan.parse_value` | `rule:institution-authority` (a GND, GeoNames, Wikidata or ARCHE URI of the institution, as `eda.PLACE_AUTHORITIES` counts them), `rule:label-prefix-role`, `rule:vienna-district-gnd`, `rule:gnd-exact-unique-label` (a plain label), `rule:kp-subject-place` (Graz Museum subject with GND link), and `rule:holding-institution` for every `currentLocation` value (it names where the object is kept and never places it). `rule:institution-authority` is the catalogue's name for the institution's own link and, like `rule:holding-institution` and `rule:identifier-not-place`, not a registered producer. Stage 4 adopts the GND, GeoNames and Wikidata URIs of such a value with origin `institution` ([reconciliation.md](reconciliation.md#cascade), tier 1), but not an ARCHE id, so an ARCHE entity without one of these in its `sameAs` is counted here although stage 4 adopts no link from it. `rule:holding-institution` is a rule this catalogue proposes and is not registered in `schema/producers.py` |
| `identifier` | | `rule:identifier-not-place`, a shelfmark or inventory number kept as a source value and never reconciled (see below). The rule is proposed by this catalogue and not registered in `schema/producers.py` |
| P1 | | a qualifier ("bei", "Umgebung", "nahe", "Gegend", "Raum", "oder", "zwischen", "vermutlich", "u.a.", "near", "env.", "prope"), a distance, altitude or compass point ("5 km N of"), habitat text after ";", a hierarchy level of more than three words, or more than five words |
| P2 | letters only, unparsed: period, style and epoch names | |
| P3 | | role prefix that `places.py` has no role for (none occurs); the role dimension below |
| P4 | | any other hierarchy (comma, " - ", "/", ">", " \| "), whose parents must choose among authority candidates |
| P5 | unparsed with a digit or Roman numeral, or a span inverted or ending after 2026 | |
| placeholder | `timespan.PLACEHOLDER`, empty literals | `places.PLACE_PLACEHOLDER`, "NULL" levels only |
| discard | Nationalbibliothek adverbs written as a value of their own ("anfangs", "früher", "teils", "später", "zuletzt" beside "1763-1933") | dates in `spatial` or `currentLocation`, Stift Heiligenkreuz `coverage` (persons and organisations) |

A ruled plain label can still end in competing GND candidates, which only stage 4 can tell, so the P4 share is a lower bound. The role of a place is a second dimension. A value whose role falls back to plain `kp:place` (`pipeline/roles.py`) is a P3 case.

### Identifier test

A place value with a digit is an identifier when every letter run of three or more letters is an upper-case code of at most five letters ("ÖMV", "TVKM") or a short prefix directly before "/" or "-" and a digit ("neg/14823"), or when it opens with a code pair and ends in a number with slash ("B-VID Skio-Urania 405/35"). The shelfmark-only values of `places.clean_label` ("; H.I.N.-140404") are identifiers too. Place names with digits keep a mixed-case word ("2332 Hennersdorf", "Wien 1., Heldenplatz"), and two exclusions cover capitalised addresses ("BURGGASSE 34 / 1070 WIEN") and coordinates ("M21 @ 48.482500N 15.664722E"). A first version without them took esel.at addresses as identifiers.

| Field, provider | Values | Examples |
|---|---|---|
| `currentLocation`, Wienbibliothek | 163,238 | "; H.I.N.-140404", "; MHc 7717", "; A-53662" |
| `currentLocation`, Volkskundemuseum Wien | 22,394 | "; AÖMV/10043/001", "; neg/98/001", "43ACC_UBS ; 50000/005 N:71" |
| `currentLocation`, Österreichisches Volkshochschularchiv | 6,883 | "; B-VID Skio-Urania 166/9" |
| `currentLocation`, Diözesanarchiv Innsbruck | 6,800 | "; 1.3.1.33.3", "; 6.7551.A9" |
| `spatial`, esel.at | 399 | "AK46", "SSTR6", "SRA/Q21" |
| `currentLocation`, Universitäts- und Landesbibliothek Tirol | 295 | |
| `spatial`, Brenner-Forum, Naturhistorisches Museum, Wienbibliothek, `currentLocation` Belvedere | 50 | "TVKM 28165-13", "[...] 300 m.", "© 1906" |

Precision was estimated in an agentic review (an agent, not a person) of two samples of 30 drawn with a fixed seed. Thirty distinct hit values drawn at random were all identifiers, the esel.at room codes ("AK46") counted as identifiers. Thirty groups drawn with weight by value count were all Wienbibliothek, Volkskundemuseum, Diözesanarchiv and Volkshochschularchiv shelfmarks. Among the 25 `spatial` groups, the Naturhistorisches Museum fragments ("[...] 300 m.", "8000'.") and Wienbibliothek "© 1906" and "[1] Bl." are no identifiers, about 17 of 446 values, but none of them is a place either.

## Shares per field

Shares of values by group proposal, computed once from the counts, groups in parentheses.

| Field | Values | rule | rule-partial | identifier | P1 | P2 | P4 | P5 | placeholder | discard |
|---|---|---|---|---|---|---|---|---|---|---|
| date `coverage` | 268,062 | 0.2 % (11) | 99.8 % (3) | | | | | | | |
| date `created` | 1,266,219 | 41.2 % (2,191) | 54.8 % (45) | | | 0.2 % (197) | | 0.9 % (1,294) | 2.1 % (56) | 0.8 % (4) |
| date `date` | 561,707 | 80.8 % (417) | 13.8 % (13) | | | 0.4 % (13) | | 4.5 % (281) | 0.5 % (8) | 0.0 % (2) |
| date `issued` | 116,066 | 6.9 % (98) | 87.1 % (6) | | | 0.0 % (4) | | 0.3 % (170) | 5.6 % (3) | |
| date `temporal` | 272,704 | 69.9 % (434) | 8.1 % (31) | | | 17.7 % (46) | | 3.2 % (279) | 1.1 % (9) | 0.0 % (1) |
| place `coverage` | 8,873 | 48.5 % (16) | | | 0.1 % (1) | | 0.9 % (3) | | | 50.5 % (83) |
| place `currentLocation` | 547,048 | 63.5 % (1,117) | | 36.5 % (136) | | | | | 0.0 % (1) | |
| place `spatial` | 1,140,675 | 77.2 % (2,159) | | 0.0 % (25) | 9.2 % (51,173) | | 9.9 % (8,237) | | 3.7 % (28) | 0.0 % (34) |
| place `subject` (Graz Museum) | 2,741 | 98.5 % (17) | | | 0.3 % (2) | | 1.3 % (2) | | | |
| all | 4,184,095 | 57.6 % (6,460) | 27.8 % (98) | 4.8 % (161) | 2.5 % (51,176) | 1.3 % (260) | 2.7 % (8,242) | 1.1 % (2,024) | 1.9 % (105) | 0.3 % (124) |

The large `rule-partial` shares come from big groups with a few unparsed values: 2 of 481,548 Nationalbibliothek `created` years, 92 inverted MAK and Technisches Museum `coverage` spans among 267,526 ("1801-1787", "1890-1818"), 4,838 ICARUS `issued` days with unknown parts among 90,493 ("1300-99-99", 41 times). Counted per value, the existing rules read 96.0 % of `created`, 94.6 % of `date`, 89.8 % of `issued` (5.6 % are empty literals), 77.7 % of `temporal` and all but 92 `coverage` values.

Of the place values, 880,922 `spatial` values (77.2 %) are ruled, 460,046 by the unique-label lookup, 371,947 by an institution's authority URI, 45,771 as Vienna districts and 3,158 by the Akademie prefix. P4 holds 113,046 and P1 104,446. 547,026 of the 547,048 `currentLocation` values name the holder or its shelfmark, 347,413 as holding institution ("Wiener Konzerthaus Archiv" 40,952, "Gesellschaft der Musikfreunde Wien Archiv" 31,115, "Salzburg Museum" 6,724) and 199,613 as identifiers, and the other 22 are placeholders. Place `coverage` splits into 4,306 Freud Museum places with GeoNames URI, 90 Freud entities with local ids (P4 and P1) and 4,477 Stift Heiligenkreuz persons and organisations (a personal name, "Maria (Mutter Jesu)", "Kaiserlich-Königliche Hof- und Staatsdruckerei (Wien)"), which are discarded as places.

The role is open (P3) for 959,101 `spatial` values, the 4,396 Freud places and all Graz Museum subjects. A rule sets it for 136,155 `spatial` values (publication place) and 3,158 Akademie values (label prefix). No place label carries a role prefix that `pipeline/places.py` lacks.

## Groups for a new rule or P5

| Field, provider | Values | Frequent values | Proposal |
|---|---|---|---|
| `date`, Vorarlberger Landesbibliothek | 14,262 | "2021.06.01" (552), "2019.10.14" (533) | new rule, ISO date with dots |
| `date`, Vorarlberger Landesbibliothek | 4,784 and 367 | "1985.04.xx" (272), "1959.xx.xx" (292) | new rule, unknown month or day |
| `issued`, ICARUS | 4,838 inside the ISO-day group | "1300-99-99" (41), "1246-06-99" | the same rule |
| `date`, Naturhistorisches Museum | 2,208 and 538 | "18##-11" (274), "18##-09 - 18##-10" (68) | the same rule for unknown digits |
| `temporal`, Naturhistorisches Museum | 2,546, 681 and 459 | "Ältere Eisenzeit \| Hallstatt Ha C-D \| 800-450 v.Chr." | new rule, year range as last level of a period hierarchy |
| `created`, Färbermuseum Gutau | 1,218 | "19. Jahrhundert 4. Viertel" (493) | extend `rule:date-century-part` to the part after the century |
| `created`, Nationalbibliothek | 506 | "1258 [=1842/1843]" (31) | new rule, take the bracketed equivalent |
| `created`, Nationalbibliothek | 9,617 | "anfangs" (5,306), "früher" (3,147) | discarded here. `timespan.field_span` lets one unparsed value fail the whole field, so these adverbs block the span of the date beside them until a rule drops them |
| `temporal`, Volkskundemuseum Wien | 823 | "Grönlandreise Rudolf Trebitsch und Gustav Stiasny 1906" | P5 |
| `temporal`, Belvedere | 743 and 557 | "Kunst um 1900" (742), "Moderne vor 1945" (554) | P5 |
| `date`, Vorarlberger Landesbibliothek | 464 | "Aufgenommen in Sri Lanka zwischen 1950 und 1997" (215) | P5, with a place for P1 |

## Case groups per prompt

A number in parentheses after an example is the value count of the signature group the example belongs to, which also holds other values of the same shape. Where values and records differ, both are named.

- P1, places in text. The Naturhistorisches Museum `spatial` localities hold 91,547 values in 49,249 groups ("Brazil, Prope Panurè ad Rio Uaupès.", "Parschlug (Horizon II: Unger's Locality) \| Styria \| Austria" 812). Further groups are Wienbibliothek "Wilmersdorf bei Berlin", "Rodaun bei Wien" (1,289), READ-COOP "Gemeinde St Johann im Wald, Tirol, Österreich" (1,167), Landessammlungen Niederösterreich "Grab 69; Leobersdorf" (507), and the esel.at venue "Semper Depot - Atelierhaus der Akademie der bildenden Künste" (487). The esel.at venue "MQ Raum D" (750 values) is misclassified into P1, because the qualifier test reads "Raum" as a vague area, whereas here it most likely names a room of the MuseumsQuartier in Vienna.
- P2, times in text. Belvedere style names "Realismus", "Spätbarock" (3,244), Gesellschaft für Mittelalter- und Neuzeitarchäologie "Late Middle Ages" (2,578 values in 1,596 records), Ubi erat lupa "antik" (2,267), Salzburg Museum "Hallstattzeit" (2,027 in `date` and in `temporal`), Kuratorium Pfahlbauten "Neolithikum" (483), and the Naturhistorisches Museum geological chains "Tithonian \| Late Jurassic \| Jurassic \| Mesozoic \| Phanerozoic" (6,870). The largest P2 group, Nationalbibliothek `temporal` "Geschichte" (23,186 of 25,634 values), holds subject headings and is a discard candidate.
- P3, role of a place field. The `spatial` values without documented role, led by Naturhistorisches Museum (213,230), Nationalbibliothek (190,332), esel.at (140,215), Wien Museum (43,839), Vorarlberger Landesbibliothek (42,147), Wiener Konzerthausgesellschaft (40,952) and Volkskundemuseum Wien (32,155), and the Freud Museum `coverage` places.
- P4, choice among authority candidates. The groups here are hierarchies that the wording marks as P4. The labels stage 4 leaves open with candidates join them in the P4 case list of [reconciliation.md](reconciliation.md#open-cases-by-reason). READ-COOP "Gemeinde Reith, Tirol, Österreich" (14,003) and "Gemeinde Loka, Untersteiermark (Spodnja Štajerska), Slowenien" (2,435), Naturhistorisches Museum "Ernstbrunn region \| Lower Austria \| AUSTRIA" (5,181), "Brazil, Brasilia." (4,956), "Wien, Österreich" (3,296) and "AUT / BL Oberösterreich / PB Gmunden / MG Hallstatt / KG Hallstatt / Salzberg / Gräberfeld" (2,968), Volkshochschularchiv "Rax, Niederösterreich" (2,985), Archiv österreichischer Landschaftsarchitektur "1220 Wien, Österreich" (2,660), Künstlerhaus "Wien, Künstlerhaus" (2,206), Wienbibliothek "Frankfurt, Main", "Princeton, NJ" (1,447). The Vorarlberger Landesbibliothek writes hierarchies without separator ("Tirol Oberinntal Fiss"), which the unique-label lookup will rule and then likely miss.
- P5, complex date strings. The P5 groups of the table above that no new rule covers.

## Limits

- P4 is a lower bound and `rule:gnd-exact-unique-label` an upper bound, because the catalogue sees no authority candidates.
- The signature and the class tests are heuristics fitted to this holding. A new provider can bring forms that fall into the wrong class until a test names them.
- Creator life dates, titles and descriptions are not inventoried. Places and times named in text outside the date and place fields belong to the gazetteer match `rule:gazetteer-text` of [pipeline.md](pipeline.md#enrichment-in-detail) and to P1 and P2 over title and description ([benchmark.md](benchmark.md#prompts)).
- The precision of the identifier test rests on the agentic review of two samples of 30. The other class tests were tried on the examples in this document only.
