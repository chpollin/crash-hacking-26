---
type: knowledge
tags: [knowledge, workflow]
query-topics: [frontmatter, field-profile, note-types]
---

# Convention Frontmatter Field Profiles

## Trigger

Consult when a note is created, when the generator changes, or when a field is to be added. Adapted from the research-vault convention of the same name.

## Required core

```yaml
required: [type, tags]
type: [place, person, theme, period, collection, moc, decision, knowledge, vault-organisation]
status: [generated, draft, complete]
tags_min: 2
tags_max: 4
```

## Profiles

| Type | Required beyond the core | Optional |
|---|---|---|
| place, person, theme, period, collection | `kp-id`, `status: generated`, `same-as`, `human-verified`, `generated-by` | |
| moc | `status: generated`, `generated-by` | |
| decision | `decides`, `verdict`, `decided-by`, `created` | `query-topics` |
| knowledge, vault-organisation | | `query-topics`, `status`, `updated` |

Generated notes carry no `created` or `updated` date, so that two builds on the same data give identical files. A field that stands in no profile is not allowed.

## Related

- [[Convention Entity Notes]]
- [[TAG-TAXONOMY]]
