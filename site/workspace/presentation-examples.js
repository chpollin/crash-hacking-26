const library = "wienbibliothek-im-rathaus";
const libraryCube = { view: "cube", cubeFloor: "places", work: JSON.stringify({ collections: { [library]: null } }) };

const viennaThroughTime = {
  title: "Vienna through time in the Wienbibliothek",
  description: "Find Vienna on the floor of the cube. Zoom from decades to catalogue years and select a thumbnail to open its records.",
};

export const vienna1848Href = "?" + new URLSearchParams({
  ...libraryCube, cubeFrom: "1840", cubeTo: "1855", geoRole: "publication", geoProposals: "0", unknownPlaceProposals: "0",
});

export function homeExample(catalog) {
  if (catalog.testData || !catalog.collections.some(({ id }) => id === library)) return null;
  return { ...viennaThroughTime, href: "?" + new URLSearchParams(libraryCube) };
}
