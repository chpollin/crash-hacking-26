# crash-hacking-26

A project for CRASH 2026, the Cultural Heritage Advanced Search Hackathon in Graz (30 November and 1 December 2026), in the focus area Trust.

## Abstract

crash-hacking-26 turns the 315 openly licensed photographs of the Graz townscape that the Graz Museum provides through Kulturpool into an Obsidian vault and builds a search on it whose answers can be traced to their sources. The photographs, most of them taken by Leopold Bude in the late 1880s and 1890s, come with descriptions, dates and subjects that name streets, buildings and places, many of which have since disappeared. Each record becomes a note that keeps its frozen API response, and places, streets, districts and subjects become entity notes, linked to the GND where the museum provides the link. An agent adds connections between the notes, and every connection records whether it comes from the museum's metadata, was proposed by the agent or was checked by a person. The search answers a question with statements that each cite the note and the record they rest on, and it says when the vault holds no answer. A fixed set of questions checks whether the answers agree with the sources and how many of them depend on connections that only the agent has asserted.

## Goals

1. Build a vault from all OPEN Graz Museum records, with one note per photograph, entity notes for places, streets, districts and subjects, and the frozen API record behind every note.
2. Let an agent curate connections between notes and record the origin of each one as metadata, agent-proposed or human verified.
3. Build a search that answers with cited statements, resolves every citation to note and Kulturpool record, and abstains when the vault has no answer.
4. Run the Trust check on a fixed question set: valid citations, agreement of each statement with its source as judged by a person, abstention on unanswerable questions, identical answers on repeated runs, and the share of answers resting on agent-only connections.
5. Publish code and a demo that opens from a link without an account, and run the same pipeline on a second collection to show that it transfers.

## Layout

| Path | Content |
|---|---|
| `CLAUDE.md` | instructions for agents working in this repository |
| `knowledge/` | project knowledge: charter, data, specification, journal; start at `knowledge/INDEX.md` |
| `scripts/` | exploration and harvesting scripts for the Kulturpool API |
| `templates/research-vault/` | Second Brain Vault template, uninstantiated |
| `templates/grounded-vault/` | Grounded Vault template, uninstantiated |
| `data/` | local harvest output, not versioned, reproducible from `scripts/` |

## Data and rights

Only records whose `edmRightsReusePolicy` is `OPEN` are used, which in Kulturpool means Public Domain or CC0. Results name Kulturpool and the holding institutions. Kulturpool data serve scientific work only.

## Templates

| Folder | Source | Commit |
|---|---|---|
| `templates/research-vault/` | [chpollin/second-brain-vault](https://github.com/chpollin/second-brain-vault) | `24af8a2` (2026-11-26) |
| `templates/grounded-vault/` | [DigitalHumanitiesCraft/grounded-vault](https://github.com/DigitalHumanitiesCraft/grounded-vault) | `e721f51` (2026-11-18) |

Both were copied on 2026-11-30 from a shallow clone of `main`, with their Git history removed. Each keeps its own licence files.

## Licence

Code under MIT (`LICENSE`), documentation under CC BY 4.0. The Kulturpool records keep the rights stated in each record.
