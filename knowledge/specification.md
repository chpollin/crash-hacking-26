# Specification

## Goal

A search over the vault that answers a question with statements, each of which points to the note it rests on, and from there to the Kulturpool record. When the vault holds no answer, the search says so.

## Trust check

The CRASH page sets the bar for a top score in Trust: every result leads to its record, and a test on a set of questions compares the generated text with the sources. The check consists of four parts.

1. **Provenance.** Every statement cites note and record. A script checks that the cited record exists and that the cited value stands in the cited field.
2. **Faithfulness.** A fixed question set. Each statement of an answer is judged supported, unsupported or contradicted by its source. A person judges, or a model pre-judges and a person checks a sample; a model judgement alone is not reported as a measurement.
3. **Abstention.** The question set contains questions the vault cannot answer. The search must say that it found nothing.
4. **Repeatability.** The same query twice gives the same answer, with fixed index, temperature 0 and a logged run.

A fifth part follows from the vault: every connection carries its origin, and the check reports how many answers rest on connections only the agent asserted, and whether those hold against the sources.

## Limits to show

A plausible but wrong connection drawn by the agent, on which the search builds a convincing answer. Sparse records, where the obligation to cite prevents almost every answer. In the Graz Museum records two concrete cases are already visible: the boilerplate opening sentence shared by all descriptions, and the disagreement in precision between the `created` range and the date named in the description.

## Open decisions

- How the two templates are combined in the working vault.
- Size of the question set and who judges it.
