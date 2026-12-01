import { createHash, randomUUID } from "node:crypto";
import { readFile, rename, writeFile } from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { proposalMask } from "../site/workspace/proposal-filter.js";
import { withArchivedPlace } from "../site/workspace/rome-evidence.js";

// Each sparse row is sufficient to display a result and open its original detail page.
export async function indexWorkspaceProposals(directory) {
  const manifest = path.join(directory, "workspace.json");
  const catalog = JSON.parse(await readFile(manifest, "utf8"));
  for (const collection of catalog.collections) {
    if (collection.proposalIndex) continue;
    const records = Object.create(null);
    for (const [page, file] of collection.details.entries()) {
      const pack = JSON.parse(await readFile(path.join(directory, file), "utf8"));
      if (pack.buildVersion !== catalog.buildVersion) throw new Error("Proposal shard version mismatch");
      for (const detail of Object.values(pack.objects)) {
        const mask = proposalMask(withArchivedPlace(detail));
        if (mask) records[detail.id] = [mask, detail.title, detail.types, detail.time?.start ?? null,
          detail.time?.end ?? null, page];
      }
    }
    const payload = JSON.stringify({ schemaVersion: 1, buildVersion: catalog.buildVersion, collectionId: collection.id, records });
    const hash = createHash("sha256").update(payload).digest("hex").slice(0, 32);
    collection.proposalIndex = `workspace/proposals-${hash}.json`;
    await writeFile(path.join(directory, collection.proposalIndex), payload);
  }
  const temporary = manifest + "." + randomUUID() + ".tmp";
  await writeFile(temporary, JSON.stringify(catalog));
  await rename(temporary, manifest);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (!process.argv[2]) throw new Error("Supply the directory containing workspace.json");
  await indexWorkspaceProposals(process.argv[2]);
}
