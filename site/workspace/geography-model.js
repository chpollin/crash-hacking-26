import { eligiblePlaces, eligibleTime, intersectsTime } from "./selection.js";

export function cubeYearFilter({ from = null, to = null, searchFrom = null, searchTo = null }) {
  return {
    from: from == null ? searchFrom : Math.max(from, searchFrom ?? from),
    to: to == null ? searchTo : Math.min(to, searchTo ?? to),
  };
}

export function geographyGroups(index, work, result, cube, {
  unknownPlaceProposals = false, from = null, to = null, hiddenCollections = [],
} = {}) {
  const groups = new Map();
  const shown = new Set();
  const plottable = new Set();
  const availableByCollection = new Map();
  const availableByPlace = new Map();
  const groupCollections = new Map();
  const hidden = new Set(hiddenCollections);
  const validWindow = from == null || to == null || from <= to;
  let first = Infinity;
  let last = -Infinity;
  let earliest = Infinity;
  let latest = -Infinity;
  const known = new Set();
  const proposals = new Set();
  const dated = new Set();
  const claims = eligiblePlaces(index, work, result, true);
  for (const claim of claims) {
    (claim.unknownProposal ? proposals : known).add(claim.id);
    if (claim.unknownProposal && !unknownPlaceProposals) continue;
    const time = cube ? index.objects.get(claim.id)?.time : null;
    if (cube) {
      if (!eligibleTime(time, work.includeProposed)) continue;
      dated.add(claim.id);
      earliest = Math.min(earliest, time.start);
      latest = Math.max(latest, time.end);
      if (!validWindow || !intersectsTime(time, from, to)) continue;
    }
    plottable.add(claim.id);
    if (!availableByCollection.has(claim.collectionId)) availableByCollection.set(claim.collectionId, new Set());
    availableByCollection.get(claim.collectionId).add(claim.id);
    const placeKey = JSON.stringify([claim.placeId, claim.unknownProposal]);
    if (!availableByPlace.has(placeKey)) availableByPlace.set(placeKey, new Set());
    availableByPlace.get(placeKey).add(claim.id);
    const coordinates = cube ? [claim.placeId, time.start, time.end] : [claim.placeId];
    const key = JSON.stringify(claim.unknownProposal ? [...coordinates, "unknown-role"] : coordinates);
    if (cube) {
      if (!groupCollections.has(key)) groupCollections.set(key, new Set());
      groupCollections.get(key).add(claim.collectionId);
    }
    if (hidden.has(claim.collectionId)) continue;
    if (cube) {
      first = Math.min(first, time.start);
      last = Math.max(last, time.end);
    }
    let group = groups.get(key);
    if (!group) {
      group = {
        key, placeId: claim.placeId, unknownProposal: claim.unknownProposal, label: claim.label ?? claim.placeId, lat: claim.lat, lon: claim.lon,
        start: cube ? time.start : null, end: cube ? time.end : null, parts: new Map(), ids: new Set(),
      };
      groups.set(key, group);
    }
    let part = group.parts.get(claim.collectionId);
    if (!part) {
      part = { collectionId: claim.collectionId, ids: new Set(), claims: [] };
      group.parts.set(claim.collectionId, part);
    }
    part.ids.add(claim.id);
    part.claims.push(claim);
    part.proposed ||= claim.status === "proposed" || claim.identityStatus === "proposed" ||
      (cube && time.status === "proposed");
    group.ids.add(claim.id);
    shown.add(claim.id);
  }
  return {
    groups: [...groups.values()].sort((a, b) => a.label.localeCompare(b.label) || a.start - b.start || a.end - b.end),
    shown, plottable, availableByCollection, availableByPlace, groupCollections, known, proposals, dated,
    domain: first === Infinity ? null : [from ?? first, to ?? last],
    fullDomain: earliest === Infinity ? null : [earliest, latest],
  };
}

export function sharedPlaceRecords(source, ids, places) {
  if (source.unknownProposal) return [];
  const connections = [];
  for (const place of places) {
    if (place.unknownProposal || place.placeId === source.placeId) continue;
    const [smaller, larger] = ids.size <= place.ids.size ? [ids, place.ids] : [place.ids, ids];
    const shared = [...smaller].filter(id => larger.has(id));
    if (shared.length) connections.push({ place, ids: shared });
  }
  return connections.sort((a, b) => b.ids.length - a.ids.length || a.place.label.localeCompare(b.place.label));
}
