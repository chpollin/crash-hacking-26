import { cp, mkdir, readFile, readdir, stat, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { countCube } from "./count-cube.mjs";
import { indexWorkspaceProposals } from "./index-workspace-proposals.mjs";

// Usage: node scripts/prepare-pages-release.mjs DATA_DIRECTORY DESTINATION [HTTPS_DATA_ROOT]
// Without a public host, serve DESTINATION on loopback and open /pages/.
const [dataArg, destinationArg, hostArg] = process.argv.slice(2);
if (!dataArg || !destinationArg) throw new Error("Expected DATA_DIRECTORY DESTINATION [HTTPS_DATA_ROOT]");
const host = hostArg === undefined ? null : new URL(hostArg);
if (host && (host.protocol !== "https:" || host.search || host.hash || host.username || host.password)) {
  throw new Error("Supply an HTTPS data root without credentials, query or fragment");
}
const site = fileURLToPath(new URL("../site/", import.meta.url));
const data = path.resolve(dataArg);
const destination = path.resolve(destinationArg);
const catalogueFile = path.join(data, "workspace.json");
const catalogue = JSON.parse(await readFile(catalogueFile, "utf8"));
if (typeof catalogue.buildVersion !== "string" || !/^[a-f0-9]+$/i.test(catalogue.buildVersion) || catalogue.coverageScope !== "full-open") {
  throw new Error("Expected a versioned full OPEN catalogue");
}
const paths = new Set();
function collect(value) {
  if (typeof value === "string" && value.startsWith("workspace/")) {
    if (!/^workspace\/[\w-]+\.json$/.test(value)) throw new Error("Invalid workspace path: " + value);
    paths.add(value);
  } else if (value && typeof value === "object") {
    Object.values(value).forEach(collect);
  }
}
collect(catalogue);
if (!paths.size) throw new Error("The catalogue references no workspace shards");
for (const name of paths) await stat(path.join(data, name));
const pilot = await readdir(path.join(site, "data")).catch(() => {
  throw new Error("Missing site/data. Build the S2 pilot data first (knowledge/pipeline.md)");
});
await mkdir(destination);
const pages = path.join(destination, "pages");
const releaseData = path.join(destination, "data", catalogue.buildVersion);
await mkdir(pages);
await mkdir(path.join(releaseData, "workspace"), { recursive: true });
for (const name of ["assets", "explore", "fonts", "geo", "houses", "itinerary", "shared", "vendor", "workspace", "main.js", "legacy.js"]) {
  await cp(path.join(site, name), path.join(pages, name), { recursive: true });
}
// Legacy deep links continue to read the pilot's small local data bundle.
for (const name of pilot) {
  if (name !== "workspace" && name !== "workspace.json") {
    await cp(path.join(site, "data", name), path.join(pages, "data", name), { recursive: true });
  }
}
const root = host
  ? new URL(catalogue.buildVersion + "/", host.href.replace(/\/?$/, "/")).href
  : "../data/" + catalogue.buildVersion + "/";
const html = await readFile(path.join(site, "index.html"), "utf8");
const marker = '<meta name="workspace-data-root" content="" />';
if (!html.includes(marker)) throw new Error("Missing data root in index.html");
await writeFile(path.join(pages, "index.html"), html.replace(marker, () => marker.replace('content=""', 'content="' + root.replaceAll("&", "&amp;").replaceAll('"', "&quot;") + '"')));
await writeFile(path.join(pages, ".nojekyll"), "");
for (const name of paths) await cp(path.join(data, name), path.join(releaseData, name));
await cp(catalogueFile, path.join(releaseData, "workspace.json"));
if (catalogue.collections.some(collection => !collection.proposalIndex)) {
  await indexWorkspaceProposals(releaseData);
}
if (catalogue.collections.some(collection => collection.cube === undefined)) await countCube(releaseData);
console.log(`Prepared ${pages} and ${releaseData} (${paths.size} shards). Data URL: ${root}`);
