import { token } from "../shared/dom.js";
import { HOME_WINDOW } from "../shared/state.js";

export const DEG = Math.PI / 180;
export const START_CAMERA = { yaw: -18 * DEG, pitch: 32 * DEG, zoom: 1 };
export const CUBE_CAMERA = { ...START_CAMERA, pitch: 22 * DEG };
export const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

let basemapRequest;
export function getBasemap() {
  basemapRequest ??= fetch(new URL("../assets/basemap.json", import.meta.url)).then((response) => {
    if (!response.ok) throw new Error("Basemap unavailable");
    return response.json();
  }).then(basemapPaths).catch(() => null);
  return basemapRequest;
}

export function windowFor(groups, fallback) {
  if (!groups.length) return fallback;
  const longitude = [...new Set(groups.map(({ lon }) => lon))].sort((a, b) => a - b);
  let gap = longitude[0] + 360 - longitude.at(-1), gapIndex = longitude.length - 1;
  for (let i = 0; i < longitude.length - 1; i += 1) {
    const distance = longitude[i + 1] - longitude[i];
    if (distance > gap) {
      gap = distance;
      gapIndex = i;
    }
  }
  const west = longitude[(gapIndex + 1) % longitude.length];
  const east = west + 360 - gap;
  let south = 90, north = -90;
  for (const { lat } of groups) {
    south = Math.min(south, lat);
    north = Math.max(north, lat);
  }
  const ew = Math.min(gap / 2, Math.max(0.35, (east - west) * 0.19));
  const ns = Math.max(0.26, (north - south) * 0.19);
  return [west - ew, Math.max(-90, south - ns), east + ew, Math.min(90, north + ns)];
}

function cameraPoint({ yaw, pitch }) {
  const [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)];
  return (x, y, z) => ({
    x: x * cy + z * sy,
    y: -(y * cp + (-x * sy + z * cy) * sp),
    depth: (-x * sy + z * cy) * cp - y * sp,
  });
}

function projectedBounds(projection, point, highest) {
  const bounds = projection.floor.flatMap(([x, z]) => [point(x, 0, z), point(x, highest, z)]);
  return {
    left: Math.min(...bounds.map((p) => p.x)),
    right: Math.max(...bounds.map((p) => p.x)),
    top: Math.min(...bounds.map((p) => p.y)),
    bottom: Math.max(...bounds.map((p) => p.y)),
  };
}

function cubeHeight(projection, w, ht) {
  // Fit the volume's proportions to this viewport once for the resting camera.
  // Turning the cube then preserves those proportions and uses one pixel scale.
  const { left, right, top, bottom } = projectedBounds(projection, cameraPoint(CUBE_CAMERA), 0);
  const height = (right - left) * ht / w - (bottom - top);
  return clamp(height / Math.cos(CUBE_CAMERA.pitch), 0.72, 2.7);
}

function frame(projection, camera, highest, w, ht, isCube) {
  const point = cameraPoint(camera);
  const { left, right, top, bottom } = projectedBounds(projection, point, highest);
  const scale = (isCube ? 0.9 : 0.78) * camera.zoom * Math.min(w / (right - left), ht / (bottom - top));
  return (x, y, z) => {
    const p = point(x, y, z);
    return {
      x: w / 2 + (p.x - (left + right) / 2) * scale,
      y: ht / 2 + (p.y - (top + bottom) / 2) * scale,
      depth: p.depth,
    };
  };
}

function path(ctx, points, { fill, stroke, weight = 1, close = false }) {
  if (!points.length) return;
  ctx.beginPath();
  points.forEach(({ x, y }, i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
  if (close) ctx.closePath();
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = weight;
    ctx.stroke();
  }
}

function plotFloor(ctx, project, projection, basemap) {
  path(ctx, projection.floor.map(([x, z]) => project(x, 0, z)), {
    fill: token("--ground"), stroke: token("--hairline"), close: true,
  });
  const corners = projection.core.map(([x, z]) => project(x, 0, z));
  path(ctx, corners, { fill: token("--floor"), stroke: token("--map-line"), close: true });
  ctx.save();
  ctx.clip();
  if (basemap) {
    const geographic = (lon, lat) => {
      const [x, z] = projection.linearXZ(lon, lat);
      return project(x, 0, z);
    };
    const origin = geographic(0, 0);
    const east = geographic(1, 0);
    const north = geographic(0, 1);
    const a = east.x - origin.x, b = east.y - origin.y;
    const c = north.x - origin.x, d = north.y - origin.y;
    ctx.transform(a, b, c, d, origin.x, origin.y);
    const scale = Math.sqrt(Math.abs(a * d - b * c));
    for (const shift of [-360, 0, 360]) {
      const [west, , east] = projection.win;
      if (east < HOME_WINDOW[0] + shift || west > HOME_WINDOW[2] + shift) continue;
      ctx.save();
      ctx.translate(shift, 0);
      for (const [outline, color, weight] of basemap) {
        ctx.strokeStyle = token(color);
        ctx.lineWidth = weight / scale;
        ctx.stroke(outline);
      }
      ctx.restore();
    }
  }
  ctx.restore();
}

function basemapPaths(data) {
  if (!data) return null;
  const layers = [[data.rivers, "--map-river", 1], [data.borders, "--map-line", 0.65], [data.coast, "--map-line", 1]];
  return layers.map(([lines, color, weight]) => {
    const outline = new Path2D();
    for (const line of lines ?? []) {
      line.forEach(([lon, lat], index) => index ? outline.lineTo(lon, lat) : outline.moveTo(lon, lat));
    }
    return [outline, color, weight];
  });
}

function ticksFor([first, last]) {
  if (first === last) return [first];
  const rough = (last - first) / 4;
  const magnitude = 10 ** Math.floor(Math.log10(rough));
  const step = Math.max(1, magnitude * ([1, 2, 5, 10].find((f) => f * magnitude >= rough)));
  const ticks = [first];
  for (let year = (Math.floor(first / step) + 1) * step; year < last; year += step) {
    if (Math.min(year - first, last - year) >= (last - first) * 0.10) ticks.push(year);
  }
  return [...ticks, last];
}

function plotTimeAxis(ctx, project, projection, domain, heightFor, singleYearHeight) {
  const [x, z] = projection.core.reduce((left, corner) =>
    project(corner[0], 0, corner[1]).x < project(left[0], 0, left[1]).x ? corner : left);
  const elevated = (year) => domain[0] === domain[1] ? singleYearHeight : heightFor(year);
  const a = project(x, elevated(domain[0]), z);
  const b = project(x, elevated(domain[1]), z);
  const axis = token("--faint");
  const outline = token("--hairline");
  if (domain[0] !== domain[1]) {
    const corners = projection.core.map(([u, v]) => [project(u, elevated(domain[0]), v), project(u, elevated(domain[1]), v)]);
    path(ctx, corners.map(([, top]) => top), { stroke: outline, close: true });
    for (const [bottom, top] of corners) path(ctx, [bottom, top], { stroke: outline });
    path(ctx, [a, b], { stroke: axis });
  } else {
    const level = projection.core.map(([u, v]) => project(u, singleYearHeight, v));
    path(ctx, level, { stroke: outline, close: true });
  }
  ctx.font = '500 12px "Inter", sans-serif';
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (const year of ticksFor(domain)) {
    const p = project(x, elevated(year), z);
    path(ctx, [{ x: p.x - 4, y: p.y }, p], { stroke: axis });
    ctx.fillStyle = axis;
    ctx.fillText(String(year), p.x - 8, p.y);
  }
  ctx.textAlign = "left";
  ctx.fillText("Catalogue dates", Math.max(4, b.x - 8), Math.max(8, b.y - 17));
}

function barFaces(project, x, z, low, high, size) {
  const footprint = [[x - size, z - size], [x + size, z - size], [x + size, z + size], [x - size, z + size]];
  const base = footprint.map(([u, v]) => project(u, low, v));
  const cap = footprint.map(([u, v]) => project(u, high, v));
  const sides = base.map((a, i) => {
    const next = (i + 1) % base.length;
    return { depth: (a.depth + base[next].depth) / 2, points: [a, base[next], cap[next], cap[i]] };
  }).sort((a, b) => a.depth - b.depth).slice(0, 2);
  return [...sides.map(({ points }) => points), cap];
}

function drawBar(ctx, faces, color, selected, proposed) {
  const ink = token(selected ? "--focus" : "--ink");
  ctx.save();
  if (proposed) ctx.setLineDash([3, 2]);
  path(ctx, faces[0], { fill: color, stroke: ink, close: true });
  path(ctx, faces[1], { fill: color, stroke: ink, close: true });
  ctx.globalAlpha = 0.22;
  path(ctx, faces[1], { fill: ink, close: true });
  ctx.globalAlpha = 1;
  path(ctx, faces[2], { fill: color, stroke: ink, weight: selected ? 2 : 1, close: true });
  ctx.restore();
}

function containsPoint(polygon, x, y) {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const a = polygon[i], b = polygon[j];
    if ((a.y > y) !== (b.y > y) && x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x) inside = !inside;
  }
  return inside;
}

function addTimeMark(batch, mark, color, selected, proposed, moving) {
  const { bottom, top, radius } = mark;
  const key = `${mark.part.collectionId}/${selected}/${proposed}`;
  if (!batch.has(key)) batch.set(key, {
    dots: new Path2D(), spans: new Path2D(), marks: [], stamps: new Set(), color, selected, proposed,
  });
  const brush = batch.get(key);
  if (moving) {
    const stamp = `${Math.round(top.x / 3)}/${Math.round(top.y / 3)}/${Math.round(bottom.y / 3)}/${radius}`;
    if (brush.stamps.has(stamp)) return;
    brush.stamps.add(stamp);
  } else brush.marks.push(mark);
  const interval = mark.group.start !== mark.group.end;
  if (interval) {
    const inside = radius - 1;
    brush.spans.rect(top.x - inside / 2, top.y, inside, bottom.y - top.y);
  }
  const r = interval ? radius / 2 : radius;
  const endpoints = interval ? [bottom, top] : [top];
  for (const { x, y } of endpoints) {
    if (moving) {
      // Use inexpensive stamps during movement. The detailed outlines and hit regions
      // are restored when the camera stops, with unchanged counts and positions.
      brush.dots.rect(x - r * 0.8, y - r * 0.8, r * 1.6, r * 1.6);
    } else {
      brush.dots.moveTo(x + r, y);
      brush.dots.arc(x, y, r, 0, Math.PI * 2);
    }
  }
}

function drawTimeMarks(ctx, batch, screen, moving) {
  const ordered = [...batch.values()].sort((a, b) => Number(a.selected) - Number(b.selected));
  for (const { dots, spans, marks, color, selected, proposed } of ordered) {
    ctx.fillStyle = color;
    ctx.strokeStyle = token(selected ? "--focus" : "--ink");
    ctx.setLineDash(proposed ? [3, 2] : []);
    ctx.lineWidth = selected ? 2 : 1;
    if (moving && proposed) ctx.globalAlpha = 0.7;
    ctx.fill(spans);
    ctx.fill(dots);
    ctx.globalAlpha = 1;
    if (!moving) {
      ctx.stroke(spans);
      ctx.stroke(dots);
    }
    for (const mark of marks) screen.push(mark);
  }
  ctx.setLineDash([]);
}

export function paintGeographyFrame(paint, {
  w, ht, projection, camera, isCube, domain, basemap, moving, spatial, places, maxTotal, focused, color,
}) {
  const chartHeight = isCube ? cubeHeight(projection, w, ht) : 0.62;
  const heightFor = domain && domain[0] !== domain[1]
    ? (year) => chartHeight * (year - domain[0]) / (domain[1] - domain[0])
    : () => chartHeight * 0.45;
  const project = frame(projection, camera, chartHeight, w, ht, isCube);
  plotFloor(paint, project, projection, basemap);
  if (domain) plotTimeAxis(paint, project, projection, domain, heightFor, chartHeight * 0.45);
  const screen = [];
  const timeBatch = new Map();
  const a = project(0, 0, 0), b = project(1, 0, 0);
  const barSize = clamp(w / 170, 3, 8) / Math.hypot(a.x - b.x, a.y - b.y);
  const [west, , east] = projection.win;
  const center = (west + east) / 2;
  const sorted = [...spatial.values()].map((place) => {
    const { lon, lat } = place;
    const wrapped = lon + 360 * Math.round((center - lon) / 360);
    const [x, z] = projection.toXZ(wrapped, lat);
    return { ...place, x, z, depth: project(x, 0, z).depth };
  }).sort((a, b) => b.depth - a.depth);
  for (const { placeId, entries, x, z } of sorted) {
    const entirePlace = isCube && focused?.group.key === places.get(placeId).key;
    for (const { group, parts } of entries) {
      let stack = 0;
      parts.forEach((part, i) => {
        const spanX = isCube ? (i - (parts.length - 1) / 2) * 7 : 0;
        const lo = isCube ? heightFor(group.start) : stack;
        const hi = isCube ? heightFor(group.end) : stack + (part.ids.size / maxTotal) * chartHeight;
        stack = hi;
        const bottom = project(x, lo, z);
        const top = project(x, hi, z);
        bottom.x += spanX;
        top.x += spanX;
        const mark = { group, part, bottom, top };
        const selected = entirePlace || (focused?.group.key === group.key && (!focused.part || focused.part === part));
        if (isCube) {
          mark.radius = clamp(Math.round(2 + Math.sqrt(part.ids.size)), 3, 13);
          addTimeMark(timeBatch, mark, color(part.collectionId), Boolean(selected), Boolean(part.proposed), moving);
        } else {
          mark.faces = barFaces(project, x, z, lo, hi, barSize);
          drawBar(paint, mark.faces, color(part.collectionId), selected, part.proposed);
          screen.push(mark);
        }
      });
    }
  }
  if (isCube) drawTimeMarks(paint, timeBatch, screen, moving);
  drawPlaceLabels(paint, project, sorted, places, w, ht);
  return screen;
}

function drawPlaceLabels(paint, project, projectedPlaces, places, width, height) {
  const candidates = projectedPlaces.slice()
    .sort((a, b) => places.get(b.placeId).ids.size - places.get(a.placeId).ids.size);
  paint.font = '500 12px "Inter", sans-serif';
  paint.textBaseline = "top";
  paint.textAlign = "left";
  paint.fillStyle = token("--ink");
  const labels = [];
  const limit = width < 480 ? 5 : 12;
  for (const { placeId, x, z } of candidates) {
    const point = project(x, 0, z);
    const left = point.x + 6;
    const top = point.y + 7;
    if (point.x < 0 || point.y < 0 || left >= width - 3 || top + 14 > height - 3) continue;
    const text = places.get(placeId).label;
    const labelWidth = paint.measureText(text).width;
    if (left + labelWidth > width - 3 || labels.some((label) => Math.abs(label.top - top) < 14 &&
        label.left < left + labelWidth + 7 && left < label.left + label.width + 7)) continue;
    labels.push({ top, left, width: labelWidth });
    paint.fillText(text, left, top);
    if (labels.length === limit) break;
  }
}

export function pickGeographyMark(screen, x, y) {
  for (let i = screen.length - 1; i >= 0; i -= 1) {
    const mark = screen[i];
    const { bottom, top, radius } = mark;
    if (mark.faces) {
      if (mark.faces.some((face) => containsPoint(face, x, y))) return mark;
    } else if (Math.abs(x - top.x) <= radius + 3 && y >= top.y - radius && y <= bottom.y + radius * 0.5) return mark;
  }
  return null;
}
