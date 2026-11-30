# Found in Space and Time

*(by a team of AI agents)*

CRASH 2026, focus area Trust

## The material

Kulturpool, the Austrian cultural heritage aggregator, holds about 2.7 million records from some 180 institutions and publishes the metadata of all of them under CC0. They range from natural history specimens and prints to townscape photographs, letters and devotional pictures. Many records carry a date, far fewer a place, the place labels run from "Europe" to a single house number, and almost none carries coordinates. Where a place or a date is missing, it often stands in the title or the description.

## What we build

1. A documented view of the data. We take every record from the Kulturpool nightly export, analyse its fields, and write the data structure and the behaviour of the API into the project's knowledge base.
2. Better places. We reconcile place names against the GND, Wikidata and GeoNames, one fixed cascade of rules first, an LLM only for the rest. Coordinates come from these authority files only.
3. Clean time. We turn the many date formats into one normalised time span per record and keep the original wording beside it.
4. A space-time cube. Every record with a place and a time span becomes a point, geography on the ground plane and time rising above it, with a view of its own for everything that has no place or no date.
5. A network. Records are linked by shared places, persons and themes, as far as the data support it.
6. A benchmark for the LLM steps. Each task an LLM takes on has its own prompt, a rule it is compared with, and a sample judged by two other LLMs against the record text, reported as an estimate.

## How a user can trust it

Every point leads to its Kulturpool record, its institution, its source and its licence. Every place and every date says who made it (the institution, an authority file, a rule, or an LLM), from which wording, and what it concerns (the object, a depicted object, a person, the provenance). An LLM value is a proposal that quotes the record exactly; LLM judges estimate how often such values hold, and only a person could confirm them. The provenance is written in PROV-O and W3C Web Annotation, so anyone can check it with standard tools.

## Data and tools

- Kulturpool export, every record; images shown according to their own rights
- LLMs on the DHinfra.at GPU cluster (deepseek-v4.1-flash, glm-5.3-flash, a reranker and embedding models)
- Open code under MIT, documentation under CC BY 4.0
