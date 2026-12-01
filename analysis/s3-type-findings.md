# Unclassified objects in the S3 OPEN workspace

Of 770,175 Kulturpool objects from 35 holding institutions, 272,675 (35.4%) have only the workspace type `undetermined`. Albertina (70,434), Wien Museum (70,095) and MAK (64,691) together account for 205,220, or 75.3% of the residual. Three institutions have zero residual objects. The counts apply to workspace build `3d8a330607a84fb572449d00`, mapping version 1.

## Raw export and workspace

Joining every OPEN object in the nightly archive to the workspace detail shards by Kulturpool UUID reproduced all 770,175 provider assignments. On every UUID the set of normalized `aggregatedCHO.dcType` and `aggregatedCHO.edmType` values matched the corresponding `rawTypes` field/value pairs. The normalizer flattens preferred labels and identifiers, discards empty strings and deduplicates values. Language tags, concept nesting, repetitions and original order lie outside this equality test.

The raw export also supplies `aggregatedCHO.hasType` on 8,882 residual objects. The workspace exports no corresponding type field. The raw `aggregatedCHO.type` identifies the EDM node class. A field named “type” at this level therefore has a different function from a museum's object-type assertion.

| Institution | Raw hasType evidence | Residual objects | Interpretation |
|---|---|---:|---|
| Keltenmuseum Hallein | AAT 300034787, “Architekturzeichnung” | 1,939 | Candidate for drawing. “Dachprofil zum Werkgadentrakt für Ziegeleindekung” provides a concrete example. |
| Keltenmuseum Hallein | AAT 300026030, “Dokument (Objektgattung)” | 219 | “Wochen- und Schlussbericht” identifies a report. A general document genre cannot establish letter or book. |
| Salzburg Museum | AAT 300234110, “archäologisches Objekt” | 3,814 | Broad archaeological category. The example is “Kleingerät (Gerät)”. |
| Salzburg Museum | AAT 300054419, “numismatics” | 2,910 | The example “Siegelstempel / Petschaft, Elise Tomaselli (?)” illustrates the danger of assigning coin to every record in a discipline. |

## Missing and broad terms

The raw dcType key is absent on 48,185 residual objects. Another 1,813 supply an array containing an empty string. Together these make 49,998 with no usable dc:type, including 44,318 at Wien Museum. A further 9,613 supply only terms in the audit's explicit generic list, including “Museumsobjekt” and “Historisches Artefakt”. The remaining 213,064 carry another value. This last group includes broad categories such as “Grafik” and terms for objects outside the ten substantive workspace types. Generic here is a reproducible lower bound under a narrow vocabulary. An EDM media category can coexist with any of the three outcomes.

## Exact mapping proposals

Match the exact field and institution before considering the following assignments. The counts describe new coverage among residual UUIDs. Expert review still needs to decide whether drawings in a sketchbook and photographic negatives belong under the project's definitions.

| Institution and source | Proposed target | Residual objects | Example UUID |
|---|---|---:|---|
| MAK, dc:type “Ornamentstich” or “ornamental engraving” | print | 9,004 unique | 3445408f-2501-4e47-9837-a1fdb998ff9e |
| MAK, dc:type AAT URI ending in 300069413 or 300073488, with labels “design drawings” and “pattern drawings” | drawing | 8,475 unique | b752182d-694e-42d6-9bb3-27fb846041fb |
| Wien Museum, dc:type “Architektur Handzeichnungen” | drawing | 1,602 | 56a62747-f9b8-41b7-a05a-b4ca23a0963a |
| Wien Museum, dc:type “Negative” or “negative” | photo, conditional on inclusion of negatives | 2,933 unique | 1f525b25-8227-475d-82bc-e4e5f1ea50de |
| Keltenmuseum Hallein, raw hasType URI http://vocab.getty.edu/aat/300034787 | drawing | 1,939 | 7894e1cd-14b4-4973-a70b-d7d0bb494d5b |

Use the full AAT URIs in the QA tables. The MAK drawing terms occur on 6,096 and 3,732 objects respectively, with 1,353 in both sets. The example “1. Skizzenbuch von Wilhelm Hermann Haarstrick” carries both terms. The proposed rules together touch 23,953 distinct objects (8.8% of the residual), including 1,939 that require the raw hasType field. This figure estimates reach. Precision requires review. Before integration, also replay against already classified records to assess additional labels and conflicts.

## Cases requiring a cataloguing decision

- Albertina supplies “Klebebandseite” on 65,489 objects. “Heilige Familie” (ffff25c6-f0b0-4a75-872d-5c5578cd9e14) names a subject, while the supplied type describes an album page. Neither identifies the technique of the mounted work.
- Wien Museum supplies “Fotoalben” and “photo albums” on 3,175 objects. The record titled “Theater (Originaltitel)” (a5457ac4-b13b-4c4e-ae83-dbe8a783bdf9) requires a policy for albums and their constituent photographs. Its two labels translate the same type.
- Österreichische Nationalbibliothek supplies “Grafik” on 11,651 residual objects, including “Lavaters Handschrift” (f77a218a-7478-44af-95d2-16f26c245a7e). Assigning print to the whole term would make an unsupported claim about technique.
- READ-COOP supplies “Verwaltungsdokument zum Franziszeischen Kataster (1817-1861)” on 6,157 objects. A cadastral context alone cannot distinguish a map from an administrative document. Retaining an explicit out-of-vocabulary outcome preserves this distinction.

## Reproduction and tables

Run `python -m analysis.s3_type_audit` from the repository root with the frozen nightly archive and the S3 workspace in their project locations. The audit checks archive membership and collection identity in both directions. The CSVs count distinct objects per value, so counts across translations, identifiers or other co-occurring terms can overlap. The example is the first matching record in archive order.

The local output directory `data/site/qa/s3-type-audit/` contains the input digests and counts in `summary.json`, all 35 institutional denominators in `institutions.csv`, source literals with examples in `original-values.csv`, and exact co-occurrences in `dc-combinations.csv`. The latter two tables describe the normalized source fields on residual objects. Raw evidence for the additional field is in `has-type.csv`. Empty and absent raw shapes are in `missing-shapes.csv`; `differences.csv` enumerates normalized field/value disagreements on the entire workspace. The evaluation design is in [the pilot protocol](s3-type-pilot.md).

Metadata from Kulturpool (CC0) and the holding institutions. The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at). Atzenhofer-Baumgartner et al. (2026), *Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at*, arXiv:2609.10552.
