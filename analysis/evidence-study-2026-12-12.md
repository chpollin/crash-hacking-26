# CRASH evidence study, 12 December 2026

## Question and scope

Can a reader distinguish an institution’s wording from a project role and a link on a shared place node? This is a technical pilot of the [planned comparison](../knowledge/plan.md#interface-experiment). The four purposively selected cases exercise different problems. They cannot estimate error rates in the collection. The existing Explore card remains the reference. No public page changes.

## Reproduction and acceptance

1. **Composition.** Reproduce the [December selection](date-evidence-2026-12-12.md) with the archived export, requiring the same SHA-256 and exact record totals per provider. The earlier full runs agreed. The archive digest was checked again in this pilot. The 2,662,452 records under 178 provider labels yield 770,282 under 36 after the aggregation rights filter.
2. **Description.** Join each case by Kulturpool ID across raw S3, graph and detail pack. Require the displayed year and its role to agree with the graph, and inspect the original labels independently. A production date inferred solely from the Kulm interval fails the scholarly check even if the screen reproduces the mapping correctly.
3. **Connectivity.** Check the authority URI against the raw source field and the shared node independently. Compare with the [field audit](place-evidence-2026-12-12.md). The Basel pair shares GeoNames 2661604. Only the concert record supplies it in spatial. Both remain disputed. The absence of accepted matches in this offline build precludes a positive match task.
4. **Presentation.** Keep build ced31085697fc0346ea94570, records and controls fixed. Select a record, toggle the three layers independently, open a row for wording and attribution, then follow a shared identifier. Reset restores Catalogue alone. Require identical accessible evidence for each condition, no unrequested object change on a toggle, no horizontal overflow, no dead link in the empty state and no promotion of an unconfirmed match.

Run from the CRASH root with the archived S3 inputs. Use an empty, session-specific output folder outside the repository. Serve only that folder. Browser checks use the optional local Python Playwright installation and Chrome. The static pages require neither at runtime.

```text
python -m analysis.evidence_study <output>
python -m http.server 8786 --bind 127.0.0.1 --directory <output>
python -m analysis.check_evidence_study <screenshots>
```

Open `/?view=field` or `/?view=layer` on that local server. The case picker and URL retain the selected layers. The field layout combines readings on a single row. The layer layout repeats a value in each applicable group. A disclosure always retains the relevant source field. The JSON download contains the case projection. Catalogue wording may include several languages. The compact label is a reading aid. The question mark on Alexandria comes from the explicit qualification in the print title.

## Technical results

The two layouts use one static renderer and one set of precomputed records. The browser check exercises 4 cases × 8 layer combinations × 2 layouts × 2 viewport sizes = 128 states. All passed. It also checks keyboard disclosure, the shared Basel route in both layouts, return navigation, reset, reload and a missing data file. This tests the local experiment only. No external authority record or live catalogue was consulted.

Density measured with the existing check_ui_density.cjs work profile at 1280 × 800 and 360 × 740. Kulm opens with Catalogue. The print shows all layers. Counts cover the first viewport. The compact field layout uses three rows for the print instead of eight. Open evidence remains accessible by keyboard and touch.

| Layout | Case | Width | Headings/levels | Styles | Elements | Words | Boxes/depth | Main top px | Controls/selects | Over limits |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Layer | Kulm | wide | 1/1 | 7 | 17 | 27 | 0/0 | 43 | 5/1 | 0 |
| Layer | Kulm | narrow | 1/1 | 7 | 17 | 27 | 0/0 | 21 | 5/1 | 0 |
| Layer | Print | wide | 1/1 | 8 | 28 | 42 | 0/0 | 43 | 10/1 | 0 |
| Layer | Print | narrow | 1/1 | 8 | 28 | 42 | 0/0 | 21 | 10/1 | 0 |
| Field | Kulm | wide | 1/1 | 6 | 16 | 26 | 0/0 | 43 | 5/1 | 0 |
| Field | Kulm | narrow | 1/1 | 6 | 16 | 26 | 0/0 | 21 | 5/1 | 0 |
| Field | Print | wide | 1/1 | 7 | 18 | 33 | 0/0 | 43 | 5/1 | 0 |
| Field | Print | narrow | 1/1 | 7 | 18 | 33 | 0/0 | 21 | 5/1 | 0 |

## Reader protocol

Ask the questions before disclosing the answer key. Rotate which layout a reader sees first. Assign the same case to different readers in each layout before allowing a crossover. Use a different case on the second pass and record order. Report each case separately. Keep the viewport, query and visible layers fixed within a comparison. Then allow layer changes and record which step led to an answer. Do not count repeat exposure as a new independent observation.

- Kulm. What does 1822 date? The source supplies a year and a period spanning 1822–1828. The project assigns creation. The production date remains open.
- Marseille. What relationship to the letter is established? The place name occurs in spatial. Publication is assigned by a provider rule. A writing location cannot be inferred from that word alone.
- Basel print. Which city is depicted and where was the print made? The wording names Basel for manufacture. The title qualifies Alexandria. Ask this role question after the two tasks below.

### Basel pair

Start with the print and enable Links in both layouts. Treat the two records as one case for counterbalancing. A hidden link is unavailable by design. Exclude such trials from discovery scoring.

1. **Discovery.** Which other record can you reach through the Basel place entry? Open it. Record the first response and navigation path before mentioning the concert. Close this score before the next question.
2. **Attribution.** Show everyone the print and concert record, even after a missed connection. In which of their original spatial fields, if either, does GeoNames 2661604 appear? Ask the reader to indicate the evidence. Record any assistance. Give no feedback on correctness between questions.

**Scoring key.** Score each task separately as correct, incorrect or unanswered. Discovery requires reaching the concert through the shared entry. Attribution requires identifying the concert field alone and showing the field evidence. The print field contains no such URI. The authority match remains disputed. The question concerns the presence of the URI, not who first supplied it to the graph. See the [source comparison](place-evidence-2026-12-12.md#a-link-inherited-from-a-shared-place).

If the reader follows the link and credits both fields, score discovery correct and attribution incorrect. If the reader misses the connection but locates the URI after seeing both records, retain the first score and score attribution on its own evidence. Report the two scores jointly by layout and flag assisted trials. Do not restrict the attribution denominator to successful discoveries.

### Recording and comparison

For each applicable question record the anonymous session code, case, layout, layer state, order, answer, first evidence action and total steps. Score wording, role attribution and identifier origin separately as correct, incorrect or unanswered. Use eligible tasks as denominators. Count unsupported attributions and missed links separately. Treat an explicitly justified unknown as correct where the key leaves the role open. Compare evidence steps among correct answers only. Prefer a layout for a task only when it preserves attribution and discovery while reducing effort. Report conflicting results separately. No reader outcomes have been collected.

## Agent-assisted development log

The shared baseline was edbbd75. The brief required reversible layers, the same source evidence and separate field and layer presentations. The implementation reused the frozen graph, workspace detail packs, URI comparison helper and local Inter font. A single implementation branched at grouping, so elapsed time cannot be allocated independently between layouts. The initial renderer repeated bilingual labels, provenance and an evidence control. It exceeded first-screen style limits. The researcher also found the print view too verbose. The revised brief required one line per value, secondary details at the point of use and visible uncertainty.

Between the recorded checkpoints at 10:58:57 and 11:12:40 UTC, 13 minutes 43 seconds elapsed across implementation, concurrent paper work, automated checks and review. This interval excludes the final reset wording and write-up. Active human time, separate review duration and a non-agent baseline were not instrumented. No efficiency gain is estimated. Read-only agent walkthroughs identified ambiguous link targets, an internal rule name and a reset icon. The revised view names the authority, links the paired record, moves rule codes into the JSON and labels the reset action. These walkthroughs are design feedback, not user study data.
