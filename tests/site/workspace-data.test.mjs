import assert from "node:assert/strict";
import test from "node:test";
import { createRepository } from "../../site/workspace/data.js";

test("tuple indexes and basket lookups share the decoded record", async ({ mock }) => {
  const record = ["ab1", "Portrait", "portrait", ["photo"], ["type"], [], null, [], [], 0];
  const catalog = {
    buildVersion: "v1", ids: { ab: "ab.json" },
    collections: [{ id: "c", count: 1, index: ["index.json"] }],
  };
  const bodies = {
    "ab.json": { objects: { ab1: ["c", 0] } },
    "index.json": { encoding: "tuple-v1", collectionId: "c", objects: [record] },
  };
  const calls = mock.method(globalThis, "fetch", async url => new Response(JSON.stringify({
    buildVersion: "v1", ...bodies[url.slice(5)],
  })));
  const repo = createRepository(catalog);
  const [object] = await repo.lookup(["ab1"]);
  assert.equal(object.title, "Portrait");
  assert.deepEqual(object.types, ["photo"]);
  assert.equal((await repo.loadIndex(["c"])).objects.get("ab1"), object);
  assert.equal(await repo.loadIndex(["c", "c"]), await repo.loadIndex(["c"]));
  assert.equal(calls.mock.callCount(), 2);
  bodies["index.json"].collectionId = "wrong";
  const retrying = createRepository(catalog);
  await assert.rejects(retrying.loadIndex(["c"]), /Invalid collection shard/);
  bodies["index.json"].collectionId = "c";
  assert.equal((await retrying.loadIndex(["c"])).objects.get("ab1").title, "Portrait");
});

test("a failed or stale detail shard can be retried without losing known basket IDs", async ({ mock }) => {
  const catalog = {
    buildVersion: "v1", ids: { ab: "ab.json" },
    collections: [{ id: "c", count: 1, index: ["index.json"], details: ["detail.json"] }],
  };
  const object = { id: "ab1", collectionId: "c", detail: 0 };
  const bodies = {
    "ab.json": { objects: { ab1: ["c", 0] } },
    "index.json": { objects: [object] },
    "detail.json": { buildVersion: "stale", objects: { ab1: { id: "ab1", title: "Test" } } },
  };
  mock.method(globalThis, "fetch", async url => new Response(JSON.stringify({
    buildVersion: "v1", ...bodies[url.slice(5)],
  })));
  const repo = createRepository(catalog);
  assert.deepEqual(await repo.lookup(["ab1", "ab2", "cd3"]), [object]);
  assert.equal((await repo.loadIndex(["c"])).objects.size, 1);
  await assert.rejects(repo.loadDetail(object), /version mismatch/);
  delete bodies["detail.json"].buildVersion;
  assert.equal((await repo.loadDetail(object)).title, "Test");
});

test("retry revalidates the shards of an incomplete collection", async ({ mock }) => {
  const catalog = {
    buildVersion: "v1",
    collections: [
      { id: "a", count: 2, index: ["a-1.json", "a-2.json"] },
      { id: "b", count: 1, index: ["b-1.json"] },
    ],
  };
  const bodies = {
    "a-1.json": [{ id: "a1", collectionId: "a" }],
    "a-2.json": [],
    "b-1.json": [{ id: "b1", collectionId: "b" }],
  };
  const calls = [];
  mock.method(globalThis, "fetch", async (url, options) => {
    calls.push([url, options?.cache]);
    return new Response(JSON.stringify({ buildVersion: "v1", objects: bodies[url.slice(5)] }));
  });
  const repo = createRepository(catalog);
  await assert.rejects(repo.loadIndex(["a", "b"]), /Incomplete collection index/);
  bodies["a-2.json"] = [{ id: "a2", collectionId: "a" }];
  calls.length = 0;
  assert.equal((await repo.loadIndex(["a", "b"])).objects.size, 3);
  assert.deepEqual(calls, [["data/a-1.json", "no-cache"], ["data/a-2.json", "no-cache"]]);
});
