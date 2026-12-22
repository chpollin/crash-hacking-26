---
title: Relations
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-12
generated-with: Claude Code (Opus 5.5), backend operator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Domain knowledge template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/domain-knowledge.md
related: [data-model, pipeline, data, reconciliation, benchmark, plan]
---

# Relations

Which relations between records the Kulturpool data support, on what basis and how far each can be trusted, measured how. The relation set below is the model of the graph. The measures it rests on come from `python network/record_graph.py <sample>`; the network itself is built by `network/build.py` and the knowledge layer by `network/build_vault.py`. The JSON-LD shape of a relation, including place roles, record groups and correspondence between persons, is the Relation section of [data-model.md](data-model.md#relation).

## Relation set

The human operator adopted this set on 2026-11-30 ([plan.md](plan.md#decisions), Relations and persons), together with persons as graph entities joined through the GND URIs institutions deliver. `network/build.py` writes only the relations inside the set and counts the others in `summary.json` (`relation_set`); `--candidates` writes every candidate type for measuring. Themes and periods as graph entities are still open.

| Relation type | Into the graph | Reason |
|---|---|---|
| `kp:sameCreator` | yes | The only type that joins collections in volume. Across providers it rests on an authority URI the institution delivers, within a provider the label is enough. |
| `kp:correspondence` | yes, as a person-person edge | A directed proposal supported by catalogue names and title text. The initial survey counted about 29,600 pairs of catalogue labels in the Wienbibliothek (`distinct_person_pairs` in `data/network/survey.json`). |
| `kp:samePlace` | yes, below country or region level, for every role except publication and current place | Mixing in publication places inflates the cross-collection links about fourfold. Publication places stay a separate layer that never joins depicted places. The role reading is derived, see below. |
| `kp:partOf` | yes, as membership of a record in a group | It never crosses a provider and is a collection structure. Record pairs would only repeat the group. |
| `kp:sameCollectingEvent` | yes, for the specimens | It links about half of the OÖ Landes-Kultur specimens in small groups that have a clear meaning in the domain. |
| `kp:sameSubject` | within a provider only | Inside a provider specific subjects form the network, as the Graz Museum's streets and buildings show. Across providers the shared values are generic (Militär, Mann, Frau, Pferd), so a cross-collection subject link needs a rule that keeps only specific headings. |
| `kp:samePeriod` | no, not built | A decade joins tens of thousands of records across up to 22 providers. The time axis of the cube shows this without edges (principle 3 of [plan.md](plan.md#principles)). |
| `kp:references` | no | No reference points to another record of the holding. |
| `kp:sameDigitalObject` | no, as a relation | About 1,300 records from eight providers share an image with another record of the same provider, and no shared image crosses providers. It is better reported as a duplicate signal to the data profile. |

The stage-7 graph distinguishes more place roles than the measures below, which split only place and publication place. Place roles follow [plan.md](plan.md#places-and-time) (Place roles): publication place for Wienbibliothek and Franziskanerkloster Graz, `kp:place` for every other place without a documented role, and the roles the Akademie states in its labels. The build reads the `kp:samePlace` row as every role except `kp:publicationPlace` and `kp:currentPlace`, the holding location; this reading is a derived detail and not yet measured per role. On S2 nearly all place relations of the set carry the role `kp:place`, and a few dozen `kp:depictedPlace` or `kp:creationPlace`; the current counts are `relation_set.emitted` in `data/network/S2/summary.json` and the roles in `data/network/S2/relations.jsonl`. A place without granularity, an unresolved string entity, is kept, and with it some coarse names such as Lappland or Herzogtum Krain.

## How a relation arises

Two records are related when they share an entity that each of them names (a place, a person, a theme, a period), when one record states a link to the other, or when the records describe the same digital object. In the Kulturpool holding almost every relation is of the first kind. No record points at another record of the holding by identifier: where `isReferencedBy`, `isRelatedTo` or `relation` are filled (about 1,760 records), they point to external resources, `isPartOf` names a collection or a database, and no description cites another inventory number. Record-to-record relations are therefore derived, by a registered rule, from statements that each record carries on its own.

A shared key relates records only when it discriminates. A key that every record of a provider carries, such as the place Graz or the photographer of the series in the Graz Museum, links all records with all others and says nothing about any pair. The survey therefore separates hub keys from specific keys by the number of records sharing them (threshold `SPECIFIC` in `network/survey.py`, currently 50). Hubs stay entity nodes that records attach to. `network/build.py` expands a key shared by at most ten records into record pairs and a key shared by 11 to 50 records into one group with a membership relation per record.

## Candidate relation types

| Relation | Basis in the record | Where it occurs | Identity of the key | Assessment |
|---|---|---|---|---|
| Correspondence (person to person) | `creator` as a writer proxy and a name-like `subject` as a proposed addressee when the surname occurs in the title | Wienbibliothek im Rathaus | catalogue name string | directed candidate pairs supported by catalogue object IDs |
| Shared place subject | EDM concept URI whose label names a street, square, building or district | Graz Museum | institution URI, about half with GND | specific and dense below the district level; districts such as Graz-Innere Stadt are hubs |
| Shared theme | EDM concept URI or `subject` string | Graz Museum (URI), Wienbibliothek, other providers with subjects (string) | URI or string | useful for the specific themes; generic ones (Architektur, Mann, belebt) are hubs |
| Shared person as creator | `creator`, with an entity URI where the institution delivers one (GND for several providers) | all providers with creators | GND or institution URI, else string | the GND URI joins providers; strings are specific within a provider and ambiguous across providers |
| Same collecting event | matching collector and date key | OÖ Landes-Kultur specimens | collector string plus `dateMin` | candidate groups whose date precision needs checking |
| Same taxon genus | first word of the scientific name in the title | OÖ Landes-Kultur specimens | string rule on the title | a domain classification relation; large genera are hubs |
| Shared place of writing or publication | `spatial` string | Wienbibliothek and other providers with `spatial` | string, partly bracketed or placeholder | Wien and other cities are hubs; smaller places specific |
| Shared period | decade of `dateMin` where the span is at most ten years | all dated providers | derived by rule | weak as a link, since a decade holds thousands of records; not built, the cube's time axis shows time |
| Same digital object | identical `isShownBy` image | eight providers, led by OÖ Landes-Kultur, MAK, Albertina and Wienbibliothek, always within one provider | URL equality | rare and exact; several records describe one image or scan |
| Shared institution | `dataProvider` | every record | Kulturpool provider name | a grouping, held by the collection note; never expanded into pairs |
| Series and parts | numbering in the title (Nr., Heft, Bd., Teil) | Wienbibliothek, few | title rule | rare; the proof sheets of the journal *Die Fackel* are the clearest series |
| Explicit reference | `isReferencedBy`, record identifiers in text | none found | – | not supported by the surveyed data |

## Reliability

The reliability of a relation follows from how its key is identified, which field it comes from and who produced the statement.

- Entity URIs that are or link to an authority join records across providers without a reconciliation step: GND URIs for creators of several providers, the GND `exactMatch` on about half of the Graz Museum concepts, Iconclass notations. How many identifiers are shared across providers is counted in [data.md](data.md#entities-and-linking-fields). The build joins creators across providers only on such URIs; on S2 almost all are GND URIs, and two pairs, both for one Austrian painter of the early 20th century, join on a Getty ULAN URI. An institution's own URIs, such as the Graz Museum URNs, join records only within that institution.
- Catalogue strings are reliable within one provider, whose cataloguers apply one form of name. Across providers they are not, because the surveyed providers write names in different orders and forms. The survey finds a handful of creator strings shared by OÖ Landes-Kultur and the Wienbibliothek, and these are coincidences of short names such as Karl or Lang. String-only entities are therefore scoped per provider until an authority links them.
- Placeholders must never link records. The survey removes `unbekannt`, `Unbekannt`, `o.O.`, `[S.l.]`, `anonym` and similar values; `anonym` alone would otherwise join tens of thousands of OÖ specimens.
- The correspondence rule needs two fields to agree, the subject and the title. Most letters of the Wienbibliothek pass it; letters with an unknown addressee or a subject that is a topic fail and produce no edge.
- The Graz Museum's subject concepts are classified by the entity type of their GND `exactMatch` (rule `graz-gnd-entity-type`), read from the lobid records that pipeline stage 4 caches: a GND person becomes a person, a GND place a place, every other heading a theme. In the S2 build of 2026-11-30, 102 of 194 concepts carried a GND link, all of them cached. The authority type differs from the former label rule (`(Graz)` suffix, `Graz-` prefix) for four concepts, three persons (an actor, a mineralogist and the photographer of the series) and the river Mur. The concepts without a GND link, mostly streets such as Neutorgasse (Graz), keep the label rule `graz-place-subject` as a rule proposal. The graph gives the Mur the granularity `region`, so the relation set drops its place links like those of every region.

A relation over a shared key is a claim of the rule that matched the key, even when every statement it rests on comes from an institution, because no record says that it shares a creator, a place or a subject with another record. The build therefore counts the rule among what the relation rests on. Such a relation carries origin `rule`, or `llm-agent` when one of its statements was proposed by an LLM, and status `proposal`. The relation rules are registered in `schema/producers.py` (`RELATION_RULES`), each with the one relation type it may produce; the adapter rules that classify subject values before any relation exists, such as `graz-gnd-entity-type`, stay in the register of `network/build.py`. No relation rule is adopted as confirming, an exact match on an authority URI included; this is decided ([plan.md](plan.md#llm-and-benchmark), LLM judges, and principle 2 of [plan.md](plan.md#principles)), and LLM judges only estimate how often a rule holds ([benchmark.md](benchmark.md)). The correspondence edge is a rule's reading of creator, subject and title and is treated the same way. `kp:references` is the one exception, since the record itself names the other record, and it keeps origin `institution` and status `stated-by-source`.

Cross-collection relations are scarce in the institution metadata. The Graz Museum and the Wienbibliothek share a few dozen subject strings, mostly generic building and occupation terms, and one place. Links between collections will come from authority identifiers for persons and places and from the place statements of pipeline stage 4, which resolves place strings to GND, Wikidata or GeoNames ([pipeline.md](pipeline.md#stages), [reconciliation.md](reconciliation.md)).

## Dated Wienbibliothek correspondence in the full OPEN export

On 2026-12-01, the Wienbibliothek im Rathaus accounted for **166,012 OPEN records** in the local Kulturpool sample. The catalogue across all rights categories contained 168,157 distinct provider UUIDs, including 2,145 outside OPEN. Within OPEN, the network rule selected 141,346 records by the first word of the title, including postcards, telegrams and bundles of letters. Of these, 141,070 supplied a usable creator label. For 121,338 records, at least one other name-like subject had a surname occurring in the title. **109,478 distinct OPEN records** also had a closed primary catalogue date eligible with proposed dates switched off. Their dates had the role creation in 109,474 cases and publication in four. The remaining 11,860 matched OPEN records lacked an eligible primary date.

Among the 109,478 dated records, 101,412 supplied URIs in the `d-nb.info/gnd/` namespace at both ends of at least one candidate pair. For 97,328 records both URIs in a pair carried conventional numeric-style identifiers (digits, optional hyphens and possible final X). The source also supplies identifiers such as `M09H-11942` under the same prefix. These counts describe the supplied strings. Authority resolution and person identity remain to be checked. The rule yielded 29,084 distinct directed pairs of catalogue labels. In 664 records it found multiple recipient labels, including 568 with two or more recipients sharing a surname. In 78 records it found multiple writer labels. The surname match can occur anywhere in the title. The role and direction require separate evidence.

| Kulturpool object | Catalogue evidence | Reading |
|---|---|---|
| `5b62070b-786b-4059-990e-e6d8429d12b9` | “Brief von Bertha von Suttner an Heinrich Glücksmann”, created “01.06.1894” | The title states the direction. The creator and subject supply GND 118620126 and 116682256. |
| `dd456ab9-da68-488c-bb7f-fa0336c07d5b` | “Briefe an Josef und Josefa Swoboda”, 1831, creator Rudolf Swoboda | Both given names support the recipient roles. The plural title shows why one catalogue UUID can represent several letters. |
| `60018105-980f-4e90-88f0-446379536e38` | “Brief an Josef Keck und ... Pierer”, 1856, creator Joseph Anton von Sonnenthal | The title names two recipients. The second subject, “Pierer, ...”, leaves the given name open. |

The measurement reads the OPEN shard in `data/samples/S3`, checks that all its UUIDs occur in the corresponding all-rights shard in `data/samples_all/S3`, and verifies that the 770,175-row stage-three output contains each OPEN Wienbibliothek UUID exactly once, including rows with an empty primary span. The script reuses the network builder's label and title rules and the workspace date projection. Its JSON output includes the OPEN shard checksum, sample labels and identifiers, and the single contributing UUID for Suttner to Glücksmann in 1894. Each correspondence remains a rule proposal. The sample readings establish individual cases and give no estimate of the rule's precision. [Reproduce the measurement](../analysis/dated_correspondence.py).

### Participant claims and the counting unit

The dated cohort measures records that the rule can propose for review. A catalogue object should link to a correspondence item or bundle with a separate participation claim for each writer and addressee. A claim records the catalogue identity, supplied identifier if present, exact role evidence and review decision independently. A creator alone is a proposed writer. A name-like subject with a matching surname alone is a candidate addressee. Exact given names and the title syntax can supply additional evidence for direction. A supplied identifier qualifies as a source assertion about identity. Resolution against an authority and confirmation of the role have their own status.

The [four-case pilot](../analysis/correspondence_claim_examples.py) preserves eleven individual role proposals with source paths. It distinguishes the explicit direction of Suttner's letter, the two Swoboda addressees of a bundle, Keck's missing authority identifier and Pierer's incomplete name. A further control preserves the supplied identifier `M09H-3541` for Stefan Milow. The cases show three uncertainties that the export preserves. A catalogue creator may stand in for a writer, supplied labels may refer to the same person, and a bundle can represent an unknown number of individual letters.

A primary catalogue date may support a dated view of the records. A proposed sending date needs a separate event claim and evidence. Keep the four records dated by publication distinguishable from the 109,474 dated by creation. Where a person-to-person projection includes two recipients for one object, show two proposed relationships and count one catalogue object in cohort totals. A bundle contributes to the count of catalogue objects. Its number of individual letters remains open until the source supports it. The compared local full OPEN graphs were built without the correspondence relation layer. The pilot is a review artifact alongside those graphs.

The opt-in pipeline stage constructs the role review export with `python -m pipeline.run --source S3 --stage correspondence --offline`. It reads every OPEN input shard and looks for correspondence titles with explicit direction markers. A named participant must have a matching catalogue entry with a source path. A Wienbibliothek title can support a direct name match, a unique surname when the title gives only that surname, or a separately labelled creator proxy where the title omits the writer. Ambiguity between catalogue people with the same surname needs further title evidence. The directional title rule is narrower than the surname screen used for the dated cohort. A role proposal is retained even when the object lacks a date.

The stage writes a manifest (locally `data/spacetime/S3/correspondence-roles/manifest.json`) and a content-addressed, line-delimited JSON-LD claim file. Parse each claim line using the manifest's `@context`. Each `kp:EvidenceClaim` links to the catalogue object, the proposed role and its participant, a title selector and a separate participant selector, and the producing activity. The activity identifies the rule script by digest and refers to the hashed inputs. The supplied person identifier remains catalogue evidence. The validator reads back every exported claim against the frozen inputs and checks quote positions, source paths, claim IDs, the activity reference and proposal status. The manifest is updated after validation. The claims carry `kp:status: proposal`, and the manifest reports `reviewStatus: not-human-reviewed`. The current scope includes technical validation and retains these statuses for any future graph and workspace integration. [Decision register](plan.md#decisions); the full readback is written locally to `data/analysis/correspondence-export-readback.json`.

## First survey, 2026-11-30

`network/survey.py` surveyed the harvested search documents first and writes `data/network/survey.json`. The record graph measures below supersede its counts; its count of about 29,600 directed person pairs in the Wienbibliothek letters is the figure the relation set cites for `kp:correspondence`.

## Metadata Record Graphs

The candidates were measured as Metadata Record Graphs (Phillips, Zavalina and Tarver, 2019). Records are nodes, and two records share an undirected edge when they carry an exact-match value in the same element. One graph is built per candidate edge type, and each is measured twice, raw and after removing placeholders and generic values. The paper finds the number of unconnected nodes the easiest measure to read and reports an inverse relation between the standardised entropy of an element's values and the density of its graph (Phillips, Zavalina and Tarver, 2019, p. 56). `network/record_graph.py` computes the measures on the samples of [plan.md](plan.md) and writes `data/network/record_graph_<sample>.json` with the excluded values, the values that bridge providers and the degree histograms.

Deviations from the paper are deliberate and recorded in the script. URIs are compared after unifying http and https and dropping a trailing slash, because the same GND URI occurs in both forms. URIs containing `placeholder`, which the Wien Museum uses as record-local stand-ins, never link. The paper takes standardised entropy from earlier work without a formula (p. 51), so the script normalises Shannon entropy by the logarithm of the number of value instances, which gives 1 when every value occurs once and 0 for a single value.

The data profile shows the same picture from the identifiers: more than half of the creator and subject identifiers the institutions deliver recur within one collection, while only about one in twenty occurs in two collections. The counts, which equal the values the creator, subject and place URI graphs below count as bridging providers, and the figures of recurring identifiers and of vocabularies per collection are in [data.md](data.md#entities-and-linking-fields).

### Excluded values

- Placeholders are values that only say the value is missing: `o.O.`, `[S.l.]`, `[Ohne Ort]`, `unbekannt`, `Unbekannt`, `anonym`, `UNBEKANNT (Person)`, `UNBEKANNT (Organisation)`, `Salinenverwaltung (Jahr unbekannt)` and their variants. In S3 they are frequent enough to dominate a raw graph, above all `anonym` on about 69,000 OÖ Landes-Kultur specimens and `o.O.` on about 33,000 Wienbibliothek records.
- Generic values are values carried by at least a quarter of the records of one provider with at least ten records in the sample. This removes collection names such as `Fotografie`, `ZOBODAT`, `Graphische Sammlung` and `photography`, provider-constant places such as Graz for the Graz Museum, Vienna for the Gustav Mahler Gesellschaft and Rabensburg for its local museum, and provider-wide subjects such as `Porträt` in the Wien Museum or `Physiognomik` in the Österreichische Nationalbibliothek. The rule also removes a real person as creator, a German painter whose works make up so large a share of the Museum der Moderne Salzburg that he is a hub there. The complete lists per sample and edge type are in the JSON output.

### Degree distributions

Density, average degree, entropy and the degree histograms of every edge type are in `data/network/record_graph_<sample>.json`. For the subject and isPartOf graphs on S3, edges and density are upper bounds, because nodes in several large groups get the sum of the group sizes as degree to keep the computation tractable (`DEGREE_BUDGET` in the script). Unconnected nodes and components are exact. On S1 and S2 every provider is capped at 30 or 300 records, which inflates density within a provider and hides how large the real hubs are, so the samples serve to develop the method and S3 gives the counts.

![Degree distribution per edge type on S3](../network/figures/record_graph_S3_degree.png)

The degree plots (log-log, grey raw, blue filtered) show for creator, subject and place the long-tailed shape the paper reports for subject graphs. The isPartOf graph rises towards high degrees, the shape the paper attributes to values every record shares, and filtering removes most of it.

### Reading per edge type

- Explicit relations do not link records. `isRelatedTo`, `relation` and `isReferencedBy` occur in about 1,760 records, almost every value is unique (entropy 1.00), and none of the 910 distinct targets in S2 is the identifier, landing page or `sameAs` of another sampled record. They point to external resources such as ARCHE and the ÖNB catalogue. The candidate `kp:references` therefore has no basis in the current data.
- isPartOf is a grouping inside a provider. No filtered isPartOf value occurs in two providers, so the graph never crosses collections. It is better represented as `kp:partOf` from a record to a group (`kp:group/<id>`) than as record pairs.
- Creator is the strongest bridge between collections. After filtering, the creator label graph has 401 components that span providers, and 1,551 creator labels occur in more than one provider, led by three Viennese photographers of the 19th century and a Renaissance printmaker. Label identity splits persons by name form, since `Alt, Rudolf von` and `Rudolf von Alt` both bridge four providers as two different values. The GND URI unifies such forms (one GND identifier carries `Raffaello Santi`, `Raffael` and `Rafael`), so `kp:sameCreator` across providers should rest on the URI or on a reconciled person, and on the label only within a provider.
- Subject links are dense inside providers and generic across them. The labels and authority URIs that bridge providers are iconographic generalities, chiefly `Mann`, `Frau`, `Kind`, `Militär` and `Pferd`, with the GND headings for man and woman shared by four providers. A cross-collection subject relation would mostly join records that show a man or a horse. Inside a provider, specific subjects form the network, as the Graz Museum's streets and buildings show.
- Place labels bridge providers mostly at the level of cities and countries (Dresden, Deutschland, Venedig, Prag, Österreich). The pipeline takes the Wienbibliothek's places as publication places by a rule for this provider ([data.md](data.md#place-roles-per-provider)), so a shared place label often means a shared place of printing or writing and says little about what the objects show. Place URIs are rare, with about 11,000 records, and would bridge more once pipeline stage 4 resolves the labels to authorities. A place relation needs the place role and the granularity before it is drawn.
- After filtering, about a third of all records has no creator link, two thirds no subject link and four fifths no place link. Any network of the whole holding leaves most records isolated on at least one edge type, and only creator connects a majority.

## Measures per relation type

One table per candidate relation type, from `network/record_graph.py` on S2 and on S3, filtered variant. S2 and S3 are OPEN samples, so the measures cover the 770,175 OPEN records at most and have not been rerun on all records. Unconnected nodes count all records of the sample, so a record without the element is unconnected. A component spans providers when its records come from more than one institution, and a value counts as shared across providers when records of at least two institutions carry it. Each table closes with one real example from S3, the value that joins the most providers where one exists. URIs in the examples appear in their normalised form, with `http` where the records write `https`. The derived types follow the rules of `network/build.py`. The measures give the spatial values of the Wienbibliothek im Rathaus the role `kp:publicationPlace` and all others the general role `kp:place`. They predate the extension of the publication role to Franziskanerkloster Graz ([plan.md](plan.md#places-and-time), Place roles), whose few dozen OPEN records cannot change them noticeably. Periods take the decade of the first date field whose years lie at most ten years apart. Correspondence joins letters with the same sender and addressee, and a collecting event is one collector on one date in a Preserved Specimen record.

### `kp:sameCreator`

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| creator label | S2 | 2,357 | 6,441 (82%) | 46 | 35 | 37 |
| creator label | S3 | 526,297 | 259,717 (34%) | 208,169 | 401 | 1,551 |
| creator URI | S2 | 1,683 | 6,849 (87%) | 46 | 38 | 45 |
| creator URI | S3 | 308,640 | 469,491 (61%) | 133,993 | 323 | 1,457 |

Example (S3, creator label): `August Stauda` joins 3277 records from 4 provider(s), e.g. „Caritas“ (Kunstsammlungen der Akademie der bildenden Künste Wien, `f21a7f3f-9eba-4eb1-9efe-000bccd3a472`); „Wien, I. Ballhausplatz, Hofburg Kaiserspitalstrakt“ (Albertina, `af498950-a506-4652-a8ec-fb8647d19fe8`).

### `kp:sameSubject`

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| subject label | S2 | 2,353 | 5,818 (74%) | 1,560 | 10 | 140 |
| subject label | S3 | 288,102 | 486,154 (63%) | 158,390 | 11 | 1,486 |
| subject URI | S2 | 1,443 | 6,626 (84%) | 510 | 2 | 34 |
| subject URI | S3 | 257,804 | 514,381 (67%) | 103,126 | 4 | 705 |
| subject authority URI | S2 | 853 | 7,160 (91%) | 563 | 1 | 21 |
| subject authority URI | S3 | 154,223 | 617,792 (80%) | 31,017 | 5 | 495 |

Example (S3, subject label): `Militär` joins 6067 records from 7 provider(s), e.g. „Schörgelgasse 29 und 31, 1901“ (Graz Museum, `6cd8cb87-0f88-4160-8fdb-666150233f2d`); „Drehgriff“ (Musealverein Waidhofen/Ybbs, `f6b97846-2c65-4dd6-801e-8ac2ce65dcc5`).

### `kp:samePlace`

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| place label, all roles | S2 | 1,477 | 6,889 (87%) | 60 | 31 | 34 |
| place label, all roles | S3 | 146,921 | 626,601 (81%) | 60,255 | 215 | 503 |
| place label, role kp:place | S2 | 1,319 | 6,985 (89%) | 56 | 18 | 20 |
| place label, role kp:place | S3 | 69,245 | 701,984 (91%) | 18,593 | 56 | 118 |
| place label, role kp:publicationPlace | S2 | 168 | 7,803 (99%) | 16 | 0 | 0 |
| place label, role kp:publicationPlace | S3 | 81,698 | 690,962 (90%) | 44,020 | 0 | 0 |
| place URI, all roles | S2 | 393 | 7,587 (96%) | 23 | 2 | 2 |
| place URI, all roles | S3 | 11,298 | 759,496 (99%) | 7,075 | 24 | 81 |
| place URI, role kp:place | S2 | 382 | 7,599 (96%) | 23 | 1 | 1 |
| place URI, role kp:place | S3 | 5,175 | 765,503 (99%) | 909 | 4 | 4 |
| place URI, role kp:publicationPlace | S2 | 11 | 7,881 (100%) | 9 | 0 | 0 |
| place URI, role kp:publicationPlace | S3 | 6,123 | 764,209 (99%) | 5,849 | 0 | 0 |

Example (S3, role kp:place): `Deutschland` joins 1184 records from 5 provider(s), e.g. „Roller“ (Fahrradmuseum Ybbs, `44c6ee5c-7afd-4005-9f98-8d5aeb9b8822`); „Kinderbuch“ (Richard Simoncic-Museum, `53ed6bf0-1f99-4bea-a8b3-535110809882`).

### `kp:samePeriod`

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| decade of a span of at most ten years | S2 | 2,998 | 4,904 (62%) | 358 | 50 | 50 |
| decade of a span of at most ten years | S3 | 440,872 | 329,333 (43%) | 44,643 | 62 | 62 |

Example (S3, decade of a span of at most ten years): `1900s` joins 44643 records from 22 provider(s), e.g. „"Abend"“ (Kunstsammlungen der Akademie der bildenden Künste Wien, `a061d308-eebc-45d0-bf69-e0763416db33`); „Briefkuvert für das Manifest von Egon Schiele für die Neukunstgruppe 1909“ (Albertina, `ffe88536-959f-4db5-990f-35c6242f808b`).

### `kp:partOf`

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| isPartOf label | S2 | 869 | 7,032 (89%) | 77 | 0 | 0 |
| isPartOf label | S3 | 102,314 | 667,867 (87%) | 73,784 | 0 | 0 |

Example (S3, isPartOf label): `Sammlung Slunecko` joins 3 records from 1 provider(s), e.g. „Weinfläschchen“ (MAK - Museum für angewandte Kunst, Wien, `5c0ff265-da53-441b-ae45-2498a78117cc`); „Bottle“ (MAK - Museum für angewandte Kunst, Wien, `7c82137d-dbfd-4e3b-a1b0-9b90344f91d4`).

### `kp:references`

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| relation, isRelatedTo, isReferencedBy | S2 | 306 | 7,877 (100%) | 5 | 0 | 0 |
| relation, isRelatedTo, isReferencedBy | S3 | 1,760 | 769,941 (100%) | 5 | 0 | 0 |

Example (S3, relation, isRelatedTo, isReferencedBy): `http://www.gustav-mahler.org/libraryid/10471` joins 3 records from 1 provider(s), e.g. „Wiener Philharmoniker 1962/63, Sonderkonzert“ (Internationale Gustav Mahler Gesellschaft, `b85fdabe-4b67-4392-8f34-c26831a1c291`); „Wiener Philharmoniker 1962/63, Sonderkonzert“ (Internationale Gustav Mahler Gesellschaft, `8fe19243-422d-46d5-b3b4-684901e8d339`).

### `kp:correspondence`

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| same sender and addressee | S2 | 213 | 7,872 (100%) | 3 | 0 | 0 |
| same sender and addressee | S3 | 121,338 | 668,021 (87%) | 2,269 | 0 | 0 |

Example (S3, same sender and addressee): `A. Pichler's Witwe & Sohn -> Frankl, Ludwig August` joins 3 records from 1 provider(s), e.g. „Brief an Ludwig August Frankl von Hochwart“ (Wienbibliothek im Rathaus, `768366e8-1650-414b-951c-54edc210c061`); „Brief an Ludwig August Frankl von Hochwart“ (Wienbibliothek im Rathaus, `66865940-eba6-40f6-a83b-4a2cc2fec769`).

### `kp:sameCollectingEvent`

The [record graph](../network/record_graph.py) combines the creator label with the first nonempty `date` label for preserved specimens. The [survey](../network/survey.py) and [network build](../network/build.py) use `dateMin` from the harvested search documents. In the example below the label identifies a month. A shared collecting day remains unproven.

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| same creator and date labels | S2 | 180 | 7,886 (100%) | 2 | 0 | 0 |
| same creator and date labels | S3 | 110,867 | 678,470 (88%) | 123 | 0 | 0 |

Example (S3, same creator and date labels): `<collector> | 2010-07`, a private collector of recent specimens whose name is withheld here, joins 3 records from 1 provider(s), e.g. „Selaginella P.Beauv.“ (OÖ Landes-Kultur GmbH, `63b9d233-82a5-483f-992e-49b334574069`); „Selaginella P.Beauv.“ (OÖ Landes-Kultur GmbH, `e2694023-edbb-4340-a61d-80330d003f72`).

### `kp:sameDigitalObject`

| Edge | Sample | Records with value | Unconnected | Largest component | Components across providers | Values across providers |
|---|---|---|---|---|---|---|
| same isShownBy | S2 | 7,892 | 7,892 (100%) | 0 | 0 | 0 |
| same isShownBy | S3 | 770,175 | 768,846 (100%) | 13 | 0 | 0 |

Example (S3, same isShownBy): `http://mak-media.azureedge.net/l/1fceee91a08ff0cc6a83ecc807549a6d.jpg` joins 3 records from 1 provider(s), e.g. „Entwürfe zu Monogrammen“ (MAK - Museum für angewandte Kunst, Wien, `35b6a252-5ab6-4e16-9ef4-633b357aab74`); „Entwürfe zu Monogrammen“ (MAK - Museum für angewandte Kunst, Wien, `93c16f8e-d40c-4a54-9f6d-c8cd8195b70c`).

### Effect of the publication place role

Separating the roles removes most of what looked like cross-collection place links. With all roles together, place labels join 215 components across providers through 503 shared values. With the role `kp:place` alone, 56 components and 118 values remain, and the largest component shrinks from about 60,000 to about 18,600 records. The publication places of the Wienbibliothek form their own large component of about 44,000 records after Wien is removed as generic, and by definition none of it crosses a provider. A typical case is `Abazzia` (Opatija), which joins letters to a pianist and to a politician. The decision in [plan.md](plan.md#places-and-time) (Place roles) gives every spatial value of the Wienbibliothek, and of Franziskanerkloster Graz, the role `kp:publicationPlace`; for Wienbibliothek letters that value is read as the place of writing, for prints and books as the place of printing. The records do not state it. The remaining cross-provider place values are mostly countries and large cities (Deutschland, Dresden, Venedig, Österreich, Linz, Prag), so a place relation that joins collections needs a reconciled place at settlement level or finer, and a specific role where the provider's data show one.

## Open questions

- Whether the derived reading of `kp:samePlace` holds: every role except publication and current place, measured so far only for `kp:place`. A measurement per role on S2 and S3 would settle it.
- Whether themes and periods become graph entities. Until then `kp:sameSubject` relations whose key is an authority URI keep that URI as basis (about a hundred on S2 in the build of 2026-11-30). Persons are decided (Relation set above); until the pipeline emits them, their relations cite raw values in `kp:sourceValues`.
- A rule that keeps only specific subject headings would allow `kp:sameSubject` across providers; none is measured yet.

## Sources

Phillips, Mark E., Oksana L. Zavalina and Hannah Tarver (2019). Using Metadata Record Graphs to Understand Digital Library Metadata. In: DC-2019, Proceedings of the International Conference on Dublin Core and Metadata Applications, Seoul, 49–58, published online 2020. https://doi.org/10.23106/dcmi.952141695. The PDF from https://dcpapers-data.dublincore.org/articles/dcmi-2019/952141695/files/dcmi-952141695.pdf was read in full on 2026-11-30 from a text extraction (pypdf) of all ten pages; the method stands on pp. 50–51, the standardised entropy without formula on p. 51, and the two findings cited above on p. 56.
