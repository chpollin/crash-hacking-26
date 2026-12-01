import { test } from "node:test";
import assert from "node:assert/strict";
import { createProjection } from "../../site/geo/projection.js";
import { paintGeographyFrame, pickGeographyMark } from "../../site/workspace/geography-canvas.js";

test("offscreen places do not use the Map or Cube label budget", (t) => {
  globalThis.document = { documentElement: {} };
  globalThis.getComputedStyle = () => ({ getPropertyValue: () => "" });
  t.after(() => {
    delete globalThis.document;
    delete globalThis.getComputedStyle;
  });
  const projection = createProjection([-10, -10, 10, 10]);
  const offscreen = Array.from({ length: 12 }, (_, i) => ({
    placeId: `edge-${i}`, lon: 10, lat: 0, entries: [],
  }));
  const visible = { placeId: "center", lon: 0, lat: 0, entries: [] };
  const spatial = new Map([...offscreen, visible].map((place) => [place.placeId, place]));
  const places = new Map([...spatial.keys()].map((id) => [id, {
    label: id, ids: new Set(id === "center" ? ["a"] : ["a", "b"]),
  }]));
  const noop = () => {};
  for (const w of [360, 800]) {
    for (const isCube of [false, true]) {
      const labels = [];
      const fills = [];
      const paint = {
        beginPath: noop, closePath: noop, moveTo: noop, lineTo: noop, fill: noop, stroke: noop,
        save: noop, restore: noop, clip: noop, setLineDash: noop,
        fillRect: (...bounds) => fills.push(bounds),
        measureText: (text) => ({ width: text.length * 6 }),
        fillText: (text) => labels.push(text),
      };
      paintGeographyFrame(paint, {
        w, ht: 600, projection, camera: { yaw: 0, pitch: Math.PI / 3, zoom: 2, panX: 0, panY: 0 }, isCube, spatial, places,
      });
      assert.deepEqual(labels, ["center"], `${isCube ? "Cube" : "Map"} at ${w}px`);
      assert.deepEqual(fills, isCube ? [] : [[0, 0, w, 600]]);
    }
  }
});

test("overlapping cube marks favour a nearby year and keep the interval selectable", () => {
  const interval = { group: { start: 1900, end: 1930 }, top: { x: 40, y: 20 }, bottom: { x: 40, y: 80 }, radius: 5 };
  const year = { group: { start: 1910, end: 1910 }, top: { x: 41, y: 54 }, bottom: { x: 41, y: 54 }, radius: 4 };
  assert.equal(pickGeographyMark([year, interval], 40, 54), year);
  assert.equal(pickGeographyMark([year, interval], 45, 70), interval);
  assert.equal(pickGeographyMark([year, interval], 60, 70), null);
});
