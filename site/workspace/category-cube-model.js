import { eligiblePlaces, eligibleTime, intersectsTime, UNKNOWN_TYPE } from "./selection.js";

export function categoryCube(index, work, result, {
  from = null, to = null, hiddenCollections = [], unknownPlaceProposals = false, withoutPlace = false,
} = {}) {
  const hidden = new Set(hiddenCollections);
  const placed = withoutPlace
    ? new Set(eligiblePlaces(index, work, result, unknownPlaceProposals).map(claim => claim.id)) : null;
  const cells = new Map(), shown = new Set(), undated = new Set(), population = new Set();
  let first = Infinity, last = -Infinity;
  let visibleFirst = Infinity, visibleLast = -Infinity;
  const validWindow = from == null || to == null || from <= to;
  for (const id of result.ids) {
    if (placed?.has(id)) continue;
    const object = index.objects.get(id);
    if (hidden.has(object.collectionId)) continue;
    population.add(id);
    const time = object.time;
    const usable = eligibleTime(time, work.includeProposed);
    if (!usable) undated.add(id);
    else {
      first = Math.min(first, time.start);
      last = Math.max(last, time.end);
    }
    const inWindow = usable && validWindow && intersectsTime(time, from, to);
    if (inWindow) {
      shown.add(id);
      visibleFirst = Math.min(visibleFirst, time.start);
      visibleLast = Math.max(visibleLast, time.end);
    }
    for (const type of new Set(object.types?.length ? object.types : [UNKNOWN_TYPE])) {
      if (!cells.has(type)) cells.set(type, { type, count: 0, visible: new Set(), groups: new Map() });
      const cell = cells.get(type);
      cell.count++;
      if (!inWindow) continue;
      cell.visible.add(id);
      const key = JSON.stringify([type, time.start, time.end, time.status === "proposed"]);
      if (!cell.groups.has(key)) cell.groups.set(key, {
        key, type, start: time.start, end: time.end, proposed: time.status === "proposed", ids: new Set(),
      });
      cell.groups.get(key).ids.add(id);
    }
  }
  const ordered = [...cells.values()].sort((a, b) => b.count - a.count || a.type.localeCompare(b.type));
  const fullDomain = first === Infinity ? null : [first, last];
  return {
    cells: typeTreemap(ordered), shown, undated, population, fullDomain,
    domain: shown.size ? [from ?? visibleFirst, to ?? visibleLast] : null,
  };
}

function typeTreemap(cells, bounds = [-1, -0.65, 1, 0.65]) {
  if (cells.length < 2) return cells.map(cell => ({ ...cell, bounds }));
  const total = cells.reduce((sum, cell) => sum + cell.count, 0);
  let split = 1, first = cells[0].count;
  while (split < cells.length - 1 && first + cells[split].count / 2 < total / 2) {
    first += cells[split++].count;
  }
  const [west, south, east, north] = bounds;
  const ratio = first / total;
  if (east - west >= north - south) {
    const dividing = west + (east - west) * ratio;
    return [...typeTreemap(cells.slice(0, split), [west, south, dividing, north]),
      ...typeTreemap(cells.slice(split), [dividing, south, east, north])];
  }
  const dividing = south + (north - south) * ratio;
  return [...typeTreemap(cells.slice(0, split), [west, south, east, dividing]),
    ...typeTreemap(cells.slice(split), [west, dividing, east, north])];
}
