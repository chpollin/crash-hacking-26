// Rows and mosaic layout of the Provenance view from the published aggregate
// (site/DESIGN.md#provenance-view). Pure functions without DOM, so counting and layout can be
// checked in Node.

// Id, the one word the view uses for the state, and its full wording for tooltips and the table.
export const STATES = [
  ["supplied", "Supplied", "Supplied by the institution"],
  ["normalised", "Normalised", "Supplied, normalised by a rule"],
  ["unreadable", "Unreadable", "Supplied, unreadable or unresolved"],
  ["rule", "By rule", "Added by a rule (proposal)"],
  ["llm", "By LLM", "Added by an LLM (proposal)"],
  ["absent", "Stated none", "The source states none"],
  ["none", "No field", "No field for this value"],
];

export const COLUMNS = ["date", "place", "person", "objectType"];

export const REASONS = {
  unreadable: "Date that no rule reads",
  "depicted-only": "Only a depicted date",
  "open-bound": "Open bound, such as “vor 1883”",
  "invalid-span": "Begin after end",
  disputed: "Disputed identity",
  "not-linked": "No authority link",
  "no-coordinate": "Authority without coordinate",
  "no-statement": "Place value without a place statement",
  "untyped-name": "Name without person evidence",
  unmapped: "Type term without a workspace mapping",
};

// The pooled row of every collection; `ledgerCell=all.<column>` opens its detail.
export const TOTAL_ID = "all";

const stateIds = STATES.map(([id]) => id);

export function stateWord(id) {
  return STATES.find(([key]) => key === id)?.[1] ?? id;
}

/** Validate the aggregate at the trust boundary; the build already checked its sums. */
export function checkAggregate(aggregate, catalog) {
  if (aggregate?.schemaVersion !== 1 || aggregate.unit !== "object"
      || JSON.stringify(aggregate.states) !== JSON.stringify(stateIds)
      || JSON.stringify(aggregate.columns) !== JSON.stringify(COLUMNS)
      || !Array.isArray(aggregate.rows)) {
    throw new Error("Unsupported provenance counts");
  }
  const counts = new Map(catalog.collections.map(row => [row.id, row.count]));
  for (const row of aggregate.rows) {
    if (counts.get(row.collectionId) !== row.count
        || COLUMNS.some(column => !Array.isArray(row.cells?.[column])
          || row.cells[column].length !== stateIds.length
          || row.cells[column].reduce((sum, n) => sum + n, 0) !== row.count)) {
      throw new Error("Provenance counts disagree with the catalogue");
    }
  }
  return aggregate;
}

function addCounters(target, source) {
  for (const [column, states] of Object.entries(source ?? {})) {
    target[column] ??= {};
    for (const [state, counts] of Object.entries(states)) {
      target[column][state] ??= {};
      for (const [key, n] of Object.entries(counts)) {
        target[column][state][key] = (target[column][state][key] ?? 0) + n;
      }
    }
  }
}

/** Pool rows by objects; producers keep their inclusive counts, reasons stay disjoint. */
export function pool(rows, fields) {
  const pooled = {
    ...fields,
    count: 0,
    cells: Object.fromEntries(COLUMNS.map(column => [column, stateIds.map(() => 0)])),
    producers: {},
    reasons: {},
  };
  for (const row of rows) {
    pooled.count += row.count;
    for (const column of COLUMNS) {
      row.cells[column].forEach((n, i) => { pooled.cells[column][i] += n; });
    }
    addCounters(pooled.producers, row.producers);
    addCounters(pooled.reasons, row.reasons);
  }
  return pooled;
}

/** Every collection by size, largest first, and the pooled total. No collection is hidden. */
export function ledgerRows(catalog, aggregate) {
  const names = new Map(catalog.collections.map(row => [row.id, row.name]));
  const rows = aggregate.rows
    .map(row => ({ ...row, kind: "collection", id: row.collectionId, name: names.get(row.collectionId) ?? row.collectionId }))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, "de"));
  return { rows, total: pool(rows, { kind: "total", id: TOTAL_ID, name: "All collections" }) };
}

/** `ledgerCell=<collectionId>.<column>` where the column is one of COLUMNS. */
export function parseCell(value) {
  const match = /^(.+)\.([A-Za-z]+)$/.exec(value ?? "");
  return match && COLUMNS.includes(match[2]) ? { row: match[1], column: match[2] } : null;
}

export function share(count, total) {
  return total ? count / total : 0;
}

function worst(row, side) {
  const sum = row.reduce((a, b) => a + b, 0);
  const max = Math.max(...row);
  const min = Math.min(...row);
  return Math.max(side * side * max / (sum * sum), sum * sum / (side * side * min));
}

/**
 * Squarified treemap of `values`, sorted largest first, in the rectangle: a row grows while its
 * worst aspect ratio improves. Returns one {x, y, w, h} per value in input order, with areas
 * proportional to the values.
 */
export function squarify(values, x, y, w, h) {
  const total = values.reduce((a, b) => a + b, 0);
  const rects = [];
  if (!total || w <= 0 || h <= 0) return values.map(() => ({ x, y, w: 0, h: 0 }));
  const scale = (w * h) / total;
  const areas = values.map(v => v * scale);
  let i = 0;
  let box = { x, y, w, h };
  while (i < areas.length) {
    const side = Math.min(box.w, box.h);
    const row = [areas[i]];
    let j = i + 1;
    while (j < areas.length && worst([...row, areas[j]], side) <= worst(row, side)) row.push(areas[j++]);
    const sum = row.reduce((a, b) => a + b, 0);
    if (box.w >= box.h) {
      // Lay the row as a column at the left edge.
      const width = box.h ? sum / box.h : 0;
      let top = box.y;
      for (const area of row) {
        const height = width ? area / width : 0;
        rects.push({ x: box.x, y: top, w: width, h: height });
        top += height;
      }
      box = { x: box.x + width, y: box.y, w: box.w - width, h: box.h };
    } else {
      const height = box.w ? sum / box.w : 0;
      let left = box.x;
      for (const area of row) {
        const width = height ? area / height : 0;
        rects.push({ x: left, y: box.y, w: width, h: height });
        left += width;
      }
      box = { x: box.x, y: box.y + height, w: box.w, h: box.h - height };
    }
    i = j;
  }
  return rects;
}

/**
 * Tiles of the collections in a panel of w by h pixels. Area follows the object count, except
 * that a collection too small to see or hit is raised to `minArea` square pixels; the rest of
 * the panel shrinks accordingly (a deliberate departure from area truth, named in DESIGN.md).
 */
export function mosaicTiles(rows, w, h, { minArea = 36 } = {}) {
  if (!rows.some(row => row.count)) return [];
  // Raising small values enlarges the sum, so the floor is found by a few fixed-point steps.
  let floor = 0;
  for (let step = 0; step < 4; step += 1) {
    floor = rows.reduce((sum, row) => sum + Math.max(row.count, floor), 0) * minArea / (w * h);
  }
  const rects = squarify(rows.map(row => Math.max(row.count, floor)), 0, 0, w, h);
  return rows.map((row, i) => ({ row, ...rects[i] }));
}

/**
 * The states of one tile as horizontal bands from top to bottom, in the order of STATES. One
 * direction in every tile, so bands compare across tiles (fresh reader, 9 December 2026).
 */
export function strips(counts, tile) {
  const total = counts.reduce((a, b) => a + b, 0);
  let start = 0;
  const out = [];
  counts.forEach((n, i) => {
    if (!n) return;
    const size = tile.h * n / total;
    out.push({ state: stateIds[i], x: tile.x, y: tile.y + start, w: tile.w, h: size });
    start += size;
  });
  return out;
}

/**
 * The tile an arrow key moves to from tile `from` in a panel: the nearest centre that lies in the
 * key's direction, with sideways distance weighted double. Null at the edge of the panel.
 */
export function neighbour(tiles, from, key) {
  const direction = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[key];
  if (!direction) return null;
  const centre = tile => [tile.x + tile.w / 2, tile.y + tile.h / 2];
  const [cx, cy] = centre(tiles[from]);
  let best = null;
  let bestScore = Infinity;
  tiles.forEach((tile, i) => {
    if (i === from) return;
    const [x, y] = centre(tile);
    const along = (x - cx) * direction[0] + (y - cy) * direction[1];
    if (along <= 0.5) return;
    const across = Math.abs((x - cx) * direction[1] + (y - cy) * direction[0]);
    const score = along + 2 * across;
    if (score < bestScore) {
      bestScore = score;
      best = i;
    }
  });
  return best;
}
