---
title: Field use analysis
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-12-22
updated: 2026-12-22
generated-with: Claude Code (Opus 5.6)
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Domain knowledge template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/domain-knowledge.md
related: [project, data, specification, data-model, testing, journal]
---

# Field use analysis

By which rules the records of all institutions are compared, and what the comparison shows. The unit is the institution, here called house, which is the label in `dataProvider` ([provider](data.md#provider-and-collection)). The basis is the export of 8 December 2026 with 2,662,452 records of 178 houses. [data.md](data.md) describes the fields and mostly covers the records OPEN by aggregation rights. This document covers every record.

All rules and findings are proposals of LLM agents, checked as described under [Evidence](#evidence). No person has confirmed them.

## Question

How do Austrian houses describe their objects, and what can be asked across all of them? The metadata are the object of study. The analysis states what a record says and in which words. It makes no claim that a statement is correct or how a house arrived at it, because the export shows neither. It also shows only what arrives at Kulturpool, after the mapping to EDM.

The argument that the analysis serves is a proposal of the agent. The researcher commissioned the analysis after reading it on 22 December 2026 and has not confirmed its wording. All houses deliver in the same format, and they do not mean the same by it. A joint display in space and time therefore has to show what the delivered record states and what only the processing has fixed.

## Four questions and four checks

| Question | Fields read | Left aside |
|---|---|---|
| What is it? | `dcType`, `hasType` | a kind named only in `medium`, `format`, `extent` or `subject` counts as answering something else |
| Who made it or took part? | `creator`, `contributor`, `publisher` | persons in `subject`, collectors |
| Where? | `spatial`, `coverage` where its value is no date, and at MAK the place in the label of a maker ("Entwurf: Wien, 1931") | `currentLocation`, which says where the object is kept |
| When? | `created`, `date`, `coverage`, `issued`, then `temporal` | names of periods without years |

Each record gets one of four states per question: it has an answer, it says that the answer is unknown, it answers something else, or it is empty. Four checks follow.

1. **Is there an answer?** The share of records with an answer.
2. **How is it written?** One of five forms, ordered by how closely the wording fixes the answer. For Who the order of the two forms of a name is a convention. The order describes the wording. A precise wording can be wrong.
3. **Who says what it means?** The field name, the wording, or nobody. "The field" means that the property names an event or a role, as `created`, `issued` and `creator` do. `date`, `coverage` and `contributor` name none. `spatial` and `temporal` are defined as the place and the time depicted, but houses use both for other places and times as well ([observed use](data.md#fields-read-against-their-edm-meaning)). This analysis therefore takes neither as a statement of what is meant, which is its own decision.
4. **Is it linked?** The record gives an identifier of an authority file for the answer.

The check of meaning is not decided for What. `dcType` has one name for kind, technique, department and topic, and "Grafik" can be any of the first three.

The rules for each question, with their exceptions for single houses, stand in the module heads of [`house_what.py`](../analysis/house_what.py), [`house_who.py`](../analysis/house_who.py), [`house_where.py`](../analysis/house_where.py) and [`house_when.py`](../analysis/house_when.py). The common reading and the form of the results stand in [`house_records.py`](../analysis/house_records.py).

### Why houses and objects are both counted

Three houses hold 43% of the records, and half of the houses have fewer than 320. A share of all records therefore describes the Nationalbibliothek first. A number of houses gives a village museum the same weight. The two disagree most for Who: 71% of the records name a person or a body, and 98 of 178 houses name none. Every figure states which of the two it counts.

**Houses are not independent of each other.** They reach Kulturpool through 88 delivery routes, the `pipeline_id` of the export. One route delivers 50 houses in Lower Austria, another 44 in Salzburg, and 72 houses have a route of their own. Houses on one route can share a collection system or a mapping. A habit found in many of them may be one decision, and the export does not show whose. Where this matters, the findings give the number of routes beside the number of houses. Nine houses deliver on more than one route. A number of routes beside a number of houses counts each house with its largest route, so the 178 houses have 78 of them. [`house_routes.py`](../analysis/house_routes.py) prints the pairs.

## Findings

Shares refer to all 2,662,452 records unless a line says otherwise.

| | Records with an answer | Houses with none | Houses where at least half of the records have one |
|---|---:|---:|---:|
| What | 92.6% | 14 | 162 |
| Who | 71.0% | 98 | 42 |
| Where | 43.8% | 76 | 57 |
| When | 84.0% | 13 | 132 |
| Where and When together | 38.6% | 88 | 42 |
| all four together | 27.5% | 130 | 14 |

**Kind and date are the common ground.** In 67 houses the most frequent combination is an answer to What and When and to no other question. No other combination is as frequent, but 55 of these houses come through the two large routes. In 17 houses each of the four questions is answered for at least half of the records.

**A view in space and time reaches two fifths of the records.** 1,026,452 records name a place and a date. For 88 houses, half of all, such a view stays empty. 60 of them come through the two large routes, the others through 28 further ones.

**One museum says what its places mean.** Of 1,167,098 records with a place, 945,823 (81.0%) give it without a role. It can be the place depicted, of making, of printing, of finding or of an event ([observed use](data.md#fields-read-against-their-edm-meaning)). The role is stated in 221,275 records, 216,065 of them at MAK, which writes role, place and time into the label of the maker ("Entwurf: Wien, 1931"). In 9,943 of these the role concerns only the work a photograph or copy shows. The place fields themselves state a role in about 5,200 records (0.5%), mostly at the Kunstsammlungen der Akademie der bildenden Künste ("Herstellungsort: …") and the Naturhistorisches Museum Wien ("cultivated in …"). A display that reads only the place fields misses the best described places of the export. 51,432 records name only the place where the object is kept, 35,472 of them at MAK, and 8,664 only a shelfmark.

**For dates the field decides.** The property names the event in 1,292,502 of 2,236,493 dated records (57.8%). The wording does in 168,291, of which 147,954 are dates at MAK that recur with a role in the label of the maker. 775,700 (34.7%) leave the event open. In 122 houses most dates stand in `created` or `issued`. In 40 most are left open, among them Wien Museum, OÖ Landes-Kultur, Naturhistorisches Museum Wien and Technisches Museum Wien. The export does not show whether the house or the mapping chose the field.

**"Museumsobjekt" is the most frequent type word in 52 houses and the only one in 46.** All 52 come through two routes, and it is the most frequent word in every house of these two. The word may therefore come from a shared system or mapping and says little about the single house. The titles of such records name the thing, for example "Tischuhr". A word of this kind is the usual answer to What in 56 houses, which hold 4% of the records.

**The type field answers several questions.** 198,146 records in 14 houses combine at least two of kind, technique and topic in it, and 55,086 in 4 houses all three, as the Vorarlberger Landesbibliothek does with "Fotografie", "Winteraufnahme" and "schwarz-weiß". A search for one word therefore does not find a kind across houses. "Fotografie" stands in 157,414 records of 19 houses, while the Architekturzentrum Wien writes "Negativ", "Dia" and "Foto".

**Persons can be followed reliably across houses only where they are linked.** 786,838 records in 25 houses link a person or body, 770,917 of them to the GND. 55 of the 80 houses that name someone link nothing. 7,880 identifiers occur in at least two houses and reach about 401,500 records in 23 houses. 13,810 names match word for word across houses, which does not show that they mean the same person. In 63 houses the usual form is a name as spoken or the name of a body, in 16 the surname comes first. 72 of the 98 houses without any name come through two routes with many houses or through `vomus-core`.

**Unnamed makers can still have a role, a place and a time.** 56,987 records at MAK write a form such as "Anonym (Ausführung: Mie, 19. Jahrhundert)". OÖ Landes-Kultur writes a bare "anonym" in 68,571 records.

**A range can be a single year.** Some houses write one year twice, as in "1912-1912", most of them at MAK. These values count as a year.

**Round years follow the wording.** Of the single years written as approximate, 68% end in 0 or 5, against 22% of plain years. The figure describes all records together. Two fifths of these years come from the Wien Museum, and single houses differ widely. The 19th century is the range most houses share (54). Most of them write it as "19. Jh.", which the analysis reads as 1801 to 1900.

**Links to authority files come from few houses.** What is linked in 24 houses, Who in 25, Where in 25, When in 3. The Nationalbibliothek supplies more than half of the linked types.

## Relation to earlier counts

- The graph of the Cube holds only the open records. The same rules applied to both populations give these shares. "Reweighted" takes the share of each house in the whole export and weights it by its number of open records.

  | | Whole export | Open records | Reweighted |
  |---|---:|---:|---:|
  | What | 92.6% | 93.5% | 92.0% |
  | Who | 71.0% | 82.8% | 81.8% |
  | Where | 43.8% | 36.6% | 38.4% |
  | When | 84.0% | 82.7% | 83.1% |
  | Where and When together | 38.6% | 35.8% | 37.3% |
  | all four together | 27.5% | 29.3% | 28.5% |

  The two larger differences, for Who and for Where, therefore come mostly from which 36 houses have open records. The open count includes 21 records of the Akademie that name CC BY beside CC0 ([rights](data.md#rights)), which changes no share shown here.
- The count of [who fixes the meaning of a date](data.md#who-fixes-the-meaning-of-a-date-or-a-place) covers the open records in the graph and asks what the pipeline had to assign. This analysis covers all records and asks what the record leaves open. Their populations differ, and so do some classes. Among the open records 9,825 dates move from the field to the wording, 9,527 of them at the Volkskundemuseum Wien, because the wording names the event as well ("Aufnahmedatum"). The dates left open agree in the 314,350 records that both classify, before the roles at the maker are read. That count notes these roles but does not include them ([role at the maker](data.md#what-the-dates-refer-to)).
- That `created` names an event does not settle what a house records there. At the Albertina more than half of the ranges with a known maker end in the maker's death year ([tests](data.md#what-the-dates-refer-to)). "The field says it" is a statement about the property.
- The pattern in approximate years holds for all records together as it did for the open ones, but not for every house.

## Figures for the talk

`analysis/talk_figures.py` draws five German figures for a talk to Austrian museums on 28 January 2027 from `site/houses/data.json`, and `scripts/svg-to-png.cjs` renders them in slide size. They lie in [figures/talk-2027-01-28/](figures/talk-2027-01-28/). Every figure names source and export date and says that an institution can know more than Kulturpool shows. No figure names an institution. The script stops when a headline no longer agrees with the counts.

1. [What, when, where and who](figures/talk-2027-01-28/1-was-wann-wo-wer.png), one square per institution.
2. [Institutions with fewer than 1,000 objects in Kulturpool](figures/talk-2027-01-28/2-kleine-haeuser.png) beside the others.
3. [Place and time on the same object](figures/talk-2027-01-28/3-ort-und-zeit.png), the condition for the cube.
4. [What a place refers to](figures/talk-2027-01-28/4-wofuer-steht-der-ort.png). This figure counts objects.
5. [Shared deliveries](figures/talk-2027-01-28/5-gemeinsame-lieferung.png). It leaves open where the place is lost. The 44 institutions of one delivery may recognise themselves by their number.

Two agents read the figures as the head of a small regional museum, each without knowledge of the project. The first heard blame in the headlines, which now say what arrives in Kulturpool. The second misread the headline and the colours of the fifth figure, and both were corrected. No person has read them yet.

## Unresolved

- **Houses and museums.** [`house_kinds.py`](../analysis/house_kinds.py) sorts the 178 labels into museums, libraries and archives, and others by their names. The researcher has to review the doubtful ones, such as Stifte, Josephinum, Landessammlungen Niederösterreich and Architekturzentrum Wien. No finding above depends on the sorting.
- **Bare place names.** A name that no list knows counts as a town. About 380,000 records rest on this rule. It misplaces some hills, farms and sites, and it reads "Baden" as the town unless a link names the state.
- **Preserved Specimen** counts as a group of kinds. It covers 366,724 records in four houses, so another reading would change the picture of What.
- **`temporal`** counts as an answer to When, although it names the time depicted. It decides 93,913 records, whose meaning counts as open.
- **`provenance`** occurs in 308,080 records and is not read. It can name earlier owners and places.
- **Name order** is the least certain boundary. Forenames are learned from the export, and several thousand names without a comma or with a rare forename are read in the wrong order.
- **Who in special cases.** 63,525 records of eSel.at name only the house itself and still count as an answer. 216,734 records name only a publisher. For specimens the creator appears to be the collector, which the export does not say.
- **No answer** means that the fields read here are empty. A place or a date in the title or the description is not seen. MAK showed how much this can hide. No other house was found to write places into the labels of makers at this scale, but titles and descriptions have not been counted.
- **Anonym** counts as unknown. The houses do not say what separates it from "unbestimmt".

## Evidence

Each count runs over all records, and a run stops when the states, forms or meanings of a house do not add up. The results of each question were read back on records drawn from every house, by the agent that wrote the rules. The last readings found five doubtful cases in 328 records for What, three in 182 for Where, one in 240 for When and two misread values in 180 records for Who. The draws are weighted differently and give no error rate. Small fixes after the last draws were not read again for What, Where and Who. States, fields and links were recounted from the raw records by separate scripts. The recount of Where differs in 151 records, each explained by a value such as "Entstehungsort unbestimmt (Bayern?)". A further recount in the coordinating session confirmed the 52 houses with "Museumsobjekt" and the rarity of role words in `spatial`. The assignment of words to forms has been checked by reading only.

An independent agent then checked this document against the data. It found that the places at MAK had been counted as missing, that `spatial` and `temporal` had been treated differently, and that houses on one delivery route had been presented as independent. The coordinating session recounted the first and the third point from the raw records, corrected all three and repeated the counts. The places read at MAK were looked through by frequency and in a random draw. The counts of the readings above and the order of names were not checked again.

Rebuild, in this order:

```
python -X utf8 -m analysis.house_records     # data/house-records/ with routes.json, unpacks the export
python -X utf8 -m analysis.house_what        # likewise house_who, house_where, house_when: data/house-fields/
python -X utf8 -m analysis.house_typical     # data/house-fields/typical.json, one usual object per house
python -X utf8 -m analysis.house_view        # site/houses/data.json and houses.csv
python -X utf8 -m analysis.house_routes      # prints houses beside routes, writes nothing
python -X utf8 -m analysis.house_open        # prints the open records beside all, writes nothing
```
