# BENCH-01 (decided, plan.md › Decisions, 048fbba), merged with LLM-01, after fix round 2

The analysis/, knowledge/data.md and knowledge/figures/ paths need the merge: wait for "merge ready" and the orchestrator's operators.md update.

1. CASE CATALOGUE. A deterministic inventory of all date and place values over data/samples_all (2,662,345 records), with no API and no LLM.
   - Reduce each value to a pattern signature. Digits become 9 and letter runs become A. Signal words are kept: um, ca., nach, vor, Jh., v. Chr., Entwurf, Ausführung, Vorlage, o. J., brackets, ?.
   - Group by signature × field × provider, with counts and 3–5 real examples per group.
   - For place values, also group by whether an authority URI is present, by hierarchy separators and by qualifiers.
   - Give each case group a proposal: a rule (existing or to write), an LLM prompt (P1–P5), placeholder, or discard.
   - Output: a script in analysis/, a section "Case catalogue" in knowledge/data.md, and a machine-readable table in knowledge/figures/ or data/analysis/.
   - REPORT FIRST, before the prompts.
2. PROMPTS:
   - P1: places in text.
   - P2: times in text.
   - P1+2: places and times combined.
   - P3: the role of a place field.
   - P4: choice among authority candidates, compared with qwen3-reranker-4b and the provider-region rule.
   - P5: complex date strings.
   Each prompt has few-shot examples from its case group, a JSON schema and the verbatim rule. Each also carries `concerns` (object | depicted_object | person | provenance) and roles including acquisition, birth and death (data-model.md). Thinking is off via chat_template_kwargs {"thinking": false}; with thinking on, the model used up 4,000 max_tokens without answering. The orchestrator's trial is in C:\Users\chris\AppData\Local\Temp\claude\0472003a34cfccb6\a6290587-fbba-4c35-9839-1fbe58c7a868\scratchpad\trial.py and trial_out.jsonld. It missed "Türkischer Tempel" as a building, so the prompts need inflected building examples.
3. BENCHMARK:
   - Sample about 20 records per LLM case group, spread over providers, into tests/fixtures/benchmark/sample.jsonl for the operator's annotation. The gold format is in data-model.md › Gold standard.
   - A run is prompt version × model (deepseek-v4.1-flash, glm-5.3-flash) × setting, frozen.
   - Scores per case group: verbatim hit rate; precision and recall on kind + verbatim + concerns + role; model agreement; tokens per record.
   - The output JSON feeds frontend's LLM-Labor view; agree the file shape with frontend.
4. PLACEMENT RULE: only values with concerns=object (or depictedPlace with depicted_object) may become kp:placedBy, and the same holds for time spans. LLM verbatim dates are converted to EDTF by rule.
5. Also decided:
   - Reproductions are placed by the print date.
   - Place roles follow plan.md.
   - The relation set follows the relations.md Recommendation.
   - Persons become graph entities joined through GND URIs: emit kp:person statements so that kp:sourceValues falls away.

FILE SHAPES agreed with frontend (LAB-01):
- tests/fixtures/benchmark/sample.jsonl: one line per record, {record, caseGroup, title, description, fields{}}. It holds every text a span can point into.
- data/benchmark/runs/<runId>.json: {run, promptVersion, promptHash, model, setting{temperature, seed}, createdAt, items[], perRecord[], scores[]}.
  - items[]: {record, kind place|time, verbatim, sourceField, span [s,e] (character offsets into the sample field text), concerns, role, granularity, authority, verbatimOk, producer, status:"proposal", edtf (time only)}.
  - perRecord[]: {record, tokensIn, tokensOut, ms}.
  - scores[]: {caseGroup, verbatimHitRate, precision, recall, tokensPerRecord, n}, with NO agreement.
- data/benchmark/runs/index.json: lists the run files, plus comparisons[] {runs:[a,b], promptVersion, perCaseGroup[{caseGroup, agreement, n}]}. Agreement is per model pair; a case group with one model gets no entry.
- Committed small set in tests/fixtures/benchmark/runs/ (3–5 records, 2 runs, 1 comparison), with gold.jsonl as in data-model.md.
- data/benchmark/ is a new backend path: confirm with the orchestrator.

P4 CASE GROUP, set by the orchestrator: the 82 GND/Wikidata disagreements from recontest (data/spacetime/recontest/labels.jsonl), plus München, Weimar, Marburg/Maribor and the comma-joined labels (READ-COOP, Künstlerhaus-Archiv). Compare the region rule, qwen3-reranker-4b and the P4 prompt. data/benchmark/ is now in the backend paths.

CHANGE (decided, plan.md › LLM judges): there is no human gold standard; LLM judges replace it.
- glm judges deepseek and vice versa; rule values are judged by both; two judges per item.
- Verdicts are supported / unsupported / contradicted, with a quoted evidence span that is verbatim-checked.
- Judge runs are recorded like any LLM run, as prov:Plan and prov:Activity.
- Labelled "LLM-Urteil"; verdicts confirm nothing.
- Files: data/benchmark/judgements/<runId>.json; gold.jsonl is gone.
- benchmark.md is updated; frontend is told.

Order: report the case catalogue → prompts → the benchmark sample for annotation.
