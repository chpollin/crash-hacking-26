# REVIEW-C36 (orchestrator → backend), received 2026-11-30

Blockers B1, B2, B4 for LLM-01 were passed to the LLM-01 builder. The doc corrections below go to the doc-fix agent (data.md, case-catalogue.md, reconciliation.md); B5–B7 to the curation round after LLM-01.

- case-catalogue.md: C1 :113 959,089→959,101; C2 :36 82,947 = temporal 46,142 + date 36,801 + created 4, Freud coverage:timespan 5,564 separate; C3 :66 qualifier list also nahe, Gegend, Raum, zwischen, vermutlich, u.a.; "MQ Raum D" (750) misclassified into P1 — name it; C4 :111 "547,026 of 547,048" (22 placeholders); C5 :90,:146 "checked by hand" → agentic review; C6 :64-65 rule:holding-institution and rule:identifier-not-place are proposed rules (not in producers.py); C7 link reconciliation.md #cascade, #open-cases-by-reason, related; C8 :138 3,296 and 2,435 count groups not values; name "<private person named in a currentLocation value>" at :111 → role.
- reconciliation.md: R1 :71 recontest ran on S3 (770,175 OPEN records, 223,015 spatial values); R2 :38 GND/Wikidata comparison exists only in recontest.py → planned for stage 4; R3 :63,:67 "Judged precision" → agentic review; R4 link case-catalogue#case-groups-per-prompt, related; R5 P4 case list owned here, benchmark.md links; R6 pipeline/reconcile.py:1393 comment "confirms" → proposal (curation round).
- data.md: D1 two meanings of OPEN (aggregation edmRights vs image class) — separate terms; D2–D4 :161-163, :187-189, :280 bind generalisations to agentic samples of 30–40, 84.6 % an estimate; D5 :199/:207 14,505 vs 10,448 distinct labels: name base sets; D6 place roles (:91, :215) and time-axis decision → link plan.md; D7 "collections" vs "providers", explain DATA-03.
- benchmark.md: B5/B6 link case-catalogue#classes and plan.md; B7 reranker role differs from reconciliation.md:100, keep in one place; ask orchestrator whether register row.

# UI-REVIEW-01, data part (orchestrator, 2026-11-30)
1. gazetteer-text span offsets shifted (93efb5ee MAK "n Dresd" 173–180, Dresden at 175; also 712786bc, 47bfd6fc, 0f8e0a27, 761aa9ee): fix offsets; extend verbatim/oa:exact check to rule values, stage 7 refuses. → curation round (named change)
2. chained rights URIs (41 records, 13 placed, e.g. 332ed1f7 ".../zero/1.0/deed.dehttps%3A//..."): split in normalise.py like scripts/sample.py; stage-7 check refuses chained. → curation round (named change)
3. Wien within ['Österreich'] lacks Land level; ~700 records merge into Österreich at "Land" level; districts never on region level beside Steiermark (Bezirk Melk). → next pipeline round
4. placement choice: "Ort aus Text" beats institution kp:depictedPlace with link (078a85c2 Algeciras, 3 cases): prefer institution statement when it resolves. → next pipeline round
5. confirm every placed record carries kp:placementLink and producer readable from the link statement (frontend fixes exporter).

# Orchestrator decisions on the state report (2026-11-30), for the curation round
(a) delete harvest_to_records (network/build.py) and helpers; repoint build_vault --network default to the graph-based network; move tests to the graph path or drop them.
(b) drop the four unemitted granularity rules from the register; state the deterministic derivation of kp:granularity (from the authority record's type) in pipeline.md.
(c) INDEX OPEN done by orchestrator (5913344).
(d) keep quoted historical names in values; roles for names in prose (Schiele, Slevogt, "Mahler" → Gesellschaft der Musikfreunde?/check).
Order: LLM-01 commit → curation commit → lanes.md handover; send hashes.

# Next pipeline round, from frontend via orchestrator
- Wien exists twice in S2 (GND Wien and GeoNames Vienna), counted twice: merge via sameAs like the 8a5f526 parallel-hierarchy merge; test that the eight known multi-entity names stay distinct while Wien collapses to one. Goes with item 3 (Wien Land level).

# Curation round, named change from contract 3cf5562 (data-model.md › Record)
- records carry kp:edmType (edm:type as delivered: IMAGE, TEXT, SOUND, VIDEO, 3D, or null; normalised only in case) and kp:dcType (list of dc:type values verbatim). No statement. Stage-7 check: kp:edmType in EDM values or null. Rebuild S2; tell frontend and orchestrator.
