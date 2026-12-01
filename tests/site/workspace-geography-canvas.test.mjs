import { test } from "node:test";
import assert from "node:assert/strict";
import { createProjection } from "../../site/geo/projection.js";
import { paintGeographyFrame } from "../../site/workspace/geography-canvas.js";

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
      const paint = {
        beginPath: noop, closePath: noop, moveTo: noop, lineTo: noop, fill: noop, stroke: noop,
        save: noop, restore: noop, clip: noop, setLineDash: noop,
        measureText: (text) => ({ width: text.length * 6 }),
        fillText: (text) => labels.push(text),
      };
      paintGeographyFrame(paint, {
        w, ht: 600, projection, camera: { yaw: 0, pitch: Math.PI / 3, zoom: 2 }, isCube, spatial, places,
      });
      assert.deepEqual(labels, ["center"], `${isCube ? "Cube" : "Map"} at ${w}px`);
    }
  }
});
