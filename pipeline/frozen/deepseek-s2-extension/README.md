# DeepSeek S2 extension

DeepSeek V4.1 Flash answered all ten Kulturpool records in one request on 2026-11-30. The purposive sample covers the Albertina, Jüdisches Museum der Stadt Wien, MAK, Österreichische Nationalbibliothek and Wien Museum. All ten records had an institution-supplied date and lacked a primary placement in the S2 graph used for selection. Titles naming places were chosen to test both potential placements and place references that concern a different object or belong to a quoted work title.

All 31 returned claims passed the verbatim span check. The [frozen run](run.json) records the checked claims and settings, [requests.json](requests.json) records the request measurements and `cache/` preserves the raw response. The [agentic review](review.json) withholds five place claims from the graph. Its reasons remain visible alongside the original proposals. The combined DeepSeek replay increased primary LLM placements from four to eleven and retained the institutional dates. The added placements include Rome as the depicted place of the Albertina drawing of the Theatre of Marcellus and Vienna as the publication place of the Wien Museum print depicting a façade in Pilsen.

Replay both archives from the repository root after stages 1 to 4 have prepared S2. The graph build reads the existing S2 relations when available. See the [pipeline run order](../../../knowledge/pipeline.md#running).

```sh
python -m pipeline.run --source S2 --stage extract,build,report --offline --llm-replay pipeline/frozen/deepseek-s2-pilot --llm-replay pipeline/frozen/deepseek-s2-extension
python site/build_site_data.py --graph data/graph/S2 --out site/data
python site/build_model_records.py --graph data/graph/S2 --out site/data --pilot pipeline/frozen/deepseek-s2-pilot --pilot pipeline/frozen/deepseek-s2-extension
```

The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at). See [Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at](https://arxiv.org/abs/2609.10552).
