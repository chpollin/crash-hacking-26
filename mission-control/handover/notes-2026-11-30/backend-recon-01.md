# RECON-01 (approved by the human operator), after the relations commit, using the case catalogue

1. Reconcile by LABEL, not by record:
   - take all distinct place values over data/samples_all, each with frequency, providers, field and whether an institution authority URI is present;
   - resolve each label once and apply the result to every record carrying it;
   - cache every answer; lobid and Wikidata within their limits, sequential.
2. One fixed cascade. Every label is logged with the tier that resolved it, or the reason it did not:
   1. institution authority link
   2. GND exact unique
   3. region rule: Land named in the text → provider's Land → Austria (not for publication places) → map extent
   4. Wikidata, for missing coordinates and agreement
   5. rest

   Reasons for the rest:
   - ambiguous (with its candidates)
   - not found
   - compound label ("Graz, Leibnitz und Umgebung", "Wien; Graz")
   - historical or foreign name (Pressburg, Laibach, Konstantinopel)
   - placeholder
3. RECONCILIATION REPORT, regenerated on every run, as a section in knowledge/pipeline.md plus JSON in data/spacetime/recon/ for the frontend. It reports:
   - the resolved share, by labels and weighted by records;
   - the share per cascade tier;
   - shares per provider and per granularity;
   - GND–Wikidata agreement;
   - the rest by reason;
   - precision per tier on a sample (agentic review now, the operator's gold standard later).
4. LLM only for the rest. Each task is a benchmark case group, scored against its rule alternative:
   - split compound labels;
   - map historical or foreign names to a current name, with the coordinate still from the authority;
   - choose among candidates with context (P4, against the region rule and qwen3-reranker-4b);
   - places in free text (P1).
5. In the graph:
   - the tier or kind of each link as the kp:producer of the sameAs (already there);
   - kp:placementRuleKind;
   - the GND–Wikidata disagreement as a flag the frontend can show. That is a new field: agree it with the orchestrator for data-model.md.

Cleanup approved: delete network/figures/record_graph_S0/S1/S2 PNGs and keep S3, which relations.md cites.

Order: follow-up round → relations commit → RECON-01 (needs the case catalogue) → STORE-01 → PROV-01 in REFACTOR-01 → LLM-01/BENCH-01. Gather into few commits.
