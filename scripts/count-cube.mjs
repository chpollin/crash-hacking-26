/**
 * Writes for each collection of a build how many of its objects the space-time cube can draw,
 * as `cube` in workspace.json. The Institutions view shows this number before it links to the cube.
 * It is counted with the selection code of the workspace, so the two cannot disagree.
 * Usage: node scripts/count-cube.mjs <directory with workspace.json>
 */
import { randomUUID } from "node:crypto";
import { readFile, rename, writeFile } from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { createRepository } from "../site/workspace/data.js";
import { emptyWork } from "../site/workspace/routes.js";
import { evaluateSelection, geographyCoverage } from "../site/workspace/selection.js";

export async function countCube(directory) {
  const manifest = path.join(directory, "workspace.json");
  const catalog = JSON.parse(await readFile(manifest, "utf8"));
  // The workspace reads its shards with fetch from data/, here they lie in the directory.
  const online = globalThis.fetch;
  globalThis.fetch = async url => ({
    ok: true, json: async () => JSON.parse(await readFile(path.join(directory, url.replace(/^data\//, "")), "utf8")),
  });
  try {
    for (const collection of catalog.collections) {
      const work = { ...emptyWork(), collections: { [collection.id]: null } };
      // A repository of its own per collection lets the finished index leave the memory.
      const index = await createRepository(catalog).loadIndex([collection.id]);
      collection.cube = geographyCoverage(index, work, evaluateSelection(index, work), true).cube;
    }
  } finally {
    globalThis.fetch = online;
  }
  const temporary = manifest + "." + randomUUID() + ".tmp";
  await writeFile(temporary, JSON.stringify(catalog));
  await rename(temporary, manifest);
  return catalog.collections;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (!process.argv[2]) throw new Error("Supply the directory containing workspace.json");
  const collections = await countCube(process.argv[2]);
  const drawn = collections.reduce((sum, { cube }) => sum + cube, 0);
  console.log(`${drawn} objects of ${collections.filter(({ cube }) => cube).length} collections in the cube`);
}
