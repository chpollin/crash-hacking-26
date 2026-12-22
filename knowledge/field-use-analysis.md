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

The argument that the analysis serves is a proposal of the agent. The researcher commissioned the analysis after reading it on 22 December 2026 and has not confirmed its wording. All houses deliver in the same format, and they do not mean the same by it. A joint display in space and time therefore has to show what the house itself states and what only the processing has fixed.

## Four questions and four checks

| Question | Fields read | Left aside |
|---|---|---|
| What is it? | `dcType`, and `medium`, `extent` or `subject` where they name a kind | materials and subjects that name no kind |
| Who made it or took part? | `creator`, `contributor`, `publisher` | persons in `subject`, collectors |
| Where? | `spatial`, and `coverage` where its value is no date | `currentLocation`, which says where the object is kept |
| When? | `created`, `date`, `coverage`, `issued`, then `temporal` | names of periods without years |

Each record gets one of four states per question: it has an answer, it says that the answer is unknown, it answers something else, or it is empty. Four checks follow.

1. **Is there an answer?** The share of records with an answer.
2. **How is it written?** One of five forms, ordered by how closely the wording fixes the answer. The order describes the wording. A precise wording can be wrong.
3. **Who says what it means?** The field name, the wording, or nobody. "The field" means that the property names an event or a role by its definition, as `created` and `issued` do. `date`, `coverage`, `spatial` and `contributor` name none.
4. **Is it linked?** The record gives an identifier of an authority file for the answer.

The check of meaning is not decided for What. `dcType` has one name for kind, technique, department and topic, and "Grafik" can be any of the first three.

The rules for each question, with their exceptions for single houses, stand in the module heads of [`house_what.py`](../analysis/house_what.py), [`house_who.py`](../analysis/house_who.py), [`house_where.py`](../analysis/house_where.py) and [`house_when.py`](../analysis/house_when.py). The common reading and the form of the results stand in [`house_records.py`](../analysis/house_records.py).

### Why houses and objects are both counted

Three houses hold 43% of the records, and half of the houses have fewer than 320. A share of all records therefore describes the Nationalbibliothek first. A number of houses gives a village museum the same weight. The two disagree most for Who: 71% of the records name a person or a body, and 98 of 178 houses name none. Every figure states which of the two it counts.

## Findings

Shares refer to all 2,662,452 records unless a line says otherwise.

| | Records with an answer | Houses with none | Houses where at least half of the records have one |
|---|---:|---:|---:|
| What | 92.6% | 14 | 162 |
| Who | 71.0% | 98 | 42 |
| Where | 35.7% | 77 | 56 |
| When | 84.0% | 13 | 132 |
| Where and When together | 30.7% | 89 | 41 |
| all four together | 21.3% | 131 | 13 |

**Kind and date are the common ground.** In 67 houses most records answer What and When and no other question. This is the most frequent pattern. In 16 houses each of the four questions is answered for at least half of the records.

**A view in space and time reaches a third of the records.** 818,507 records name a place and a date. For 89 houses, half of all, such a view stays empty.

**Nobody says what a place means.** Of 951,033 records with a place, 945,823 (99.5%) give it without a role, neither in the field nor in the wording. It can be the place depicted, of making, of printing, of finding or of an event ([observed use](data.md#fields-read-against-their-edm-meaning)). The exceptions are mostly the Kunstsammlungen der Akademie der bildenden Künste ("Herstellungsort: …") and the Naturhistorisches Museum Wien ("cultivated in …"). In 276,163 records the only place is the one where the object is kept, 251,539 of them at MAK.

**For dates the choice of the field decides.** The property names the event in 1,386,406 of 2,236,493 dated records (62%), the wording in 20,337, and 829,750 (37%) leave it open. In 138 houses most dates stand in a field that names an event. In 25 most stand in `date` or `coverage`, among them MAK, Wien Museum, OÖ Landes-Kultur and Naturhistorisches Museum Wien.

**"Museumsobjekt" is the most frequent type word in 52 houses and the only one in 46.** The titles of such records say "Siegelring" or "Tischuhr". A word of this kind is the usual answer to What in 56 houses, which hold 4% of the records.

**The type field answers several questions.** 190,709 records in 12 houses combine kind, technique and topic in it, as the Vorarlberger Landesbibliothek does with "Fotografie", "Winteraufnahme" and "schwarz-weiß". A search for one word therefore does not find a kind across houses. "Fotografie" stands in 157,414 records of 19 houses. A rough pattern for photographs finds 219,885 records in 39 houses.

**Persons can be followed only where they are linked.** 786,838 records in 25 houses link a person or body, 770,917 of them to the GND. 55 of the 80 houses that name someone link nothing. 7,880 identifiers occur in at least two houses and reach about 401,500 records in 22 houses. 13,810 names match word for word across houses, which does not show that they mean the same person. 63 houses mostly write names as spoken and 16 with the surname first.

**Unnamed makers can still have a role, a place and a time.** 56,987 records at MAK write a form such as "Anonym (Ausführung: Mie, 19. Jahrhundert)". OÖ Landes-Kultur writes a bare "anonym" in 68,571 records.

**A range can be a single year.** 104,150 values in 18 houses write one year twice, as in "1912-1912", most of them at MAK. They count as a year.

**Round years follow the wording.** Of the single years written as approximate, 68% end in 0 or 5, against 22% of plain years. Whole centuries are the ranges most houses share: 1801 to 1900 occurs in 54 houses.

**Links to authority files come from few houses.** What is linked in 24 houses, Who in 25, Where in 25, When in 3. The Nationalbibliothek supplies more than half of the linked types.

## Relation to earlier counts

- The count of [who fixes the meaning of a date](data.md#who-fixes-the-meaning-of-a-date-or-a-place) covers the open records in the graph and asks what the pipeline had to assign. This analysis covers all records and asks what the record leaves open. Their populations differ, and so do some classes. Among the open records 9,821 dates move from the field to the wording, 9,524 of them at the Volkskundemuseum Wien, because the wording names the event as well ("Aufnahmedatum"). The open dates stay almost equal (314,443 against 314,350).
- That `created` names an event does not settle what a house records there. At the Albertina more than half of the ranges with a known maker end in the maker's death year ([tests](data.md#what-the-dates-refer-to)). "The field says it" is a statement about the property.
- The pattern in approximate years holds for all houses as it did for the open records.

## Unresolved

- **Houses and museums.** [`house_kinds.py`](../analysis/house_kinds.py) sorts the 178 labels into museums, libraries and archives, and others by their names. The researcher has to review the doubtful ones, such as Stifte, Josephinum, Landessammlungen Niederösterreich and Architekturzentrum Wien. No finding above depends on the sorting.
- **Bare place names.** A name that no list knows counts as a town. About 380,000 records rest on this rule. It misplaces some hills, farms and sites, and it reads "Baden" as the town unless a link names the state.
- **Preserved Specimen** counts as a group of kinds. It covers 366,724 records in four houses, so another reading would change the picture of What.
- **`temporal`** counts as an answer to When, although it names the time depicted. It decides 93,913 records.
- **`provenance`** occurs in 308,080 records and is not read. It can name earlier owners and places.
- **Name order** is the least certain boundary. Forenames are learned from the export, and several thousand names without a comma or with a rare forename are read in the wrong order.
- **Who in special cases.** 63,525 records of eSel.at name only the house itself. 216,734 records name only a publisher. For specimens the creator appears to be the collector, which the export does not say.
- **Anonym** counts as unknown. The houses do not say what separates it from "unbestimmt".

## Evidence

Each count runs over all records, and a run stops when the states, forms or meanings of a house do not add up. The results of each question were read back on records drawn from every house, by the agent that wrote the rules. The last readings found five doubtful cases in 328 records for What, three in 182 for Where, one in 240 for When and two misread values in 180 records for Who. The draws are weighted differently and give no error rate. Small fixes after the last draws were not read again for What, Where and Who. States, fields and links were recounted from the raw records by separate scripts. The recount of Where differs in 151 records, each explained by a value such as "Entstehungsort unbestimmt (Bayern?)". A further recount in the coordinating session confirmed the 52 houses with "Museumsobjekt" and the rarity of role words in `spatial`. The assignment of words to forms has been checked by reading only.

Rebuild, in this order:

```
python -X utf8 -m analysis.house_records     # data/house-records/, unpacks the export
python -X utf8 -m analysis.house_what        # likewise house_who, house_where, house_when: data/house-fields/
python -X utf8 -m analysis.house_view        # site/houses/data.json and houses.csv
```
