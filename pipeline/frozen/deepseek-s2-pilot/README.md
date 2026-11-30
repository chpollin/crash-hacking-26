# DeepSeek S2 pilot

DeepSeek V4.1 Flash answered one request for five S2 Kulturpool records on 2026-11-30. The run `p12-v1-deepseek-v4.1-flash-S2-demo-f8c434af` yielded 24 values that passed the verbatim span check. The cache preserves the response shared by all five records and the parsed values for each record. `sample.jsonl` holds the benchmark inputs and `run.json` holds the checked claims and request measurements.

The study review in `review.json` withholds one proposed creation date from placement on the primary timeline. The calendar title names the year it covers. Its proposed date stays in the graph as a supplementary span. The review is an agentic source reading. All Large Language Model (LLM) values retain the status `proposal`.

## Replay

Run these commands from the repository root after stages 1 to 4 have produced `data/spacetime/S2`. The graph merge also reads the existing `data/network/S2` relation output if present. The [pipeline run order](../../../knowledge/pipeline.md#running) explains how to rebuild it.

```sh
python -m pipeline.run --source S2 --stage extract,build,report --offline --llm-replay pipeline/frozen/deepseek-s2-pilot
python site/build_site_data.py --graph data/graph/S2 --out site/data
python site/build_model_records.py --graph data/graph/S2 --out site/data --pilot pipeline/frozen/deepseek-s2-pilot
```

Stage 5 checks each archived input against the current S2 benchmark pool, then verifies the cached answers through the benchmark’s span checker. The graph adds four proposed primary places. Three have an institution-supplied date and appear on the timeline. The five pilot records retain their Kulturpool identifiers and holding institution attribution.

## Archive identity

The SHA-256 digests use the repository’s `canonical_json`. The sample digest treats the JSON Lines records as an array. The cache digest treats the response files as an array ordered by filename.

| Data | SHA-256 |
| --- | --- |
| Sample | `7560fc4a3fe93fa55038d99e538f446004963ae60031d19eed804e75269940b2` |
| Run | `cdaebc532f32f1e7d5fcffb83b35ca44a810ea0ab8d9643b313780daa53bc49f` |
| Review | `a68b520179f09ec86b1b5b5cf5231e7e33514d7a5f5657ad2ed43dd05347f86d` |
| Cache responses | `4e50eea6a2241cfb19e917a0c961d3cc49966e364d4d0b55d11ad3ba664a0dde` |

The input metadata are from Kulturpool and the holding institutions under CC0. The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at). [Cluster paper by Atzenhofer-Baumgartner et al. (2026)](https://arxiv.org/abs/2609.10552)
