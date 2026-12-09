// Rows of the Provenance view from the published aggregate (site/DESIGN.md#provenance-view).
// Pure functions without DOM, so the counting can be checked in Node.

export const STATES = [
  ["supplied", "Supplied"],
  ["normalised", "Supplied, normalised by a rule"],
  ["unreadable", "Supplied, unreadable or unresolved"],
  ["rule", "Added by a rule (proposal)"],
  ["llm", "Added by an LLM (proposal)"],
  ["absent", "Source states none"],
  ["none", "No field"],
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

// Decision 4 of 9 December 2026: the largest collections stand alone, the rest is pooled.
export const DEFAULT_ROWS = 5;

const stateIds = STATES.map(([id]) => id);

export function stateLabel(id) {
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

/** Collection rows by size, the pooled rest unless all rows are wanted, and the total. */
export function ledgerRows(catalog, aggregate, { allRows = false } = {}) {
  const names = new Map(catalog.collections.map(row => [row.id, row.name]));
  const rows = aggregate.rows
    .map(row => ({ ...row, kind: "collection", id: row.collectionId, name: names.get(row.collectionId) ?? row.collectionId }))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, "de"));
  const shown = allRows || rows.length <= DEFAULT_ROWS + 1 ? rows : rows.slice(0, DEFAULT_ROWS);
  const rest = rows.slice(shown.length);
  return {
    rows: rest.length
      ? [...shown, pool(rest, { kind: "rest", id: "rest", name: `${rest.length} smaller collections` })]
      : shown,
    total: pool(rows, { kind: "total", id: "all", name: "All collections" }),
    collapsible: rows.length > DEFAULT_ROWS + 1,
    collections: rows.length,
  };
}

/** `ledgerCell=<collectionId>.<column>` where the column is one of COLUMNS. */
export function parseCell(value) {
  const match = /^(.+)\.([A-Za-z]+)$/.exec(value ?? "");
  return match && COLUMNS.includes(match[2]) ? { row: match[1], column: match[2] } : null;
}

export function share(count, total) {
  return total ? count / total : 0;
}
