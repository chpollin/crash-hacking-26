# Relations

Which relations between records the harvested data support, how often, on what basis and how far each can be trusted, and how they could be modelled as statements with origin. The relation types listed here are candidates. Which of them are built is decided after the profile of the samples S1 and S2 (step 4 of [plan.md](plan.md)). The counts come from `python network/survey.py`, which writes `data/network/survey.json`; the network itself is built by `network/build.py` and the knowledge layer by `network/build_vault.py`.

## How a relation arises

Two records are related when they share an entity that each of them names (a place, a person, a theme, a period), when one record states a link to the other, or when the records describe the same digital object. In the Kulturpool holding almost every relation is of the first kind. No record in the surveyed sources points at another record by identifier: `isReferencedBy` is empty, `isPartOf` names a collection or a database, and no description cites another inventory number. Record-to-record relations are therefore derived, by a registered rule, from statements that each record carries on its own.

A shared key relates records only when it discriminates. A key that every record of a provider carries, such as the place Graz or the photographer Bude in the Graz Museum, links all records with all others and says nothing about any pair. The survey therefore separates hub keys from specific keys by the number of records sharing them (threshold `SPECIFIC` in `network/survey.py`, currently 50). Hubs stay entity nodes that records attach to. Only specific keys are expanded into record pairs.

## Candidate relation types

| Relation | Basis in the record | Where it occurs | Identity of the key | Assessment |
|---|---|---|---|---|
| Correspondence (person to person) | `creator` as sender, a name-like `subject` as addressee, confirmed when the addressee's surname stands in the title ("Brief an …") | Wienbibliothek im Rathaus | catalogue name string | the strongest person relation in the holding, directed and counted per letter |
| Shared place subject | EDM concept URI whose label names a street, square, building or district | Graz Museum | institution URI, about half with GND | specific and dense below the district level; districts such as Graz-Innere Stadt are hubs |
| Shared theme | EDM concept URI or `subject` string | Graz Museum (URI), Wienbibliothek, other providers with subjects (string) | URI or string | useful for the specific themes; generic ones (Architektur, Mann, belebt) are hubs |
| Shared person as creator | `creator` (EDM agent URI in the Graz slice) | all providers with creators | string outside the Graz slice | specific within a provider, ambiguous across providers |
| Same collecting event | one collector on one day | OÖ Landes-Kultur specimens | collector string plus `dateMin` | specific and many small groups; joins specimens gathered together |
| Same taxon genus | first word of the scientific name in the title | OÖ Landes-Kultur specimens | string rule on the title | a domain classification relation; large genera are hubs |
| Shared place of writing or publication | `spatial` string | Wienbibliothek and other providers with `spatial` | string, partly bracketed or placeholder | Wien and other cities are hubs; smaller places specific |
| Shared period | decade of `dateMin` where the span is at most ten years | all dated providers | derived by rule | weak as a link, since a decade holds thousands of records; serves the cube's time axis better than the network |
| Same digital object | identical `isShownBy` image | OÖ Landes-Kultur, Wienbibliothek | URL equality | rare and exact; several records describe one image or scan |
| Shared institution | `dataProvider` | every record | Kulturpool provider name | a grouping, held by the collection note; never expanded into pairs |
| Series and parts | numbering in the title (Nr., Heft, Bd., Teil) | Wienbibliothek, few | title rule | rare; the Fackel proof sheets of Karl Kraus are the clearest series |
| Explicit reference | `isReferencedBy`, record identifiers in text | none found | – | not supported by the surveyed data |

## Reliability

The reliability of a relation follows from how its key is identified, which field it comes from and who produced the statement.

- Institution URIs (Graz Museum agents, places, concepts) identify an entity within the institution, and the GND `exactMatch` on about half of the Graz concepts identifies it beyond. These are the only keys that can join records across providers without a reconciliation step.
- Catalogue strings are reliable within one provider, whose cataloguers apply one form of name. Across providers they are not, because the surveyed providers write names in different orders and forms. The survey finds a handful of creator strings shared by OÖ Landes-Kultur and the Wienbibliothek, and these are coincidences of short names such as Karl or Lang. String-only entities are therefore scoped per provider until an authority links them.
- Placeholders must never link records. The survey removes `unbekannt`, `Unbekannt`, `o.O.`, `[S.l.]`, `anonym` and similar values; `anonym` alone would otherwise join tens of thousands of OÖ specimens.
- The correspondence rule needs two fields to agree, the subject and the title. Most letters of the Wienbibliothek pass it; letters with an unknown addressee or a subject that is a topic fail and produce no edge.
- The place-subject rule for the Graz Museum is a label rule (`(Graz)` suffix, `Graz-` prefix). It misses places without such a label, such as Mur, Innenstadt or Botanischer Garten, and it leaves persons named as subjects (Girardi, Mohs) among the themes. Classifying the concepts by their GND entity type is the obvious correction and would turn the rule's guess into an authority statement.
- Period links rest on a time span the institution states, but the Graz Museum's `created` ranges span decades, so only a small part of its records falls into one decade. The month and year in its descriptions are more precise and are extracted by the spacetime stage.

Cross-collection relations are scarce in the institution metadata. The Graz Museum and the Wienbibliothek share a few dozen subject strings, mostly generic building and occupation terms, and one place. Links between collections will come from authority identifiers for persons and places and from the place statements of the spacetime stage, which resolves place strings to GeoNames, GND or Wikidata.

## Survey snapshot, 2026-11-30

Run on the Graz Museum EDM slice, the complete OÖ Landes-Kultur file and the Wienbibliothek file while its harvest was still running (about 157,000 of its records read). Specific pairs are record pairs from keys shared by at most 50 records.

| Source | Relation | Records with key | Shared keys | Specific pairs | Largest key |
|---|---|---|---|---|---|
| Graz Museum | place subject (URI) | 315 | 54 | 3,258 | Graz-Innere Stadt (200) |
| Graz Museum | theme subject (URI) | 315 | 70 | 6,277 | Architektur (300) |
| Graz Museum | creator (URI) | 315 | 2 | 3 | Bude, Leopold (315) |
| Graz Museum | place (URI) | 315 | 1 | 0 | Graz (315) |
| Graz Museum | decade | 54 | 4 | 432 | 1900s (22) |
| OÖ Landes-Kultur | collecting event | 110,951 | 16,159 | 455,175 | one collector on one day (123) |
| OÖ Landes-Kultur | taxon genus | 183,920 | 3,216 | 272,538 | Rubus (16,688) |
| OÖ Landes-Kultur | creator | 115,688 | 1,652 | 96,842 | one collector (16,016) |
| OÖ Landes-Kultur | same image | 549 | 229 | 462 | up to 8 records on one image |
| Wienbibliothek | creator | 129,324 | 7,714 | 417,912 | Kienzl, Wilhelm (2,583) |
| Wienbibliothek | subject person | 109,006 | 2,358 | 150,851 | Franzos, Karl Emil (4,451) |
| Wienbibliothek | spatial | 106,448 | 2,102 | 125,992 | Wien (41,588) |
| Wienbibliothek | contributor | 10,394 | 1,272 | 37,423 | Artaria und Compagnie (1,149) |
| Wienbibliothek | series in title | 518 | 42 | 700 | Fackel proof sheets (22) |

In the Wienbibliothek part read so far, about 117,000 records are letters or cards by their title, and about 101,000 of them yield a confirmed sender-addressee edge. They connect about 15,000 persons in about 31,500 directed person pairs, of which several thousand carry three or more letters and about 800 run in both directions. The strongest edges are family and editorial correspondences, such as Wilhelm Kienzl's letters to Nina and Lili Kienzl and the exchange between Josef Reiter and Max von Millenkovich-Morold.

In the Graz Museum, 295 of the 315 records have at least one specific place-subject link, which makes the street and building subjects the backbone of its network, while person and place in the narrow sense are constant.

## Provisional model

Whatever set of relation types is chosen, relations are modelled on top of the statements of `knowledge/data-model.md` and never change them. The current build implements all candidates on the Graz Museum slice and the harvested search documents, so that the decision can be taken on a network one can inspect.

- Each record carries institution statements (`kp:place`, `kp:person`, `kp:theme`, `kp:period`) with origin `institution`, status `stated-by-source`, source field and verbatim value. Until the spacetime stage delivers its graph, `network/build.py` produces these statements from the harvests with an interim adapter in the same shape.
- A record-record relation is a node of type `kp:Relation` with `kp:relationType` (`kp:sharedPlace`, `kp:sharedPerson`, `kp:sharedTheme`, `kp:sharedPeriod`, `kp:sameDigitalObject`, `kp:sameCollectingEvent`), source and target record, `kp:via` the shared entity, `kp:basis` the statements of both records it rests on, and `kp:rule` the registered rule that derived it.
- The origin of a relation is the weakest origin among its basis statements, ordered institution, authority, llm-agent. A relation resting on one agent-made place statement is an agent relation, however certain the other side is. Its status is `stated-by-source` only when all basis statements are; otherwise `proposal`.
- Correspondence is a person-person edge from sender to addressee with the letters as evidence, derived by its own rule from the creator and subject statements of each letter.
- Hub keys are kept as entity nodes with their record count and are not expanded into pairs. The cube and the vault show them as entities a record belongs to.
- `kp:humanVerified` is false on every relation until a person decides, as for statements.

The relation node, the predicates for roles beyond `kp:person` (sender, addressee, contributor), and source fields beyond the current enumeration (`isPartOf`, `isShownBy`, `contributor`, `dateMin/dateMax`) are not yet part of the shared contract and are proposed to the coordinator in the NETWORK-01 report.

## Open questions

- Which candidates are built, decided with the human operator from the S1 and S2 profile.
- Which authority joins persons across providers. The Wienbibliothek names follow the GND form, which makes a GND lookup for its correspondents a promising first step.
- Whether the Graz concepts are classified by GND entity type, replacing the label rule.
- Whether the decade link belongs in the network at all, or only on the cube's time axis.
