# Date evidence and provider selection in the December Kulturpool export

The Kulturpool archive of 8 December 2026 contains 2,662,452 records under 178 provider labels. Selecting Public Domain Mark or CC0 at aggregation level retains 770,282 records under 36 labels (S3). Counts refer to catalogue records. Provider labels can cover groups of institutions. The November search harvest is outside this comparison.

The comparison weights each provider’s full-export proportion by its share of S3 records and sums the weighted proportions. A provider absent from S3 has weight zero. This descriptive calculation holds the rates within each provider fixed. It cannot establish why particular records received particular rights statements.

The share of records labelled IMAGE in edmType rises from 55.73% in the export to 76.62% in S3. Reweighting alone gives 73.77%. The export also contains 4,848 records labelled 3D, 4,184 VIDEO and 86 SOUND. S3 contains only IMAGE and TEXT.

A non-placeholder spatial label occurs in 951,218 records (35.73%) in the export and 204,480 (26.55%) in S3. The reweighted rate is 28.78%. This measure excludes coverage and currentLocation. The later [field use analysis](../knowledge/field-use-analysis.md) also reads coverage and the labels of makers and therefore reports a higher share. A label does not establish a coordinate or the role of a place.

The profile checks HTTP and HTTPS strings in spatial, creator, subject and dcType against the eight vocabulary patterns in analysis/eda.py. GeoNames occurs in 118,169 records in the export and 2,030 in S3. The respective rates are 4.44% and 0.26%, with 0.27% after reweighting. Wikidata occurs in 107,558 records in the export and 1,241 in S3. URI matches do not establish that the identifiers resolve or that the links describe places.

The December four-digit year heuristic finds a match in 80.82% of the export and 80.63% of S3. The earlier November measure counted a parsed search interval or a candidate date string. The two measures cannot be used to calculate change over time.

At least two of created, date, issued and temporal have a nonblank label in 224,546 records (8.43%) in the export and 22,915 (2.97%) in S3. With the full-export field rates and the S3 provider weights, the calculated share is 3.18%.

For each field the comparison uses the set of trimmed labels returned by eda.values_of. This projection prefers a German label for named entities. Of the 224,546 records with multiple fields, 41,801 have identical label sets. Of the remainder, 40,005 lack a four-digit year in at least one field, 113,443 have equal year sets, 18,662 have different sets with a common year and 10,635 have no year in common. This test compares numerals. It does not expand ranges or decide whether events coincide.

In the S3 files of the Salzburg Museum (6,724 records) and Keltenmuseum Hallein (2,158), date and temporal have identical arrays throughout, including blank labels. For 2,907 and 1,443 records respectively, the graph assigns creation to date and depicted to temporal. The two role labels alone provide no independent evidence for two events.

Every one of the 6,157 READ-COOP SCE records in S3 pairs a date with a temporal range starting in that year. All 2,299 records with a Carinthian region label have 1822 and 1822–1828. The 3,697 Tyrol and 161 Vorarlberg records have 1855 and 1855–1861. The graph takes the single year as the primary creation date throughout. This distribution alone cannot establish when each document was produced.

For Kulturpool record 2b92ab29-42fc-457a-8160-b54a70981025, the cadastral protocol for Kulm, the local Explore search on 12 December displayed 1822. The detail showed “Created”, “1822”, “From the institution” and the period 1822–1828. The source supplies date and temporal. The pipeline assigns the creation role. The workspace records the catalogue origin and the rule used for normalisation separately.

In Wien Museum record 517782 the year of the watercolour in the title matches created (1896), while date reads “um 1900”. In record 972676 the dates of the plan in the title match date (1898–1899), while created reads “um 2000”. These two reproductions give no reliable field order for identifying the year mentioned in the title. The production dates of the copies remain open.

Among records with a detected year and no label in the four date fields, the MAK accounts for 230,386 and the Technisches Museum Wien for 36,316 of 266,704 cases. In the latter museum’s record 80ea41cb-6776-4724-ba76-b50ec2d10c33, coverage reads 1992–1993. The description dates the laptop model’s appearance to 1992. It leaves the production year of this unit open.

The Kunstsammlungen der Akademie der bildenden Künste Wien supply six S3 records with two German role prefixes in created. All six have the date gap unreadable in the local graph. In bff0a72d-f79e-498e-b020-d946de030371 the photograph is dated 1881–1919 and the original around 1650. The label unreadable describes a processing outcome. The catalogue explicitly dates both.

Run `python -m analysis.date_selection`, `python -m analysis.date_pairs` and `python -m analysis.academy_dates` at CRASH commit cf4a07ea58778936d1f0ca9e9a039926ff70eee4. Use the export with SHA-256 `22dd20b1ed81c4b3c6376ce710f48d7bcedd6e0efd75e64b9cdbdd55e2932f4c`, its sample statistics, S3 files and local graph. The selected providers were joined on Kulturpool ID. Search the local workspace build `ced31085697fc0346ea94570` for “Bauparzellenprotokoll der Gemeinde Kulm”. Compare the original fields, the graph roles and `site/workspace_evidence.py` with the displayed detail. No external catalogue or image was used to confirm an individual object date.
