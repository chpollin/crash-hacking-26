---
type: vault-organisation
tags: [hub, kulturpool]
status: generated
generated-by: network/build_vault.py
---

# HOME

Knowledge layer of crash-hacking-26: one note per place, person, theme, period and collection, built from the metadata that Kulturpool aggregates from Austrian holding institutions. Every statement names the record, the source field and the verbatim string it rests on. Rules for agents and the note form stand in [[CLAUDE]], the reasons for this form in [[Decision Log]].

Built on 2026-11-30 from the harvest input (36 files), not from a merged graph, 770175 records. The record counts of the collections below belong to this build and are not the full holdings of the institutions. The figures are the data operator's and name the record set they were drawn from in their captions.

## Collections

Records come from Kulturpool (https://kulturpool.at), metadata under CC0, held by these institutions:

- [[collections/Albertina|Albertina]], 137747 records
- [[collections/Austrian Centre for Digital Humanities|Austrian Centre for Digital Humanities]], 5 records
- [[collections/Fahrradmuseum Ybbs|Fahrradmuseum Ybbs]], 74 records
- [[collections/Franziskanerkloster Graz|Franziskanerkloster Graz]], 56 records
- [[collections/Graz Museum|Graz Museum]], 315 records
- [[collections/Internationale Gustav Mahler Gesellschaft|Internationale Gustav Mahler Gesellschaft]], 1752 records
- [[collections/Jüdisches Museum der Stadt Wien GmbH|Jüdisches Museum der Stadt Wien GmbH]], 2882 records
- [[collections/Keltenmuseum Hallein|Keltenmuseum Hallein]], 2158 records
- [[collections/Kunstsammlungen der Akademie der bildenden Künste Wien|Kunstsammlungen der Akademie der bildenden Künste Wien]], 7617 records
- [[collections/Künstlerhaus-Archiv, Wien|Künstlerhaus-Archiv, Wien]], 2064 records
- [[collections/MAK - Museum für angewandte Kunst, Wien|MAK - Museum für angewandte Kunst, Wien]], 82077 records
- [[collections/Musealverein WaidhofenYbbs|Musealverein Waidhofen/Ybbs]], 467 records
- [[collections/Museum Horn|Museum Horn]], 7 records
- [[collections/Museum Kaumberg|Museum Kaumberg]], 469 records
- [[collections/Museum Lilienfeld|Museum Lilienfeld]], 3 records
- [[collections/Museum der Moderne Salzburg|Museum der Moderne Salzburg]], 3397 records
- [[collections/Museum für Dorfkultur Großengersdorf|Museum für Dorfkultur Großengersdorf]], 101 records
- [[collections/Otto Berger Heimatmuseum|Otto Berger Heimatmuseum]], 78 records
- [[collections/OÖ Landes-Kultur GmbH|OÖ Landes-Kultur GmbH]], 184713 records
- [[collections/READ-COOP SCE|READ-COOP SCE]], 6157 records
- [[collections/Richard Simoncic-Museum|Richard Simoncic-Museum]], 3260 records
- [[collections/Salzburg Museum|Salzburg Museum]], 6724 records
- [[collections/Schaubetrieb Ofenkachelmanufaktur Erndt|Schaubetrieb Ofenkachelmanufaktur Erndt]], 310 records
- [[collections/Sigmund Freud Museum, Dokumentarchiv|Sigmund Freud Museum, Dokumentarchiv]], 5697 records
- [[collections/Stadtmuseum Hollabrunn Alte Hofmühle|Stadtmuseum Hollabrunn Alte Hofmühle]], 59 records
- [[collections/Universität Wien|Universität Wien]], 1355 records
- [[collections/Universität für angewandte Kunst Wien|Universität für angewandte Kunst Wien]], 4 records
- [[collections/Volkskundemuseum Wien|Volkskundemuseum Wien]], 19126 records
- [[collections/WIFAR - Wiener Filmarchiv der Arbeiterbewegung|WIFAR - Wiener Filmarchiv der Arbeiterbewegung]], 3770 records
- [[collections/Wien Museum|Wien Museum]], 105923 records
- [[collections/Wienbibliothek im Rathaus|Wienbibliothek im Rathaus]], 166012 records
- [[collections/museumOrth|museumOrth]], 2861 records
- [[collections/Österreichische Galerie Belvedere|Österreichische Galerie Belvedere]], 545 records
- [[collections/Österreichische Gesellschaft für Mittelalter- und Neuzeitarchäologie|Österreichische Gesellschaft für Mittelalter- und Neuzeitarchäologie]], 5 records
- [[collections/Österreichische Nationalbibliothek|Österreichische Nationalbibliothek]], 22385 records

## Figures

![[figures/01-place-and-date.svg]]

How many records of each collection carry a place, a date, both or neither? 25 largest of 108 collections, sorted by the share with both. Placeholders such as o.O. and dates in coverage count as no place; a date is dateMin or a year in a date field.

![[figures/02-completeness.svg]]

How full are the records of each collection? Share of records with each field. Derived span: Kulturpool's dateMin, present for harvested OPEN records only.

![[figures/04-decades.svg]]

In which decade does each record's time span begin? Start of Kulturpool's dateMin, else the earliest year in the date fields. Undated: no year in any date field.

![[figures/05-provider-decade.svg]]

Which periods does each collection cover? Records per start decade, log scale.

![[figures/08-place-sources.svg]]

Where could each record's place come from? Institution: the institution delivers a place value without an authority URI, to be reconciled; counted here regardless of the weakest-origin rule, which the human operator is still deciding. Authority: the institution's place carries an authority URI. Rule: a place name of the holding found in title or subject, a proposal with 69 % precision. Open for LLM: no place found, what remains for the LLM step; no place in this figure was made by an LLM. No place: not placeable from Kulturpool data (OÖ specimens).

## Maps of content

- [[Places MOC]], 100 notes
- [[Persons MOC]], 672 notes
- [[Themes MOC]], 96 notes
- [[Periods MOC]], 4 notes
- [[Collections MOC]], 35 notes

## Operations

- [[CLAUDE]], rules, note form and corrections
- [[Decision Log]]

## Acknowledgement

The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at).
