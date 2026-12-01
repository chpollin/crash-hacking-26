// Each field has three bits: rule, model, and both on one assertion.
// The third bit must be set before combining distinct assertions in a record.
const rule = 1;
const llm = 2;
const joint = 4;

function assertionMethod(entry) {
  const status = entry?.status ?? entry?.["kp:status"];
  if (status !== "proposed" && status !== "proposal") return 0;
  const producer = entry.producer ?? entry["kp:producer"];
  const origin = entry.origin ?? entry["kp:origin"];
  if (producer?.startsWith("llm:") || ["llm", "llm-agent"].includes(origin)) return llm;
  if (producer?.startsWith("rule:") || origin === "rule") return rule;
  return 0;
}

function valueMask(field, entry) {
  const methods = assertionMethod(entry) | assertionMethod(entry?.identity);
  const mask = methods === (rule | llm) ? methods | joint : methods;
  return field === "date" ? mask << 3 : mask;
}

export function proposalMask(record) {
  let mask = valueMask("date", record.time);
  for (const span of record.timeSpans ?? []) mask |= valueMask("date", span);
  for (const place of record.places ?? []) mask |= valueMask("place", place);
  return mask;
}

export function matchesProposalMask(mask, state) {
  if (!state?.proposalField) return true;
  const method = { rule, llm, both: joint }[state.proposalMethod] ?? (rule | llm);
  const field = state.proposalField;
  return (field !== "date" && Boolean(mask & method))
    || (field !== "place" && Boolean(mask & (method << 3)));
}

export function matchesProposal(record, state) {
  return !state?.proposalField || matchesProposalMask(proposalMask(record), state);
}

export function proposalValueMatches(field, entry, state) {
  return Boolean(state?.proposalField) && matchesProposalMask(valueMask(field, entry), state);
}
