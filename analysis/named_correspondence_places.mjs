/** Run from the repository root with node analysis/named_correspondence_places.mjs DATA_ROOT. */
import {readFile} from "node:fs/promises";
import {join} from "node:path";
import {searchRecords} from "../site/workspace/search-data.js";
import {createSelectionIndex, eligiblePlaces, eligibleTime} from "../site/workspace/selection.js";

const root = process.argv[2] ?? "data/qa-open-date-20261201/site/data";
const read = async path => JSON.parse(await readFile(join(root, path), "utf8"));
globalThis.fetch = async path => ({ok: true, json: () => read(path.replace(/^data\//, ""))});
const catalog = await read("workspace.json");
const collection = process.argv[3] ?? "wienbibliothek-im-rathaus";
const provider = catalog.collections.find(c => c.id === collection);
const year = process.argv[4] ? Number(process.argv[4]) : undefined;
const queries = collection === "internationale-gustav-mahler-gesellschaft"
  ? ["Symphonie", "Bernstein", "Philharmoniker"]
  : ["Brief an Karl Kraus", "Brief an Ludwig August Frankl", "Nationalgarde", "Revolution",
    "Kaiser Ferdinand", "Wahlmänner", "Wohnhausanlage", "Gemeinde Wien"];
const objects = [];
for (const path of provider.index) {
  const shard = await read(path);
  if (shard.buildVersion !== catalog.buildVersion) throw Error(path);
  for (const [id,title,,types,,,time,places,people,detail] of shard.objects) {
    objects.push({id,title,collectionId:collection,types,time,places,people,detail});
  }
}
const index = createSelectionIndex(objects);
for (const query of queries) {
  const {records} = await searchRecords(catalog, {query,collection,mode:"text",from:year,to:year});
  const ids = new Set(records.map(r => r.id));
  const dated = new Set([...ids].filter(id => eligibleTime(index.objects.get(id).time, false)));
  const mapped = eligiblePlaces(index, {placeRole:"publication",includeProposed:false}, {ids});
  const points = mapped.filter(p => dated.has(p.id));
  const proposed = eligiblePlaces(index, {placeRole:"publication",includeProposed:true}, {ids:dated});
  const unspecific = [...dated].flatMap(id => index.objects.get(id).places.filter(p =>
    p.role === "unknown" && p.status === "asserted" && p.identityStatus === "asserted" &&
    Number.isFinite(p.lat) && Number.isFinite(p.lon)).map(p => ({...p,placeId:p.id,id})));
  const places = [...new Set(points.map(p => p.placeId))];
  const examples = [];
  const examplesFrom = points.length ? points : proposed.length ? proposed : unspecific;
  for (const placeId of [...new Set(examplesFrom.map(p => p.placeId))].slice(0,4)) {
    const p = examplesFrom.find(x => x.placeId === placeId);
    const o = index.objects.get(p.id);
    const details = (await read(provider.details[o.detail])).objects[o.id];
    examples.push({id:o.id,title:o.title,year:o.time.raw,place:p.label,role:p.role,identity:p.identityStatus,
      source:details.originalFields.spatial,uri:details.sourceUrl ?? details.kulturpoolUrl});
  }
  console.log(JSON.stringify({version:catalog.buildVersion,collection,query,year,ids:ids.size,dated:dated.size,
    map:new Set(mapped.map(p => p.id)).size,cube:new Set(points.map(p => p.id)).size,places:places.length,
    proposedCube:new Set(proposed.map(p => p.id)).size,proposedPlaces:new Set(proposed.map(p=>p.placeId)).size,
    unknownDated:new Set(unspecific.map(p=>p.id)).size,unknownPlaces:new Set(unspecific.map(p=>p.placeId)).size,examples}));
}
