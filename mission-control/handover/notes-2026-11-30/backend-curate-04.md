# CURATE-04: fold into the DISTILL commit (data.md distil, part 2)

- case-catalogue.md must exist before the commit; the catalogue agent writes it. data.md:381, benchmark.md:18,27 and lanes.md:54,93 already reference it.
- data.md:
  - :87 and the :298–310 role table: mark the column as an observation and link plan.md › Place roles;
  - :143–158 time-role proposal: mark as replaced by data-model.md;
  - :3 says the figures cover OPEN records, then gives 2.66 M: fix;
  - :414–416 cites the deleted explore_*.py: fold the findings in and drop the section;
  - :7, :245, :331: derived details belong to the journal "Details derived from the principles", not plan.md Principles;
  - :164 z-axis recommendation is decided: mark it;
  - add links to data-model, pipeline, reconciliation, relations and benchmark;
  - add front matter;
  - retitle "Decision inputs" (or drop it, as DISTILL says).
- Duplicates: one owner, the others link.

  | Fact | Owner |
  |---|---|
  | Wrong provider URIs | reconciliation.md |
  | The 17 extra OPEN records; the five largest providers | data.md |
  | OÖ CC0 aggregation with CC BY-NC image | data.md › Rights |
  | 874 InC (open question) | api.md |
  | Export size | api.md |
  | Run commands | pipeline.md (lanes.md links) |
  | Gazetteer precision 45/50 | pipeline.md |
  | Region rule 25/29 | reconciliation.md |

  Name the analysis gazetteer (69 %) as a DATA-03 instrument, distinct from rule:gazetteer-text.
- pipeline.md:43: stage 4 input "person labels" does not exist in reconcile.py; drop it or mark it as later. Add links to relations.md (stage 6) and data.md.
- relations.md:
  - :41 counts (971 of 2,018) do not match data/network/S2/summary.json (1,920 samePlace, 30 depicted): recount or point to summary.json;
  - the section rename to "Relation set" breaks lanes.md:39;
  - :115, :120, :221: align place roles with plan.md (incl. Franziskanerkloster), replace "spacetime stage", and state that the S3 measures are OPEN-only;
  - the identifier counts and figures 11 and 03 are owned by data.md.
- reconciliation.md:
  - :23: the decision is the human operator's (plan.md › Reconciliation of all places); RECON-01 implements it;
  - :35: the map box cites the superseded Central Europe row; use the Europe map, and check whether lon −25…45 covers the whole of Europe;
  - :39–44: the rest reasons are the target; name today's reason codes from reconcile.py (fix3b reports them).
- benchmark.md:
  - rule values get two judges, LLM values one (the other model); report the limit;
  - "about 20 records per case group" refers to the aggregated benchmark groups, not the 68,653 catalogue groups;
  - align P3/P4 scope with the catalogue;
  - list qwen3-reranker-4b as a model alternative, not a rule;
  - mark fixture paths as planned;
  - add links.
- lanes.md BACKEND-01: fix the report claims and the "none open" lines.
- network/build.py status string about confirming the set: fix3b handles it.
