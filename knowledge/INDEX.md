# INDEX

Knowledge base of crash-hacking-26. Read in this order.

| Document | Question it answers |
|---|---|
| [project.md](project.md) | What is this project, for whom, with which material? |
| [data.md](data.md) | What does the Kulturpool holding contain, under which rights, and how dense are its records? |
| [architecture.md](architecture.md) | Which stages turn records into the cube, and what does the cluster offer? |
| [data-model.md](data-model.md) | What is the JSON-LD contract between pipeline, layer and site? |
| [specification.md](specification.md) | What must the layer and the cube do, and how is Trust checked? |
| [pipeline.md](pipeline.md) | Which stages enrich and model the records into one JSON-LD graph, in which order, owned by whom? |
| [plan.md](plan.md) | In which sample stages and order is the data processed, and what is decided? |
| [operators.md](operators.md) | Which operator owns which package and which paths? |
| [journal.md](journal.md) | What is open, and how did we get here? |

## Terms

- **Kulturpool**: the Austrian cultural heritage aggregator; its API at `https://api.kulturpool.at` serves search, object records and institutions, and a nightly full export.
- **Object rights**: the rights of a record's digital object and preview image (`edmRightsName`); they decide whether an image may be shown. Metadata are CC0 regardless.
- **Knowledge layer**: the vault between records and interface, holding entities, coordinates, time spans, connections and the origin of each statement.
- **Origin**: where a statement comes from, as `institution`, `authority` or `llm-agent`; human verified is a separate state.
- **Space-time cube**: the exploration interface, with geography on the ground plane and time on the vertical axis.
- **Trust**: the CRASH focus area asking whether a user can see why a result is there.
- **Research vault** and **grounded vault**: the two templates under `templates/`; the first supplies conventions for entity notes and agent curation, the second the chain from frozen source to checked statement.
