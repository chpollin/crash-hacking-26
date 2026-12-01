import { eligiblePlaces, eligibleTime, intersectsTime } from "./selection.js";

export function cubeYearFilter({ from = null, to = null, searchFrom = null, searchTo = null }) {
  return {
    from: from == null ? searchFrom : Math.max(from, searchFrom ?? from),
    to: to == null ? searchTo : Math.min(to, searchTo ?? to),
  };
}

export function geographyGroups(index, work, result, cube, {
  unknownPlaceProposals = false, from = null, to = null, hiddenCollections = [],
  roles = null, includeProposed = null,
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
  const recordedUnknown = new Set();
  const proposedUnknown = new Set();
  const dated = new Set();
  const availableRoles = new Set();
  const activeRoles = roles && new Set(roles);
  const geographic = activeRoles ? { includeProposed: true } : null;
  const datedProposal = includeProposed ?? work.includeProposed;
  const claims = eligiblePlaces(index, work, result, true, geographic);
  for (const claim of claims) {
    const time = index.objects.get(claim.id)?.time;
    const unknownRole = claim.role === "unknown";
    if (!unknownRole && (!cube || eligibleTime(time, true))) availableRoles.add(claim.role);
    const isProposal = claim.status === "proposed" || claim.identityStatus === "proposed";
    if (activeRoles && !unknownRole
      && (!activeRoles.has(claim.role) || (isProposal && !datedProposal))) continue;
    (unknownRole ? proposals : known).add(claim.id);
    if (unknownRole && !unknownPlaceProposals) continue;
    const hasDate = eligibleTime(time, datedProposal);
    if (hasDate) {
      dated.add(claim.id);
      earliest = Math.min(earliest, time.start);
      latest = Math.max(latest, time.end);
    }
    if ((cube || from != null || to != null) && (!hasDate || !validWindow || !intersectsTime(time, from, to))) continue;
    plottable.add(claim.id);
    if (!availableByCollection.has(claim.collectionId)) availableByCollection.set(claim.collectionId, new Set());
    availableByCollection.get(claim.collectionId).add(claim.id);
    const separateProposal = !activeRoles && claim.unknownProposal;
    const placeKey = JSON.stringify([claim.placeId, separateProposal]);
    if (!availableByPlace.has(placeKey)) availableByPlace.set(placeKey, new Set());
    availableByPlace.get(placeKey).add(claim.id);
    const coordinates = cube ? [claim.placeId, time.start, time.end] : [claim.placeId];
    const key = JSON.stringify(separateProposal ? [...coordinates, "unknown-role"] : coordinates);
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
        start: cube ? time.start : null, end: cube ? time.end : null, parts: new Map(), ids: new Set(), explicitIds: new Set(),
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
    part.proposed ||= isProposal || (cube && time.status === "proposed");
    group.ids.add(claim.id);
    if (!unknownRole) group.explicitIds.add(claim.id);
    group.unknownProposal &&= claim.unknownProposal;
    shown.add(claim.id);
    if (unknownRole) (isProposal ? proposedUnknown : recordedUnknown).add(claim.id);
  }
  return {
    groups: [...groups.values()].sort((a, b) => a.label.localeCompare(b.label) || a.start - b.start || a.end - b.end),
    shown, plottable, availableByCollection, availableByPlace, groupCollections, known, proposals, dated, availableRoles,
    recordedUnknown, proposedUnknown,
    domain: first === Infinity ? null : [from ?? first, to ?? last],
    fullDomain: earliest === Infinity ? null : [earliest, latest],
  };
}

export function proposedPlaceEvidence(claim, index, cube) {
  return claim.status === "proposed" || claim.identityStatus === "proposed" ||
    (cube && index.objects.get(claim.id)?.time?.status === "proposed");
}

export function placeRoleSegments(part, index, cube) {
  const byObject = new Map();
  for (const claim of part.claims) {
    if (!byObject.has(claim.id)) byObject.set(claim.id, new Map());
    const objectRoles = byObject.get(claim.id);
    const role = claim.unknownProposal ? "unknown" : claim.role;
    const proposed = proposedPlaceEvidence(claim, index, cube);
    objectRoles.set(role, (objectRoles.get(role) ?? true) && proposed);
  }
  const segments = new Map();
  for (const [id, objectRoles] of byObject) {
    for (const [role, proposed] of objectRoles) {
      const key = `${role}/${proposed}`;
      if (!segments.has(key)) segments.set(key, { role, proposed, weight: 0, ids: new Set() });
      const segment = segments.get(key);
      segment.ids.add(id);
      segment.weight += 1 / objectRoles.size;
    }
  }
  return [...segments].sort(([a], [b]) => a.localeCompare(b)).map(([, segment]) => segment);
}

// Keep intervals spanning two decades at their catalogue dates. Assigning them to
// either bucket would imply a precision the catalogue does not provide.
export function cubeDecadeOverview(spatial, index) {
  const overview = new Map();
  const groups = [];
  for (const [placeId, place] of spatial) {
    const decades = new Map();
    const entries = [];
    for (const entry of place.entries) {
      const { start, end } = entry.group;
      const decade = Math.floor(start / 10) * 10;
      if (end > decade + 9) {
        entries.push(entry);
        continue;
      }
      if (!decades.has(decade)) decades.set(decade, []);
      decades.get(decade).push(entry);
    }
    for (const [start, members] of decades) {
      entries.push(members.length === 1 ? members[0] : combinedDecade(members, start, index));
    }
    entries.sort((a, b) => a.group.start - b.group.start || a.group.end - b.group.end);
    overview.set(placeId, { ...place, entries });
    for (const entry of entries) groups.push(entry.group);
  }
  return { spatial: overview, groups };
}

function combinedDecade(members, start, index) {
  const first = members[0].group;
  const group = { ...first, key: JSON.stringify([first.placeId, "decade", start]),
    start, end: start + 9, decade: true, sourceKeys: new Set(), parts: new Map(),
    ids: new Set(), explicitIds: new Set() };
  const slots = new Set();
  for (const member of members) {
    group.sourceKeys.add(member.group.key);
    group.unknownProposal &&= member.group.unknownProposal;
    for (const id of member.group.explicitIds) group.explicitIds.add(id);
    for (const id of member.group.ids) group.ids.add(id);
    for (const collectionId of member.slots) slots.add(collectionId);
    for (const source of member.parts) {
      if (!group.parts.has(source.collectionId)) {
        group.parts.set(source.collectionId, { collectionId: source.collectionId, ids: new Set(), claims: [] });
      }
      const part = group.parts.get(source.collectionId);
      part.proposed ||= source.proposed;
      for (const id of source.ids) part.ids.add(id);
      for (const claim of source.claims) part.claims.push(claim);
    }
  }
  const parts = [...group.parts.values()].sort((a, b) => a.collectionId.localeCompare(b.collectionId));
  for (const part of parts) part.roleSegments = placeRoleSegments(part, index, true);
  return { group, parts, slots: [...slots].sort((a, b) => a.localeCompare(b)) };
}

export function sharedPlaceRecords(source, ids, places) {
  if (source.unknownProposal) return [];
  const sourceIds = source.explicitIds ? new Set([...ids].filter(id => source.explicitIds.has(id))) : ids;
  const connections = [];
  for (const place of places) {
    if (place.unknownProposal || place.placeId === source.placeId) continue;
    const targetIds = place.explicitIds ?? place.ids;
    const [smaller, larger] = sourceIds.size <= targetIds.size ? [sourceIds, targetIds] : [targetIds, sourceIds];
    const shared = [...smaller].filter(id => larger.has(id));
    if (shared.length) connections.push({ place, ids: shared });
  }
  return connections.sort((a, b) => b.ids.length - a.ids.length || a.place.label.localeCompare(b.place.label));
}
