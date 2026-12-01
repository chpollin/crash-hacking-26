import { candidateSelection, collectionPart, evaluateCandidateSummaries, fieldProfile, UNKNOWN_TYPE } from "./selection.js";

export function summarizeProfile(summary, types) {
  const profile = { total: 0, fields: Object.create(null), types: Object.create(null) };
  const wanted = new Set(types);
  for (const group of summary.profiles) {
    const membership = group.types.length ? group.types : [UNKNOWN_TYPE];
    if (!membership.some(id => wanted.has(id))) continue;
    profile.total += group.count;
    for (const id of membership) profile.types[id] = (profile.types[id] ?? 0) + group.count;
    for (const [id, stats] of Object.entries(group.profile)) {
      const field = profile.fields[id] ??= { present: 0, resolved: 0 };
      field.present += stats.present;
      field.resolved += stats.resolved;
      field.example ??= stats.example;
    }
  }
  return profile;
}

export function participantCounts(result, summary) {
  if (summary) {
    if (result.shared.size !== 1) return null;
    const [descriptor] = result.shared.values();
    return new Map([...descriptor.parts].map(([id, objects]) => [id, objects.count]));
  }

  const participants = new Map([...result.parts.keys()].map(id => [id, new Set()]));
  for (const { parts } of result.shared.values()) {
    for (const [id, objects] of parts) {
      for (const objectId of objects.keys()) participants.get(id).add(objectId);
    }
  }
  return new Map([...participants].map(([id, objects]) => [id, objects.size]));
}

export async function candidatePreview({ id, draft, types, loadIndex, loadSummary }) {
  const collections = { ...draft.collections, [id]: types };
  const selections = Object.keys(collections);
  const work = { ...draft, scope: "full", keys: null };
  if (loadSummary) {
    const data = new Map(await Promise.all(selections.map(async key => [key, await loadSummary(key)])));
    const result = evaluateCandidateSummaries(data, { ...work, collections });
    if (result.reason === "incomplete") throw new Error("Incomplete connection summary");
    return { result, summary: true, profile: types ? summarizeProfile(data.get(id), types) : null };
  }
  const index = await loadIndex(selections);
  const result = candidateSelection(index, work, id, types);
  const profile = types ? fieldProfile(index, collectionPart(index, id, types)) : null;
  return { result, index, profile };
}
