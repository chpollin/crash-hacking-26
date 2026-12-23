// The published counts of what the processing made of the values (site/workspace_ledger.py).
// Institutions reads them for its question Processing.

const STATES = ["supplied", "normalised", "unreadable", "rule", "llm", "absent", "none"];
const COLUMNS = ["date", "place", "person", "objectType"];

/** Validate the aggregate at the trust boundary; the build already checked its sums. */
export function checkAggregate(aggregate, catalog) {
  if (aggregate?.schemaVersion !== 1 || aggregate.unit !== "object"
      || JSON.stringify(aggregate.states) !== JSON.stringify(STATES)
      || JSON.stringify(aggregate.columns) !== JSON.stringify(COLUMNS)
      || !Array.isArray(aggregate.rows)) {
    throw new Error("Unsupported provenance counts");
  }
  const counts = new Map(catalog.collections.map(row => [row.id, row.count]));
  for (const row of aggregate.rows) {
    if (counts.get(row.collectionId) !== row.count
        || COLUMNS.some(column => !Array.isArray(row.cells?.[column])
          || row.cells[column].length !== STATES.length
          || row.cells[column].reduce((sum, n) => sum + n, 0) !== row.count)) {
      throw new Error("Provenance counts disagree with the catalogue");
    }
  }
  return aggregate;
}
