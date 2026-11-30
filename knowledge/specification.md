# Specification

## Goal

A knowledge layer that represents what agents know about the OPEN Kulturpool holding, and a space-time cube that is organised by it. Every point in the cube can be followed to the entity note that places it, the origin of its place and date, and the Kulturpool record.

## Knowledge layer

- Entity notes for places, persons, periods, themes and collections. A place note carries coordinates, the granularity of the place and the authority identifier it was resolved to.
- Each statement in a note, such as a coordinate, a time span or a connection, records its origin: institution metadata, authority file or agent. Human verified is a separate state set only by a person.
- Records are referenced by Kulturpool identifier and stay in the data store.
- An export turns the layer into the JSON the cube reads: one row per record with place, coordinates, time span, the entity notes involved and the origin of place and date.

## Space-time cube

Geography on the ground plane, time on the vertical axis, one point or column per record or per aggregated group. The map covers Central Europe and extends to Europe; places outside are compressed towards the edge. Selecting a point shows the record, the entity notes and the origin of its placement. Filters by collection, theme and origin, including a view that shows only agent-made placements. Records without a place have their own view next to the map, showing how many there are per collection and how they spread over time.

## Trust check

The CRASH page sets the bar for a top score in Trust: every result leads to its record, and a test compares generated statements with the sources. For the cube this means:

1. **Traceability.** Every point resolves to an entity note and a Kulturpool record. A script checks that each cited record exists and that each placement taken from metadata stands in the cited field.
2. **Agent share.** The share of points whose place or date was set by an agent, per provider.
3. **Faithfulness.** A sample of agent-made placements is judged by a person as supported, unsupported or contradicted by the record. A model may pre-judge; a model judgement alone is not reported as a measurement.
4. **Repeatability.** Running extraction and resolution twice on the same records gives the same placements, with fixed inputs, temperature 0 and a logged run.

## Limits to show

A plausible but wrong connection drawn by the agent, on which the search builds a convincing answer. Sparse records, where the obligation to cite prevents almost every answer. In the Graz Museum records two concrete cases are already visible: the boilerplate opening sentence shared by all descriptions, and the disagreement in precision between the `created` range and the date named in the description.

## Open decisions

- How the two templates are combined in the working vault.
- Which authority files resolve places (GND, GeoNames, Wikidata) and which model runs the extraction.
- Rendering technology for the cube and the aggregation level for several hundred thousand records.
- Size of the judged sample and who judges it.
