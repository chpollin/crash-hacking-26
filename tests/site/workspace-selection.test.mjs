import assert from "node:assert/strict";
import test from "node:test";
import {
  candidateSelection,
  collectionPart,
  createSelectionIndex,
  eligiblePlaces,
  eligibleTime,
  evaluateCandidateSummaries,
  evaluateSelection,
  fieldProfile,
  intersectIds,
  intersectsTime,
  UNKNOWN_TYPE,
  validTime,
} from "../../site/workspace/selection.js";

function place(id, role = "depicted", attributes = {}) {
  const [lat, lon] = id === "graz" ? [47.07, 15.44] : [48.21, 16.37];
  return {
    id, role, lat, lon, label: id, origin: "institution", status: "asserted",
    identityStatus: "confirmed", coordinateSource: "authority", ...attributes,
  };
}

function object(id, types, places = [], start = null, end = start, role = "creation") {
  return {
    id, collectionId: id[0], types, places,
    fields: [
      ...(places.length ? ["place"] : []),
      ...places.filter((claim) => claim.role === "depicted").map(() => "depicted"),
      ...(start === null ? [] : ["date"]),
    ],
    resolvedFields: places.length ? ["place"] : [],
    time: start === null ? null : { start, end, role, status: "asserted" },
  };
}

const index = createSelectionIndex([
  object("A1", ["photo"], [place("graz", "depicted", { ref: 0 }), place("graz", "depicted", { ref: 1 })], 1900),
  object("A2", ["photo"], [place("vienna", "creation")]),
  object("A3", ["letter"], [], 1905),
  object("B1", ["photo"], [place("graz")], 1910, 1912),
  object("B2", ["photo"], [place("vienna")], 1920),
  object("C1", ["photo"], [place("vienna")], 1930),
]);

const both = {
  collections: { A: ["photo"], B: ["photo"] },
  connection: { kind: "place", role: "depicted" },
  scope: "full",
};

function presentOnMap(index, work, result) {
  return new Set(eligiblePlaces(index, work, result).map((claim) => claim.id));
}

function presentInCube(index, work, result) {
  return [...presentOnMap(index, work, result)]
    .map((id) => index.objects.get(id))
    .filter((item) => eligibleTime(item.time, work.includeProposed));
}

test("A has three objects, or two photos with role-specific field coverage", () => {
  assert.equal(evaluateSelection(index, { collections: { A: null } }).ids.size, 3);
  const photos = evaluateSelection(index, { collections: { A: ["photo"] } });
  assert.deepEqual([...photos.ids], ["A1", "A2"]);
  const { fields, total } = fieldProfile(index, photos.ids);
  assert.equal(total, 2);
  assert.equal(fields.place.present, 2);
  assert.equal(fields.depicted.present, 1);
  assert.equal(fields.date.present, 1);
});

test("Graz alone is shared because Vienna's roles differ", () => {
  const result = evaluateSelection(index, { ...both, scope: "shared" });
  assert.deepEqual([...result.shared.keys()], ["graz"]);
  const { parts } = result.shared.get("graz");
  assert.deepEqual([...parts.get("A").keys()], ["A1"]);
  assert.deepEqual([...parts.get("B").keys()], ["B1"]);
  assert.deepEqual(parts.get("A").get("A1").map(({ ref }) => ref), [0, 1]);
  const union = evaluateSelection(index, both);
  assert.deepEqual([...union.ids], ["A1", "A2", "B1", "B2"]);
  assert.deepEqual([...presentOnMap(index, both, union)], ["A1", "B1", "B2"]);
  assert.deepEqual(presentInCube(index, both, union).map(({ id }) => id), ["A1", "B1", "B2"]);
});

test("The union opens disjoint collections even when a comparison has no shared key", () => {
  const work = { collections: { A: ["letter"], B: null }, scope: "full" };
  assert.deepEqual([...evaluateSelection(index, work).ids], ["A3", "B1", "B2"]);
  const typeComparison = { ...work, connection: { kind: "type" } };
  assert.equal(evaluateSelection(index, { ...typeComparison, scope: "shared" }).reason, "no-common-key");
  assert.deepEqual([...evaluateSelection(index, typeComparison).ids], ["A3", "B1", "B2"]);
});

test("Opening shared Graz yields equal segments and Cube bounds 1900 to 1912", () => {
  const work = { ...both, scope: "shared" };
  const result = evaluateSelection(index, work);
  assert.deepEqual([...result.ids], ["A1", "B1"]);
  const segments = new Map([
    ["A", new Set()],
    ["B", new Set()],
  ]);
  for (const claim of eligiblePlaces(index, work, result)) {
    assert.equal(claim.placeId, "graz");
    segments.get(claim.collectionId).add(claim.id);
  }
  assert.deepEqual([...segments.values()].map((ids) => ids.size), [1, 1]);
  const cube = presentInCube(index, work, result);
  assert.equal(Math.min(...cube.map(({ time }) => time.start)), 1900);
  assert.equal(Math.max(...cube.map(({ time }) => time.end)), 1912);
  const focus = intersectIds(segments.get("A"), result.ids);
  assert.deepEqual([...focus], ["A1"]);
  const basket = new Set([...focus, ...focus]);
  assert.deepEqual([...basket], ["A1"]);
  const updated = evaluateSelection(index, { collections: { B: ["photo"] } });
  assert.equal(intersectIds(focus, updated.ids).size, 0);
  assert.equal(updated.ids.has("A1"), false);
  assert.deepEqual([...basket], ["A1"]);
});

test("C joins by type, while B and C sharing Vienna do not qualify all three", () => {
  const placePreview = candidateSelection(index, both, "C", ["photo"]);
  assert.equal(placePreview.valid, false);
  assert.equal(placePreview.reason, "no-common-key");
  assert.deepEqual([...placePreview.parts.get("C")], ["C1"]);
  const typePreview = candidateSelection(index, {
    ...both, connection: { kind: "type" },
  }, "C", ["photo"]);
  assert.equal(typePreview.valid, true);
  assert.deepEqual([...typePreview.shared.keys()], ["photo"]);
});

test("A3 remains available by itself even though no map or Cube mark can represent it", () => {
  const work = { collections: { A: ["letter"] } };
  const result = evaluateSelection(index, work);
  assert.deepEqual([...result.ids], ["A3"]);
  assert.equal(presentOnMap(index, work, result).size, 0);
  assert.equal(presentInCube(index, work, result).length, 0);
});

test("Multiple selected places use OR and restrict the visual claims as well as object IDs", () => {
  const extra = createSelectionIndex([
    object("A1", ["photo"], [place("graz"), place("vienna"), place("linz")]),
    object("A2", ["photo"], [place("vienna")]),
    object("B1", ["photo"], [place("graz"), place("linz")]),
    object("B2", ["photo"], [place("vienna")]),
  ]);
  const work = { ...both, scope: "shared", keys: ["graz", "vienna"] };
  const result = evaluateSelection(extra, work);
  assert.deepEqual([...result.ids].sort(), ["A1", "A2", "B1", "B2"]);
  assert.deepEqual(new Set(eligiblePlaces(extra, work, result).map(({ placeId }) => placeId)),
    new Set(["graz", "vienna"]));
  assert.equal(evaluateSelection(extra, { ...work, keys: [] }).reason, "no-selected-key");
});

test("Disputed or unresolved claims fail, while a proposed identity requires opt-in", () => {
  const extra = createSelectionIndex([
    object("A1", ["photo"], [
      place("graz", "depicted", { identityStatus: "proposed" }),
      place("vienna", "depicted", { status: "disputed" }),
      place("linz", "depicted", { identityStatus: "unknown" }),
      place("salzburg", "unknown"),
    ]),
    object("B1", ["photo"], [place("graz"), place("vienna"), place("linz"), place("salzburg")]),
  ]);
  assert.equal(evaluateSelection(extra, { ...both, scope: "shared" }).valid, false);
  const work = { ...both, scope: "shared", includeProposed: true };
  const result = evaluateSelection(extra, work);
  assert.deepEqual([...result.shared.keys()], ["graz"]);
  assert.deepEqual(eligiblePlaces(extra, work, result).map(({ identityStatus }) => identityStatus),
    ["proposed", "confirmed"]);
});

test("People retain both evidence roles and a filtered connection requires a match on each side", () => {
  const extra = createSelectionIndex([
    { ...object("A1", ["photo"]), people: [place("person", "creator")] },
    { ...object("B1", ["photo"]), people: [place("person", "unknown")] },
  ]);
  const work = { ...both, scope: "shared", connection: { kind: "person" } };
  const result = evaluateSelection(extra, work);
  assert.equal(result.shared.get("person").parts.get("A").get("A1")[0].role, "creator");
  assert.equal(result.shared.get("person").parts.get("B").get("B1")[0].role, "unknown");
  assert.equal(evaluateSelection(extra, {
    ...work, connection: { kind: "person", role: "creator" },
  }).valid, false);
});

test("Time uses inclusive intersections and a shared documented dating role", () => {
  const extra = createSelectionIndex([
    object("A1", ["photo"], [], 1900, 1910),
    object("B1", ["photo"], [], 1912, 1920),
    object("C1", ["photo"], [], 1910, 1912, "publication"),
    object("C2", ["photo"], [], 1910, 1912, "unknown"),
  ]);
  const work = { ...both, scope: "shared", connection: { kind: "period", from: 1910, to: 1912 } };
  assert.deepEqual([...evaluateSelection(extra, work).shared.keys()], ["creation"]);
  assert.equal(candidateSelection(extra, work, "C").valid, false);
  assert.equal(evaluateSelection(extra, { ...work, connection: { kind: "period", from: 1910 } }).reason,
    "period");
  assert.equal(intersectsTime({ start: 1900, end: 1910 }, 1910, null), true);
  assert.equal(validTime({ start: 1900, end: null }), false);
  assert.equal(validTime({ start: 1910, end: 1900 }), false);
});

test("A proposed dating requires opt-in and a disputed dating always fails", () => {
  const first = object("A1", ["photo"], [], 1900);
  const second = object("B1", ["photo"], [], 1900);
  const work = { ...both, scope: "shared", connection: { kind: "period", from: 1900, to: 1900 } };
  const proposed = createSelectionIndex([
    first, { ...second, time: { ...second.time, status: "proposed" } },
  ]);
  assert.equal(evaluateSelection(proposed, work).valid, false);
  assert.equal(evaluateSelection(proposed, { ...work, includeProposed: true }).valid, true);
  assert.equal(eligibleTime({ ...second.time, status: "disputed" }, true), false);
  assert.equal(eligibleTime({ ...second.time, status: "unknown" }, true), false);
});

test("Unknown types are selectable, while multi-typed objects count once per group and total", () => {
  const extra = createSelectionIndex([
    object("A1", ["photo", "letter", "photo"]),
    object("A2", []),
    object("B1", [UNKNOWN_TYPE]),
  ]);
  assert.deepEqual([...collectionPart(extra, "A")], ["A1", "A2"]);
  assert.deepEqual([...collectionPart(extra, "A", [UNKNOWN_TYPE])], ["A2"]);
  assert.deepEqual([...collectionPart(extra, "A", ["photo", "letter"])], ["A1"]);
  const { types, total } = fieldProfile(extra, ["A1", "A1", "A2"]);
  assert.equal(total, 2);
  assert.equal(types.photo, 1);
  assert.equal(types.letter, 1);
  assert.equal(types[UNKNOWN_TYPE], 1);
  assert.equal(evaluateSelection(extra, {
    collections: { A: null, B: null }, scope: "shared", connection: { kind: "type" },
  }).valid, false);
});

test("Candidate shards preserve unique per-key counts, comparable roles and all-way intersections", () => {
  const summaries = new Map([
    ["A", {
      profiles: [{ types: ["photo", "other"], count: 2, id: "A1" }, { types: ["letter"], count: 1 }],
      matches: [
        { key: "graz", label: "Graz", kind: "place", types: ["photo", "other"], count: 2,
          id: "A1", claims: [place("graz"), place("graz"), place("graz", "creation")] },
        { key: "vienna", kind: "place", types: ["photo"], count: 1,
          id: "A2", claims: [place("vienna", "creation")] },
      ],
    }],
    ["B", {
      profiles: [{ types: ["photo"], count: 2 }],
      matches: [
        { key: "graz", kind: "place", types: ["photo"], count: 1, id: "B1", claims: [place("graz")] },
        { key: "vienna", kind: "place", types: ["photo"], count: 1, id: "B2", claims: [place("vienna")] },
      ],
    }],
    ["C", {
      profiles: [{ types: ["photo"], count: 1 }],
      matches: [
        { key: "vienna", kind: "place", types: ["photo"], count: 1, id: "C1", claims: [place("vienna")] },
      ],
    }],
  ]);
  const preview = evaluateCandidateSummaries(summaries, both);
  assert.deepEqual([...preview.parts], [["A", 2], ["B", 2]]);
  assert.deepEqual([...preview.shared.keys()], ["graz"]);
  const graz = preview.shared.get("graz");
  assert.equal(graz.parts.get("A").count, 2);
  assert.equal(graz.parts.get("A").examples[0].claims.length, 2);
  assert.equal(graz.parts.get("B").count, 1);
  const all = { ...both, collections: { ...both.collections, C: ["photo"] } };
  assert.equal(evaluateCandidateSummaries(summaries, all).reason, "no-common-key");
  const types = evaluateCandidateSummaries(summaries, { ...all, connection: { kind: "type" } });
  assert.deepEqual([...types.shared.keys()], ["photo"]);
  assert.equal(types.shared.get("photo").parts.get("A").count, 2);
  summaries.delete("C");
  assert.equal(evaluateCandidateSummaries(summaries, all).reason, "incomplete");
});
