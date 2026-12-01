# Space Time ([Kulturpool](https://kulturpool.at/)) Cube

*(by a team of AI agents)*

CRASH 2026, focus area Trust

## The material

Kulturpool, the Austrian cultural heritage aggregator, held 2,662,345 records from 177 collections in its nightly export of 26 November 2026 and publishes the metadata of all of them under CC0. They range from natural history specimens and prints to townscape photographs, letters and devotional pictures. Many records carry a date, far fewer a place, the place labels run from "Europe" to a single house number, and almost none carries coordinates. Where a place is missing, it sometimes stands in the title or the description.

## What we build

1. A documented view of the data. We take every record from the Kulturpool nightly export, analyse its fields, and catalogue the patterns in which dates and places are written.
2. Better places. Every place label is reconciled once against the GND, Wikidata and GeoNames through one fixed cascade of rules, with a report of what each step built so far resolved; an LLM is planned only for the rest. Coordinates come from these authority files only.
3. Clean time. We turn the many date formats into one normalised time span per record and keep the original wording beside it.
4. A map of Europe and a space-time cube with time on its vertical axis. Every record with a place and a time span becomes a point. The Without place view accounts for records that cannot be plotted on the map. Preview images appear where their rights allow, and IIIF deep zoom is planned.
5. A network. Records are linked by shared creators, places and subjects and by correspondence, as far as the data support it.
6. A benchmark for the LLM steps. Each task an LLM takes on has its own prompt, a rule it is compared with, and a sample judged against the record text by an LLM other than the one that produced the value, reported as an estimate.

## How a user can trust it

Every point leads to its Kulturpool record, its institution, its source and its licence. Every place and every date says who made it (the institution, an authority file, a rule, or an LLM), from which wording, and what it concerns (the object, a depicted object, a person, the provenance). An LLM value is a proposal that quotes the record exactly; LLM judges estimate how often such values hold, and only a person could confirm them. The provenance is to be expressed in PROV-O and W3C Web Annotation, so that anyone can check it with standard tools.

## Data and tools

- Kulturpool export, every record as material, built so far from samples of the records OPEN by aggregation rights; images shown according to their own rights
- GND, Wikidata and GeoNames for places and coordinates
- LLMs on the DHinfra.at GPU cluster
- Open code under MIT, documentation under CC BY 4.0
