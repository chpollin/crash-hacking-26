# Relation rules to register in schema/producers.py (from network, 2026-11-30)

The nine relation rules below are what validate_relation needs in merged mode. Each writes kp:rule on a kp:Relation, and on a kp:RecordGroup above 10 records. Origin `rule`, or `llm-agent` for an LLM proposal; status proposal. The one exception is rule:stated-reference.

| id | predicate | basis |
|---|---|---|
| rule:same-place | kp:samePlace | same place entity/authority URI within one place role |
| rule:same-creator | kp:sameCreator | same creator entity/authority URI; string entities scoped per provider |
| rule:same-subject | kp:sameSubject | same theme entity, subject person or authority URI |
| rule:same-period | kp:samePeriod | same decade (merged: from graph kp:timeSpan) |
| rule:part-of | kp:partOf | same isPartOf within one provider |
| rule:same-digital-object | kp:sameDigitalObject | same isShownBy URL |
| rule:same-collecting-event | kp:sameCollectingEvent | Preserved Specimen, same provider, collector and dateMin |
| rule:letter-edge | kp:correspondence | letter creator → name-like subject whose surname is in the title |
| rule:stated-reference | kp:references | origin institution, status stated-by-source; rule only resolves target URI |

Adapter rules (not graph statements in merged mode, optional): rule:graz-place-subject, rule:letter-subject-person, rule:edm-entity-type, rule:publication-place-provider (overlaps rule:provider-spatial-publication), rule:decade-bin, rule:decade-bin-created.

Network switches to the `rule:` prefix and imports the register after the commit. Then it reruns check_relations on S0–S2. Send it the commit.
