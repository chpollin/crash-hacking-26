import assert from "node:assert/strict";
import { test } from "node:test";
import { filterModelRecords } from "../../site/shared/model-records.js";
import { rolesOf } from "../../site/shared/state.js";

test("the evidence list includes undated and person-only records under the matching filters", () => {
  const roleList = rolesOf({ roleOrder: ["unassigned", "publication"] });
  const filter = { roleList, roles: [true, true], hidden: new Set(), providers: null, timeSet: false };
  const records = [
    { id: "undated", provider: "archive", y: null, modelEvidence: [{ kind: "place", role: "kp:publicationPlace", place: "vienna" }] },
    { id: "person", provider: "museum", y: 1900, modelEvidence: [{ kind: "place", role: "kp:place", concerns: "person", place: "prague" }] },
  ];
  const ids = (patch) => filterModelRecords(records, { ...filter, ...patch }).map((r) => r.id);
  assert.deepEqual(ids({}), ["undated", "person"]);
  assert.deepEqual(ids({ roles: [true, false] }), ["person"]);
  assert.deepEqual(ids({ from: 1850, timeSet: true }), ["person"]);
  assert.deepEqual(ids({ teil: "undatiert" }), ["undated"]);
  assert.deepEqual(ids({ teil: "datum" }), ["person"]);
  assert.deepEqual(ids({ inPlace: new Set(["vienna"]) }), ["undated"]);
  assert.deepEqual(ids({ providers: new Set(["archive"]), roles: [true, false] }), []);
});
