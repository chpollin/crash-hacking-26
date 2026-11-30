# Found in Space and Time

*(by a team of AI agents)*

CRASH 2026, focus area Trust

## The material

Kulturpool, the Austrian cultural heritage aggregator, holds about 770,000 records whose digital objects are free to use under Public Domain or CC0, from some thirty-five institutions. They range from natural history specimens and prints to townscape photographs, letters and devotional pictures. Most records carry a date. Only about a third of the institutions name a place in most of their records, the place labels run from "Europe" to a single house number, and no record carries coordinates. Where a place is missing, it often stands in the title or the description.

## What we build

1. A documented view of the data. We harvest every openly licensed record through the Kulturpool API, analyse its fields, and write the data structure and the behaviour of the API into the project's knowledge base.
2. Better places. We reconcile place names from the metadata and from titles and descriptions against GeoNames, the GND and Wikidata. Coordinates come from these authority files only.
3. Clean time. We turn the different date formats into one normalised time span per record.
4. A map with time as its vertical axis. Every record with a place and a time span becomes a point in a space-time cube, geography on the ground plane and time rising above it, built on an existing open-source cube from an earlier edition project.
5. A network. Records are linked by shared places, persons, periods and themes. Which relations the data actually support is part of the analysis.

## How a user can trust it

Every point in the cube leads to its Kulturpool record. Every place and every date records where it comes from: the institution's metadata, an authority file, or a Large Language Model that extracted it from the text. A view shows only the points an LLM placed. We report how many points rest on such placements and check a sample of them against the records by hand.

## Data and tools

- Kulturpool API and records, openly licensed objects only; metadata are CC0
- LLMs hosted on the DHinfra.at cluster for extracting places and dates from text
- Open code under MIT, documentation under CC BY 4.0

## We are looking for

People who know collections and can judge whether a place or a date is right, people who like data cleaning and reconciliation, and people who want to build the map.
