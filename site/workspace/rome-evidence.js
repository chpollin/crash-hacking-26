// Frozen S2 extension, item 8350aba158cb07e2.
import evidence from "./rome-evidence.json" with { type: "json" };

export function withArchivedPlace(record) {
  const { recordId, title, claim } = evidence;
  if (record.id !== recordId || record.collectionId !== "albertina" || record.title !== title ||
      record.places?.some(place => place.id === claim.id && place.role === claim.role)) return record;
  return { ...record, places: [...(record.places ?? []), claim] };
}
