# INDEX

Knowledge base of crash-hacking-26, following the Promptotyping document functions. Read in this order.

| Document | Function | Question it answers |
|---|---|---|
| [project.md](project.md) | Charter | What is this project, for whom, with which material and method? |
| [plan.md](plan.md) | Planning | In which sample stages does the work proceed, what is decided, what is open? |
| [specification.md](specification.md) | Specification | What must graph, cube and knowledge layer do, and how is Trust checked? |
| [data.md](data.md) | Material | What does the holding contain, under which rights, and how are its fields used per provider? |
| [api.md](api.md) | Material | How do the Kulturpool API and the nightly export behave? |
| [pipeline.md](pipeline.md) | Architecture | Which stages turn records into one JSON-LD graph, in which order, owned by whom? |
| [architecture.md](architecture.md) | Architecture | Which components, which LLM infrastructure, which limits of scale? |
| [data-model.md](data-model.md) | Specification | What is the JSON-LD contract between the stages? |
| [testing.md](testing.md) | Quality assurance | Which checks exist, what do they guarantee, and what is not checked? |
| [relations.md](relations.md) | Domain knowledge | Which relations between records do the data support, measured how? |
| [cube-reference.md](cube-reference.md) | Architecture | How is the regesta space-time cube built, and what do we adopt, adapt or replace? |
| [operators.md](operators.md) | Governance | Which operator owns which package and which paths? |
| [journal.md](journal.md) | Provenance | What is open, and how did we get here? Read its section Open first. |

Outside this folder: `site/DESIGN.md` (design and export contract of the cube), `mission-control/` (board, lane contracts and reports), `vault/HOME.md` (knowledge layer), `knowledge/examples/` (ten records for modelling), `knowledge/figures/` (figures of the holding).

## Terms

- **Kulturpool**: the Austrian cultural heritage aggregator; API at `https://api.kulturpool.at`, nightly export of all records.
- **OPEN**: records whose digital object is Public Domain or CC0. The project's material is OPEN plus the CC licences without a no-derivatives clause, defined in [plan.md](plan.md#material). Kulturpool publishes all metadata under CC0.
- **Sample stages S0 to S3**: deterministic samples; S0 is the whole Graz Museum, S1 ⊂ S2 ⊂ S3 reach from 30 records per provider to the whole OPEN holding.
- **Statement**: one claim about a record, such as a place in a role, with its source field, verbatim value, origin, producer, run and status.
- **Origin**: who made a statement: `institution`, `authority`, `rule` (a deterministic match in free text) or `llm-agent`; human verified is a separate state set only by a person.
- **Knowledge layer**: the generated notes in `vault/`, one per place, person, theme, period and collection.
- **Space-time cube**: the exploration interface, with geography on the ground plane and time on the vertical axis.
- **Trust**: the CRASH focus area asking whether a user can see why a result is there.
