# crash-hacking-26

A project for CRASH 2026, the Cultural Heritage Advanced Search Hackathon in Graz (30 November and 1 December 2026). Openly licensed cultural heritage records from the Kulturpool API are turned into an Obsidian vault, and search runs on that vault. Every answer has to be traceable back to the record it rests on. The focus area is Trust.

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
