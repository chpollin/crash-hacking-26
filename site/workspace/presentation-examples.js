const library = "wienbibliothek-im-rathaus";
const cubeOf = id => ({ view: "cube", cubeFloor: "places", work: JSON.stringify({ collections: { [id]: null } }) });

export const vienna1848Href = "?" + new URLSearchParams({
  ...cubeOf(library), cubeFrom: "1840", cubeTo: "1855", geoRole: "publication", geoProposals: "0", unknownPlaceProposals: "0",
});

/**
 * The collection that Map and Cube show while nothing is chosen. The Volkskundemuseum has objects in many
 * places and loads in a fraction of the time the larger Wienbibliothek needs. A build without coordinates
 * for it takes the collection with the most objects to draw. Null without any, then both views stay empty.
 * `cube` is written by scripts/count-cube.mjs.
 */
export function exampleCollection(catalog) {
  if (catalog.testData) return null;
  const chosen = catalog.collections.find(({ id }) => id === "volkskundemuseum-wien");
  const largest = catalog.collections.toSorted((a, b) => (b.cube ?? 0) - (a.cube ?? 0))[0];
  return chosen?.cube ? chosen.id : largest?.cube ? largest.id : null;
}
