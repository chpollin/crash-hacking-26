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

## Metadata Record Graphs

The candidates were measured as Metadata Record Graphs (Phillips, Zavalina and Tarver, 2019). Records are nodes, and two records share an undirected edge when they carry an exact-match value in the same element. One graph is built per candidate edge type, and each is measured twice, raw and after removing placeholders and generic values. The paper finds the number of unconnected nodes the easiest measure to read and reports an inverse relation between the standardised entropy of an element's values and the density of its graph (Phillips, Zavalina and Tarver, 2019). `network/record_graph.py` computes the measures on the samples of [plan.md](plan.md) and writes `data/network/record_graph_<sample>.json` with the excluded values, the values that bridge providers and the degree histograms.

Deviations from the paper are deliberate and recorded in the script. URIs are compared after unifying http and https and dropping a trailing slash, because the same GND URI occurs in both forms. URIs containing `placeholder`, which the Wien Museum uses as record-local stand-ins, never link. The paper takes standardised entropy from earlier work without a formula, so the script normalises Shannon entropy by the logarithm of the number of value instances, which gives 1 when every value occurs once and 0 for a single value.

### Excluded values

- Placeholders are values that only say the value is missing: `o.O.`, `[S.l.]`, `[Ohne Ort]`, `unbekannt`, `Unbekannt`, `anonym`, `UNBEKANNT (Person)`, `UNBEKANNT (Organisation)`, `Salinenverwaltung (Jahr unbekannt)` and their variants. In S3 they are frequent enough to dominate a raw graph, above all `anonym` on about 69,000 OÖ Landes-Kultur specimens and `o.O.` on about 33,000 Wienbibliothek records.
- Generic values are values carried by at least a quarter of the records of one provider with at least ten records in the sample. This removes collection names such as `Fotografie`, `ZOBODAT`, `Graphische Sammlung` and `photography`, provider-constant places such as Graz for the Graz Museum, Vienna for the Gustav Mahler Gesellschaft and Rabensburg for its local museum, and provider-wide subjects such as `Porträt` in the Wien Museum or `Physiognomik` in the Österreichische Nationalbibliothek. The rule also removes Max Slevogt as creator in the Museum der Moderne Salzburg, a real person whose share of that collection makes him a hub there. The complete lists per sample and edge type are in the JSON output.

### Measures on S3

All 770,175 OPEN records from 35 providers, filtered variant unless marked raw. Edges, density and average degree are upper bounds for the subject and isPartOf graphs, where nodes in several large groups get the sum of the group sizes as degree to keep the computation tractable (`DEGREE_BUDGET` in the script). Unconnected nodes and components are exact.

| Edge type | Records with element | Unconnected | Density | Largest component | Components across providers | Values bridging providers | Entropy (raw) |
|---|---|---|---|---|---|---|---|
| creator label | 526,297 | 259,717 | 0.0016 | 208,169 | 401 | 1,551 | 0.57 |
| creator URI | 308,640 | 469,491 | 0.0002 | 133,993 | 323 | 1,457 | 0.64 |
| subject label | 288,102 | 486,154 | ≤ 0.0087 | 158,390 | 11 | 1,486 | 0.46 |
| subject URI | 257,804 | 514,381 | ≤ 0.0022 | 103,126 | 4 | 705 | 0.50 |
| subject authority (GND, AAT, Iconclass) | 154,223 | 617,792 | ≤ 0.0004 | 31,017 | 5 | 495 | 0.50 |
| place label | 146,921 | 626,601 | 0.0009 | 60,255 | 215 | 503 | 0.39 |
| place URI | 11,298 | 759,496 | 0.00004 | 7,075 | 24 | 81 | 0.47 |
| isPartOf label | 102,314 | 667,867 | ≤ 0.0043 | 73,784 | 0 | 0 | 0.23 |
| isPartOf label, raw | 549,632 | 220,547 | ≤ 0.12 | 184,713 | 2 | – | 0.23 |
| relation, isRelatedTo, isReferencedBy | 1,760 | 769,941 | 0 | 5 | 0 | 0 | 1.00 |

The same tables for S0, S1 and S2 are in `data/network/record_graph_tables.md`. On S1 and S2 the ranking of the edge types matches S3, but every provider is capped at 30 or 300 records, which inflates within-provider density and hides how large the real hubs are. The samples serve to develop the method, and S3 gives the counts.

![Degree distribution per edge type on S3](../network/figures/record_graph_S3_degree.png)

The degree plots (log-log, grey raw, blue filtered) show for creator, subject and place the long-tailed shape the paper reports for subject graphs. The isPartOf graph rises towards high degrees, the shape the paper attributes to values every record shares, and filtering removes most of it.

### Reading per edge type

- Explicit relations do not link records. `isRelatedTo`, `relation` and `isReferencedBy` occur in about 1,760 records, almost every value is unique (entropy 1.00), and none of the 910 distinct targets in S2 is the identifier, landing page or `sameAs` of another sampled record. They point to external resources such as ARCHE and the ÖNB catalogue. The candidate `kp:references` therefore has no basis in the current data.
- isPartOf is a grouping inside a provider. No filtered isPartOf value occurs in two providers, so the graph never crosses collections. It is better represented as `kp:partOf` from a record to a group (`kp:group/<id>`) than as record pairs.
- Creator is the strongest bridge between collections. After filtering, the creator label graph has 401 components that span providers, and 1,551 creator labels occur in more than one provider, led by August Stauda, Albrecht Dürer, Josef Löwy and Ludwig Angerer. Label identity splits persons by name form, since `Alt, Rudolf von` and `Rudolf von Alt` both bridge four providers as two different values. The GND URI unifies such forms (one GND identifier carries `Raffaello Santi`, `Raffael` and `Rafael`), so `kp:sameCreator` across providers should rest on the URI or on a reconciled person, and on the label only within a provider.
- Subject links are dense inside providers and generic across them. The labels and authority URIs that bridge providers are iconographic generalities, chiefly `Mann`, `Frau`, `Kind`, `Militär` and `Pferd`, with the GND headings for man and woman shared by four providers. A cross-collection subject relation would mostly join records that show a man or a horse. Inside a provider, specific subjects form the network, as the Graz Museum's streets and buildings show.
- Place labels bridge providers mostly at the level of cities and countries (Dresden, Deutschland, Venedig, Prag, Österreich). The orchestrator's overview indicates that the Wienbibliothek's places are publication places, so a shared place label often means a shared place of printing or writing and says little about what the objects show. Place URIs are rare, with about 11,000 records, and would bridge more once the spacetime stage resolves the labels to authorities. A place relation needs the place role and the granularity before it is drawn.
- After filtering, about a third of all records has no creator link, two thirds no subject link and four fifths no place link. Any network of the whole holding leaves most records isolated on at least one edge type, and only creator connects a majority.

## Provisional model

Whatever set of relation types is chosen, relations are modelled on top of the statements of `knowledge/data-model.md` and follow its Relation section, which the coordinator added on 2026-11-30.

- Each record carries institution statements (`kp:place`, `kp:person`, `kp:theme`, `kp:period`) with origin `institution`, status `stated-by-source`, source field and verbatim value. The spacetime stage produces them for the merged graph. `network/build.py` reads that graph and, until it exists, produces statements of the same shape from the samples with an interim adapter.
- A relation is a node of type `kp:Relation` with `kp:relationType` (`kp:samePlace`, `kp:sameCreator`, `kp:sameSubject`, `kp:samePeriod`, `kp:partOf`, `kp:correspondence`), `kp:source` and `kp:target` records or a group, `kp:basis` the shared entity, `kp:rule` the registered rule that derived it, origin, status and `kp:humanVerified`.
- The origin of a relation is the weakest origin among the statements it rests on, ordered institution, authority, llm-agent. A relation resting on one agent-made place statement is an agent relation, however certain the other side is. Its status is `stated-by-source` only when all those statements are, otherwise `proposal`.
- Correspondence is a person-person edge from sender to addressee with the letters as evidence, derived by its own rule from the creator and subject statements of each letter.
- Place relations join records only within one place role. Since the decision of 2026-11-30 in [plan.md](plan.md), the Wienbibliothek's places carry the role `kp:publicationPlace`, so a shared place of printing or writing never links a record to one that depicts or was made at that place. Each `kp:samePlace` relation names its role in `kp:placeRole`.
- The statements a relation rests on are listed in `kp:evidence`, adopted into the data model on 2026-11-30.
- Hub keys are kept as entity nodes with their record count and are not expanded into pairs. The cube and the vault show them as entities a record belongs to.
- `kp:humanVerified` is false on every relation until a person decides, as for statements.

The candidate types `kp:sameCollectingEvent` and `kp:sameDigitalObject`, and source fields beyond the current statement enumeration (`isPartOf`, `isShownBy`, `contributor`, `dateMin/dateMax`), and `kp:placeRole` on place relations, are not yet in the shared contract and are proposed in the lane report.

## Open questions

- Which candidates are built, decided by the human operator from the measures above.
- Whether `kp:sameCreator` across providers waits for person reconciliation or uses GND URIs where institutions deliver them.
- Which authority joins persons across providers. The Wienbibliothek names follow the GND form, which makes a GND lookup for its correspondents a promising first step.
- Whether the Graz concepts are classified by GND entity type, replacing the label rule.
- Whether the decade link belongs in the network at all, or only on the cube's time axis.

## Sources

Phillips, Mark E., Oksana L. Zavalina and Hannah Tarver (2019). Using Metadata Record Graphs to Understand Digital Library Metadata. Proceedings of the International Conference on Dublin Core and Metadata Applications 2019, 49–58. https://doi.org/10.23106/dcmi.952141695. Full text read on 2026-11-30.
