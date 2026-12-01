export const UNKNOWN_TYPE = "undetermined";
export const DEFAULT_PLACE_ROLE = "depicted";

export function createSelectionIndex(objects = []) {
  const index = { objects: new Map(), collections: new Map() };
  for (const object of objects) {
    if (index.objects.has(object.id)) {
      throw new Error(`Duplicate workspace object ID: ${object.id}`);
    }
    index.objects.set(object.id, object);
    if (!index.collections.has(object.collectionId)) {
      index.collections.set(object.collectionId, new Map());
    }
    index.collections.get(object.collectionId).set(object.id, object);
  }
  return index;
}

function objectTypes(object) {
  return object.types?.length ? object.types : [UNKNOWN_TYPE];
}

export function collectionPart(index, collectionId, types = null) {
  const collection = index.collections.get(collectionId);
  if (!collection) return new Set();
  if (types === null) return new Set(collection.keys());
  const requested = new Set(types);
  const ids = new Set();
  for (const [id, object] of collection) {
    if (objectTypes(object).some((type) => requested.has(type))) ids.add(id);
  }
  return ids;
}

export function fieldProfile(index, ids) {
  const fields = Object.create(null);
  const types = Object.create(null);
  let total = 0;
  for (const id of ids instanceof Set ? ids : new Set(ids)) {
    const object = index.objects.get(id);
    if (!object) continue;
    total += 1;
    for (const type of new Set(objectTypes(object))) {
      types[type] = (types[type] ?? 0) + 1;
    }
    for (const field of new Set(object.fields)) {
      fields[field] ??= { present: 0, resolved: 0 };
      fields[field].present += 1;
    }
    for (const field of new Set(object.resolvedFields)) {
      fields[field] ??= { present: 0, resolved: 0 };
      fields[field].resolved += 1;
    }
  }
  return { total, fields, types };
}

export function validTime(time) {
  return Boolean(time && Number.isInteger(time.start) && Number.isInteger(time.end)
    && time.start <= time.end);
}

export function intersectsTime(time, from, to) {
  return validTime(time) && (from == null || time.end >= from)
    && (to == null || time.start <= to);
}

function explicitRole(role) {
  return Boolean(role && role !== "unknown" && role !== "all");
}

function placeRoleMatches(claimRole, selectedRole) {
  return explicitRole(claimRole) && (!explicitRole(selectedRole) || claimRole === selectedRole);
}

function allowedStatus(status, includeProposed) {
  return status === "asserted" || status === "confirmed"
    || (includeProposed && status === "proposed");
}

export function eligibleTime(time, includeProposed) {
  return validTime(time) && allowedStatus(time.status, includeProposed);
}

function claimEligible(claim, includeProposed) {
  return Boolean(claim.id) && allowedStatus(claim.status, includeProposed)
    && allowedStatus(claim.identityStatus, includeProposed);
}

export function activePlaceRole(work) {
  return work.connection?.kind === "place"
    ? (work.connection.role ?? work.placeRole ?? DEFAULT_PLACE_ROLE)
    : (work.placeRole ?? DEFAULT_PLACE_ROLE);
}

function connectionClaims(object, work) {
  const { kind, role, from, to } = work.connection;
  if (kind === "type") {
    return objectTypes(object).filter((type) => type !== UNKNOWN_TYPE)
      .map((id) => ({ id, label: id }));
  }
  if (kind === "period") {
    const time = object.time;
    if (!eligibleTime(time, work.includeProposed) || !intersectsTime(time, from, to) || !explicitRole(time.role)
      || (explicitRole(role) && time.role !== role)) return [];
    return [{ ...time, id: time.role, label: `${from}–${to}` }];
  }
  const claims = kind === "place" ? object.places : object.people;
  const selectedRole = kind === "place" ? activePlaceRole(work) : role;
  return (claims ?? []).filter((claim) => claimEligible(claim, work.includeProposed)
    && (kind === "place"
      ? placeRoleMatches(claim.role, selectedRole)
      : !explicitRole(selectedRole) || claim.role === selectedRole));
}

function connectionKey(claim, work) {
  if (work.connection.kind === "place" && !explicitRole(activePlaceRole(work))) {
    return JSON.stringify([claim.role, claim.id]);
  }
  return claim.id;
}

function matchingTypes(types, requested) {
  return requested === null || (types?.length ? types : [UNKNOWN_TYPE])
    .some((type) => requested.has(type));
}

function summaryHits(summary, requested, work, acceptedKeys) {
  const keys = new Map();
  const { kind, role, from, to } = work.connection;
  const add = (claim, count, example) => {
    const key = connectionKey(claim, work);
    if (acceptedKeys && !acceptedKeys.has(key)) return;
    if (!keys.has(key)) {
      keys.set(key, { claim, hits: { count: 0, examples: [] } });
    }
    const { hits } = keys.get(key);
    hits.count += count;
    if (example && hits.examples.length < 3) hits.examples.push(example);
  };
  if (kind === "type") {
    for (const profile of summary.profiles) {
      if (!matchingTypes(profile.types, requested)) continue;
      for (const type of new Set(profile.types)) {
        if (type === UNKNOWN_TYPE) continue;
        const claim = { id: type, label: type };
        const example = profile.id ? { id: profile.id, claims: [claim] } : null;
        add(claim, profile.count, example);
      }
    }
    return keys;
  }
  const matchKind = kind === "period" ? "time" : kind;
  const wantedRole = kind === "place" ? activePlaceRole(work) : role;
  for (const match of summary.matches) {
    if (match.kind !== matchKind || !matchingTypes(match.types, requested)) continue;
    const roles = new Map();
    for (const claim of match.claims) {
      if (explicitRole(wantedRole) && claim.role !== wantedRole) continue;
      if (kind === "period") {
        const time = { ...claim, start: match.start, end: match.end };
        if (!eligibleTime(time, work.includeProposed) || !intersectsTime(time, from, to)
          || !explicitRole(claim.role)) continue;
      } else if (!claimEligible({ ...claim, id: match.key }, work.includeProposed)
        || (kind === "place" && !explicitRole(claim.role))) continue;
      const group = kind === "person" ? wantedRole : claim.role;
      if (!roles.has(group)) roles.set(group, []);
      roles.get(group).push(claim);
    }
    for (const [matchedRole, claims] of roles) {
      const id = kind === "period" ? matchedRole : match.key;
      const label = kind === "period" ? `${from}–${to}` : match.label;
      add({ id, label, role: matchedRole }, match.count, { id: match.id, claims });
    }
  }
  return keys;
}

function collectionKeys(index, work, ids, acceptedKeys) {
  const keys = new Map();
  for (const id of ids) {
    for (const claim of connectionClaims(index.objects.get(id), work)) {
      const key = connectionKey(claim, work);
      if (acceptedKeys && !acceptedKeys.has(key)) continue;
      if (!keys.has(key)) keys.set(key, { claim, hits: new Map() });
      const { hits } = keys.get(key);
      if (!hits.has(id)) hits.set(id, []);
      hits.get(id).push(claim);
    }
  }
  return keys;
}

function commonKeys(ordered, work, collectKeys) {
  const shared = new Map();
  for (const [collectionId, part] of ordered) {
    const keys = collectKeys(collectionId, part, shared.size ? shared : null);
    if (shared.size === 0) {
      for (const [key, { claim, hits }] of keys) {
        shared.set(key, {
          id: claim.id,
          label: claim.label ?? claim.id,
          role: work.connection.kind === "person" ? work.connection.role : claim.role,
          parts: new Map([[collectionId, hits]]),
        });
      }
    } else {
      for (const [key, descriptor] of shared) {
        if (keys.has(key)) descriptor.parts.set(collectionId, keys.get(key).hits);
        else shared.delete(key);
      }
    }
    if (shared.size === 0) break;
  }
  return shared;
}

function connectionIssue(connection) {
  if (!["type", "place", "person", "period"].includes(connection?.kind)) return "connection";
  if (connection.kind === "period" && !validTime({ start: connection.from, end: connection.to })) {
    return "period";
  }
  return null;
}

export function evaluateCandidateSummaries(summaries, work) {
  const requested = new Map(Object.entries(work.collections ?? {})
    .map(([id, types]) => [id, types === null ? null : new Set(types)]));
  const parts = new Map();
  const result = { valid: false, parts, shared: new Map(), reason: null };
  for (const [id, types] of requested) {
    const summary = summaries.get(id);
    if (!summary) {
      result.reason = "incomplete";
      return result;
    }
    const count = summary.profiles.reduce((total, profile) => (
      matchingTypes(profile.types, types) ? total + profile.count : total
    ), 0);
    parts.set(id, count);
  }
  if (parts.size === 0 || [...parts.values()].some((count) => count === 0)) {
    result.reason = "empty";
    return result;
  }
  if (parts.size > 1) {
    result.reason = connectionIssue(work.connection);
    if (result.reason) return result;
    const ordered = [...parts].sort((a, b) => a[1] - b[1]);
    result.shared = commonKeys(ordered, work,
      (id, _count, keys) => summaryHits(summaries.get(id), requested.get(id), work, keys));
    if (result.shared.size === 0) {
      result.reason = "no-common-key";
      return result;
    }
  }
  result.valid = true;
  return result;
}

export function evaluateSelection(index, work) {
  const parts = new Map(
    Object.entries(work.collections ?? {})
      .map(([id, types]) => [id, collectionPart(index, id, types)]),
  );
  const result = {
    valid: false, ids: new Set(), parts, shared: new Map(), activeKeys: new Set(), reason: null,
  };
  if (parts.size === 0) {
    result.reason = "empty";
    return result;
  }
  if (work.scope === "shared" && parts.size > 1) {
    if ([...parts.values()].some((ids) => ids.size === 0)) {
      result.reason = "empty";
      return result;
    }
    result.reason = connectionIssue(work.connection);
    if (result.reason) return result;
    const ordered = [...parts].sort((a, b) => a[1].size - b[1].size);
    result.shared = commonKeys(ordered, work,
      (_id, ids, keys) => collectionKeys(index, work, ids, keys));
    if (result.shared.size === 0) {
      result.reason = "no-common-key";
      return result;
    }
    for (const key of work.keys ?? result.shared.keys()) {
      if (!result.shared.has(key)) continue;
      result.activeKeys.add(key);
      for (const hits of result.shared.get(key).parts.values()) {
        for (const id of hits.keys()) result.ids.add(id);
      }
    }
    if (result.ids.size === 0) {
      result.reason = "no-selected-key";
      return result;
    }
  } else {
    for (const ids of parts.values()) {
      for (const id of ids) result.ids.add(id);
    }
    if (result.ids.size === 0) {
      result.reason = "empty";
      return result;
    }
  }
  result.valid = true;
  return result;
}

export function candidateSelection(index, work, collectionId, types = null) {
  return evaluateSelection(index, {
    ...work,
    scope: "shared",
    keys: null,
    collections: { ...work.collections, [collectionId]: types },
  });
}

export function eligiblePlaces(index, work, result, unknownPlaceProposals = false, geographic = null) {
  const role = geographic ? "all" : activePlaceRole(work);
  const includeProposed = geographic?.includeProposed ?? work.includeProposed;
  const placeRestriction = work.scope === "shared" && work.connection?.kind === "place"
    && result.parts.size > 1;
  const output = [];
  for (const id of result.ids) {
    const object = index.objects.get(id);
    for (const claim of object.places ?? []) {
      if (!Number.isFinite(claim.lat) || Math.abs(claim.lat) > 90
        || !Number.isFinite(claim.lon) || Math.abs(claim.lon) > 180) continue;
      const unknownProposal = !placeRestriction && unknownPlaceProposals
        && (!claim.role || claim.role === "unknown") && claim.status === "proposed"
        && claimEligible(claim, true);
        const recordedUnknown = geographic && !placeRestriction && unknownPlaceProposals
          && (!claim.role || claim.role === "unknown") && claim.status === "asserted"
          && claimEligible(claim, includeProposed);
      const explicit = claimEligible(claim, includeProposed) && placeRoleMatches(claim.role, role)
        && (!placeRestriction || result.activeKeys.has(connectionKey(claim, work)));
        if (explicit || unknownProposal || recordedUnknown) {
          output.push({ ...claim, role: claim.role || "unknown", id, placeId: claim.id, collectionId: object.collectionId, unknownProposal });
      }
    }
  }
  return output;
}

export function defaultsToAllGeographicPlaces(work) {
  return work.connection?.kind !== "place"
    && (!work.placeRole || work.placeRole === DEFAULT_PLACE_ROLE || work.placeRole === "all");
}

export function geographyCoverage(index, work, result, allPlaces = false) {
  const mapped = new Set(eligiblePlaces(index, work, result, allPlaces,
    allPlaces ? { includeProposed: true } : null).map(({ id }) => id));
  let cube = 0;
  for (const id of mapped) {
    if (eligibleTime(index.objects.get(id)?.time, allPlaces || work.includeProposed)) cube++;
  }
  return { explorer: result.ids.size, map: mapped.size, cube };
}

export function intersectIds(ids, scope) {
  const intersection = new Set();
  for (const id of ids) {
    if (scope.has(id)) intersection.add(id);
  }
  return intersection;
}
