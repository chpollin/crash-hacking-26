---
type: vault-organisation
tags: [hub, kulturpool]
status: generated
generated-by: network/build_vault.py
---

# HOME

This project vault covers the collections in the network build below, the entities named by its Graz Museum records, and correspondents with at least 50 letters recorded across sender and addressee roles. Each statement row gives the catalogue record, source field and wording. [[CLAUDE]] explains the evidence and [[Decision Log]] records the design decisions.

Built on 2026-11-30 from the merged graph `data/graph/S2`, 7892 records. Each collection count gives the number of distinct catalogue records in this build.

## Collections

Records come from Kulturpool (https://kulturpool.at), metadata under CC0, held by these institutions:

- [[collections/Albertina|Albertina]], 300 records
- [[collections/Austrian Centre for Digital Humanities|Austrian Centre for Digital Humanities]], 5 records
- [[collections/Fahrradmuseum Ybbs|Fahrradmuseum Ybbs]], 74 records
- [[collections/Franziskanerkloster Graz|Franziskanerkloster Graz]], 56 records
- [[collections/Graz Museum|Graz Museum]], 300 records
- [[collections/Internationale Gustav Mahler Gesellschaft|Internationale Gustav Mahler Gesellschaft]], 300 records
- [[collections/Jüdisches Museum der Stadt Wien GmbH|Jüdisches Museum der Stadt Wien GmbH]], 300 records
- [[collections/Keltenmuseum Hallein|Keltenmuseum Hallein]], 300 records
- [[collections/Kunstsammlungen der Akademie der bildenden Künste Wien|Kunstsammlungen der Akademie der bildenden Künste Wien]], 300 records
- [[collections/Künstlerhaus-Archiv, Wien|Künstlerhaus-Archiv, Wien]], 300 records
- [[collections/MAK - Museum für angewandte Kunst, Wien|MAK - Museum für angewandte Kunst, Wien]], 300 records
- [[collections/Musealverein WaidhofenYbbs|Musealverein Waidhofen/Ybbs]], 300 records
- [[collections/Museum Horn|Museum Horn]], 7 records
- [[collections/Museum Kaumberg|Museum Kaumberg]], 300 records
- [[collections/Museum Lilienfeld|Museum Lilienfeld]], 3 records
- [[collections/Museum der Moderne Salzburg|Museum der Moderne Salzburg]], 300 records
- [[collections/Museum für Dorfkultur Großengersdorf|Museum für Dorfkultur Großengersdorf]], 101 records
- [[collections/Otto Berger Heimatmuseum|Otto Berger Heimatmuseum]], 78 records
- [[collections/OÖ Landes-Kultur GmbH|OÖ Landes-Kultur GmbH]], 300 records
- [[collections/READ-COOP SCE|READ-COOP SCE]], 300 records
- [[collections/Richard Simoncic-Museum|Richard Simoncic-Museum]], 300 records
- [[collections/Salzburg Museum|Salzburg Museum]], 300 records
- [[collections/Schaubetrieb Ofenkachelmanufaktur Erndt|Schaubetrieb Ofenkachelmanufaktur Erndt]], 300 records
- [[collections/Sigmund Freud Museum, Dokumentarchiv|Sigmund Freud Museum, Dokumentarchiv]], 300 records
- [[collections/Stadtmuseum Hollabrunn Alte Hofmühle|Stadtmuseum Hollabrunn Alte Hofmühle]], 59 records
- [[collections/Universität Wien|Universität Wien]], 300 records
- [[collections/Universität für angewandte Kunst Wien|Universität für angewandte Kunst Wien]], 4 records
- [[collections/Volkskundemuseum Wien|Volkskundemuseum Wien]], 300 records
- [[collections/WIFAR - Wiener Filmarchiv der Arbeiterbewegung|WIFAR - Wiener Filmarchiv der Arbeiterbewegung]], 300 records
- [[collections/Wien Museum|Wien Museum]], 300 records
- [[collections/Wienbibliothek im Rathaus|Wienbibliothek im Rathaus]], 300 records
- [[collections/museumOrth|museumOrth]], 300 records
- [[collections/Österreichische Galerie Belvedere|Österreichische Galerie Belvedere]], 300 records
- [[collections/Österreichische Gesellschaft für Mittelalter- und Neuzeitarchäologie|Österreichische Gesellschaft für Mittelalter- und Neuzeitarchäologie]], 5 records
- [[collections/Österreichische Nationalbibliothek|Österreichische Nationalbibliothek]], 300 records

## Figures

These overview figures use A3 (records under every rights statement).

![[figures/01-place-and-date.svg]]

How many records of each collection carry a place, a date, both or neither? 25 largest of 177 collections, sorted by the share with both. Placeholders such as o.O. and dates in coverage count as no place; a date is dateMin or a year in a date field.

![[figures/02-completeness.svg]]

How full are the records of each collection? Share of records with each field. Derived span: Kulturpool's dateMin, present for harvested OPEN records only.

![[figures/04-decades.svg]]

In which decade does each record's time span begin? Start of Kulturpool's dateMin, else the earliest year in the date fields. Undated: no year in any date field.

![[figures/05-provider-decade.svg]]

Which periods does each collection cover? Records per start decade, log scale.

![[figures/08-place-sources.svg]]

Where could each record's place come from? Institution counts supplied place values awaiting reconciliation. Authority counts supplied places with an authority URI. Rule counts names from the holding found in a title or subject. A provider-weighted review of 100 such matches estimated that 69% named a place of the record. Open for LLM counts records left for model extraction. No place identifies OÖ specimens without a usable place in this analysis.

## Maps of content

- [[Places MOC]], 100 notes
- [[Persons MOC]], 4 notes
- [[Themes MOC]], 92 notes
- [[Periods MOC]], 4 notes
- [[Collections MOC]], 35 notes

## Operations

- [[CLAUDE]], rules, note form and corrections
- [[Decision Log]]

## Acknowledgement

The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at).
