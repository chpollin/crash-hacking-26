# Specification

## Goal

A space-time cube over all OPEN Kulturpool records in which every point can be followed to its Kulturpool record and shows how its place and date were made: taken from the institution, resolved against an authority file, found by a rule in the text, or proposed by an LLM. The cube, the network views and the knowledge layer are built from one JSON-LD graph ([pipeline.md](pipeline.md), [data-model.md](data-model.md)).

## Graph

- Every record carries a normalised time span with its source string, EDTF form and rule, and its place statements with role, verbatim source value, source field, origin, producer, run, status and human-verified flag.
- Places carry granularity, authority identifiers and coordinates taken from an authority record.
- Relations between records carry their type, basis, evidence (the statements they rest on) and the weakest origin of that evidence.
- The graph keeps every record, also those without place or date.

## Space-time cube

- Map of Central Europe on the ground plane, extendable to Europe; time on the vertical axis.
- A record stands at its finest place with coordinates and at the begin year of its span; the span is a vertical line.
- Placements an LLM made are visibly marked (dashed proposal ring), and the detail panel shows how the place and the date were made.
- A composition bar shows how many records are placed and dated, only dated, only placed, or neither; records without place have their own band with their time distribution.
- Layers and filters: collection, origin, place role (publication places as their own layer), specimens off by default.
- Selecting a record shows its record link, its statements and its relations.

Design, interaction and the export contract of `site/data/` are specified in `site/DESIGN.md`.

## Knowledge layer

The vault in `vault/` holds one generated note per place, person, theme, period and collection, built from the graph. Each note lists the statements it rests on with record, source field, verbatim value, origin and status. Notes are never edited by hand; a correction is recorded as a decision in the vault and takes effect once the pipeline applies it.

## Trust check

The CRASH page sets the bar for a top score in Trust: every result leads to its record, and a test compares generated statements with the sources. For the cube this means:

1. **Traceability.** Every point resolves to its record and to the statements that place and date it. A script checks that each cited record exists and that each value taken from metadata stands verbatim in the cited field.
2. **Origin shares.** The share of placed records by origin of their placement (institution, authority, rule, LLM), per provider and per pipeline stage.
3. **Faithfulness.** A sample of authority, rule and LLM placements is judged by a person as supported, unsupported or contradicted by the record. A model may pre-judge; a model judgement alone is not reported as a measurement.
4. **Repeatability.** Running the pipeline twice on the same sample gives identical output, with frozen lookups, temperature 0 and logged runs.

## Limits to show

- A plausible but wrong place, for example a homonym resolved to the wrong town, that the cube then shows with confidence.
- Fields whose meaning differs by provider: a place in `spatial` can be a depicted place, a place of writing, a concert city or an exhibition venue.
- Dates whose precision differs between field and description, such as the Graz Museum's `created` range against the month named in the description.
- The majority of records without a place, which no amount of enrichment from Kulturpool data alone can place.
