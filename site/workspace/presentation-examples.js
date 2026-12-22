const library = "wienbibliothek-im-rathaus";
const cubeOf = id => ({ view: "cube", cubeFloor: "places", work: JSON.stringify({ collections: { [id]: null } }) });

export const vienna1848Href = "?" + new URLSearchParams({
  ...cubeOf(library), cubeFrom: "1840", cubeTo: "1855", geoRole: "publication", geoProposals: "0", unknownPlaceProposals: "0",
});

/**
 * The cube that Home opens: the Wienbibliothek, whose places cluster in Vienna, or the collection
 * with the most objects to draw where this build has no coordinates for it. Null without any.
 * `cube` is written by scripts/count-cube.mjs. An export without these counts opens the Wienbibliothek.
 */
export function homeCubeHref(catalog) {
  if (catalog.testData) return null;
  const chosen = catalog.collections.find(({ id }) => id === library);
  const largest = catalog.collections.toSorted((a, b) => (b.cube ?? 0) - (a.cube ?? 0))[0];
  const target = chosen && (chosen.cube ?? 1) ? chosen : largest?.cube ? largest : null;
  return target && "?" + new URLSearchParams(cubeOf(target.id));
}
